"""Codec JSON próprio do perfil Graham/Buffett Simplificados."""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import fields, is_dataclass
from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from types import ModuleType

from flowscope.domain.fundamental import (
    causa as causa_fundamental,
)
from flowscope.domain.fundamental import (
    models_base,
    models_config,
    models_resultado,
    normalization,
    qualitative,
)
from flowscope.domain.fundamental_simplificado import (
    causa as causa_simplificada,
)
from flowscope.domain.fundamental_simplificado import (
    models_dados,
)
from flowscope.domain.fundamental_simplificado import (
    models_resultado as models_resultado_simplificado,
)
from flowscope.domain.fundamental_simplificado.models import (
    AvaliacaoSimplificada,
)

_MODULOS_PERMITIDOS: dict[str, ModuleType] = {
    "flowscope.domain.fundamental.causa": causa_fundamental,
    "flowscope.domain.fundamental.models_base": models_base,
    "flowscope.domain.fundamental.models_config": models_config,
    "flowscope.domain.fundamental.models_resultado": models_resultado,
    "flowscope.domain.fundamental.normalization": normalization,
    "flowscope.domain.fundamental.qualitative": qualitative,
    "flowscope.domain.fundamental_simplificado.causa": causa_simplificada,
    "flowscope.domain.fundamental_simplificado.models_dados": models_dados,
    "flowscope.domain.fundamental_simplificado.models_resultado": (
        models_resultado_simplificado
    ),
}

CODEC_SIMPLIFICADO_VERSION = "GB_SIMPLE_CODEC_V1"


def _caminho_classe(classe: type) -> str:
    """Retorna o caminho importável de uma classe."""
    return f"{classe.__module__}.{classe.__qualname__}"


def _importar_classe(caminho: str) -> type:
    """Resolve uma classe de módulo de domínio permitido pelo caminho."""
    modulo_nome, _, nome = caminho.rpartition(".")
    modulo = _MODULOS_PERMITIDOS.get(modulo_nome)
    if modulo is None:
        raise ValueError(f"Módulo não permitido no codec: {modulo_nome}")
    classe = getattr(modulo, nome, None)
    if not isinstance(classe, type):
        raise TypeError(f"Classe inválida no codec: {caminho}")
    return classe


def _marcador_enum(valor: Enum) -> dict[str, object]:
    """Codifica Enum com caminho da classe e valor."""
    return {
        "$tipo": "enum",
        "classe": _caminho_classe(type(valor)),
        "valor": valor.value,
    }


def _marcador_dataclass(valor: object) -> dict[str, object]:
    """Codifica dataclass com caminho da classe e campos."""
    return {
        "$tipo": "dataclass",
        "classe": _caminho_classe(type(valor)),
        "campos": {
            campo.name: _codificar(getattr(valor, campo.name))
            for campo in fields(valor)  # type: ignore[arg-type]
        },
    }


def _codificar_sequencia(valor: object) -> object:
    """Codifica listas, tuplas e conjuntos preservando o tipo."""
    if isinstance(valor, tuple):
        return {
            "$tipo": "tuple",
            "itens": [_codificar(item) for item in valor],
        }
    if isinstance(valor, list):
        return [_codificar(item) for item in valor]
    return {
        "$tipo": "conjunto",
        "itens": [_codificar(item) for item in valor],  # type: ignore[union-attr]
    }


def _codificar_composto(valor: object) -> object:
    """Codifica tipos compostos ou marcadores especiais."""
    if isinstance(valor, Decimal):
        return {"$tipo": "decimal", "valor": str(valor)}
    if isinstance(valor, datetime):
        return {"$tipo": "datetime", "valor": valor.isoformat()}
    if isinstance(valor, date):
        return {"$tipo": "date", "valor": valor.isoformat()}
    if is_dataclass(valor) and not isinstance(valor, type):
        return _marcador_dataclass(valor)
    if isinstance(valor, Mapping):
        return {
            str(chave): _codificar(item)
            for chave, item in sorted(
                valor.items(), key=lambda par: str(par[0])
            )
        }
    if isinstance(valor, (list, tuple, set, frozenset)):
        return _codificar_sequencia(valor)
    return str(valor)


def _codificar(valor: object) -> object:
    """Codifica recursivamente valores de domínio preservando tipos."""
    if valor is None:
        return None
    if isinstance(valor, Enum):
        return _marcador_enum(valor)
    if isinstance(valor, (str, int, float, bool)):
        return valor
    return _codificar_composto(valor)


def _dec_marcador_decimal(valor: Mapping[str, object]) -> Decimal:
    """Decodifica marcador decimal."""
    return Decimal(str(valor["valor"]))


def _dec_marcador_datetime(valor: Mapping[str, object]) -> datetime:
    """Decodifica marcador datetime."""
    return datetime.fromisoformat(str(valor["valor"]))


def _dec_marcador_date(valor: Mapping[str, object]) -> date:
    """Decodifica marcador date."""
    return date.fromisoformat(str(valor["valor"]))


def _dec_marcador_enum(valor: Mapping[str, object]) -> object:
    """Decodifica marcador de Enum."""
    classe = _importar_classe(str(valor["classe"]))
    return classe(valor["valor"])


def _dec_marcador_tuple(valor: Mapping[str, object]) -> tuple[object, ...]:
    """Decodifica marcador de tupla."""
    return tuple(
        _decodificar(item)
        for item in valor["itens"]  # type: ignore[union-attr]
    )


def _dec_marcador_conjunto(valor: Mapping[str, object]) -> frozenset[object]:
    """Decodifica marcador de conjunto."""
    return frozenset(
        _decodificar(item)
        for item in valor["itens"]  # type: ignore[union-attr]
    )


def _dec_marcador_dataclass(valor: Mapping[str, object]) -> object:
    """Decodifica marcador de dataclass."""
    classe = _importar_classe(str(valor["classe"]))
    campos = valor.get("campos", {})
    return classe(
        **{
            chave: _decodificar(item)
            for chave, item in campos.items()  # type: ignore[union-attr]
        }
    )


_DECODIFICADORES = {
    "decimal": _dec_marcador_decimal,
    "datetime": _dec_marcador_datetime,
    "date": _dec_marcador_date,
    "enum": _dec_marcador_enum,
    "tuple": _dec_marcador_tuple,
    "conjunto": _dec_marcador_conjunto,
    "dataclass": _dec_marcador_dataclass,
}


def _decodificar_dict(valor: Mapping[str, object]) -> object:
    """Decodifica dicionário marcado ou dicionário comum."""
    tipo = valor.get("$tipo")
    decodificador = (
        _DECODIFICADORES.get(tipo) if isinstance(tipo, str) else None
    )
    if decodificador is None:
        return {chave: _decodificar(item) for chave, item in valor.items()}
    return decodificador(valor)


def _decodificar(valor: object) -> object:
    """Decodifica recursivamente valores marcados pelo codec."""
    if isinstance(valor, list):
        return [_decodificar(item) for item in valor]
    if isinstance(valor, dict):
        return _decodificar_dict(valor)
    return valor


def avaliacao_para_dict(resultado: AvaliacaoSimplificada) -> dict[str, object]:
    """Retorna a avaliação simplificada em dicionário JSON tipado."""
    codificado = _codificar(resultado)
    if not isinstance(codificado, dict):
        raise TypeError("Avaliação simplificada inválida para codificação")
    return codificado


def avaliacao_de_dict(dados: Mapping[str, object]) -> AvaliacaoSimplificada:
    """Reconstrói uma avaliação simplificada a partir de dicionário."""
    if not isinstance(dados, Mapping):
        raise TypeError("Dicionário da avaliação simplificada inválido")
    objeto = _decodificar(dict(dados))
    if not isinstance(objeto, AvaliacaoSimplificada):
        raise TypeError("Dicionário não representa AvaliacaoSimplificada")
    return objeto


def serializar_avaliacao_simplificada(resultado: AvaliacaoSimplificada) -> str:
    """Serializa a avaliação em JSON determinístico."""
    return json.dumps(
        avaliacao_para_dict(resultado),
        ensure_ascii=False,
        sort_keys=True,
    )


def desserializar_avaliacao_simplificada(texto: str) -> AvaliacaoSimplificada:
    """Lê uma avaliação simplificada de texto JSON."""
    dados = json.loads(texto)
    if not isinstance(dados, Mapping):
        raise TypeError("JSON da avaliação simplificada inválido")
    return avaliacao_de_dict(dados)


resultado_para_dict = avaliacao_para_dict
resultado_de_dict = avaliacao_de_dict
serializar_resultado = serializar_avaliacao_simplificada
desserializar_resultado = desserializar_avaliacao_simplificada

__all__ = [
    "CODEC_SIMPLIFICADO_VERSION",
    "avaliacao_de_dict",
    "avaliacao_para_dict",
    "desserializar_avaliacao_simplificada",
    "desserializar_resultado",
    "resultado_de_dict",
    "resultado_para_dict",
    "serializar_avaliacao_simplificada",
    "serializar_resultado",
]
