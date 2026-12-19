"""Critérios Graham determinísticos para ações e BDRs."""

from decimal import Decimal

from flowscope.domain.fundamental.catalog import GB_CRITERIA_V1, CatalogoGB
from flowscope.domain.fundamental.criteria_acoes_comuns import (
    _PONTOS_MARGEM,
    _estado_sem_fundamentos,
    _overlay_bdr,
    _sem_fundamentos_bdr,
    _subescore,
    _tem_serie_ou_contagem,
)
from flowscope.domain.fundamental.criteria_acoes_solidez import (
    _criterio_solidez,
)
from flowscope.domain.fundamental.criteria_common import (
    criterio_mapeado,
    montar_resultado,
    sem_dados,
)
from flowscope.domain.fundamental.dados import DadosAvaliacao
from flowscope.domain.fundamental.models import (
    EstadoCriterio,
    Filosofia,
    ResultadoCriterio,
)
from flowscope.domain.fundamental.scoring import (
    calcular_graham_number,
    calcular_margem_seguranca,
    media_disponiveis,
)


def _criterio_estabilidade(
    dados: DadosAvaliacao, catalogo: CatalogoGB
) -> ResultadoCriterio:
    """Avalia a estabilidade dos lucros em 10 anos."""
    if _sem_fundamentos_bdr(dados):
        return _estado_sem_fundamentos("g_estabilidade_lucros", dados, catalogo)
    if not _tem_serie_ou_contagem(
        dados, dados.serie_lucros_10a, dados.anos_lucro_positivo_10
    ):
        return sem_dados(
            "g_estabilidade_lucros",
            dados,
            motivo="Série histórica anual de 10 anos ausente.",
            catalogo=catalogo,
        )
    anos = dados.contagem_lucro_positivo()
    return criterio_mapeado(
        "g_estabilidade_lucros",
        dados,
        Decimal(anos) if anos is not None else None,
        (
            (Decimal(0), Decimal(0)),
            (Decimal(5), Decimal(40)),
            (Decimal(8), Decimal(75)),
            (Decimal(10), Decimal(100)),
        ),
        formula="Anos com lucro positivo nos últimos 10 anos.",
        unidade="anos",
        catalogo=catalogo,
    )

def _criterio_dividendos(
    dados: DadosAvaliacao, catalogo: CatalogoGB
) -> ResultadoCriterio:
    """Avalia o histórico de dividendos em anos consecutivos."""
    if _sem_fundamentos_bdr(dados):
        return _estado_sem_fundamentos("g_historico_dividendos", dados, catalogo)
    if not _tem_serie_ou_contagem(
        dados,
        dados.serie_dividendos_10a,
        dados.anos_dividendos_consecutivos,
    ):
        return sem_dados(
            "g_historico_dividendos",
            dados,
            motivo="Histórico longo de dividendos ausente.",
            catalogo=catalogo,
        )
    anos = dados.contagem_dividendos()
    return criterio_mapeado(
        "g_historico_dividendos",
        dados,
        Decimal(anos) if anos is not None else None,
        (
            (Decimal(0), Decimal(0)),
            (Decimal(5), Decimal(30)),
            (Decimal(10), Decimal(60)),
            (Decimal(20), Decimal(100)),
            (Decimal(100), Decimal(100)),
        ),
        formula="Anos consecutivos com dividendo.",
        unidade="anos",
        catalogo=catalogo,
    )

def _criterio_crescimento(
    dados: DadosAvaliacao, catalogo: CatalogoGB
) -> ResultadoCriterio:
    """Avalia o crescimento do LPA em 10 anos."""
    if _sem_fundamentos_bdr(dados):
        return _estado_sem_fundamentos("g_crescimento_lpa", dados, catalogo)
    return criterio_mapeado(
        "g_crescimento_lpa",
        dados,
        dados.cagr_lpa_10a,
        (
            (Decimal(-1), Decimal(0)),
            (Decimal(0), Decimal(30)),
            (Decimal("0.03"), Decimal(100)),
            (Decimal(10), Decimal(100)),
        ),
        formula="CAGR do LPA em 10 anos.",
        unidade="fração ao ano",
        justificativa_sem_dados="Série histórica de LPA ausente.",
        catalogo=catalogo,
    )

def _criterio_ativos(
    dados: DadosAvaliacao, catalogo: CatalogoGB
) -> ResultadoCriterio:
    """Avalia qualidade dos ativos por VPA e ROIC."""
    if _sem_fundamentos_bdr(dados):
        return _estado_sem_fundamentos("g_qualidade_ativos", dados, catalogo)
    if dados.vpa is not None and dados.vpa <= 0:
        return criterio_mapeado(
            "g_qualidade_ativos",
            dados,
            dados.vpa,
            (),
            reprovado=True,
            formula="VPA positivo e ROIC.",
            unidade="BRL",
            resultado_extra="VPA negativo ou nulo reprova o critério.",
            catalogo=catalogo,
        )
    if dados.vpa is None or dados.roic is None:
        return sem_dados(
            "g_qualidade_ativos",
            dados,
            motivo="VPA ou ROIC ausente.",
            catalogo=catalogo,
        )
    return criterio_mapeado(
        "g_qualidade_ativos",
        dados,
        dados.roic,
        (
            (Decimal(-1), Decimal(0)),
            (Decimal(0), Decimal(30)),
            (Decimal("0.08"), Decimal(60)),
            (Decimal("0.12"), Decimal(100)),
            (Decimal(10), Decimal(100)),
        ),
        formula="ROIC com VPA positivo.",
        unidade="fração",
        catalogo=catalogo,
    )

def _criterio_tamanho(
    dados: DadosAvaliacao, catalogo: CatalogoGB
) -> ResultadoCriterio:
    """Avalia tamanho e liquidez por valor de mercado e volume médio."""
    if _sem_fundamentos_bdr(dados):
        return _estado_sem_fundamentos("g_tamanho_liquidez", dados, catalogo)
    valor = _subescore(
        dados.valor_mercado,
        (
            (Decimal(0), Decimal(0)),
            (Decimal(50000000), Decimal(0)),
            (Decimal(300000000), Decimal(60)),
            (Decimal(1000000000), Decimal(100)),
            (Decimal(1000000000000), Decimal(100)),
        ),
    )
    volume = _subescore(
        dados.volume_medio,
        (
            (Decimal(0), Decimal(0)),
            (Decimal(100000), Decimal(0)),
            (Decimal(1000000), Decimal(60)),
            (Decimal(5000000), Decimal(100)),
            (Decimal(1000000000), Decimal(100)),
        ),
    )
    if valor is None and volume is None:
        return sem_dados(
            "g_tamanho_liquidez",
            dados,
            motivo="Valor de mercado e volume médio ausentes.",
            catalogo=catalogo,
        )
    return montar_resultado(
        "g_tamanho_liquidez",
        estado=EstadoCriterio.AVALIADO,
        escore=media_disponiveis((valor, volume)),
        dados=dados,
        valor_observado={
            "valor_mercado": dados.valor_mercado,
            "volume_medio": dados.volume_medio,
        },
        resultado_regra="Média dos subitens de tamanho e liquidez.",
        catalogo=catalogo,
    )

def _criterio_pl(dados: DadosAvaliacao, catalogo: CatalogoGB) -> ResultadoCriterio:
    """Avalia P/L com reprovação para valores não positivos."""
    if _sem_fundamentos_bdr(dados):
        return _estado_sem_fundamentos("g_pl", dados, catalogo)
    if dados.pl is not None and dados.pl <= 0:
        return criterio_mapeado(
            "g_pl",
            dados,
            dados.pl,
            (),
            reprovado=True,
            formula="preço / lucro por ação",
            unidade="x",
            resultado_extra="P/L não positivo reprova o critério.",
            catalogo=catalogo,
        )
    return criterio_mapeado(
        "g_pl",
        dados,
        dados.pl,
        (
            (Decimal(0), Decimal(100)),
            (Decimal(15), Decimal(100)),
            (Decimal(20), Decimal(50)),
            (Decimal(30), Decimal(0)),
            (Decimal(1000), Decimal(0)),
        ),
        formula="preço / lucro por ação",
        unidade="x",
        catalogo=catalogo,
    )

def _criterio_pvp(dados: DadosAvaliacao, catalogo: CatalogoGB) -> ResultadoCriterio:
    """Avalia P/VP com reprovação para patrimônio negativo."""
    if _sem_fundamentos_bdr(dados):
        return _estado_sem_fundamentos("g_pvp", dados, catalogo)
    reprovado = (
        (dados.pvp is not None and dados.pvp <= 0)
        or (dados.patrimonio is not None and dados.patrimonio <= 0)
        or (dados.vpa is not None and dados.vpa <= 0)
    )
    if reprovado:
        return criterio_mapeado(
            "g_pvp",
            dados,
            dados.pvp,
            (),
            reprovado=True,
            formula="preço / valor patrimonial",
            unidade="x",
            resultado_extra="Patrimônio negativo reprova o critério.",
            catalogo=catalogo,
        )
    return criterio_mapeado(
        "g_pvp",
        dados,
        dados.pvp,
        (
            (Decimal(0), Decimal(100)),
            (Decimal(1), Decimal(100)),
            (Decimal("1.5"), Decimal(75)),
            (Decimal(3), Decimal(0)),
            (Decimal(1000), Decimal(0)),
        ),
        formula="preço / valor patrimonial",
        unidade="x",
        catalogo=catalogo,
    )

def _criterio_margem_graham(
    dados: DadosAvaliacao, catalogo: CatalogoGB
) -> ResultadoCriterio:
    """Avalia a margem de segurança clássica de Graham."""
    if _sem_fundamentos_bdr(dados):
        return _estado_sem_fundamentos("g_margem_seguranca", dados, catalogo)
    if (
        (dados.lpa is not None and dados.lpa <= 0)
        or (dados.vpa is not None and dados.vpa <= 0)
    ):
        return criterio_mapeado(
            "g_margem_seguranca",
            dados,
            None,
            (),
            reprovado=True,
            formula="sqrt(22,5 * LPA * VPA)",
            resultado_extra="LPA ou VPA não positivo reprova o critério.",
            catalogo=catalogo,
        )
    graham = calcular_graham_number(dados.lpa, dados.vpa)
    margem = calcular_margem_seguranca(graham, dados.preco)
    if margem is None:
        return sem_dados(
            "g_margem_seguranca",
            dados,
            motivo="LPA, VPA ou preço ausentes para margem de segurança.",
            formula="sqrt(22,5 * LPA * VPA)",
            catalogo=catalogo,
        )
    return criterio_mapeado(
        "g_margem_seguranca",
        dados,
        margem,
        _PONTOS_MARGEM,
        formula="(GrahamNumber - preço) / GrahamNumber",
        unidade="fração",
        valor_observado={"graham_number": graham, "preco": dados.preco},
        catalogo=catalogo,
    )

def _criterio_dy_cobertura(
    dados: DadosAvaliacao, catalogo: CatalogoGB
) -> ResultadoCriterio:
    """Avalia DY apenas com cobertura recorrente confirmada."""
    if _sem_fundamentos_bdr(dados):
        return _estado_sem_fundamentos("g_dy_cobertura", dados, catalogo)
    if dados.dy is None or dados.dy_cobertura_confirmada is not True:
        return sem_dados(
            "g_dy_cobertura",
            dados,
            motivo="DY sem cobertura por lucro/FCF recorrente confirmada.",
            catalogo=catalogo,
        )
    return criterio_mapeado(
        "g_dy_cobertura",
        dados,
        dados.dy,
        (
            (Decimal(0), Decimal(0)),
            (Decimal("0.03"), Decimal(60)),
            (Decimal("0.06"), Decimal(100)),
            (Decimal(1), Decimal(100)),
        ),
        formula="DY 12m com cobertura confirmada.",
        unidade="fração",
        catalogo=catalogo,
    )

def criterios_graham_acoes(
    dados: DadosAvaliacao,
    catalogo: CatalogoGB = GB_CRITERIA_V1,
) -> tuple[ResultadoCriterio, ...]:
    """Retorna todos os critérios Graham de ações e BDRs."""
    economia = dados.economia()
    return (
        _criterio_solidez(dados, catalogo, economia),
        _criterio_estabilidade(dados, catalogo),
        _criterio_dividendos(dados, catalogo),
        _criterio_crescimento(dados, catalogo),
        _criterio_ativos(dados, catalogo),
        _criterio_tamanho(dados, catalogo),
        _criterio_pl(dados, catalogo),
        _criterio_pvp(dados, catalogo),
        _criterio_margem_graham(dados, catalogo),
        _criterio_dy_cobertura(dados, catalogo),
        *_overlay_bdr(dados, Filosofia.GRAHAM, catalogo),
    )
