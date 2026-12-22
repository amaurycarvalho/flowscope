"""Conversão decimal exata usada pela fundação de persistência.

Este módulo concentra ``Decimal`` ↔ ``INTEGER`` escalado, ``TEXT`` canônico,
literal original, representação híbrida e arredondamento explícito. ``float``
é sempre rejeitado e nenhuma conversão arredonda silenciosamente.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from flowscope.infrastructure.persistence.errors import PersistenceDecimalError

#: Menor inteiro representável em 64 bits com sinal.
INT64_MIN = -(2**63)

#: Maior inteiro representável em 64 bits com sinal.
INT64_MAX = 2**63 - 1

_TEXTO_DECIMAL = re.compile(
    r"^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$"
)


@dataclass(frozen=True)
class HybridDecimal:
    """Representações consistentes de um valor decimal híbrido."""

    integer: int
    canonical_text: str
    literal_text: str


def _validate_scale(scale: object) -> int:
    """Valida uma escala inteira não negativa."""
    if not isinstance(scale, int) or isinstance(scale, bool) or scale < 0:
        raise PersistenceDecimalError(f"Escala decimal inválida: {scale!r}")
    return scale


def _reject_float(value: object, field: str) -> None:
    """Rejeita ``float`` e ``bool`` como origem de valor decimal."""
    if isinstance(value, float):
        raise PersistenceDecimalError(
            f"Valor decimal para {field} não pode passar por float"
        )
    if isinstance(value, bool):
        raise PersistenceDecimalError(
            f"Booleano não é valor decimal válido para {field}"
        )


def parse_text(text: object, *, field: str = "valor") -> Decimal:
    """Interpreta um texto decimal finito válido, rejeitando NaN/infinitos."""
    if not isinstance(text, str) or not _TEXTO_DECIMAL.fullmatch(text):
        raise PersistenceDecimalError(
            f"Texto decimal inválido para {field}: {text!r}"
        )
    try:
        valor = Decimal(text)
    except InvalidOperation as exc:
        raise PersistenceDecimalError(
            f"Texto decimal inválido para {field}: {text!r}"
        ) from exc
    _require_finite(valor, field)
    return valor


def _require_finite(valor: Decimal, field: str) -> None:
    """Garante que o decimal seja finito."""
    if not valor.is_finite():
        raise PersistenceDecimalError(
            f"Decimal não finito não é permitido para {field}: {valor}"
        )


def coerce_decimal(value: object, *, field: str = "valor") -> Decimal:
    """Retorna ``Decimal`` a partir de string, inteiro ou ``Decimal`` sem float."""
    _reject_float(value, field)
    if isinstance(value, Decimal):
        _require_finite(value, field)
        return value
    if isinstance(value, int):
        return Decimal(value)
    if isinstance(value, str):
        return parse_text(value, field=field)
    raise PersistenceDecimalError(
        f"Tipo inválido para valor decimal de {field}: {type(value).__name__}"
    )


def _decimal_to_unscaled(value: Decimal) -> tuple[int, int, bool]:
    """Extrai dígitos inteiros, expoente e sinal de um decimal finito."""
    tupla = value.as_tuple()
    expoente = tupla.exponent
    if not isinstance(expoente, int):
        raise PersistenceDecimalError(f"Decimal não finito: {value}")
    digitos = 0
    for digito in tupla.digits:
        digitos = digitos * 10 + digito
    return digitos, expoente, bool(tupla.sign)


def _scaled_integer(value: Decimal, scale: int) -> int:
    """Calcula exatamente ``value * 10**scale`` ou falha por precisão."""
    digitos, expoente, negativo = _decimal_to_unscaled(value)
    if digitos == 0:
        return 0
    expoente_total = expoente + scale
    if expoente_total >= 0:
        resultado = digitos * (10**expoente_total)
    else:
        divisor = 10 ** (-expoente_total)
        if digitos % divisor != 0:
            raise PersistenceDecimalError(
                f"Valor {value} excede a escala {scale} sem arredondamento"
            )
        resultado = digitos // divisor
    return -resultado if negativo else resultado


def _check_int64(valor: int) -> int:
    """Garante que o inteiro esteja no intervalo de 64 bits com sinal."""
    if valor < INT64_MIN or valor > INT64_MAX:
        raise PersistenceDecimalError(
            f"Overflow de inteiro de 64 bits: {valor}"
        )
    return valor


def encode_integer(value: object, scale: int) -> int:
    """Retorna o ``INTEGER`` escalado exato de um decimal, sem arredondar."""
    escala = _validate_scale(scale)
    decimal = coerce_decimal(value)
    return _check_int64(_scaled_integer(decimal, escala))


def decode_integer(value: object, scale: int) -> Decimal:
    """Retorna o ``Decimal`` exato de um ``INTEGER`` escalado."""
    escala = _validate_scale(scale)
    if not isinstance(value, int) or isinstance(value, bool):
        raise PersistenceDecimalError(
            f"Valor INTEGER escalado inválido: {value!r}"
        )
    inteiro = _check_int64(value)
    return Decimal(f"{inteiro}e-{escala}")


def canonical_text(value: object) -> str:
    """Produz a forma canônica sem notação científica e sem zeros supérfluos."""
    decimal = coerce_decimal(value)
    digitos, expoente, negativo = _decimal_to_unscaled(decimal)
    if digitos == 0:
        return "0"
    lista = [int(d) for d in str(digitos)]
    while len(lista) > 1 and lista[-1] == 0:
        lista.pop()
        expoente += 1
    texto_digitos = "".join(str(d) for d in lista)
    texto = _format_fixed(texto_digitos, expoente)
    return f"-{texto}" if negativo else texto


def _format_fixed(digitos: str, expoente: int) -> str:
    """Formata dígitos e expoente em notação decimal fixa."""
    if expoente >= 0:
        return digitos + "0" * expoente
    posicao = len(digitos) + expoente
    if posicao > 0:
        return f"{digitos[:posicao]}.{digitos[posicao:]}"
    return f"0.{'0' * (-posicao)}{digitos}"


def literal_text(value: object, *, field: str = "valor") -> str:
    """Preserva a grafia literal original de um decimal finito."""
    decimal = coerce_decimal(value, field=field)
    if isinstance(value, str):
        return value
    return str(decimal)


def encode_hybrid(
    value: object, scale: int, *, literal: str | None = None
) -> HybridDecimal:
    """Codifica as representações operacional, canônica e literal do valor."""
    decimal = coerce_decimal(value)
    escala = _validate_scale(scale)
    texto_literal = literal if literal is not None else literal_text(value)
    if parse_text(texto_literal) != decimal:
        raise PersistenceDecimalError(
            f"Literal {texto_literal!r} diverge do valor decimal {decimal}"
        )
    return HybridDecimal(
        integer=encode_integer(decimal, escala),
        canonical_text=canonical_text(decimal),
        literal_text=texto_literal,
    )


def decode_hybrid(
    stored: object,
    scale: int,
    *,
    literal_text_original: str | None = None,
) -> Decimal:
    """Recupera o decimal híbrido validando consistência da representação."""
    del literal_text_original
    if isinstance(stored, HybridDecimal):
        valor = decode_integer(stored.integer, scale)
        _verify_canonical(valor, stored.canonical_text)
        if stored.literal_text:
            _verify_literal(valor, stored.literal_text)
        return valor
    raise PersistenceDecimalError(
        f"Representação híbrida inválida: {stored!r}"
    )


def _verify_canonical(valor: Decimal, canonico: str) -> None:
    """Verifica se o texto canônico representa o mesmo valor."""
    try:
        if parse_text(canonico) != valor:
            raise PersistenceDecimalError(
                f"Texto canônico {canonico!r} diverge de {valor}"
            )
    except PersistenceDecimalError as exc:
        raise PersistenceDecimalError(
            f"Representação canônica inconsistente: {exc}"
        ) from exc


def _verify_literal(valor: Decimal, literal: str) -> None:
    """Verifica se a literal original representa o mesmo valor."""
    if parse_text(literal) != valor:
        raise PersistenceDecimalError(
            f"Literal {literal!r} inconsistente com o valor {valor}"
        )


def hybrid_is_consistent(
    integer: int,
    scale: int,
    canonical: str,
    literal: str | None = None,
) -> bool:
    """Retorna se as representações híbridas correspondem ao mesmo decimal."""
    try:
        valor = decode_integer(integer, scale)
        if parse_text(canonical) != valor:
            return False
        return literal is None or parse_text(literal) == valor
    except PersistenceDecimalError:
        return False


def round_decimal(
    value: object,
    scale: int,
    rounding: str,
    *,
    policy: str,
) -> Decimal:
    """Aplica arredondamento somente com política explícita e documentada."""
    if not isinstance(policy, str) or not policy.strip():
        raise PersistenceDecimalError(
            "Arredondamento exige política explícita documentada"
        )
    escala = _validate_scale(scale)
    decimal = coerce_decimal(value)
    try:
        return decimal.quantize(Decimal(1).scaleb(-escala), rounding=rounding)
    except InvalidOperation as exc:
        raise PersistenceDecimalError(
            f"Arredondamento inválido com modo {rounding!r}"
        ) from exc


__all__ = [
    "INT64_MAX",
    "INT64_MIN",
    "HybridDecimal",
    "canonical_text",
    "coerce_decimal",
    "decode_hybrid",
    "decode_integer",
    "encode_hybrid",
    "encode_integer",
    "hybrid_is_consistent",
    "literal_text",
    "parse_text",
    "round_decimal",
]
