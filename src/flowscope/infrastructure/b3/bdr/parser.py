"""Parser do texto de avisos aos acionistas de BDR.

Extrai identidade (ISIN, depositário, empresa, nível e observação fiscal) de
qualquer texto legível e eventos de dividendo com valor por BDR, data-com,
data de pagamento e tipo. Suporta múltiplos eventos por aviso e variantes de
redação em português e inglês, incluindo datas com mês por extenso.
"""

import re

from flowscope.domain.bdr import DividendoBdr
from flowscope.infrastructure.b3.bdr.parser_eventos import (
    data_pagamento_do_evento,
    pares_eventos,
)

_ISIN_ANCORADO = (
    re.compile(r"c[óo]digo\s+ISIN\s*[:\-]?\s*([A-Z]{2}[A-Z0-9]{9}\d)", re.IGNORECASE),
    re.compile(r"ISIN\s+code\s*[:\-]?\s*([A-Z]{2}[A-Z0-9]{9}\d)", re.IGNORECASE),
)
_ISIN = re.compile(r"\b([A-Z]{2}[A-Z0-9]{9}\d)\b")
_TIPO_JCP = re.compile(r"juros sobre capital", re.IGNORECASE)
_TIPO_DIVIDENDO = re.compile(r"dividendo", re.IGNORECASE)

_NIVEL_PROGRAMA = (
    re.compile(r"Programa de BDR\s+(Nível\s+[^,]+?)\s+da", re.IGNORECASE),
    re.compile(
        r"(Unsponsored\s+Level\s+[^,]+?)\s+BDR Program", re.IGNORECASE
    ),
)
_OBSERVACAO = (
    re.compile(r"Obs\.:\s*(.+?)\.(?:\s|$)", re.IGNORECASE),
    re.compile(r"PS:\s*(.+?)\.(?:\s|$)", re.IGNORECASE),
)
_DEPOSITARIO_ROTULO = (
    re.compile(
        r"deposit[aá]rio\s*[:\-]\s*([^\n:]+?)"
        r"(?=\s+(?:Empresa|Gestor|Programa|CNPJ|ISIN)\b|$)",
        re.IGNORECASE,
    ),
)
_DEPOSITARIO_REAL = (
    re.compile(
        r"(?:O|A|Os|As)\s+([A-ZÀ-Ú][^,]{1,60}?)\s*,\s*"
        r"na qualidade de deposit[aá]rio",
        re.IGNORECASE,
    ),
    re.compile(
        r"(?:The|The bank)\s+([A-ZÀ-Ú][^,]{1,60}?)\s*,\s*as Depositary",
        re.IGNORECASE,
    ),
)
_EMPRESA_ROTULO = (
    re.compile(
        r"empresa\s*[:\-]\s*([^\n:]+?)"
        r"(?=\s+(?:Deposit[aá]rio|Gestor|Programa|CNPJ|ISIN)\b|$)",
        re.IGNORECASE,
    ),
)
_EMPRESA_REAL = (
    re.compile(
        r"\bda\s+([A-ZÀ-Ú][^,]{1,60}?)\s*,\s*c[óo]digo\s+ISIN",
        re.IGNORECASE,
    ),
    re.compile(r"\bof\s+([A-ZÀ-Ú][^,]{1,60}?)\s*\(Company\)", re.IGNORECASE),
)

_TIPO_DIVIDENDOS = "Dividendos"
_TIPO_JCP_TEXTO = "Juros sobre Capital Próprio"


def parse_identidade(texto: str) -> DividendoBdr | None:
    """Extrai a identidade fiscal/programa de qualquer texto legível de aviso."""
    if not texto or not texto.strip():
        return None
    plano = _achatar(texto)
    return DividendoBdr(
        valor=None,
        data_com=None,
        tipo=_tipo(plano),
        isin=_isin(plano),
        depositario=_depositario(texto, plano),
        empresa=_empresa(texto, plano),
        nivel_programa=_primeiro_texto_grupos(_NIVEL_PROGRAMA, plano),
        observacao=_primeiro_texto_grupos(_OBSERVACAO, plano),
    )


def parse_dividendos(texto: str) -> list[DividendoBdr]:
    """Extrai todos os eventos de dividendo reconhecíveis do texto do aviso."""
    if not texto or not texto.strip():
        return []
    plano = _achatar(texto)
    identidade = parse_identidade(texto)
    resultados: list[DividendoBdr] = []
    for evento in pares_eventos(plano):
        dividendo = _evento_dividendo(identidade, plano, evento)
        if dividendo is not None:
            resultados.append(dividendo)
    return resultados


def _evento_dividendo(
    identidade: DividendoBdr | None,
    plano: str,
    evento: tuple[object, object, str],
) -> DividendoBdr | None:
    """Monta um evento de dividendo, ou ``None`` sem valor/data-com."""
    valor, data_com, trecho = evento
    if valor is None or data_com is None:
        return None
    return DividendoBdr(
        valor=valor,
        data_com=data_com,
        data_pagamento=data_pagamento_do_evento(trecho, plano),
        tipo=_tipo(trecho) or _tipo(plano),
        **_campos_identidade(identidade),
    )


def _campos_identidade(
    identidade: DividendoBdr | None,
) -> dict[str, str | None]:
    """Extrai os campos de identidade do aviso para reutilizar nos eventos."""
    if identidade is None:
        return {
            "isin": None,
            "depositario": None,
            "empresa": None,
            "nivel_programa": None,
            "observacao": None,
        }
    return {
        "isin": identidade.isin,
        "depositario": identidade.depositario,
        "empresa": identidade.empresa,
        "nivel_programa": identidade.nivel_programa,
        "observacao": identidade.observacao,
    }


def parse_dividendo(texto: str) -> DividendoBdr | None:
    """Extrai o primeiro dividendo do texto, ou ``None`` sem valor/data-com."""
    eventos = parse_dividendos(texto)
    return eventos[0] if eventos else None


def _achatar(texto: str) -> str:
    """Colapsa espaços e quebras de linha para simplificar as expressões."""
    return re.sub(r"\s+", " ", texto).strip()


def _primeiro_texto_grupos(
    padroes: tuple[re.Pattern[str], ...], texto: str
) -> str | None:
    """Retorna o primeiro grupo textual capturado por qualquer padrão."""
    for padrao in padroes:
        match = padrao.search(texto)
        if match is not None:
            valor = match.group(1).strip()
            if valor:
                return valor
    return None


def _isin(texto: str) -> str | None:
    """Extrai o ISIN ancorado em 'código ISIN', com fallback genérico."""
    for padrao in _ISIN_ANCORADO:
        match = padrao.search(texto)
        if match is not None:
            return match.group(1).strip() or None
    match = _ISIN.search(texto)
    if match is None:
        return None
    valor = match.group(1).strip()
    return valor or None


def _depositario(texto: str, plano: str) -> str | None:
    """Extrai o depositário do rótulo ou da prosa do aviso."""
    return _primeiro_texto_grupos(_DEPOSITARIO_ROTULO, texto) or (
        _primeiro_texto_grupos(_DEPOSITARIO_REAL, plano)
    )


def _empresa(texto: str, plano: str) -> str | None:
    """Extrai a empresa do rótulo ou da prosa do aviso."""
    return _primeiro_texto_grupos(_EMPRESA_ROTULO, texto) or (
        _primeiro_texto_grupos(_EMPRESA_REAL, plano)
    )


def _tipo(texto: str) -> str | None:
    """Detecta o tipo do evento no texto."""
    if _TIPO_JCP.search(texto):
        return _TIPO_JCP_TEXTO
    if _TIPO_DIVIDENDO.search(texto):
        return _TIPO_DIVIDENDOS
    return None
