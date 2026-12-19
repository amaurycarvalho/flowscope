"""Critérios Graham e Buffett adaptados de FIAGRO."""

from flowscope.domain.fundamental.catalog import GB_CRITERIA_V1, CatalogoGB
from flowscope.domain.fundamental.criteria_fii_comuns import (
    _criterio_cobertura,
    _criterio_endividamento_fii,
    _criterio_multiplos_fii,
    _criterio_nav,
    _criterio_rendimento_fii,
    _rubrica,
    _todos_sem_dados,
)
from flowscope.domain.fundamental.criteria_fii_credito import (
    _comb,
    _criterio_fiagro_credito,
    _criterio_fiagro_producao,
)
from flowscope.domain.fundamental.criteria_fii_imoveis import _criterio_concentracao
from flowscope.domain.fundamental.criteria_fii_tijolo import (
    criterios_fii_tijolo_buffett,
    criterios_fii_tijolo_graham,
)
from flowscope.domain.fundamental.criteria_fiinfra import (
    _criterios_fiinfra,
    _criterios_fiinfra_buffett,
)
from flowscope.domain.fundamental.dados import DadosAvaliacao
from flowscope.domain.fundamental.models import (
    ComposicaoFiagro,
    ResultadoCriterio,
)
from flowscope.domain.fundamental.scoring import media_disponiveis


def _criterios_fiagro_graham(
    dados: DadosAvaliacao, catalogo: CatalogoGB
) -> tuple[ResultadoCriterio, ...]:
    """Critérios Graham adaptados à composição do FIAGRO."""
    composicao = dados.composicao()
    if composicao is ComposicaoFiagro.DESCONHECIDA:
        return _todos_sem_dados(
            (
                "fg_credito",
                "fg_producao",
                "fg_distribuicoes",
                "fg_concentracao",
                "fg_valuation",
                "fg_rendimento",
                "fg_sanity",
            ),
            dados,
            catalogo,
            "Composição predominante de FIAGRO desconhecida.",
        )
    if composicao is ComposicaoFiagro.IMOBILIARIO:
        return criterios_fii_tijolo_graham(dados, catalogo)
    return (
        _criterio_fiagro_credito("fg_credito", dados, catalogo, composicao),
        _criterio_fiagro_producao("fg_producao", dados, catalogo, composicao),
        _criterio_cobertura(
            "fg_distribuicoes",
            dados,
            catalogo,
            motivo="Cobertura de distribuições ausente.",
        ),
        _criterio_concentracao(
            "fg_concentracao",
            dados,
            catalogo,
            motivo="Concentração e governança ausentes.",
        ),
        _criterio_nav(
            "fg_valuation",
            dados,
            catalogo,
            motivo="Valuation/NAV ajustado ausente.",
        ),
        _criterio_rendimento_fii("fg_rendimento", dados, catalogo),
        _criterio_multiplos_fii(
            "fg_sanity",
            dados,
            catalogo,
            motivo="Múltiplos ausentes.",
        ),
    )

def criterios_fiagro(
    dados: DadosAvaliacao, catalogo: CatalogoGB = GB_CRITERIA_V1
) -> tuple[ResultadoCriterio, ...]:
    """Despacha critérios adaptados de FIAGRO/FIINFRA."""
    if dados.classe == "FII" and dados.sub_tipo == "fiinfra":
        return _criterios_fiinfra(dados, catalogo)
    if dados.classe == "FII" and dados.sub_tipo == "fiagro":
        return _criterios_fiagro_graham(dados, catalogo)
    return criterios_fii_tijolo_graham(dados, catalogo)

def criterios_fiagro_buffett(
    dados: DadosAvaliacao, catalogo: CatalogoGB = GB_CRITERIA_V1
) -> tuple[ResultadoCriterio, ...]:
    """Retorna critérios Buffett adaptados de FIAGRO/FIINFRA."""
    if dados.classe == "FII" and dados.sub_tipo == "fiinfra":
        return _criterios_fiinfra_buffett(dados, catalogo)
    if dados.classe == "FII" and dados.sub_tipo == "fiagro":
        composicao = dados.composicao()
        if composicao is ComposicaoFiagro.DESCONHECIDA:
            return _todos_sem_dados(
                (
                    "fb_fg_qualidade",
                    "fb_fg_gestao",
                    "fb_fg_previsibilidade",
                    "fb_fg_riscos",
                    "fb_fg_alavancagem",
                    "fb_fg_valor",
                    "fb_fg_sanity",
                ),
                dados,
                catalogo,
                "Composição predominante de FIAGRO desconhecida.",
            )
        if composicao is ComposicaoFiagro.IMOBILIARIO:
            return criterios_fii_tijolo_buffett(dados, catalogo)
        return _fiagro_buffett_composicao(dados, catalogo, composicao)
    return criterios_fii_tijolo_buffett(dados, catalogo)

def _fiagro_buffett_composicao(
    dados: DadosAvaliacao,
    catalogo: CatalogoGB,
    composicao: ComposicaoFiagro,
) -> tuple[ResultadoCriterio, ...]:
    """Monta critérios Buffett conforme composição do FIAGRO."""
    qualidade = (
        dados.participacoes_qualidade
        if composicao is ComposicaoFiagro.PARTICIPACOES
        else dados.credito_qualidade
    )
    riscos = (
        dados.participacoes_qualidade
        if composicao is ComposicaoFiagro.PARTICIPACOES
        else dados.safra_clima_commodities
    )
    if composicao is ComposicaoFiagro.HIBRIDO:
        qualidade = media_disponiveis(
            (dados.credito_qualidade, dados.participacoes_qualidade)
        )
        riscos = media_disponiveis(
            (dados.safra_clima_commodities, dados.participacoes_qualidade)
        )
    return (
        _rubrica(
            "fb_fg_qualidade",
            dados,
            qualidade,
            catalogo,
            motivo="Qualidade dos ativos subjacentes ausente.",
        ),
        _rubrica(
            "fb_fg_gestao",
            dados,
            dados.gestao_fii or dados.gestao,
            catalogo,
            motivo="Gestão e governança ausentes.",
        ),
        _comb("fb_fg_previsibilidade", dados, catalogo),
        _rubrica(
            "fb_fg_riscos",
            dados,
            riscos,
            catalogo,
            motivo="Riscos de produção e concentração ausentes.",
        ),
        _criterio_endividamento_fii("fb_fg_alavancagem", dados, catalogo),
        _criterio_nav(
            "fb_fg_valor",
            dados,
            catalogo,
            motivo="Valor intrínseco/NAV ajustado ausente.",
        ),
        _criterio_multiplos_fii(
            "fb_fg_sanity",
            dados,
            catalogo,
            motivo="Rendimento e múltiplos ausentes.",
        ),
    )
