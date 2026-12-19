"""Formatação dos detalhes dos núcleos da avaliação fundamentalista."""

from collections.abc import Sequence

from flowscope.application.fundamental.mapa_mental_modelos import _fmt_decimal
from flowscope.domain.fundamental import (
    Bloqueio,
    DimensaoResultado,
    EstadoCriterio,
    ResultadoCriterio,
    ResultadoFilosofia,
)


def _linhas_dimensao(dimensao: DimensaoResultado | None) -> list[str]:
    """Descreve pontuação, classificação, cobertura e estado de uma dimensão."""
    if dimensao is None:
        return ["- Dimensão: N/A"]
    pontuacao = _fmt_decimal(dimensao.pontuacao)
    classificacao = dimensao.classificacao or "Sem pontuação conclusiva"
    cobertura = _fmt_decimal(dimensao.cobertura * 100)
    linhas = [
        f"- {dimensao.dimensao.value}: {classificacao} ({pontuacao})",
        f"  - Cobertura ponderada: {cobertura}%",
    ]
    if not dimensao.conclusiva and dimensao.motivo:
        linhas.append(f"  - Motivo: {dimensao.motivo}")
    return linhas

def _linhas_criterio(criterio: ResultadoCriterio) -> str:
    """Formata uma linha de critério com estado, peso e escore."""
    escore = _fmt_decimal(criterio.escore) if criterio.escore is not None else "N/A"
    partes = [
        f"{criterio.nome} [{criterio.estado.value}]",
        f"peso {criterio.peso}",
        f"escore {escore}",
    ]
    if criterio.critico:
        partes.append("crítico")
    if criterio.justificativa:
        partes.append(criterio.justificativa)
    return "- " + "; ".join(partes)

def _linhas_evidencias(criterios: Sequence[ResultadoCriterio]) -> list[str]:
    """Lista fontes e fórmulas das evidências dos critérios."""
    linhas: list[str] = []
    for criterio in criterios:
        evidencia = criterio.evidencia
        if evidencia is None:
            continue
        fontes = ", ".join(evidencia.fontes) or "sem fonte"
        linhas.append(
            f"- {criterio.nome}: {evidencia.formula or 'N/A'}; "
            f"fontes: {fontes}; data: "
            f"{evidencia.data_referencia.isoformat() if evidencia.data_referencia else 'N/A'}"
        )
    return linhas

def _linhas_bloqueios(bloqueios: Sequence[Bloqueio]) -> list[str]:
    """Descreve bloqueios aplicáveis e sua evidência."""
    linhas: list[str] = []
    for bloqueio in bloqueios:
        if not bloqueio.aplicavel:
            continue
        estado = "CONFIRMADO" if bloqueio.confirmado else "NÃO CONFIRMADO"
        efeito = bloqueio.efeito.value if bloqueio.confirmado else "Sem efeito"
        linhas.append(
            f"- {bloqueio.descricao} ({estado}; efeito: {efeito})"
        )
        if bloqueio.evidencia is not None:
            linhas.append(
                f"  - Evidência: {bloqueio.evidencia.resultado_regra}; "
                f"valor: {bloqueio.evidencia.valor_observado}"
            )
    return linhas or ["- Nenhum bloqueio aplicável."]

def _todos_criterios(resultado: ResultadoFilosofia) -> list[ResultadoCriterio]:
    """Reúne todos os critérios das dimensões da filosofia."""
    return [
        criterio
        for dimensao in resultado.dimensoes
        for criterio in dimensao.criterios
    ]

def _linhas_conteudo_nucleo(resultado: ResultadoFilosofia) -> list[str]:
    """Monta as seções de recomendação, dimensões, critérios e evidências."""
    confianca = resultado.confianca or "INDETERMINADA"
    linhas = [
        f"- Recomendação atual: {resultado.recomendacao.value}",
        f"- Confiança: {confianca}",
        f"- Interpretação: {resultado.interpretacao}",
        *_linhas_dimensao(resultado.qualidade),
        *_linhas_dimensao(resultado.preco),
        "",
        "#### Critérios",
        *(_linhas_criterio(c) for c in _todos_criterios(resultado)),
        "",
        "#### Não aplicáveis",
        *_linhas_nao_aplicaveis(resultado),
        "",
        "#### Dados ausentes",
        *_linhas_sem_dados(resultado),
        "",
        "#### Evidências e fontes",
    ]
    evidencias = _linhas_evidencias(_todos_criterios(resultado))
    linhas.extend(evidencias or ["- Sem evidências registradas."])
    linhas.extend(["", "#### Bloqueios e riscos", *_linhas_bloqueios(resultado.bloqueios)])
    linhas.extend(
        [
            "",
            "#### Limitações",
            *(
                [f"- {item}" for item in resultado.limitacoes]
                or ["- Sem limitações registradas."]
            ),
        ]
    )
    return linhas

def _linhas_nao_aplicaveis(resultado: ResultadoFilosofia) -> list[str]:
    """Lista critérios não aplicáveis com justificativa."""
    itens = [
        f"- {c.nome}: {c.justificativa}"
        for d in resultado.dimensoes
        for c in d.criterios
        if c.estado is EstadoCriterio.NAO_APLICAVEL
    ]
    return itens or ["- Nenhum critério não aplicável."]

def _linhas_sem_dados(resultado: ResultadoFilosofia) -> list[str]:
    """Lista critérios sem dados/desatualizados/conflitantes."""
    itens = [
        f"- {c.nome} ({c.estado.value}): {c.justificativa or 'dado ausente'}"
        for d in resultado.dimensoes
        for c in d.criterios
        if c.estado
        in (
            EstadoCriterio.SEM_DADOS,
            EstadoCriterio.DESATUALIZADO,
            EstadoCriterio.CONFLITANTE,
        )
    ]
    return itens or ["- Nenhum dado ausente registrado."]
