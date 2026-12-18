"""Helpers base de serialização JSON do mapa mental."""

from __future__ import annotations

from flowscope.domain.mapa_mental import (
    Evidencia,
)


def _enum(valor: object, classe: type, padrao: object) -> object:
    """Retorna o enum do valor textual, caindo no padrão quando inválido."""
    if isinstance(valor, classe):
        return valor
    try:
        return classe(str(valor))
    except (ValueError, TypeError):
        return padrao


def _texto(valor: object) -> str:
    """Coerção segura para texto, preservando vazio quando não for string."""
    return valor if isinstance(valor, str) else ""


def _lista_textos(valor: object) -> tuple[str, ...]:
    """Retorna tupla de strings não vazias a partir de uma lista JSON."""
    if not isinstance(valor, list):
        return ()
    return tuple(str(item) for item in valor if str(item).strip())


def _evidencia_para_dict(evidencia: Evidencia) -> dict:
    """Serializa uma evidência."""
    return {
        "id_fonte": evidencia.id_fonte,
        "tipo_fonte": evidencia.tipo_fonte,
        "titulo": evidencia.titulo,
        "caminho_ou_url": evidencia.caminho_ou_url,
        "data": evidencia.data,
        "trecho": evidencia.trecho,
    }


def _evidencia_de_dict(dados: object) -> Evidencia | None:
    """Reconstrói uma evidência, exigindo fonte identificável."""
    if not isinstance(dados, dict):
        return None
    id_fonte = _texto(dados.get("id_fonte")).strip()
    if not id_fonte:
        return None
    return Evidencia(
        id_fonte=id_fonte,
        tipo_fonte=_texto(dados.get("tipo_fonte")),
        titulo=_texto(dados.get("titulo")),
        caminho_ou_url=_texto(dados.get("caminho_ou_url")),
        data=_texto(dados.get("data")),
        trecho=_texto(dados.get("trecho")),
    )


def _evidencias_de_lista(valor: object) -> tuple[Evidencia, ...]:
    """Reconstrói as evidências válidas de uma lista JSON."""
    if not isinstance(valor, list):
        return ()
    itens = [_evidencia_de_dict(item) for item in valor]
    return tuple(item for item in itens if item is not None)


def _float(valor: object, padrao: float) -> float:
    """Retorna float do número JSON tolerando valor inválido."""
    if isinstance(valor, (int, float)) and not isinstance(valor, bool):
        return float(valor)
    return padrao


def _lista_de_dicts(
    valor: object, conversor: object
) -> tuple:
    """Reconstrói uma tupla de objetos a partir de uma lista JSON."""
    if not isinstance(valor, list):
        return ()
    itens = [conversor(item) for item in valor]
    return tuple(item for item in itens if item is not None)
