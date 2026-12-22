"""Codec de títulos e documentos do snapshot de direitos/obrigações.

Mapeia ``TituloRendaFixa``/``DocumentoRelacionado`` para o payload JSON usando
o codec decimal central, preservando ``None`` e zero.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import MISSING, fields
from datetime import date

from flowscope.domain.renda_fixa import (
    DocumentoRelacionado,
    PapelTitulo,
    TipoTitulo,
    TituloRendaFixa,
)
from flowscope.infrastructure.persistence.decimal_inventory import DecimalCodec

TABLE = "direitos_obrigacoes_snapshot"
DATAS_TITULO = frozenset(
    {"data_emissao", "data_vencimento", "data_ltv", "data_referencia"}
)
DECIMAIS_TITULO = {
    "quantidade": "titulo_quantidade",
    "valor": "titulo_valor",
    "saldo_devedor": "titulo_saldo_devedor",
    "valor_posicao": "titulo_valor_posicao",
    "ltv": "titulo_ltv",
}


def data_iso(valor: date | None) -> str | None:
    """Serializa data opcional em ISO."""
    return valor.isoformat() if valor is not None else None


def data_de(valor: object) -> date | None:
    """Reconstrói data opcional de texto ISO."""
    if not valor:
        return None
    try:
        return date.fromisoformat(str(valor))
    except ValueError:
        return None


def enum_de(cls: type, valor: object, padrao: object) -> object:
    """Reconstrói enum tolerando valor desconhecido."""
    try:
        return cls(valor)
    except (TypeError, ValueError):
        return padrao


def decimal_de(
    valor: object, campo: str, codec: DecimalCodec
) -> object:
    """Reconstrói um decimal opcional pelo componente central."""
    if valor is None or valor == "":
        return None
    return codec.decode(TABLE, campo, valor)


def documento_para_dict(
    documento: DocumentoRelacionado,
) -> dict[str, object]:
    """Serializa um documento relacionado."""
    return {
        "descricao": documento.descricao,
        "url": documento.url,
        "fonte": documento.fonte,
        "data": documento.data,
    }


def documento_de_dict(
    dados: Mapping[str, object],
) -> DocumentoRelacionado:
    """Reconstrói um documento relacionado."""
    return DocumentoRelacionado(
        descricao=str(dados.get("descricao") or ""),
        url=str(dados.get("url") or ""),
        fonte=str(dados.get("fonte") or ""),
        data=str(dados.get("data") or ""),
    )


def titulo_para_dict(
    titulo: TituloRendaFixa, codec: DecimalCodec
) -> dict[str, object]:
    """Serializa um título individual usando o codec decimal central."""
    dados: dict[str, object] = {}
    for campo in fields(TituloRendaFixa):
        nome = campo.name
        dados[nome] = _valor_serializado(
            nome, getattr(titulo, nome), codec
        )
    return dados


def _valor_serializado(
    nome: str, valor: object, codec: DecimalCodec
) -> object:
    """Serializa um campo individual do título."""
    if nome in {"tipo", "papel"}:
        return valor.value
    if nome in DATAS_TITULO:
        return data_iso(valor)
    if nome in DECIMAIS_TITULO:
        key = DECIMAIS_TITULO[nome]
        return (
            None
            if valor is None
            else codec.encode(TABLE, key, valor)
        )
    if nome == "codigos":
        return list(valor)
    if nome == "documentos":
        return [documento_para_dict(item) for item in valor]
    return valor


def titulo_de_dict(
    dados: Mapping[str, object], codec: DecimalCodec
) -> TituloRendaFixa:
    """Reconstrói um título individual do payload."""
    valores: dict[str, object] = {
        "tipo": enum_de(TipoTitulo, dados.get("tipo"), TipoTitulo.OUTRO),
        "papel": enum_de(
            PapelTitulo, dados.get("papel"), PapelTitulo.OBRIGACAO
        ),
    }
    for campo in fields(TituloRendaFixa):
        nome = campo.name
        if nome in {"tipo", "papel"}:
            continue
        valores[nome] = _valor_titulo(campo, dados, codec)
    return TituloRendaFixa(**valores)  # type: ignore[arg-type]


def _valor_titulo(
    campo: object, dados: Mapping[str, object], codec: DecimalCodec
) -> object:
    """Retorna o campo individual do título a partir do payload."""
    nome = campo.name
    if nome in DATAS_TITULO:
        return data_de(dados.get(nome))
    if nome in DECIMAIS_TITULO:
        return decimal_de(dados.get(nome), DECIMAIS_TITULO[nome], codec)
    if nome == "codigos":
        return _codigos_de(dados)
    if nome == "documentos":
        return _documentos_de(dados)
    return _texto_titulo(campo, dados)


def _codigos_de(dados: Mapping[str, object]) -> tuple[str, ...]:
    """Reconstrói a lista de códigos de um título."""
    return tuple(
        str(item) for item in (dados.get("codigos") or []) if str(item)
    )


def _documentos_de(
    dados: Mapping[str, object],
) -> tuple[DocumentoRelacionado, ...]:
    """Reconstrói os documentos relacionados de um título."""
    return tuple(
        documento_de_dict(item)
        for item in (dados.get("documentos") or [])
        if isinstance(item, Mapping)
    )


def _texto_titulo(campo: object, dados: Mapping[str, object]) -> object:
    """Reconstrói um campo textual/opcional do título com default do modelo."""
    valor = _valor_campo(campo, dados)
    if isinstance(campo.default, str) and valor is not None:
        return str(valor)
    return valor


def _valor_campo(campo: object, dados: Mapping[str, object]) -> object:
    """Resolve valor do campo, usando o default do modelo quando ausente."""
    nome = campo.name
    default = campo.default
    if nome in dados:
        valor = dados[nome]
    elif default is MISSING:
        valor = None
    else:
        valor = default
    if valor is None and default == "":
        return ""
    return valor


__all__ = [
    "DATAS_TITULO",
    "DECIMAIS_TITULO",
    "TABLE",
    "data_de",
    "data_iso",
    "decimal_de",
    "documento_de_dict",
    "documento_para_dict",
    "enum_de",
    "titulo_de_dict",
    "titulo_para_dict",
]
