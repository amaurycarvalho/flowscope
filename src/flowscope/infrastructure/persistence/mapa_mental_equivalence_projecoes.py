"""Derivação das projeções esperadas do mapa para validação de equivalência."""

from __future__ import annotations

from flowscope.domain.mapa_mental import Evidencia, MapaMental
from flowscope.infrastructure.persistence.mapa_mental_codecs import MindMapCodec
from flowscope.infrastructure.persistence.mapa_mental_repository import (
    LinhaMapaMental,
    MindMapRepository,
)


def comparar_metadado(
    falhas: list[str],
    ticker: str,
    linha: LinhaMapaMental,
    mapa: MapaMental,
    digest: str,
) -> None:
    """Compara os metadados de uma linha persistida com o mapa legado."""
    esperado = (
        mapa.schema_version,
        mapa.prompt_version,
        mapa.modelo,
        mapa.criado_em,
        mapa.atualizado_em,
        digest,
    )
    atual = (
        linha.schema_version,
        linha.prompt_version,
        linha.modelo,
        linha.criado_em,
        linha.atualizado_em,
        linha.hash_conteudo,
    )
    if esperado != atual:
        falhas.append(f"{ticker}: metadados divergentes")
    if linha.instrumento_id is None:
        falhas.append(f"{ticker}: instrumento ausente")


def projecoes_esperadas(
    repo: MindMapRepository,
    ticker: str,
    mapa: MapaMental,
    codec: MindMapCodec,
) -> dict[str, tuple[tuple[object, ...], ...]]:
    """Deriva todas as projeções esperadas a partir do mapa legado."""
    return {
        "fontes": projecao_fontes(mapa),
        "elementos": projecao_elementos(mapa, codec),
        "relacoes": projecao_relacoes(mapa),
        "evidencias": projecao_evidencias(repo, ticker, mapa),
        "questoes": tuple(
            (ordem, texto)
            for ordem, texto in enumerate(mapa.questoes_abertas, start=1)
        ),
        "evolucao": tuple(
            (
                ordem,
                item.data,
                item.elemento_id,
                item.interpretacao_anterior,
                item.nova_evidencia,
                item.motivo,
            )
            for ordem, item in enumerate(mapa.evolucao, start=1)
        ),
    }


def projecao_evidencias(
    repo: MindMapRepository, ticker: str, mapa: MapaMental
) -> tuple[tuple[object, ...], ...]:
    """Deriva as evidências esperadas com vínculo de documento resolvido."""
    linhas: list[tuple[object, ...]] = []
    for contexto_tipo, contexto_id, evidencias in _contextos_evidencia(mapa):
        for ordem, evidencia in enumerate(evidencias, start=1):
            linhas.append(
                (
                    contexto_tipo,
                    contexto_id,
                    ordem,
                    evidencia.id_fonte,
                    evidencia.tipo_fonte,
                    evidencia.titulo,
                    evidencia.caminho_ou_url,
                    evidencia.data,
                    evidencia.trecho,
                    repo.documento_id_esperado(ticker, evidencia),
                )
            )
    return tuple(
        sorted(
            linhas,
            key=lambda item: (str(item[0]), str(item[1]), int(item[2])),
        )
    )


def projecao_fontes(mapa: MapaMental) -> tuple[tuple[object, ...], ...]:
    """Deriva as fontes projetadas a partir do mapa."""
    return tuple(
        (
            fonte.chave,
            fonte.tipo,
            fonte.titulo,
            fonte.caminho,
            fonte.data,
            fonte.hash,
            fonte.processado_em,
        )
        for fonte in sorted(mapa.fontes, key=lambda item: item.chave)
    )


def projecao_elementos(
    mapa: MapaMental, codec: MindMapCodec
) -> tuple[tuple[object, ...], ...]:
    """Deriva os elementos projetados com confiança REAL."""
    return tuple(
        (
            elemento.id,
            elemento.grupo.value,
            elemento.subgrupo,
            elemento.titulo,
            elemento.texto,
            elemento.classificacao.value,
            codec.codificar_confianca(elemento.confianca),
            elemento.materialidade.value,
            elemento.horizonte.value,
            elemento.atualizado_em,
        )
        for elemento in sorted(mapa.elementos, key=lambda item: item.id)
    )


def projecao_relacoes(mapa: MapaMental) -> tuple[tuple[object, ...], ...]:
    """Deriva as relações projetadas a partir do mapa."""
    return tuple(
        (
            relacao.id,
            relacao.origem_id,
            relacao.destino_id,
            relacao.tipo.value,
            relacao.sentido,
            relacao.descricao,
            relacao.certeza.value,
        )
        for relacao in sorted(mapa.relacoes, key=lambda item: item.id)
    )


def _contextos_evidencia(
    mapa: MapaMental,
) -> list[tuple[str, str, tuple[Evidencia, ...]]]:
    """Lista os contextos de evidência de elementos e relações."""
    contextos = [
        ("elemento", elemento.id, elemento.evidencias)
        for elemento in mapa.elementos
    ]
    contextos.extend(
        ("relacao", relacao.id, relacao.evidencias)
        for relacao in mapa.relacoes
    )
    return contextos


__all__ = [
    "comparar_metadado",
    "projecao_elementos",
    "projecao_evidencias",
    "projecao_fontes",
    "projecao_relacoes",
    "projecoes_esperadas",
]
