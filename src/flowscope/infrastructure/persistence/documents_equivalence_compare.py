"""Comparações campo a campo usadas na equivalência de documentos."""
from __future__ import annotations

from flowscope.domain.fii.guidance import AvaliacaoGuidance
from flowscope.domain.renda_fixa import CarteiraInferencias
from flowscope.infrastructure.persistence.documents_codecs import (
    avaliacao_de_dict,
)


def _comparar_guidance(
    legado: dict[str, dict[str, AvaliacaoGuidance]],
    banco: dict[str, dict[str, AvaliacaoGuidance]],
) -> bool:
    """Compara ledgers de guidance campo a campo, incluindo decimais."""
    if set(legado) != set(banco):
        return False
    for ticker, entradas in legado.items():
        outras = banco.get(ticker, {})
        if set(entradas) != set(outras):
            return False
        for chave, avaliacao in entradas.items():
            if avaliacao_de_dict(avaliacao) != avaliacao_de_dict(outras[chave]):
                return False
    return True


def _comparar_inferencias(
    legado: dict[str, CarteiraInferencias],
    banco: dict[str, CarteiraInferencias | None],
) -> bool:
    """Compara carteiras de inferências por ticker e item."""
    if set(legado) != {t for t, c in banco.items() if c is not None}:
        return False
    return all(
        banco.get(ticker) is not None
        and _carteira_inferencia_igual(carteira, banco[ticker])
        for ticker, carteira in legado.items()
    )


def _carteira_inferencia_igual(
    carteira: CarteiraInferencias,
    outra: CarteiraInferencias | None,
) -> bool:
    """Indica se duas carteiras de inferência têm cabeçalho e itens iguais."""
    if outra is None:
        return False
    if (
        carteira.parser_version != outra.parser_version
        or carteira.adquirido_em != outra.adquirido_em
        or len(carteira.itens) != len(outra.itens)
    ):
        return False
    return all(
        _item_inferencia_chave(item) == _item_inferencia_chave(outro)
        for item, outro in zip(carteira.itens, outra.itens, strict=True)
    )


def _item_inferencia_chave(item: object) -> tuple:
    """Monta a tupla identitária de um item inferido para comparação."""
    return (
        item.tipo.value,  # type: ignore[attr-defined]
        item.papel.value,  # type: ignore[attr-defined]
        item.descricao,  # type: ignore[attr-defined]
        item.documento,  # type: ignore[attr-defined]
        item.chave_documento,  # type: ignore[attr-defined]
        item.hash_resumo,  # type: ignore[attr-defined]
        item.trecho,  # type: ignore[attr-defined]
        round(float(item.confianca), 6),  # type: ignore[attr-defined]
        item.data_referencia,  # type: ignore[attr-defined]
        item.fonte,  # type: ignore[attr-defined]
        item.identificacao,  # type: ignore[attr-defined]
    )


__all__ = [
    "_comparar_guidance",
    "_comparar_inferencias",
]
