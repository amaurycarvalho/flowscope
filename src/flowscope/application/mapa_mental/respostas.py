"""Execução em lote do Respondedor para fontes e perguntas."""

from __future__ import annotations

import json
import logging
from collections.abc import Sequence

from flowscope.application.mapa_mental.completions import chamar_com_correcao
from flowscope.application.mapa_mental.modelos import (
    FonteColetada,
    PerguntaInvestigacao,
)
from flowscope.application.mapa_mental.parser import (
    parse_respostas_lote,
    unidades_de_respostas,
)
from flowscope.application.mapa_mental.prompts import SYSTEM_PROMPT_RESPONDEDOR
from flowscope.application.mapa_mental.recuperacao import IndiceLexical
from flowscope.domain.llm import LLMPort
from flowscope.domain.mapa_mental import (
    Evidencia,
    UnidadeInvestigacao,
    normalizar_id,
)

logger = logging.getLogger("flowscope")

MAX_TRECHOS_POR_FONTE = 6
MAX_TRECHOS_POR_PERGUNTA = 3


def lacuna(
    fonte: FonteColetada, rodada: int, motivo: str
) -> UnidadeInvestigacao:
    """Retorna uma unidade de lacuna quando a IA não devolve resposta válida."""
    return UnidadeInvestigacao(
        id=normalizar_id(f"{fonte.chave}-{rodada}-lacuna"),
        id_fonte=fonte.chave,
        hash_fonte=fonte.hash,
        pergunta="Lacuna de investigação",
        resposta="Não foi possível obter resposta estruturada.",
        evidencias=(
            Evidencia(
                id_fonte=fonte.chave,
                tipo_fonte=(
                    "documento" if fonte.tipo == "documento" else "noticia"
                ),
                titulo=fonte.titulo,
                caminho_ou_url=fonte.caminho,
                data=fonte.data,
            ),
        ),
        lacunas=(motivo,),
        rodada=rodada,
    )


def _evidencias_fonte(
    fonte: FonteColetada,
    perguntas: Sequence[PerguntaInvestigacao],
    indice: IndiceLexical,
) -> list[object]:
    """Retorna evidências cruzadas únicas e limitadas para a fonte."""
    vistas: set[tuple[str, str]] = set()
    resultado: list[object] = []
    for pergunta in perguntas:
        achados = indice.recuperar(
            pergunta.pergunta,
            excluir_chave=fonte.chave,
            maximo=MAX_TRECHOS_POR_PERGUNTA,
        )
        for achado in achados:
            chave = (achado.id_fonte, achado.trecho)
            if chave in vistas:
                continue
            vistas.add(chave)
            resultado.append(achado)
            if len(resultado) >= MAX_TRECHOS_POR_FONTE:
                return resultado
    return resultado


def _bloco_fonte(
    fonte: FonteColetada,
    perguntas: Sequence[PerguntaInvestigacao],
    evidencias: Sequence[object],
) -> str:
    """Monta o bloco de uma fonte na entrada do Respondedor em lote."""
    perguntas_json = json.dumps(
        [
            {
                "id": p.id,
                "dimensao": p.dimensao,
                "pergunta": p.pergunta,
                "motivo": p.motivo,
            }
            for p in perguntas
        ],
        ensure_ascii=False,
    )
    trechos = "\n".join(
        f"- {getattr(e, 'id_fonte', '')} ({getattr(e, 'titulo', '')}): "
        f"{getattr(e, 'trecho', '')}"
        for e in evidencias
    )
    return (
        f"## Fonte: {fonte.chave}\n"
        f"Tipo: {fonte.tipo} | Título: {fonte.titulo} | Data: {fonte.data}\n"
        f"Conteúdo:\n{fonte.conteudo}\n\n"
        f"Perguntas:\n{perguntas_json}\n\n"
        f"Evidências cruzadas de outras fontes:\n{trechos or '(nenhuma)'}"
    )


def mensagem_respondedor_lote(
    ticker: str,
    itens: Sequence[tuple[FonteColetada, Sequence[PerguntaInvestigacao]]],
    indice: IndiceLexical,
) -> str:
    """Retorna a entrada do Respondedor em lote com evidências cruzadas."""
    blocos = [
        _bloco_fonte(
            fonte,
            perguntas,
            _evidencias_fonte(fonte, perguntas, indice),
        )
        for fonte, perguntas in itens
    ]
    return (
        f"Ticker investigado: {ticker}\n"
        f"Lote de {len(blocos)} fonte(s).\n\n" + "\n\n---\n\n".join(blocos)
    )


def responder_lote(
    ticker: str,
    itens: Sequence[tuple[FonteColetada, list[PerguntaInvestigacao]]],
    todas: Sequence[FonteColetada],
    llm: LLMPort,
    *,
    rodada: int,
    indice: IndiceLexical | None = None,
) -> list[UnidadeInvestigacao]:
    """Retorna unidades de investigação do Respondedor para um lote."""
    if not itens:
        return []
    indice_lexical = indice if indice is not None else IndiceLexical(todas)
    mensagem = mensagem_respondedor_lote(ticker, itens, indice_lexical)
    perguntas_por_fonte = {fonte.chave: perguntas for fonte, perguntas in itens}
    ids = {f.chave for f in todas}

    def parser(texto: str) -> object | None:
        return parse_respostas_lote(
            texto,
            perguntas_por_fonte,
            fontes_validas=ids,
            rodada=rodada,
        )

    respostas = chamar_com_correcao(
        llm, SYSTEM_PROMPT_RESPONDEDOR, mensagem, parser
    )
    if not isinstance(respostas, dict):
        logger.warning(
            "Resposta inválida do Respondedor para %d fonte(s); %s",
            len(itens),
            "dividindo lote" if len(itens) > 1 else "registrando lacuna",
        )
        return _resolver_falha(
            ticker, list(itens), todas, llm, rodada, indice_lexical
        )
    return _converter_respostas(
        ticker,
        list(itens),
        respostas,
        todas,
        llm,
        rodada,
        indice_lexical,
    )


def _converter_respostas(
    ticker: str,
    itens: list[tuple[FonteColetada, list[PerguntaInvestigacao]]],
    respostas: dict,
    todas: Sequence[FonteColetada],
    llm: LLMPort,
    rodada: int,
    indice_lexical: IndiceLexical,
) -> list[UnidadeInvestigacao]:
    """Retorna unidades das respostas válidas e resolve fontes ausentes."""
    unidades: list[UnidadeInvestigacao] = []
    faltantes: list[tuple[FonteColetada, list[PerguntaInvestigacao]]] = []
    for fonte, perguntas in itens:
        respostas_fonte = respostas.get(fonte.chave)
        if not respostas_fonte:
            faltantes.append((fonte, perguntas))
            continue
        unidades.extend(
            unidades_de_respostas(
                respostas_fonte,
                id_fonte=fonte.chave,
                hash_fonte=fonte.hash,
                rodada=rodada,
            )
        )
    if faltantes:
        unidades.extend(
            _resolver_falha(
                ticker, faltantes, todas, llm, rodada, indice_lexical
            )
        )
    return unidades


def _resolver_falha(
    ticker: str,
    itens: list[tuple[FonteColetada, list[PerguntaInvestigacao]]],
    todas: Sequence[FonteColetada],
    llm: LLMPort,
    rodada: int,
    indice_lexical: IndiceLexical,
) -> list[UnidadeInvestigacao]:
    """Divide o lote ao meio recursivamente antes de registrar lacuna."""
    if len(itens) > 1:
        meio = len(itens) // 2
        return responder_lote(
            ticker, itens[:meio], todas, llm, rodada=rodada,
            indice=indice_lexical,
        ) + responder_lote(
            ticker, itens[meio:], todas, llm, rodada=rodada,
            indice=indice_lexical,
        )
    fonte, _ = itens[0]
    return [lacuna(fonte, rodada, "Respostas inválidas")]


def responder_fonte(
    fonte: FonteColetada,
    perguntas: Sequence[PerguntaInvestigacao],
    todas: Sequence[FonteColetada],
    llm: LLMPort,
    *,
    rodada: int,
    ticker: str = "",
    indice: IndiceLexical | None = None,
) -> list[UnidadeInvestigacao]:
    """Retorna respostas do Respondedor para uma única fonte."""
    return responder_lote(
        ticker,
        [(fonte, list(perguntas))],
        todas,
        llm,
        rodada=rodada,
        indice=indice,
    )
