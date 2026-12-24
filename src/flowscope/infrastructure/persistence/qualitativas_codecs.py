"""Codec canônico das avaliações qualitativas estruturadas.

Preserva datas e decimais exatos em texto canônico via componente decimal
central, rejeita ``float`` em valor financeiro e tolera registros persistidos
corrompidos na leitura. A validação estrita é usada na importação legada.
"""

from __future__ import annotations

import hashlib
import json
import logging
from collections.abc import Mapping
from datetime import date
from decimal import Decimal

from flowscope.domain.fundamental.qualitative import (
    AvaliacaoQualitativaIA,
    EvidenciaQualitativa,
)
from flowscope.infrastructure.persistence.decimal_core import (
    coerce_decimal,
    parse_text,
)
from flowscope.infrastructure.persistence.decimal_inventory import DecimalCodec
from flowscope.infrastructure.persistence.errors import (
    PersistenceDecimalError,
    PersistenceError,
    PersistenceValidationError,
)
from flowscope.infrastructure.persistence.mapa_mental_decimals import (
    TABLE_AVALIACAO,
    mapa_mental_codec,
)

logger = logging.getLogger("flowscope")

_ERROS_DECODE = (
    PersistenceError,
    ValueError,
    TypeError,
    KeyError,
    ArithmeticError,
)


class QualitativeCodec:
    """Serialização canônica e decodificação das avaliações qualitativas."""

    def __init__(
        self: QualitativeCodec, decimal_codec: DecimalCodec | None = None
    ) -> None:
        """Recebe o codec decimal central da capability."""
        self._decimal = decimal_codec or mapa_mental_codec()

    @property
    def decimal_codec(self: QualitativeCodec) -> DecimalCodec:
        """Retorna o codec decimal central associado."""
        return self._decimal

    def codificar_decimal(
        self: QualitativeCodec, field: str, valor: Decimal | None
    ) -> str | None:
        """Codifica um decimal qualitativo em texto canônico exato."""
        if valor is None:
            return None
        return str(self._decimal.encode(TABLE_AVALIACAO, field, valor))

    def decodificar_decimal(
        self: QualitativeCodec, field: str, stored: object
    ) -> Decimal | None:
        """Decodifica um decimal qualitativo persistido em texto canônico."""
        if stored is None:
            return None
        return self._decimal.decode(TABLE_AVALIACAO, field, stored)

    def serializar_dict(
        self: QualitativeCodec, avaliacao: AvaliacaoQualitativaIA
    ) -> dict[str, object]:
        """Monta o dicionário versionado da avaliação qualitativa."""
        return {
            "schema_version": 1,
            "criterio": avaliacao.criterio,
            "conclusao": avaliacao.conclusao,
            "evidencias": [
                {
                    "id_fonte": item.id_fonte,
                    "fonte": item.fonte,
                    "trecho": item.trecho,
                    "data": _iso_data(item.data),
                }
                for item in avaliacao.evidencias
            ],
            "fontes": list(avaliacao.fontes),
            "data_referencia": _iso_data(avaliacao.data_referencia),
            "premissas": list(avaliacao.premissas),
            "confianca": self.codificar_decimal(
                "confianca", avaliacao.confianca
            ),
            "limitacoes": list(avaliacao.limitacoes),
            "modelo": avaliacao.modelo,
            "prompt_version": avaliacao.prompt_version,
            "valor_rubrica": self.codificar_decimal(
                "valor_rubrica", avaliacao.valor_rubrica
            ),
            "recomendacao": avaliacao.recomendacao,
            "contraditoria": bool(avaliacao.contraditoria),
            "valido_ate": _iso_data(avaliacao.valido_ate),
        }

    def serializar(
        self: QualitativeCodec, avaliacao: AvaliacaoQualitativaIA
    ) -> str:
        """Serializa a avaliação em JSON canônico e determinístico."""
        return json.dumps(
            self.serializar_dict(avaliacao),
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            default=str,
        )

    def hash_conteudo(
        self: QualitativeCodec, avaliacao: AvaliacaoQualitativaIA
    ) -> str:
        """Calcula o SHA-256 do payload canônico da avaliação."""
        digest = hashlib.sha256(self.serializar(avaliacao).encode("utf-8"))
        return digest.hexdigest()

    def decodificar_payload(
        self: QualitativeCodec, payload_json: str, *, ticker: str = ""
    ) -> AvaliacaoQualitativaIA | None:
        """Reconstrói a avaliação do payload, tolerando registro corrompido."""
        try:
            dados = json.loads(payload_json, parse_float=Decimal)
            return _avaliacao_de_mapping(dados, strict=False)
        except _ERROS_DECODE:
            logger.warning(
                "Registro de avaliação qualitativa corrompido: %s", ticker
            )
            return None

    def decodificar_legado(
        self: QualitativeCodec,
        dados: object,
        *,
        criterio: str,
    ) -> AvaliacaoQualitativaIA:
        """Valida estritamente uma avaliação legada antes da importação."""
        if not isinstance(criterio, str) or not criterio.strip():
            raise PersistenceValidationError(
                "Avaliação qualitativa sem critério"
            )
        return _avaliacao_de_mapping(
            dados, strict=True, criterio_padrao=criterio
        )


def _iso_data(valor: date | None) -> str | None:
    """Retorna a data opcional em ISO-8601."""
    return valor.isoformat() if valor is not None else None


def _avaliacao_de_mapping(
    dados: object,
    *,
    strict: bool,
    criterio_padrao: str | None = None,
) -> AvaliacaoQualitativaIA:
    """Reconstrói uma avaliação qualitativa de um mapeamento JSON."""
    if not isinstance(dados, Mapping):
        raise PersistenceValidationError(
            "Avaliação qualitativa não é um objeto"
        )
    criterio = _texto(dados.get("criterio"), strict=strict)
    if not criterio and criterio_padrao is not None:
        criterio = criterio_padrao
    conclusao = _texto(dados.get("conclusao"), strict=strict)
    fontes = _lista_textos(dados.get("fontes"), strict=strict)
    evidencias = _evidencias(dados.get("evidencias"), strict=strict)
    data_ref = _data(dados.get("data_referencia"))
    confianca = _decimal(dados.get("confianca"), "confianca", strict=strict)
    modelo = _texto(dados.get("modelo"), strict=strict)
    prompt_version = _texto(dados.get("prompt_version"), strict=strict)
    if strict:
        _exigir_obrigatorios(
            conclusao=conclusao,
            fontes=fontes,
            evidencias=evidencias,
            data_ref=data_ref,
            confianca=confianca,
            modelo=modelo,
            prompt_version=prompt_version,
        )
    return AvaliacaoQualitativaIA(
        criterio=criterio,
        conclusao=conclusao,
        evidencias=evidencias,
        fontes=fontes,
        data_referencia=data_ref,
        premissas=_lista_textos(dados.get("premissas"), strict=strict),
        confianca=confianca,
        limitacoes=_lista_textos(dados.get("limitacoes"), strict=strict),
        modelo=modelo,
        prompt_version=prompt_version,
        valor_rubrica=_decimal(
            dados.get("valor_rubrica"), "valor_rubrica", strict=strict
        ),
        recomendacao=_recomendacao(dados.get("recomendacao")),
        contraditoria=_booleano(dados.get("contraditoria", False)),
        valido_ate=_data(dados.get("valido_ate")),
    )


def _exigir_obrigatorios(
    *,
    conclusao: str,
    fontes: tuple[str, ...],
    evidencias: tuple[EvidenciaQualitativa, ...],
    data_ref: date | None,
    confianca: Decimal | None,
    modelo: str,
    prompt_version: str,
) -> None:
    """Valida os campos obrigatórios de uma avaliação importada."""
    if not conclusao.strip():
        raise PersistenceValidationError("Avaliação sem conclusão")
    if not fontes:
        raise PersistenceValidationError("Avaliação sem fontes")
    if not evidencias:
        raise PersistenceValidationError("Avaliação sem evidências")
    if data_ref is None:
        raise PersistenceValidationError("Avaliação sem data de referência")
    if confianca is None:
        raise PersistenceValidationError("Avaliação sem confiança")
    if not modelo.strip() or not prompt_version.strip():
        raise PersistenceValidationError(
            "Avaliação sem modelo ou prompt_version"
        )


def _texto(valor: object, *, strict: bool) -> str:
    """Normaliza um campo textual, rejeitando tipo inválido se estrito."""
    if valor is None:
        return ""
    if isinstance(valor, str):
        return valor
    if strict:
        raise PersistenceValidationError("Campo textual inválido")
    return ""


def _lista_textos(valor: object, *, strict: bool) -> tuple[str, ...]:
    """Normaliza uma lista de textos, rejeitando tipo inválido se estrito."""
    if valor is None:
        return ()
    if not isinstance(valor, list):
        raise PersistenceValidationError("Lista textual inválida")
    if strict and any(not isinstance(item, str) for item in valor):
        raise PersistenceValidationError("Item de lista textual inválido")
    return tuple(str(item) for item in valor if str(item).strip())


def _evidencias(
    valor: object, *, strict: bool
) -> tuple[EvidenciaQualitativa, ...]:
    """Reconstrói as evidências qualitativas validando a estrutura."""
    if valor is None:
        return ()
    if not isinstance(valor, list):
        raise PersistenceValidationError("Evidências devem ser uma lista")
    itens: list[EvidenciaQualitativa] = []
    for item in valor:
        if not isinstance(item, Mapping):
            raise PersistenceValidationError("Evidência deve ser objeto")
        id_fonte = _texto(item.get("id_fonte"), strict=strict)
        if strict and not id_fonte.strip():
            raise PersistenceValidationError("Evidência sem id_fonte")
        itens.append(
            EvidenciaQualitativa(
                id_fonte=id_fonte,
                fonte=_texto(item.get("fonte"), strict=strict),
                trecho=_texto(item.get("trecho"), strict=strict),
                data=_data(item.get("data")),
            )
        )
    return tuple(itens)


def _data(valor: object) -> date | None:
    """Interpreta uma data ISO opcional, rejeitando valor inválido."""
    if valor is None or valor == "":
        return None
    if isinstance(valor, date):
        return valor
    if not isinstance(valor, str):
        raise PersistenceValidationError("Data inválida")
    try:
        return date.fromisoformat(valor)
    except ValueError as exc:
        raise PersistenceValidationError(f"Data inválida: {valor}") from exc


def _decimal(valor: object, field: str, *, strict: bool) -> Decimal | None:
    """Interpreta um decimal exato, rejeitando ``float`` explicitamente."""
    if valor is None:
        return None
    if isinstance(valor, Decimal):
        return coerce_decimal(valor, field=field)
    if isinstance(valor, str):
        return parse_text(valor, field=field)
    if isinstance(valor, int):
        return coerce_decimal(valor, field=field)
    if strict:
        raise PersistenceDecimalError(
            f"Valor decimal inválido para {field}: {valor!r}"
        )
    raise PersistenceValidationError(
        f"Valor decimal inválido para {field}: {valor!r}"
    )


def _recomendacao(valor: object) -> str | None:
    """Normaliza a recomendação opcional preservando ausência."""
    if valor is None:
        return None
    if isinstance(valor, str):
        return valor
    raise PersistenceValidationError("Recomendação inválida")


def _booleano(valor: object) -> bool:
    """Interpreta o indicador de contradição preservando bool."""
    if isinstance(valor, bool):
        return valor
    if isinstance(valor, int) and valor in (0, 1):
        return bool(valor)
    if valor is None:
        return False
    raise PersistenceValidationError("Indicador de contradição inválido")


__all__ = ["QualitativeCodec"]
