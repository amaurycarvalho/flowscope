"""Helpers de formatação e ramos do mapa mental para a árvore do chat."""

from __future__ import annotations

from flowscope.application.chat.arvore import No, no_folha, no_interno
from flowscope.domain.mapa_mental import (
    ElementoMapa,
    Evidencia,
    GrupoMapa,
    MapaMental,
    RelacaoMapa,
)


def texto_evidencia(evidencia: Evidencia) -> str:
    """Retorna uma evidência formatada para o conteúdo do ramo."""
    partes = [evidencia.id_fonte]
    if evidencia.titulo:
        partes.append(evidencia.titulo)
    if evidencia.caminho_ou_url:
        partes.append(evidencia.caminho_ou_url)
    if evidencia.data:
        partes.append(evidencia.data)
    if evidencia.trecho:
        partes.append(f'"{evidencia.trecho}"')
    return " | ".join(partes)


def evidencias_texto(elemento: ElementoMapa) -> str:
    """Lista as evidências de um elemento em texto."""
    return "\n".join(f"- {texto_evidencia(e)}" for e in elemento.evidencias)


def relacoes_do_elemento(
    elemento: ElementoMapa, relacoes: tuple[RelacaoMapa, ...]
) -> list[RelacaoMapa]:
    """Retorna as relações em que o elemento participa."""
    return [
        r
        for r in relacoes
        if r.origem_id == elemento.id or r.destino_id == elemento.id
    ]


def relacoes_texto(relacoes: list[RelacaoMapa]) -> str:
    """Formata as relações associadas a um elemento."""
    return "\n".join(
        f"- {r.id}: {r.origem_id} -> {r.destino_id} "
        f"({r.tipo.value}, {r.certeza.value}) {r.descricao}"
        for r in relacoes
    )


def meta(base: str, mapa: MapaMental) -> No:
    """Monta a folha de metadados do mapa."""
    fontes = ", ".join(f.chave for f in mapa.fontes)
    conteudo = (
        f"ticker: {mapa.ticker}\n"
        f"atualizado_em: {mapa.atualizado_em}\n"
        f"criado_em: {mapa.criado_em}\n"
        f"modelo: {mapa.modelo}\n"
        f"prompt_version: {mapa.prompt_version}\n"
        f"fontes_processadas: {len(mapa.fontes)}\n"
        f"fontes: {fontes}"
    )
    return no_folha(
        f"{base}/meta",
        "meta",
        conteudo=conteudo,
        campos={
            "ticker": mapa.ticker,
            "modelo": mapa.modelo,
            "prompt_version": mapa.prompt_version,
            "atualizado_em": mapa.atualizado_em,
            "fontes": fontes,
        },
    )


def indice(base: str, mapa: MapaMental) -> No:
    """Monta um índice compacto dos agrupamentos e elementos."""
    linhas = []
    for grupo in GrupoMapa.valores():
        elementos = mapa.elementos_do_grupo(grupo)
        titulos = "; ".join(f"{e.id}: {e.titulo}" for e in elementos)
        linhas.append(f"{grupo.value} ({len(elementos)}): {titulos or '-'}")
    if mapa.relacoes:
        linhas.append(f"relacoes: {len(mapa.relacoes)}")
    if mapa.questoes_abertas:
        linhas.append(f"questoes_em_aberto: {len(mapa.questoes_abertas)}")
    conteudo = "\n".join(linhas)
    return no_folha(
        f"{base}/indice",
        "indice",
        conteudo=conteudo,
        campos={"indice": conteudo},
    )


def relacoes(base: str, mapa: MapaMental) -> No:
    """Monta o ramo de relações transversais do mapa."""
    no_relacoes = no_interno(f"{base}/relacoes", "relacoes")
    for relacao in mapa.relacoes:
        conteudo = (
            f"{relacao.origem_id} -> {relacao.destino_id}\n"
            f"tipo: {relacao.tipo.value}\n"
            f"certeza: {relacao.certeza.value}\n"
            f"sentido: {relacao.sentido}\n"
            f"descricao: {relacao.descricao}\n"
            "evidencias:\n"
            + "\n".join(f"- {texto_evidencia(e)}" for e in relacao.evidencias)
        )
        no_relacoes.filho(
            no_folha(
                f"{base}/relacoes/{relacao.id}",
                relacao.id,
                conteudo=conteudo,
                campos={
                    "origem_id": relacao.origem_id,
                    "destino_id": relacao.destino_id,
                    "tipo": relacao.tipo.value,
                    "certeza": relacao.certeza.value,
                    "descricao": relacao.descricao,
                    "evidencias": "; ".join(e.id_fonte for e in relacao.evidencias),
                },
            )
        )
    return no_relacoes


def questoes(base: str, mapa: MapaMental) -> No:
    """Monta o ramo de questões em aberto."""
    no_questoes = no_interno(f"{base}/questoes-em-aberto", "questoes-em-aberto")
    if not mapa.questoes_abertas:
        no_questoes.filho(
            no_folha(
                f"{base}/questoes-em-aberto/nenhuma",
                "nenhuma",
                conteudo="Sem questões em aberto.",
            )
        )
        return no_questoes
    for indice_q, questao in enumerate(mapa.questoes_abertas, start=1):
        no_questoes.filho(
            no_folha(
                f"{base}/questoes-em-aberto/q-{indice_q}",
                f"q-{indice_q}",
                conteudo=questao,
                campos={"questao": questao},
            )
        )
    return no_questoes


def conteudo_elemento(elemento: ElementoMapa) -> str:
    """Compõe o texto do elemento com sua classificação e metadados."""
    return (
        f"Classificação: {elemento.classificacao.value}\n"
        f"Confiança: {elemento.confianca:.2f}\n"
        f"Materialidade: {elemento.materialidade.value}\n"
        f"Horizonte: {elemento.horizonte.value}\n\n"
        f"{elemento.texto}"
    )
