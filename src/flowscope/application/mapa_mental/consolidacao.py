"""Consolidação incremental do mapa mental pelo Consolidador."""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import replace

from flowscope.application.mapa_mental.completions import chamar_com_correcao
from flowscope.application.mapa_mental.modelos import FonteColetada
from flowscope.application.mapa_mental.parser import parse_consolidado
from flowscope.application.mapa_mental.prompts import SYSTEM_PROMPT_CONSOLIDADOR
from flowscope.domain.llm import LLMPort
from flowscope.domain.mapa_mental import (
    FonteMapa,
    MapaMental,
    TriagemNoticia,
    UnidadeInvestigacao,
    renderizar_markdown,
)

MAX_UNIDADES_PERSISTIDAS = 200
MAX_UNIDADES_ENVIO = 40
MAX_TEXTO_RESPOSTA = 800
MAX_TEXTO_PERGUNTA = 300
MAX_EVIDENCIAS_POR_UNIDADE = 2
MAX_TRECHO_EVIDENCIA = 160


def _eh_lacuna(unidade: UnidadeInvestigacao) -> bool:
    """Indica se a unidade representa apenas falha de obtenção."""
    return unidade.pergunta == "Lacuna de investigação"


def ha_descobertas(unidades: Sequence[UnidadeInvestigacao]) -> bool:
    """Indica se há ao menos uma resposta fundamentada real."""
    return any(
        not _eh_lacuna(u) and bool(u.resposta.strip()) for u in unidades
    )


def investigacao_acumulada(
    anterior: MapaMental | None,
    unidades: Sequence[UnidadeInvestigacao],
    reprocessar: bool,
) -> tuple[UnidadeInvestigacao, ...]:
    """Retorna o histórico de investigação preservando a evolução."""
    anteriores = (
        () if anterior is None or reprocessar else anterior.investigacao
    )
    return (*anteriores, *unidades)[-MAX_UNIDADES_PERSISTIDAS:]


def fontes_mapa(
    fontes: Sequence[FonteColetada],
    anterior: MapaMental | None,
    atualizado_em: str,
) -> tuple[FonteMapa, ...]:
    """Retorna as fontes coletadas convertidas em fontes persistidas."""
    pendentes = anterior.fontes_por_chave if anterior is not None else {}
    resultado: list[FonteMapa] = []
    for fonte in fontes:
        existente = pendentes.get(fonte.chave)
        processado = (
            existente.processado_em
            if existente is not None and existente.hash == fonte.hash
            else atualizado_em
        )
        resultado.append(
            FonteMapa(
                chave=fonte.chave,
                tipo=fonte.tipo,
                titulo=fonte.titulo,
                caminho=fonte.caminho,
                data=fonte.data,
                hash=fonte.hash,
                processado_em=processado,
            )
        )
    return tuple(resultado)


def _unidade_prompt(unidade: UnidadeInvestigacao) -> dict:
    """Serializa uma descoberta de forma compacta para o Consolidador."""
    return {
        "id_fonte": unidade.id_fonte,
        "pergunta": unidade.pergunta[:MAX_TEXTO_PERGUNTA],
        "resposta": unidade.resposta[:MAX_TEXTO_RESPOSTA],
        "classificacao": unidade.classificacao.value,
        "certeza": unidade.certeza.value,
        "evidencias": [
            {"id_fonte": e.id_fonte, "trecho": e.trecho[:MAX_TRECHO_EVIDENCIA]}
            for e in unidade.evidencias[:MAX_EVIDENCIAS_POR_UNIDADE]
        ],
        "lacunas": list(unidade.lacunas),
        "novas_perguntas": list(unidade.novas_perguntas),
    }


def _selecionar_unidades(
    investigacao: Sequence[UnidadeInvestigacao],
    maximo: int = MAX_UNIDADES_ENVIO,
) -> list[UnidadeInvestigacao]:
    """Seleciona descobertas em rodízio por fonte para manter cobertura."""
    por_fonte: dict[str, list[UnidadeInvestigacao]] = {}
    for unidade in investigacao:
        por_fonte.setdefault(unidade.id_fonte, []).append(unidade)
    selecionadas: list[UnidadeInvestigacao] = []
    posicoes = {chave: 0 for chave in por_fonte}
    while len(selecionadas) < maximo:
        adicionou = False
        for chave, lista in por_fonte.items():
            posicao = posicoes[chave]
            if posicao >= len(lista):
                continue
            selecionadas.append(lista[posicao])
            posicoes[chave] = posicao + 1
            adicionou = True
            if len(selecionadas) >= maximo:
                break
        if not adicionou:
            break
    return selecionadas


def _mensagem_consolidador(
    ticker: str,
    anterior: MapaMental | None,
    fontes: Sequence[FonteMapa],
    investigacao: Sequence[UnidadeInvestigacao],
) -> str:
    """Retorna a entrada do Consolidador com mapa anterior e descobertas."""
    anterior_txt = (
        renderizar_markdown(anterior) if anterior is not None else "(sem mapa)"
    )
    fontes_txt = "\n".join(
        f"- {f.chave} ({f.tipo}) {f.titulo} [{f.data}]" for f in fontes
    )
    enviadas = _selecionar_unidades(investigacao)
    descobertas = json.dumps(
        [_unidade_prompt(u) for u in enviadas],
        ensure_ascii=False,
    )
    return (
        f"Ticker: {ticker}\n\n"
        f"Fontes disponíveis (use estes id_fonte nas evidências):\n{fontes_txt}\n\n"
        f"Mapa anterior:\n{anterior_txt}\n\n"
        f"Novas descobertas:\n{descobertas}"
    )


def consolidar(
    ticker: str,
    anterior: MapaMental | None,
    fontes: Sequence[FonteColetada],
    triagens: tuple[TriagemNoticia, ...],
    unidades: Sequence[UnidadeInvestigacao],
    llm: LLMPort,
    modelo: str,
    *,
    prompt_version: str,
    criado_em: str,
    atualizado_em: str,
    reprocessar: bool,
) -> MapaMental | None:
    """Retorna o mapa consolidado válido, ou ``None`` em resposta inválida."""
    investigacao = investigacao_acumulada(anterior, unidades, reprocessar)
    fontes_m = fontes_mapa(fontes, anterior, atualizado_em)
    reais = [u for u in unidades if not _eh_lacuna(u)]
    if not reais:
        return None
    mensagem = _mensagem_consolidador(ticker, anterior, fontes_m, reais)

    def parser(texto: str) -> object | None:
        return parse_consolidado(
            texto,
            ticker=ticker,
            fontes=fontes_m,
            triagem=triagens,
            investigacao=investigacao,
            prompt_version=prompt_version,
            modelo=modelo,
            criado_em=criado_em,
            atualizado_em=atualizado_em,
        )

    mapa = chamar_com_correcao(
        llm, SYSTEM_PROMPT_CONSOLIDADOR, mensagem, parser
    )
    if not isinstance(mapa, MapaMental):
        return None
    evolucao = anterior.evolucao if anterior is not None else ()
    return replace(mapa, evolucao=(*evolucao, *mapa.evolucao))
