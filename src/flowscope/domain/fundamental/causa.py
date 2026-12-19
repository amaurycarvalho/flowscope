"""Detecção determinística da causa de mudança entre avaliações."""

from enum import Enum

from flowscope.domain.fundamental.models import ResultadoAvaliacao

_CAMPOS_IGNORADOS = frozenset(
    {"execution_id", "created_at", "hash_entradas"}
)


class CausaMudanca(str, Enum):
    """Causas padronizadas de mudança de recomendação."""

    CLASSIFICACAO = "classificacao"
    CRITERIOS = "criterios"
    DADOS_FINANCEIROS = "dados_financeiros"
    EVIDENCIAS_QUALITATIVAS = "evidencias_qualitativas"
    PRECO = "preco"
    OUTRA = "outra"


def _hash_financeiro(resultado: ResultadoAvaliacao) -> str:
    """Retorna o hash financeiro explícito ou das entradas sem preço."""
    if resultado.hash_dados_financeiros:
        return resultado.hash_dados_financeiros
    entradas = {
        chave: valor
        for chave, valor in resultado.entradas.items()
        if chave not in {"preco", "preco_referencia", "data_referencia"}
        and not chave.startswith("qualitativo")
    }
    from flowscope.domain.fundamental.normalization import hash_entradas

    return hash_entradas(entradas)


def _hash_qualitativo(resultado: ResultadoAvaliacao) -> str:
    """Retorna o hash qualitativo explícito ou das entradas qualitativas."""
    if resultado.hash_evidencias_qualitativas:
        return resultado.hash_evidencias_qualitativas
    entradas = {
        chave: valor
        for chave, valor in resultado.entradas.items()
        if chave.startswith("qualitativo")
    }
    from flowscope.domain.fundamental.normalization import hash_entradas

    return hash_entradas(entradas)


def _classificacao(resultado: ResultadoAvaliacao) -> tuple[object, ...]:
    """Retorna tipo, subtipo e setor usados na detecção de classificação."""
    return (resultado.classe, resultado.subtipo, resultado.setor)


def _criterios(resultado: ResultadoAvaliacao) -> tuple[object, ...]:
    """Retorna metadados de versão dos critérios e parâmetros."""
    return (
        resultado.criteria_version,
        resultado.parameters_version,
        resultado.valuation_version,
        resultado.engine_version,
    )


def _preco(resultado: ResultadoAvaliacao) -> tuple[object, ...]:
    """Retorna preço e data de referência."""
    return (resultado.preco_referencia, resultado.data_referencia)


def _recomendacoes(resultado: ResultadoAvaliacao) -> tuple[object, ...]:
    """Retorna o par de recomendações Graham e Buffett."""
    return (
        resultado.recomendacao_graham if hasattr(resultado, "recomendacao_graham")
        else (
            resultado.resultado_graham.recomendacao
            if resultado.resultado_graham
            else None
        ),
        resultado.resultado_buffett.recomendacao
        if resultado.resultado_buffett
        else None,
    )


def _outros_campos(resultado: ResultadoAvaliacao) -> tuple[object, ...]:
    """Captura campos não cobertos pelas causas específicas."""
    return (
        resultado.classe,
        resultado.subtipo,
        resultado.setor,
        resultado.fontes,
        resultado.limitacoes,
        resultado.schema_version,
        tuple(sorted(resultado.entradas)),
    )


def detectar_causas(
    anterior: ResultadoAvaliacao,
    atual: ResultadoAvaliacao,
) -> tuple[CausaMudanca, ...]:
    """Compara duas execuções em ordem determinística de causas."""
    causas: list[CausaMudanca] = []
    if _classificacao(anterior) != _classificacao(atual):
        causas.append(CausaMudanca.CLASSIFICACAO)
    if _criterios(anterior) != _criterios(atual):
        causas.append(CausaMudanca.CRITERIOS)
    if _hash_financeiro(anterior) != _hash_financeiro(atual):
        causas.append(CausaMudanca.DADOS_FINANCEIROS)
    if _hash_qualitativo(anterior) != _hash_qualitativo(atual):
        causas.append(CausaMudanca.EVIDENCIAS_QUALITATIVAS)
    if _preco(anterior) != _preco(atual):
        causas.append(CausaMudanca.PRECO)
    if not causas and _recomendacoes(anterior) != _recomendacoes(atual):
        causas.append(CausaMudanca.OUTRA)
    if not causas and _outros_campos(anterior) != _outros_campos(atual):
        causas.append(CausaMudanca.OUTRA)
    return tuple(causas)


def causas_explicadas(
    anterior: ResultadoAvaliacao, atual: ResultadoAvaliacao
) -> tuple[str, ...]:
    """Retorna descrições legíveis das causas detectadas."""
    return tuple(causa.value for causa in detectar_causas(anterior, atual))


def causa_principal(
    anterior: ResultadoAvaliacao, atual: ResultadoAvaliacao
) -> CausaMudanca | None:
    """Retorna a primeira causa detectada, ou ``None`` sem mudança."""
    causas = detectar_causas(anterior, atual)
    return causas[0] if causas else None
