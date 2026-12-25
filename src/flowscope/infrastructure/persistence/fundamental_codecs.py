"""Codec único das observações fundamentalistas persistidas no SQLite.

Reconstrói a ``AnaliseFundamental`` do registro legado, gera o payload JSON
versionado e a projeção tipada dos 24 indicadores a partir da mesma observação.
Toda conversão decimal passa pelo codec central; ``None`` e zero são distintos.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal, InvalidOperation

from flowscope.application.fundamental_ports import (
    SCHEMA_VERSION_FUNDAMENTOS,
    observacao_completa,
)
from flowscope.domain.fii import AnaliseFundamental, TipoAtivo
from flowscope.infrastructure.b3.bdr import constants as bdr_constants
from flowscope.infrastructure.fii.fundamental_analysis_codec import (
    analise_de_dict,
    analise_para_dict,
)
from flowscope.infrastructure.persistence.decimal_inventory import DecimalCodec
from flowscope.infrastructure.persistence.decimals import coerce_decimal
from flowscope.infrastructure.persistence.errors import (
    PersistenceDecimalError,
    PersistenceValidationError,
)
from flowscope.infrastructure.persistence.fundamental_decimals import (
    FUNDAMENTAL_PROJECTION_FIELDS,
    fundamental_codec,
)


@dataclass(frozen=True)
class RegistroFundamental:
    """Observação fundamental com metadados e análise reconstruída."""

    ticker: str
    data: date
    analise: AnaliseFundamental
    schema_version: int
    completa: bool
    parser_version: str | None
    fetched_at: str | None


def registro_de_legado(
    ticker: str, data_iso: str, registro: Mapping[str, object]
) -> RegistroFundamental:
    """Decodifica um registro do arquivo legado ``fundamentos/*.json``."""
    try:
        data_ref = date.fromisoformat(str(data_iso))
    except ValueError as exc:
        raise PersistenceValidationError(
            f"Data inválida no registro legado de {ticker}: {data_iso!r}"
        ) from exc
    if not isinstance(registro, Mapping):
        raise PersistenceValidationError(
            f"Registro legado inválido para {ticker} em {data_iso}"
        )
    return _registro_do_mapping(registro, str(ticker), data_ref)


def registro_de_payload(
    payload_json: str, ticker: str, data: date
) -> RegistroFundamental:
    """Reconstrói a observação a partir do payload JSON persistido."""
    try:
        dados = json.loads(payload_json)
    except (TypeError, json.JSONDecodeError) as exc:
        raise PersistenceValidationError(
            f"Payload fundamental inválido para {ticker} em {data}: {exc}"
        ) from exc
    if not isinstance(dados, Mapping):
        raise PersistenceValidationError(
            f"Payload fundamental não é objeto para {ticker} em {data}"
        )
    return _registro_do_mapping(dados, str(ticker), data)


def payload_de_registro(registro: RegistroFundamental) -> dict[str, object]:
    """Monta o envelope JSON versionado com a análise completa."""
    return {
        "schema_version": registro.schema_version,
        "completa": registro.completa,
        "parser_version": registro.parser_version,
        "fetched_at": registro.fetched_at,
        "analise": analise_para_dict(registro.analise),
    }


def payload_json_de_registro(registro: RegistroFundamental) -> str:
    """Serializa o envelope versionado de forma determinística."""
    return json.dumps(
        payload_de_registro(registro),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )


def projecao_de_registro(
    registro: RegistroFundamental, codec: DecimalCodec | None = None
) -> dict[str, object]:
    """Gera as colunas tipadas dos 24 indicadores a partir da observação."""
    central = codec or fundamental_codec()
    valores = _valores_promovidos(registro.analise)
    projecao: dict[str, object] = {}
    for campo in FUNDAMENTAL_PROJECTION_FIELDS:
        valor = valores.get(campo)
        projecao[campo] = (
            None
            if valor is None
            else central.encode("fundamento_observacao", campo, valor)
        )
    return projecao


def colunas_de_registro(
    registro: RegistroFundamental, codec: DecimalCodec | None = None
) -> dict[str, object]:
    """Gera todas as colunas persistidas (metadados e indicadores)."""
    analise = registro.analise
    colunas: dict[str, object] = {
        "data_referencia": (
            analise.data_referencia.isoformat()
            if analise.data_referencia is not None
            else None
        ),
        "schema_version": registro.schema_version,
        "completa": 1 if registro.completa else 0,
        "parser_version": registro.parser_version,
        "fetched_at": registro.fetched_at,
        "tipo_ativo": _valor_enum(analise.classificacao.tipo),
        "sub_tipo": _valor_enum(analise.classificacao.sub_tipo),
        "fonte_classificacao": _valor_enum(analise.classificacao.fonte),
    }
    colunas.update(projecao_de_registro(registro, codec))
    return colunas


def registro_de_analise(
    ticker: str,
    data: date,
    analise: AnaliseFundamental,
    *,
    schema_version: int = SCHEMA_VERSION_FUNDAMENTOS,
    now: Callable[[], datetime] | None = None,
    bdr_parser_version: str | None = None,
) -> RegistroFundamental:
    """Cria o registro persistido a partir de uma análise computada."""
    relogio = now or (lambda: datetime.now(UTC))
    parser = None
    if analise.classificacao.tipo is TipoAtivo.BDR:
        parser = bdr_parser_version or bdr_constants.PARSER_VERSION
    return RegistroFundamental(
        ticker=str(ticker).strip().upper(),
        data=data,
        analise=analise,
        schema_version=schema_version,
        completa=observacao_completa(analise),
        parser_version=parser,
        fetched_at=relogio().isoformat(),
    )


def versao_bdr_valida(
    registro: RegistroFundamental, parser_version: str | None = None
) -> bool:
    """Indica se a observação de BDR está na versão atual do parser."""
    if registro.analise.classificacao.tipo is not TipoAtivo.BDR:
        return True
    esperado = parser_version or bdr_constants.PARSER_VERSION
    return registro.parser_version == esperado


def _registro_do_mapping(
    dados: Mapping[str, object], ticker: str, data: date
) -> RegistroFundamental:
    """Valida o envelope e reconstrói a análise fundamental completa."""
    schema_version = _inteiro_obrigatorio(
        dados.get("schema_version"), "schema_version", ticker, data
    )
    analise_dict = dados.get("analise")
    if not isinstance(analise_dict, Mapping):
        raise PersistenceValidationError(
            f"Observação sem análise estruturada para {ticker} em {data}"
        )
    try:
        analise = analise_de_dict(analise_dict)
    except (KeyError, TypeError, ValueError) as exc:
        raise PersistenceValidationError(
            f"Análise fundamental inválida para {ticker} em {data}: {exc}"
        ) from exc
    return RegistroFundamental(
        ticker=ticker.strip().upper(),
        data=data,
        analise=analise,
        schema_version=schema_version,
        completa=bool(dados.get("completa")),
        parser_version=_texto_opcional(dados.get("parser_version")),
        fetched_at=_texto_opcional(dados.get("fetched_at")),
    )


def _inteiro_obrigatorio(
    valor: object, campo: str, ticker: str, data: date
) -> int:
    """Retorna o inteiro positivo obrigatório do envelope."""
    if isinstance(valor, bool) or valor is None:
        raise PersistenceValidationError(
            f"{campo} ausente/inválido em {ticker} {data}"
        )
    if isinstance(valor, int):
        return valor
    if isinstance(valor, str) and valor.strip().lstrip("-").isdigit():
        return int(valor)
    raise PersistenceValidationError(
        f"{campo} inválido em {ticker} {data}: {valor!r}"
    )


def _texto_opcional(valor: object) -> str | None:
    """Normaliza texto opcional preservando ausência como ``None``."""
    if valor is None:
        return None
    texto = str(valor)
    return texto if texto != "" else None


def _valor_enum(valor: object | None) -> str | None:
    """Extrai o valor textual de um enum opcional."""
    if valor is None:
        return None
    return str(getattr(valor, "value", valor))


def _valores_promovidos(analise: AnaliseFundamental) -> dict[str, object]:
    """Extrai os 24 indicadores promovidos de uma análise."""
    metricas = analise.metricas
    short = analise.short
    return {
        "cotacao": analise.cotacao,
        "vp_cota": analise.vp_cota,
        "p_vp": metricas.p_vp if metricas else None,
        "p_l": analise.p_l,
        "dividendos_12m_por_cota": analise.dividendos_12m_por_cota,
        "dividend_yield": metricas.dividend_yield if metricas else None,
        "ultimo_dividendo_valor": analise.ultimo_dividendo.valor,
        "ffo_yield": metricas.ffo_yield if metricas else None,
        "p_ffo": metricas.p_ffo if metricas else None,
        "ffo_12m": _valor_ffo(analise, "ffo_12m"),
        "ffo_3m": _valor_ffo(analise, "ffo_3m"),
        "lpa": analise.lpa,
        "roe": analise.roe,
        "roic": analise.roic,
        "receita": analise.receita,
        "lucro_liquido": analise.lucro_liquido,
        "ebit": analise.ebit,
        "patrimonio": analise.patrimonio,
        "cotas": analise.cotas,
        "cotistas": analise.cotistas,
        "cap_rate": analise.cap_rate,
        "vacancia_media": analise.vacancia_media,
        "qtd_imoveis": analise.qtd_imoveis,
        "shorts_pct": short.shorts_pct if short else None,
    }


def _valor_ffo(analise: AnaliseFundamental, campo: str) -> Decimal | None:
    """Recupera FFO 12m/3m de evidências ou atributo, sem inventar valor."""
    metricas = analise.metricas
    if metricas is None:
        return None
    direto = getattr(metricas, campo, None)
    if isinstance(direto, Decimal):
        return direto
    for evidencia in metricas.evidence:
        valor = evidencia.inputs.get(campo)
        if valor is None:
            continue
        try:
            return coerce_decimal(valor, field=campo)
        except (PersistenceDecimalError, InvalidOperation):
            continue
    return None


__all__ = [
    "RegistroFundamental",
    "colunas_de_registro",
    "payload_de_registro",
    "payload_json_de_registro",
    "projecao_de_registro",
    "registro_de_analise",
    "registro_de_legado",
    "registro_de_payload",
    "versao_bdr_valida",
]
