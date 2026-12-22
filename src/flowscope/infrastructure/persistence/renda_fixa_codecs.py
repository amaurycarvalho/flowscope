"""Codec do snapshot de direitos/obrigações com decimais centrais.

Serializa a ``CarteiraTitulos`` completa (cabeçalho, fontes, títulos,
agregados e ausências) para o payload JSON usando ``text_canonical`` do
componente central e reconstrói o modelo fielmente, preservando ``None`` e
zero. O mapeamento de títulos vive em ``renda_fixa_titulos_codec``.
"""

from __future__ import annotations

import json
from collections.abc import Mapping

from flowscope.application.renda_fixa.serializacao import carteira_de_dict
from flowscope.domain.renda_fixa import (
    AusenciaFonte,
    CarteiraTitulos,
    FonteTitulos,
    PapelTitulo,
    TipoTitulo,
    TituloAgregado,
)
from flowscope.infrastructure.persistence.decimal_inventory import DecimalCodec
from flowscope.infrastructure.persistence.errors import (
    PersistenceDecimalError,
    PersistenceValidationError,
)
from flowscope.infrastructure.persistence.renda_fixa_decimals import rights_codec
from flowscope.infrastructure.persistence.renda_fixa_titulos_codec import (
    TABLE,
    data_de,
    data_iso,
    decimal_de,
    documento_de_dict,
    documento_para_dict,
    enum_de,
    titulo_de_dict,
    titulo_para_dict,
)


def carteira_para_dict(
    carteira: CarteiraTitulos, codec: DecimalCodec | None = None
) -> dict[str, object]:
    """Serializa a carteira completa com decimais em texto canônico."""
    central = codec or rights_codec()
    return {
        "ticker": carteira.ticker,
        "cnpj": carteira.cnpj,
        "tipo_ativo": carteira.tipo_ativo,
        "assinatura": carteira.assinatura,
        "parser_version": carteira.parser_version,
        "adquirido_em": carteira.adquirido_em,
        "data_referencia": data_iso(carteira.data_referencia),
        "fontes": {
            nome: _fonte_para_dict(fonte)
            for nome, fonte in carteira.fontes.items()
        },
        "obrigacoes": [
            titulo_para_dict(item, central) for item in carteira.obrigacoes
        ],
        "direitos": [
            titulo_para_dict(item, central) for item in carteira.direitos
        ],
        "agregados": [
            _agregado_para_dict(item, central) for item in carteira.agregados
        ],
        "ausencias": [
            _ausencia_para_dict(item) for item in carteira.ausencias
        ],
    }


def carteira_para_json(
    carteira: CarteiraTitulos, codec: DecimalCodec | None = None
) -> str:
    """Serializa a carteira em JSON determinístico."""
    return json.dumps(
        carteira_para_dict(carteira, codec),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )


def carteira_de_payload(
    payload_json: str, codec: DecimalCodec | None = None
) -> CarteiraTitulos:
    """Reconstrói a carteira a partir do payload JSON persistido."""
    try:
        dados = json.loads(payload_json)
    except (TypeError, json.JSONDecodeError) as exc:
        raise PersistenceValidationError(
            f"Payload de direitos/obrigações inválido: {exc}"
        ) from exc
    if not isinstance(dados, Mapping):
        raise PersistenceValidationError(
            "Payload de direitos/obrigações não é objeto"
        )
    return carteira_de_dict_estruturado(dados, codec)


def carteira_de_dict_estruturado(
    dados: Mapping[str, object], codec: DecimalCodec | None = None
) -> CarteiraTitulos:
    """Reconstrói a carteira de um dicionário usando o codec central."""
    central = codec or rights_codec()
    try:
        return CarteiraTitulos(
            ticker=str(dados.get("ticker") or "").strip().upper(),
            cnpj=str(dados.get("cnpj") or ""),
            tipo_ativo=str(dados.get("tipo_ativo") or ""),
            assinatura=str(dados.get("assinatura") or ""),
            parser_version=str(dados.get("parser_version") or ""),
            adquirido_em=str(dados.get("adquirido_em") or ""),
            data_referencia=data_de(dados.get("data_referencia")),
            fontes=_fontes_de(dados.get("fontes")),
            obrigacoes=_titulos_de(dados.get("obrigacoes"), central),
            direitos=_titulos_de(dados.get("direitos"), central),
            agregados=_agregados_de(dados.get("agregados"), central),
            ausencias=_ausencias_de(dados.get("ausencias")),
        )
    except (PersistenceDecimalError, KeyError, TypeError, ValueError) as exc:
        raise PersistenceValidationError(
            f"Carteira de direitos/obrigações inválida: {exc}"
        ) from exc


def carteira_legada_de_dict(dados: Mapping[str, object]) -> CarteiraTitulos:
    """Decodifica o formato legado da carteira com o codec da aplicação."""
    return carteira_de_dict(dict(dados))


def _fonte_para_dict(fonte: FonteTitulos) -> dict[str, object]:
    """Serializa os metadados de uma fonte."""
    return {
        "data_referencia": data_iso(fonte.data_referencia),
        "arquivo": fonte.arquivo,
        "hash": fonte.hash,
    }


def _fonte_de_dict(dados: Mapping[str, object]) -> FonteTitulos:
    """Reconstrói os metadados de uma fonte."""
    return FonteTitulos(
        data_referencia=data_de(dados.get("data_referencia")),
        arquivo=str(dados.get("arquivo") or ""),
        hash=str(dados.get("hash") or ""),
    )


def _fontes_de(dados: object) -> dict[str, FonteTitulos]:
    """Reconstrói o mapa de proveniência das fontes."""
    if not isinstance(dados, Mapping):
        return {}
    return {
        str(nome): _fonte_de_dict(item)
        for nome, item in dados.items()
        if isinstance(item, Mapping)
    }


def _titulos_de(
    dados: object, codec: DecimalCodec
) -> tuple:
    """Reconstrói uma coleção de títulos do payload."""
    return tuple(
        titulo_de_dict(item, codec)
        for item in (dados or [])
        if isinstance(item, Mapping)
    )


def _agregado_para_dict(
    agregado: TituloAgregado, codec: DecimalCodec
) -> dict[str, object]:
    """Serializa um agregado com decimal central."""
    valor = (
        None
        if agregado.valor is None
        else codec.encode(TABLE, "agregado_valor", agregado.valor)
    )
    return {
        "tipo": agregado.tipo.value,
        "papel": agregado.papel.value,
        "valor": valor,
        "fonte": agregado.fonte,
        "data_referencia": data_iso(agregado.data_referencia),
        "id": agregado.id,
    }


def _agregado_de_dict(
    dados: Mapping[str, object], codec: DecimalCodec
) -> TituloAgregado:
    """Reconstrói um agregado do payload."""
    return TituloAgregado(
        tipo=enum_de(TipoTitulo, dados.get("tipo"), TipoTitulo.OUTRO),
        papel=enum_de(PapelTitulo, dados.get("papel"), PapelTitulo.DIREITO),
        valor=decimal_de(dados.get("valor"), "agregado_valor", codec),
        fonte=str(dados.get("fonte") or ""),
        data_referencia=data_de(dados.get("data_referencia")),
        id=str(dados.get("id") or "agregado"),
    )


def _agregados_de(
    dados: object, codec: DecimalCodec
) -> tuple[TituloAgregado, ...]:
    """Reconstrói os agregados do payload."""
    return tuple(
        _agregado_de_dict(item, codec)
        for item in (dados or [])
        if isinstance(item, Mapping)
    )


def _ausencia_para_dict(ausencia: AusenciaFonte) -> dict[str, object]:
    """Serializa uma ausência explícita de fonte."""
    return {
        "tipo": ausencia.tipo.value,
        "papel": ausencia.papel.value,
        "motivo": ausencia.motivo,
        "id": ausencia.id,
    }


def _ausencia_de_dict(dados: Mapping[str, object]) -> AusenciaFonte:
    """Reconstrói uma ausência explícita de fonte."""
    return AusenciaFonte(
        tipo=enum_de(TipoTitulo, dados.get("tipo"), TipoTitulo.OUTRO),
        papel=enum_de(PapelTitulo, dados.get("papel"), PapelTitulo.DIREITO),
        motivo=str(dados.get("motivo") or ""),
        id=str(dados.get("id") or "sem-fonte"),
    )


def _ausencias_de(dados: object) -> tuple[AusenciaFonte, ...]:
    """Reconstrói as ausências explícitas do payload."""
    return tuple(
        _ausencia_de_dict(item)
        for item in (dados or [])
        if isinstance(item, Mapping)
    )


__all__ = [
    "carteira_de_dict_estruturado",
    "carteira_de_payload",
    "carteira_legada_de_dict",
    "carteira_para_dict",
    "carteira_para_json",
    "documento_de_dict",
    "documento_para_dict",
]
