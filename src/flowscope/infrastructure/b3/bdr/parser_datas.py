"""Datas e padrões de data-com/pagamento de avisos de BDR."""

import re
import unicodedata
from datetime import date

from flowscope.infrastructure.fii.fundamentus.normalizers import para_data

_MESES = {
    "janeiro": 1,
    "fevereiro": 2,
    "marco": 3,
    "abril": 4,
    "maio": 5,
    "junho": 6,
    "julho": 7,
    "agosto": 8,
    "setembro": 9,
    "outubro": 10,
    "novembro": 11,
    "dezembro": 12,
    "january": 1,
    "february": 2,
    "march": 3,
    "april": 4,
    "may": 5,
    "june": 6,
    "july": 7,
    "august": 8,
    "september": 9,
    "october": 10,
    "november": 11,
    "december": 12,
}

_MESES_PADRAO = "|".join(
    sorted((re.escape(nome) for nome in _MESES), key=len, reverse=True)
)
_NUMERO = r"(?:\d{1,3}(?:\.\d{3})*,\d+|\d+,\d+|\d+\.\d+)"
_DATA_NUMERICA = r"\d{1,2}/\d{1,2}/\d{4}"
_DATA_PT = rf"\d{{1,2}}\s+de\s+(?:{_MESES_PADRAO})\s+de\s+\d{{4}}"
_DATA_EN = rf"(?:{_MESES_PADRAO})\s+\d{{1,2}},?\s+\d{{4}}"
_DATA_EN_DIA = rf"\d{{1,2}}\s+(?:{_MESES_PADRAO})\s+\d{{4}}"
_DATA_TOKEN = rf"(?:{_DATA_NUMERICA}|{_DATA_PT}|{_DATA_EN}|{_DATA_EN_DIA})"

def _compilar_data(padroes: tuple[str, ...]) -> tuple[re.Pattern[str], ...]:
    """Compila padrões de data capturando o token de data no grupo 1."""
    return tuple(
        re.compile(padrao, re.IGNORECASE) for padrao in padroes
    )


_DATA_COM = _compilar_data(
    (
        rf"titulares\s+de\s+BDRs?\s+em\s+({_DATA_TOKEN})",
        rf"aos\s+titulares\s+de\s+BDRs?\s+em\s+({_DATA_TOKEN})",
        rf"entitled\s+BDR\s+Shareholders\s+on\s+({_DATA_TOKEN})",
        rf"data[\s-]*com\s*[:\-]?\s*({_DATA_TOKEN})",
        rf"data\s+com\s*[:\-]?\s*({_DATA_TOKEN})",
        rf"record\s+date(?:\s+(?:of|on|is))?[\s:\-]*({_DATA_TOKEN})",
        rf"data\s+de\s+registro\s*[:\-]?\s*({_DATA_TOKEN})",
    )
)
_DATA_PAGAMENTO = _compilar_data(
    (
        rf"data\s+de\s+pagamento\s*[:\-]?\s*({_DATA_TOKEN})",
        rf"pago\s+no\s+dia\s+({_DATA_TOKEN})",
        rf"pagamento\s+(?:em|no\s+dia)\s*[:\-]?\s*({_DATA_TOKEN})",
        rf"payment\s+will\s+be\s+completed\s+on\s+({_DATA_TOKEN})",
        rf"payment\s+date\s*[:\-]?\s*({_DATA_TOKEN})",
        rf"payable\s+on\s+({_DATA_TOKEN})",
        rf"payment\s+on\s+({_DATA_TOKEN})",
    )
)
def _numero_sem_acento(texto: str) -> str:
    """Remove acentos e normaliza caixa de um token textual."""
    sem_acento = "".join(
        caractere
        for caractere in unicodedata.normalize("NFD", texto)
        if unicodedata.category(caractere) != "Mn"
    )
    return sem_acento.strip().lower()


def _parse_data_texto(texto: str) -> date | None:
    """Interpreta uma data numérica ou por extenso em PT/EN."""
    limpo = texto.strip()
    if "/" in limpo:
        return para_data(limpo)
    dias = re.fullmatch(
        rf"(\d{{1,2}})\s+de\s+({_MESES_PADRAO})\s+de\s+(\d{{4}})",
        limpo,
        re.IGNORECASE,
    )
    if dias is not None:
        return _data_de_partes(
            int(dias.group(3)), dias.group(2), int(dias.group(1))
        )
    ingles = re.fullmatch(
        rf"({_MESES_PADRAO})\s+(\d{{1,2}}),?\s+(\d{{4}})",
        limpo,
        re.IGNORECASE,
    )
    if ingles is not None:
        return _data_de_partes(
            int(ingles.group(3)), ingles.group(1), int(ingles.group(2))
        )
    ingles_dia = re.fullmatch(
        rf"(\d{{1,2}})\s+({_MESES_PADRAO})\s+(\d{{4}})",
        limpo,
        re.IGNORECASE,
    )
    if ingles_dia is not None:
        return _data_de_partes(
            int(ingles_dia.group(3)), ingles_dia.group(2), int(ingles_dia.group(1))
        )
    return None


def _data_de_partes(ano: int, mes_texto: str, dia: int) -> date | None:
    """Monta a data a partir de ano, mês por extenso e dia."""
    mes = _MESES.get(_numero_sem_acento(mes_texto))
    if mes is None:
        return None
    try:
        return date(ano, mes, dia)
    except ValueError:
        return None


def _datas(
    padroes: tuple[re.Pattern[str], ...], texto: str
) -> list[tuple[int, int, date]]:
    """Coleta datas únicas capturadas pelos padrões, ordenadas por posição."""
    encontradas: dict[tuple[int, int], date] = {}
    for padrao in padroes:
        for match in padrao.finditer(texto):
            data = _parse_data_texto(match.group(1))
            if data is not None:
                encontradas[match.span(1)] = data
    return sorted(
        (inicio, fim, data)
        for (inicio, fim), data in encontradas.items()
    )


