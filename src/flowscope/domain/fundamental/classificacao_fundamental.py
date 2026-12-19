"""Classificação econômica e composição de FIAGRO."""

import unicodedata

from flowscope.domain.fundamental.models import (
    ClasseEconomica,
    ComposicaoFiagro,
)


def _texto_normalizado(valor: str | None) -> str:
    """Retira acentos e normaliza o texto para comparação."""
    if not valor:
        return ""
    decomposto = unicodedata.normalize("NFKD", valor)
    sem_acento = "".join(ch for ch in decomposto if not unicodedata.combining(ch))
    return sem_acento.strip().lower()

def _contem(texto: str, termos: tuple[str, ...]) -> bool:
    """Indica se algum termo aparece no texto normalizado."""
    return any(termo in texto for termo in termos)

def classificar_economica(
    setor: str | None,
    subsetor: str | None = None,
    explicita: str | None = None,
) -> ClasseEconomica:
    """Classifica a ação em banco, seguradora, cíclica ou intensiva."""
    if explicita:
        normalizada = _texto_normalizado(explicita).replace(" ", "_")
        for classe in ClasseEconomica:
            if normalizada in (classe.value, classe.name.lower()):
                return classe
    texto = f"{_texto_normalizado(setor)} {_texto_normalizado(subsetor)}"
    if _contem(texto, ("banco", "bancos", "bancario")):
        return ClasseEconomica.BANCO
    if _contem(texto, ("seguradora", "seguros", "previdencia", "resseguradora")):
        return ClasseEconomica.SEGURADORA
    if _contem(
        texto,
        (
            "mineracao",
            "siderurgia",
            "metalurgia",
            "petroleo",
            "quimica",
            "petroquimica",
            "papel e celulose",
            "acucar",
            "etanol",
            "construcao civil",
            "automoveis",
            "commodities",
            "fertilizantes",
            "frigorifico",
        ),
    ):
        return ClasseEconomica.CICLICA
    if _contem(
        texto,
        (
            "energia eletrica",
            "saneamento",
            "telecomunicacoes",
            "logistica",
            "transporte",
            "rodovias",
            "infraestrutura",
            "gas",
            "agua",
        ),
    ):
        return ClasseEconomica.INTENSIVA_CAPITAL
    return ClasseEconomica.NAO_FINANCEIRA

def normalizar_composicao_fiagro(valor: str | None) -> ComposicaoFiagro:
    """Normaliza a composição de FIAGRO, retornando desconhecida se ausente."""
    texto = _texto_normalizado(valor)
    if not texto:
        return ComposicaoFiagro.DESCONHECIDA
    mapa = {
        "recebivel": ComposicaoFiagro.RECEBIVEIS,
        "recebiveis": ComposicaoFiagro.RECEBIVEIS,
        "cri": ComposicaoFiagro.RECEBIVEIS,
        "credito": ComposicaoFiagro.RECEBIVEIS,
        "imobiliario": ComposicaoFiagro.IMOBILIARIO,
        "imovel": ComposicaoFiagro.IMOBILIARIO,
        "tijolo": ComposicaoFiagro.IMOBILIARIO,
        "participacao": ComposicaoFiagro.PARTICIPACOES,
        "participacoes": ComposicaoFiagro.PARTICIPACOES,
        "equity": ComposicaoFiagro.PARTICIPACOES,
        "hibrido": ComposicaoFiagro.HIBRIDO,
        "misto": ComposicaoFiagro.HIBRIDO,
        "multicategoria": ComposicaoFiagro.HIBRIDO,
    }
    for chave, composicao in mapa.items():
        if chave in texto:
            return composicao
    return ComposicaoFiagro.DESCONHECIDA
