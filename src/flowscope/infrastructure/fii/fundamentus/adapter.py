"""Adaptador do provider do Fundamentus para a porta ``FundamentalDataProvider``.

Converte o ``AtivoFundamental`` normalizado nos campos fundamentalistas
consumidos pela análise, registrando o Fundamentus como origem de cada valor.
"""

from datetime import date
from decimal import Decimal

from flowscope.application.fundamental_aquisicao import (
    DesfechoAquisicao,
    desfecho_de_campos,
)
from flowscope.application.fundamental_ports import (
    CAMPO_CAP_RATE,
    CAMPO_COTACAO,
    CAMPO_COTAS_EMITIDAS,
    CAMPO_DATA_REFERENCIA,
    CAMPO_DISCRIMINADOR,
    CAMPO_DIVIDA_BRUTA,
    CAMPO_DIVIDA_LIQUIDA,
    CAMPO_DIVIDA_LIQUIDA_PATRIMONIO,
    CAMPO_DIVIDEND_YIELD,
    CAMPO_DIVIDENDO_POR_COTA,
    CAMPO_EBIT_12M,
    CAMPO_ESPECIE,
    CAMPO_EV_EBIT,
    CAMPO_FFO_3M,
    CAMPO_FFO_12M,
    CAMPO_FFO_TREND,
    CAMPO_FFO_YIELD,
    CAMPO_GESTAO,
    CAMPO_LIQUIDEZ_CORRENTE,
    CAMPO_LPA,
    CAMPO_LUCRO_LIQUIDO_12M,
    CAMPO_MARGEM_BRUTA,
    CAMPO_MARGEM_EBIT,
    CAMPO_MARGEM_LIQUIDA,
    CAMPO_MAX_52_SEM,
    CAMPO_MIN_52_SEM,
    CAMPO_NOME,
    CAMPO_P_FFO,
    CAMPO_P_L,
    CAMPO_P_VP,
    CAMPO_PATRIMONIO,
    CAMPO_QTD_IMOVEIS,
    CAMPO_RECEITA_3M,
    CAMPO_RECEITA_12M,
    CAMPO_RENDIMENTOS_3M,
    CAMPO_RENDIMENTOS_12M,
    CAMPO_ROE,
    CAMPO_ROIC,
    CAMPO_SEGMENTO,
    CAMPO_SETOR,
    CAMPO_SUBSETOR,
    CAMPO_VACANCIA_MEDIA,
    CAMPO_VOLUME_MEDIO_2M,
    CAMPO_VP_COTA,
    CampoFundamental,
    OrigemDados,
)
from flowscope.domain.fii.classification import TipoAtivo, classificar_ticker
from flowscope.domain.fii.fundamentus import AtivoFundamental
from flowscope.infrastructure.conditional_cache import CacheOutcome
from flowscope.infrastructure.fundamental_falhas import classificar_falha_excecao

from .provider import FONTE_FUNDAMENTUS, FundamentusProvider

_INDICADOR_DIV_YIELD = "Div. Yield"
_INDICADOR_FFO_YIELD = "FFO Yield"
_INDICADOR_FFO_COTA = "FFO/Cota"
_INDICADOR_DIVIDENDO_COTA = "Dividendo/cota"
_INDICADOR_P_VP = "P/VP"
_INDICADOR_P_L = "P/L"
_INDICADOR_VP_COTA = "VP/Cota"
_INDICADOR_VPA = "VPA"
_INDICADOR_LPA = "LPA"
_INDICADOR_ROE = "ROE"
_INDICADOR_ROIC = "ROIC"
_INDICADOR_MARGEM_BRUTA = "Marg. Bruta"
_INDICADOR_MARGEM_EBIT = "Marg. EBIT"
_INDICADOR_MARGEM_LIQUIDA = "Marg. Líquida"
_INDICADOR_LIQUIDEZ_CORRENTE = "Liquidez Corr"
_INDICADOR_DIV_LIQ_PATRIM = "Dív Líq / Patrim"
_INDICADOR_EV_EBIT = "EV / EBIT"
_BALANCO_DIVIDA_BRUTA = "Dív. Bruta"
_BALANCO_DIVIDA_LIQUIDA = "Dív. Líquida"
_DEMONSTRATIVO_EBIT = "EBIT"
_DEMONSTRATIVO_LUCRO_LIQUIDO = "Lucro Líquido"
_IMOVEL_CAP_RATE = "cap_rate"
_IMOVEL_VACANCIA = "vacancia_media"
_DEMONSTRATIVO_FFO = "FFO"
_DEMONSTRATIVO_RECEITA = "Receita"
_DEMONSTRATIVO_RECEITA_LIQUIDA = "Receita Líquida"
_DEMONSTRATIVO_REND_DISTRIBUIDO = "Rend. Distribuído"
_BALANCO_PATRIMONIO_LIQ = "Patrim. Líq"
_BALANCO_PATRIMONIO_LIQUIDO = "Patrim Líquido"
_IMOVEL_QTD = "qtd_imoveis"
_CEM = Decimal(100)
_QUATRO = Decimal(4)


class FundamentusFundamentalDataProvider:
    """Implementa ``FundamentalDataProvider`` sobre o provider do Fundamentus."""

    def __init__(
        self: "FundamentusFundamentalDataProvider",
        provider: FundamentusProvider | None = None,
    ) -> None:
        """Inicializa o adaptador com o provider do Fundamentus."""
        self._provider = provider or FundamentusProvider()

    def obter(
        self: "FundamentusFundamentalDataProvider",
        ticker: str,
        reference_date: date,
    ) -> dict[str, CampoFundamental]:
        """Obtém os campos normalizados do ticker no Fundamentus."""
        campos, _ = self.obter_com_resultado(ticker, reference_date)
        return campos

    def obter_com_resultado(
        self: "FundamentusFundamentalDataProvider",
        ticker: str,
        reference_date: date,
    ) -> tuple[dict[str, CampoFundamental], OrigemDados]:
        """Obtém os campos e a origem (cache ou rede) do snapshot.

        BDRs não são consultados no Fundamentus: o portal não cobre esses
        ativos, então a fonte devolve vazio sem requisição de rede.
        """
        campos, origem, _ = self.obter_com_desfecho(ticker, reference_date)
        return campos, origem

    def obter_com_desfecho(
        self: "FundamentusFundamentalDataProvider",
        ticker: str,
        reference_date: date,
    ) -> tuple[dict[str, CampoFundamental], OrigemDados, DesfechoAquisicao]:
        """Obtém campos, origem e desfecho neutro, sem propagar exceções."""
        if classificar_ticker(ticker).tipo is TipoAtivo.BDR:
            return {}, OrigemDados.REDE, DesfechoAquisicao()
        try:
            campos, origem = self._obter_campos(ticker)
        except Exception as exc:  # falhas viram categoria neutra
            return (
                {},
                OrigemDados.REDE,
                DesfechoAquisicao.falha(
                    FONTE_FUNDAMENTUS,
                    classificar_falha_excecao(exc),
                ),
            )
        return (
            campos,
            origem,
            desfecho_de_campos(campos, FONTE_FUNDAMENTUS),
        )

    def _obter_campos(
        self: "FundamentusFundamentalDataProvider", ticker: str
    ) -> tuple[dict[str, CampoFundamental], OrigemDados]:
        """Consulta o provider e converte o snapshot em campos normalizados."""
        get_with_outcome = getattr(self._provider, "get_with_outcome", None)
        if callable(get_with_outcome):
            ativo, outcome = get_with_outcome(ticker)
            origem = (
                OrigemDados.CACHE
                if outcome in (CacheOutcome.HIT, CacheOutcome.REVALIDATED)
                else OrigemDados.REDE
            )
            return campos_do_ativo(ativo), origem
        ativo = self._provider.get(ticker)
        return campos_do_ativo(ativo), OrigemDados.REDE


def _adicionar(
    campos: dict[str, CampoFundamental], chave: str, valor: object
) -> None:
    """Adiciona um campo com a fonte do Fundamentus quando o valor existe."""
    if valor is not None:
        campos[chave] = CampoFundamental(valor, FONTE_FUNDAMENTUS)


def campos_do_ativo(ativo: AtivoFundamental) -> dict[str, CampoFundamental]:
    """Mapeia um ``AtivoFundamental`` para os campos da análise."""
    campos: dict[str, CampoFundamental] = {}
    if ativo.nome:
        campos[CAMPO_NOME] = CampoFundamental(ativo.nome, FONTE_FUNDAMENTUS)
    _adicionar(campos, CAMPO_COTACAO, ativo.cotacao)
    _adicionar(campos, CAMPO_MIN_52_SEM, ativo.min_52_sem)
    _adicionar(campos, CAMPO_MAX_52_SEM, ativo.max_52_sem)
    _adicionar(campos, CAMPO_COTAS_EMITIDAS, ativo.cotas_emitidas)

    campos.update(_campos_classificacao(ativo))

    indicadores = ativo.indicadores
    dividend_yield = _percentual(indicadores.get(_INDICADOR_DIV_YIELD))
    _adicionar(campos, CAMPO_DIVIDEND_YIELD, dividend_yield)
    ffo_yield = _percentual(indicadores.get(_INDICADOR_FFO_YIELD))
    _adicionar(campos, CAMPO_FFO_YIELD, ffo_yield)
    _adicionar(campos, CAMPO_P_VP, indicadores.get(_INDICADOR_P_VP))
    _adicionar(campos, CAMPO_P_L, indicadores.get(_INDICADOR_P_L))
    _adicionar(campos, CAMPO_LPA, indicadores.get(_INDICADOR_LPA))
    _adicionar(campos, CAMPO_ROE, _percentual(indicadores.get(_INDICADOR_ROE)))
    _adicionar(campos, CAMPO_ROIC, _percentual(indicadores.get(_INDICADOR_ROIC)))
    _adicionar(
        campos, CAMPO_CAP_RATE, _percentual(_decimal_imovel(ativo, _IMOVEL_CAP_RATE))
    )
    _adicionar(
        campos,
        CAMPO_VACANCIA_MEDIA,
        _percentual(_decimal_imovel(ativo, _IMOVEL_VACANCIA)),
    )
    vp_cota = _valor_indicador(indicadores, _INDICADOR_VP_COTA, _INDICADOR_VPA)
    _adicionar(campos, CAMPO_VP_COTA, vp_cota)
    _adicionar(
        campos,
        CAMPO_DIVIDENDO_POR_COTA,
        indicadores.get(_INDICADOR_DIVIDENDO_COTA),
    )
    _adicionar(campos, CAMPO_P_FFO, _p_ffo(ativo, indicadores, ffo_yield))

    ffo_12m = ativo.demonstrativos_12m.get(_DEMONSTRATIVO_FFO)
    ffo_3m = ativo.demonstrativos_3m.get(_DEMONSTRATIVO_FFO)
    _adicionar(campos, CAMPO_FFO_12M, ffo_12m)
    _adicionar(campos, CAMPO_FFO_3M, ffo_3m)
    _adicionar(campos, CAMPO_FFO_TREND, _ffo_trend(ffo_12m, ffo_3m))
    _adicionar(
        campos,
        CAMPO_RECEITA_12M,
        _demonstrativo(
            ativo.demonstrativos_12m,
            _DEMONSTRATIVO_RECEITA,
            _DEMONSTRATIVO_RECEITA_LIQUIDA,
        ),
    )
    _adicionar(
        campos,
        CAMPO_RECEITA_3M,
        _demonstrativo(
            ativo.demonstrativos_3m,
            _DEMONSTRATIVO_RECEITA,
            _DEMONSTRATIVO_RECEITA_LIQUIDA,
        ),
    )
    _adicionar(
        campos,
        CAMPO_RENDIMENTOS_12M,
        ativo.demonstrativos_12m.get(_DEMONSTRATIVO_REND_DISTRIBUIDO),
    )
    _adicionar(
        campos,
        CAMPO_RENDIMENTOS_3M,
        ativo.demonstrativos_3m.get(_DEMONSTRATIVO_REND_DISTRIBUIDO),
    )
    _adicionar_patrimonio(ativo, campos)
    _adicionar(campos, CAMPO_QTD_IMOVEIS, ativo.imoveis.get(_IMOVEL_QTD))
    _adicionar(campos, CAMPO_DATA_REFERENCIA, ativo.data_ultima_cotacao)
    _adicionar_campos_brutos_acao(ativo, campos, indicadores)
    return campos


def _adicionar_campos_brutos_acao(
    ativo: AtivoFundamental,
    campos: dict[str, CampoFundamental],
    indicadores: dict[str, Decimal],
) -> None:
    """Expõe campos adicionais já presentes no parser bruto do Fundamentus."""
    _adicionar(
        campos,
        CAMPO_MARGEM_BRUTA,
        _percentual(indicadores.get(_INDICADOR_MARGEM_BRUTA)),
    )
    _adicionar(
        campos,
        CAMPO_MARGEM_EBIT,
        _percentual(indicadores.get(_INDICADOR_MARGEM_EBIT)),
    )
    _adicionar(
        campos,
        CAMPO_MARGEM_LIQUIDA,
        _percentual(indicadores.get(_INDICADOR_MARGEM_LIQUIDA)),
    )
    _adicionar(
        campos,
        CAMPO_LIQUIDEZ_CORRENTE,
        indicadores.get(_INDICADOR_LIQUIDEZ_CORRENTE),
    )
    _adicionar(
        campos,
        CAMPO_DIVIDA_LIQUIDA_PATRIMONIO,
        indicadores.get(_INDICADOR_DIV_LIQ_PATRIM),
    )
    _adicionar(
        campos, CAMPO_EV_EBIT, indicadores.get(_INDICADOR_EV_EBIT)
    )
    _adicionar(
        campos, CAMPO_DIVIDA_BRUTA, ativo.balanco.get(_BALANCO_DIVIDA_BRUTA)
    )
    _adicionar(
        campos,
        CAMPO_DIVIDA_LIQUIDA,
        ativo.balanco.get(_BALANCO_DIVIDA_LIQUIDA),
    )
    _adicionar(
        campos,
        CAMPO_EBIT_12M,
        ativo.demonstrativos_12m.get(_DEMONSTRATIVO_EBIT),
    )
    _adicionar(
        campos,
        CAMPO_LUCRO_LIQUIDO_12M,
        ativo.demonstrativos_12m.get(_DEMONSTRATIVO_LUCRO_LIQUIDO),
    )
    _adicionar(campos, CAMPO_VOLUME_MEDIO_2M, ativo.volume_medio_2m)


def _campos_classificacao(
    ativo: AtivoFundamental,
) -> dict[str, CampoFundamental]:
    """Mapeia discriminador e rótulos de classificação do ativo."""
    campos: dict[str, CampoFundamental] = {}
    if ativo.discriminador:
        campos[CAMPO_DISCRIMINADOR] = CampoFundamental(
            ativo.discriminador, FONTE_FUNDAMENTUS
        )
    for chave, valor in (
        (CAMPO_ESPECIE, ativo.especie),
        (CAMPO_SETOR, ativo.setor),
        (CAMPO_SUBSETOR, ativo.subsetor),
        (CAMPO_SEGMENTO, ativo.segmento),
        (CAMPO_GESTAO, ativo.gestao),
    ):
        if valor:
            campos[chave] = CampoFundamental(valor, FONTE_FUNDAMENTUS)
    return campos


def _adicionar_patrimonio(
    ativo: AtivoFundamental, campos: dict[str, CampoFundamental]
) -> None:
    """Adiciona o patrimônio líquido reportado no balanço, quando presente."""
    patrimonio = ativo.balanco.get(_BALANCO_PATRIMONIO_LIQ)
    if patrimonio is None:
        patrimonio = ativo.balanco.get(_BALANCO_PATRIMONIO_LIQUIDO)
    if patrimonio is not None:
        campos[CAMPO_PATRIMONIO] = CampoFundamental(patrimonio, FONTE_FUNDAMENTUS)


def _valor_indicador(
    indicadores: dict[str, Decimal], principal: str, alternativa: str
) -> Decimal | None:
    """Retorna o indicador principal ou, na ausência, o alternativo."""
    valor = indicadores.get(principal)
    if valor is not None:
        return valor
    return indicadores.get(alternativa)


def _demonstrativo(
    demonstrativos: dict[str, Decimal], principal: str, alternativa: str
) -> Decimal | None:
    """Retorna o demonstrativo principal ou, na ausência, o alternativo."""
    valor = demonstrativos.get(principal)
    if valor is not None:
        return valor
    return demonstrativos.get(alternativa)


def _percentual(valor: Decimal | None) -> Decimal | None:
    """Retorna um percentual reportado (ex.: ``10,26``) convertido em fração."""
    if valor is None:
        return None
    return valor / _CEM


def _decimal_imovel(ativo: AtivoFundamental, chave: str) -> Decimal | None:
    """Retorna um valor do bloco de imóveis como ``Decimal``, ou ``None``."""
    valor = ativo.imoveis.get(chave)
    if valor is None or isinstance(valor, Decimal):
        return valor
    return Decimal(valor)


def _p_ffo(
    ativo: AtivoFundamental,
    indicadores: dict[str, Decimal],
    ffo_yield: Decimal | None,
) -> Decimal | None:
    """Calcula o P/FFO a partir do FFO Yield ou de FFO/Cota e cotação."""
    if ffo_yield is not None and ffo_yield > 0:
        return Decimal(1) / ffo_yield
    ffo_cota = indicadores.get(_INDICADOR_FFO_COTA)
    if ffo_cota is not None and ffo_cota > 0 and ativo.cotacao is not None:
        return ativo.cotacao / ffo_cota
    return None


def _ffo_trend(ffo_12m: Decimal | None, ffo_3m: Decimal | None) -> Decimal | None:
    """Calcula o momentum do FFO como ``(FFO_3m × 4) / FFO_12m − 1``."""
    if ffo_12m is None or ffo_3m is None or ffo_12m <= 0:
        return None
    return (ffo_3m * _QUATRO) / ffo_12m - Decimal(1)
