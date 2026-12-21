"""Formatação e detalhamento do perfil simplificado."""

from __future__ import annotations

from decimal import Decimal

from flowscope.domain.fundamental.models_base import (
    Dimensao,
    EstadoCriterio,
    Recomendacao,
)
from flowscope.domain.fundamental_simplificado.models import (
    AvaliacaoSimplificada,
    DimensaoResultadoSimplificada,
    ResultadoCriterio,
    ResultadoFilosofiaSimplificado,
)

_NA = "N/A"
_CONFIANCA_DISPLAY = {
    "ALTA": "alta",
    "MEDIA": "média",
    "BAIXA": "baixa",
    "INSUFICIENTE": "insuficiente",
}


def texto_recomendacao_simplificada(
    resultado: ResultadoFilosofiaSimplificado | None,
) -> str:
    """Formata recomendação com confiança ou motivo curto de inconclusão."""
    if resultado is None:
        return _NA
    if resultado.recomendacao is Recomendacao.INCONCLUSIVO:
        impeditiva = any(
            p.impeditiva for p in resultado.pendencias_essenciais
        )
        if impeditiva or resultado.motivo_inconclusivo == "dados_essenciais_ausentes":
            return "Inconclusivo · dados essenciais ausentes"
        return "Inconclusivo · dados insuficientes"
    confianca = _CONFIANCA_DISPLAY.get(resultado.confianca, resultado.confianca.lower())
    return f"{resultado.recomendacao.value} · confiança {confianca}"


def textos_recomendacoes_simplificadas(
    resultado: AvaliacaoSimplificada | None,
) -> tuple[str, str]:
    """Retorna os textos exibidos de Graham e Buffett para o resultado."""
    if resultado is None:
        return _NA, _NA
    return (
        texto_recomendacao_simplificada(resultado.resultado_graham),
        texto_recomendacao_simplificada(resultado.resultado_buffett),
    )


def _fmt_decimal(valor: Decimal | None) -> str:
    """Formata decimal com duas casas, ou ``N/A``."""
    if valor is None:
        return _NA
    return f"{valor:.2f}"


def _fmt_percentual(valor: Decimal) -> str:
    """Formata razão decimal como percentual com duas casas."""
    return f"{valor * Decimal(100):.2f}%"


def _linhas_dimensao(dimensao: DimensaoResultadoSimplificada | None) -> list[str]:
    """Descreve pontuação, classificação, cobertura e motivo."""
    if dimensao is None:
        return [f"- {Dimensao.QUALIDADE.value}: {_NA}"]
    pontuacao = _fmt_decimal(dimensao.pontuacao)
    classificacao = dimensao.classificacao or "Sem pontuação conclusiva"
    estado = "conclusiva" if dimensao.conclusiva else "não conclusiva"
    detalhe = (
        f"- {dimensao.dimensao.value}: {classificacao} ({pontuacao}); "
        f"cobertura {_fmt_percentual(dimensao.cobertura)}; {estado}"
    )
    linhas = [detalhe]
    if dimensao.motivo:
        linhas.append(f"  - Motivo: {dimensao.motivo}")
    return linhas


def _linhas_criterio(criterio: ResultadoCriterio) -> str:
    """Formata uma linha de critério com estado, peso, escore e justificativa."""
    escore = _fmt_decimal(criterio.escore)
    partes = [
        f"{criterio.nome} [{criterio.estado.value}]",
        f"peso {criterio.peso}",
        f"escore {escore}",
    ]
    if criterio.justificativa:
        partes.append(criterio.justificativa)
    return "- " + "; ".join(partes)


def _todos_criterios(
    resultado: ResultadoFilosofiaSimplificado,
) -> list[ResultadoCriterio]:
    """Reúne critérios das duas dimensões."""
    return [
        criterio
        for dimensao in resultado.dimensoes
        for criterio in dimensao.criterios
    ]


def _linhas_grupo(
    criterios: list[ResultadoCriterio], estados: tuple[EstadoCriterio, ...]
) -> list[str]:
    """Lista critérios pertencentes aos estados informados."""
    itens = [c for c in criterios if c.estado in estados]
    return [*(_linhas_criterio(c) for c in itens)]


def _linhas_lista(titulo: str, itens: tuple[str, ...], vazio: str) -> list[str]:
    """Monta seção Markdown de lista de textos."""
    linhas = [f"#### {titulo}"]
    linhas.extend(f"- {item}" for item in itens)
    if not itens:
        linhas.append(f"- {vazio}")
    return linhas


def _linhas_riscos(resultado: ResultadoFilosofiaSimplificado) -> list[str]:
    """Lista bloqueios e riscos aplicáveis."""
    linhas = ["#### Bloqueios e riscos"]
    aplicaveis = [b for b in resultado.bloqueios if b.aplicavel]
    if not aplicaveis:
        linhas.append("- Nenhum risco grave aplicável.")
        return linhas
    for bloqueio in aplicaveis:
        estado = "CONFIRMADO" if bloqueio.confirmado else "NÃO CONFIRMADO"
        linhas.append(f"- {bloqueio.descricao} ({estado})")
    return linhas


def detalhar_filosofia_simplificada(
    resultado: ResultadoFilosofiaSimplificado,
) -> str:
    """Gera detalhamento textual completo de um núcleo de filosofia."""
    criterios = _todos_criterios(resultado)
    linhas = [
        f"### {resultado.filosofia.value}",
        "",
        f"- Recomendação: {texto_recomendacao_simplificada(resultado)}",
        f"- Confiança global: {resultado.confianca}",
        f"- Interpretação: {resultado.interpretacao}",
        *_linhas_dimensao(resultado.qualidade),
        *_linhas_dimensao(resultado.preco),
        "",
        "#### Critérios avaliados",
        *_linhas_grupo(criterios, (EstadoCriterio.AVALIADO,)),
        "",
        "#### Critérios reprovados",
        *_linhas_grupo(criterios, (EstadoCriterio.REPROVADO,)),
        "",
        "#### Critérios sem dados",
        *_linhas_grupo(
            criterios,
            (
                EstadoCriterio.SEM_DADOS,
                EstadoCriterio.DESATUALIZADO,
                EstadoCriterio.CONFLITANTE,
            ),
        ),
        "",
        "#### Critérios não aplicáveis",
        *_linhas_grupo(criterios, (EstadoCriterio.NAO_APLICAVEL,)),
        "",
        *_linhas_lista(
            "Aproximações",
            resultado.aproximacoes,
            "Sem aproximações registradas.",
        ),
        "",
        *_linhas_lista(
            "Pendências essenciais",
            tuple(p.descricao for p in resultado.pendencias_essenciais),
            "Sem pendências essenciais.",
        ),
        "",
        *_linhas_riscos(resultado),
        "",
        *_linhas_lista(
            "Limitações",
            resultado.limitacoes,
            "Sem limitações registradas.",
        ),
    ]
    return "\n".join(linhas).rstrip()


def detalhar_avaliacao_simplificada(
    resultado: AvaliacaoSimplificada,
) -> str:
    """Gera detalhamento auditável completo da avaliação simplificada."""
    linhas = [
        f"# Avaliação fundamentalista simplificada — {resultado.ticker}",
        "",
        f"- Classe/subtipo: {resultado.classe} / {resultado.subtipo or _NA}",
        f"- Setor: {resultado.setor or _NA}",
        f"- Data de referência: {resultado.data_referencia or _NA}",
        f"- Data/hora da avaliação: {resultado.data_avaliacao or _NA}",
        f"- Preço de referência: {_fmt_decimal(resultado.preco_referencia)}",
        f"- Fingerprint da configuração: {resultado.config_fingerprint}",
        "",
    ]
    if resultado.resultado_graham is not None:
        linhas.extend(
            [detalhar_filosofia_simplificada(resultado.resultado_graham), ""]
        )
    if resultado.resultado_buffett is not None:
        linhas.extend(
            [detalhar_filosofia_simplificada(resultado.resultado_buffett), ""]
        )
    linhas.extend(_linhas_lista("Fontes", resultado.fontes, "Sem fontes."))
    return "\n".join(linhas).rstrip()


def detalhar_avaliacao_completa(
    resultado: object,
) -> str:
    """Gera detalhamento textual do perfil alternativo configurado."""
    from flowscope.application.fundamental.mapa_mental import (
        construir_secao_avaliacao,
    )

    secao = construir_secao_avaliacao(resultado)  # type: ignore[arg-type]
    return f"# Avaliação fundamentalista — detalhamento\n\n{secao.markdown}".rstrip()


__all__ = [
    "detalhar_avaliacao_completa",
    "detalhar_avaliacao_simplificada",
    "detalhar_filosofia_simplificada",
    "texto_recomendacao_simplificada",
    "textos_recomendacoes_simplificadas",
]
