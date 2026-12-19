"""Consulta direcionada por CNPJ no registro de fundos da CVM."""

import csv
from collections.abc import Mapping

from flowscope.domain.cvm import RegistroClasseCvm, normalizar_cnpj
from flowscope.infrastructure.cvm.registro_fundo_layout import (
    _ALIASES_CNPJ_CLASSE,
    _ALIASES_CNPJ_FUNDO,
    _ALIASES_ID_REGISTRO,
    _montar_classe,
    _normalizar_nome,
    _texto,
)


def _cnpj_formatado(cnpj: str) -> str:
    """Formata CNPJ de 14 dígitos para comparação com layouts legados."""
    if len(cnpj) != 14:
        return cnpj
    return (
        f"{cnpj[:2]}.{cnpj[2:5]}.{cnpj[5:8]}/"
        f"{cnpj[8:12]}-{cnpj[12:]}"
    )


def _cabecalho_csv(conteudo: bytes) -> list[str]:
    """Retorna os nomes normalizados do cabeçalho do CSV."""
    for linha in conteudo.split(b"\n"):
        texto = linha.rstrip(b"\r").decode("latin1", errors="replace")
        if not texto.strip():
            continue
        return [
            _normalizar_nome(coluna)
            for coluna in next(csv.reader([texto], delimiter=";"))
        ]
    return []


def _linha_csv(linha: bytes, cabecalho: list[str]) -> dict[str, object]:
    """Retorna a linha bruta como dicionário normalizado do cabeçalho."""
    texto = linha.rstrip(b"\r").decode("latin1", errors="replace")
    valores = next(csv.reader([texto], delimiter=";"))
    return {
        chave: (valores[pos] if pos < len(valores) else None)
        for pos, chave in enumerate(cabecalho)
    }


def _candidato_cnpj(linha: bytes, alvo: str) -> bool:
    """Indica se a linha contém o CNPJ alvo em formato dígitos ou pontuado."""
    return alvo.encode() in linha or _cnpj_formatado(alvo).encode() in linha


def _buscar_fundo_csv(
    conteudo: bytes | None,
    identificador: str | None,
    cnpj_fundo: str | None,
) -> dict[str, object]:
    """Localiza a linha do fundo por ID de registro ou CNPJ."""
    if conteudo is None:
        return {}
    cabecalho = _cabecalho_csv(conteudo)
    if not cabecalho:
        return {}
    id_b = f"{identificador};".encode() if identificador else None
    for linha in conteudo.split(b"\n"):
        dados = _linha_do_fundo(linha, cabecalho, id_b, cnpj_fundo)
        if dados is not None:
            return dados
    return {}


def _linha_do_fundo(
    linha: bytes,
    cabecalho: list[str],
    id_b: bytes | None,
    cnpj_fundo: str | None,
) -> dict[str, object] | None:
    """Retorna a linha do fundo quando ela corresponde ao ID ou CNPJ."""
    if not linha:
        return None
    if id_b is not None and linha.startswith(id_b):
        return _linha_csv(linha, cabecalho)
    if not cnpj_fundo or not _candidato_cnpj(linha, cnpj_fundo):
        return None
    dados = _linha_csv(linha, cabecalho)
    return dados if _cnpj_fundo_confere(dados, cnpj_fundo) else None


def _cnpj_fundo_confere(
    dados: Mapping[str, object], cnpj_fundo: str
) -> bool:
    """Indica se a linha do fundo corresponde ao CNPJ informado."""
    for aliases in (_ALIASES_CNPJ_FUNDO, _ALIASES_CNPJ_CLASSE):
        if normalizar_cnpj(_texto(dados, aliases)) == cnpj_fundo:
            return True
    return False


def _classe_com_fundo(
    conteudo_classes: bytes | None,
    conteudo_fundos: bytes | None,
    alvo: str,
) -> RegistroClasseCvm | None:
    """Retorna a classe do CNPJ já combinada com seu registro de fundo."""
    if conteudo_classes is None:
        return None
    cabecalho = _cabecalho_csv(conteudo_classes)
    if not cabecalho:
        return None
    melhor: RegistroClasseCvm | None = None
    for linha in conteudo_classes.split(b"\n"):
        if not linha or not _candidato_cnpj(linha, alvo):
            continue
        dados = _linha_csv(linha, cabecalho)
        if normalizar_cnpj(_texto(dados, _ALIASES_CNPJ_CLASSE)) != alvo:
            continue
        identificador = _texto(dados, _ALIASES_ID_REGISTRO)
        cnpj_fundo = normalizar_cnpj(
            _texto(dados, _ALIASES_CNPJ_FUNDO)
        ) or None
        fundo = _buscar_fundo_csv(conteudo_fundos, identificador, cnpj_fundo)
        registro = _montar_classe(dados, fundo, alvo)
        if registro.ativo:
            return registro
        melhor = melhor or registro
    return melhor
