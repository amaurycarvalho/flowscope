"""Composição de fontes fundamentalistas com prioridade por campo.

O Fundamentus é a fonte primária por padrão; B3, CVM e o motor de FFO atuam
como fallback quando a fonte anterior falha ou não fornece um campo. Cada
campo resultante preserva a origem que o forneceu.
"""

import logging
from collections.abc import Sequence
from datetime import date

from flowscope.application.fundamental_aquisicao import (
    CategoriaFalha,
    DesfechoAquisicao,
    FalhaFonte,
    desfecho_de_campos,
)
from flowscope.application.fundamental_ports import (
    CAMPOS_FUNDAMENTAIS,
    CampoFundamental,
    FfoProvider,
    FundamentalDataProvider,
    OrigemDados,
)
from flowscope.domain.fii.analysis import FfoObservacao
from flowscope.domain.fii.errors import TickerNaoEncontrado

logger = logging.getLogger("flowscope")


def _nome_fonte(provider: FundamentalDataProvider) -> str:
    """Retorna o nome estável da fonte, preferindo um atributo ``nome``."""
    nome = getattr(provider, "nome", None)
    if isinstance(nome, str) and nome.strip():
        return nome
    return type(provider).__name__


class CompositeFundamentalProvider:
    """Resolve cada campo pela primeira fonte que o fornecer, em ordem."""

    def __init__(
        self: "CompositeFundamentalProvider",
        providers: Sequence[FundamentalDataProvider],
    ) -> None:
        """Inicializa o composto com as fontes na ordem de prioridade."""
        self._providers = tuple(providers)

    @property
    def providers(
        self: "CompositeFundamentalProvider",
    ) -> tuple[FundamentalDataProvider, ...]:
        """Retorna as fontes na ordem de prioridade configurada."""
        return self._providers

    def obter(
        self: "CompositeFundamentalProvider", ticker: str, reference_date: date
    ) -> dict[str, CampoFundamental]:
        """Compõe os campos consultando as fontes por prioridade."""
        campos, _, _ = self.obter_com_desfecho(ticker, reference_date)
        return campos

    def obter_com_resultado(
        self: "CompositeFundamentalProvider", ticker: str, reference_date: date
    ) -> tuple[dict[str, CampoFundamental], OrigemDados]:
        """Compõe os campos e reporta a origem do primeiro contribuinte."""
        campos, origem, _ = self.obter_com_desfecho(ticker, reference_date)
        return campos, origem

    def obter_com_desfecho(
        self: "CompositeFundamentalProvider", ticker: str, reference_date: date
    ) -> tuple[dict[str, CampoFundamental], OrigemDados, DesfechoAquisicao]:
        """Compõe os campos e agrega o desfecho neutro das fontes tentadas."""
        resultado: dict[str, CampoFundamental] = {}
        origem = OrigemDados.REDE
        fontes: list[str] = []
        falhas: list[FalhaFonte] = []
        contribuicao = False
        for provider in self._providers:
            if CAMPOS_FUNDAMENTAIS.issubset(resultado):
                break
            campos, origem_fonte, desfecho = self._consultar(
                provider, ticker, reference_date
            )
            fontes.extend(desfecho.fontes_tentadas)
            falhas.extend(desfecho.falhas)
            contribuicao = contribuicao or desfecho.contribuicao_utilizavel
            if campos and not resultado:
                origem = origem_fonte
            contribuicao = self._mesclar_campos(
                resultado, campos
            ) or contribuicao
        return (
            resultado,
            origem,
            DesfechoAquisicao(tuple(fontes), tuple(falhas), contribuicao),
        )

    @staticmethod
    def _mesclar_campos(
        resultado: dict[str, CampoFundamental],
        campos: dict[str, CampoFundamental],
    ) -> bool:
        """Mescla campos ainda ausentes e indica se algum valor foi usado."""
        contribuiu = False
        for chave, campo in campos.items():
            if chave not in resultado and campo.valor is not None:
                resultado[chave] = campo
                contribuiu = True
        return contribuiu

    @staticmethod
    def _consultar(
        provider: FundamentalDataProvider, ticker: str, reference_date: date
    ) -> tuple[dict[str, CampoFundamental], OrigemDados, DesfechoAquisicao]:
        """Consulta uma fonte, tolerando ticker ausente e falhas."""
        nome = _nome_fonte(provider)
        try:
            obter_desfecho = getattr(provider, "obter_com_desfecho", None)
            if callable(obter_desfecho):
                campos, origem, desfecho = obter_desfecho(
                    ticker, reference_date
                )
                _logar_falhas(nome, ticker, desfecho)
                return campos, origem, desfecho
            obter_com_resultado = getattr(provider, "obter_com_resultado", None)
            if callable(obter_com_resultado):
                campos, origem = obter_com_resultado(ticker, reference_date)
            else:
                campos = provider.obter(ticker, reference_date)
                origem = OrigemDados.REDE
            return campos, origem, desfecho_de_campos(campos, nome)
        except TickerNaoEncontrado:
            logger.info("Ticker sem dados na fonte %s: %s", nome, ticker)
            return (
                {},
                OrigemDados.REDE,
                DesfechoAquisicao.falha(
                    nome, CategoriaFalha.TICKER_INEXISTENTE
                ),
            )
        except Exception:  # fonte indisponível: segue para o fallback
            logger.warning(
                "Fonte fundamentalista %s indisponível para %s",
                nome,
                ticker,
                exc_info=True,
            )
            return (
                {},
                OrigemDados.REDE,
                DesfechoAquisicao.falha(nome, CategoriaFalha.OUTRA),
            )


def _logar_falhas(
    nome: str, ticker: str, desfecho: DesfechoAquisicao
) -> None:
    """Registra falhas neutras reportadas por um adaptador."""
    for falha in desfecho.falhas:
        if falha.categoria is CategoriaFalha.TICKER_INEXISTENTE:
            logger.info("Ticker sem dados na fonte %s: %s", nome, ticker)
        else:
            logger.warning(
                "Fonte fundamentalista %s indisponível para %s",
                nome,
                ticker,
            )


class CompositeFfoProvider:
    """Resolve o FFO pela primeira fonte que o fornecer, em ordem.

    O Fundamentus é a fonte primária; o motor determinístico da CVM entra como
    fallback quando o Fundamentus falha ou não traz o FFO.
    """

    def __init__(
        self: "CompositeFfoProvider",
        providers: Sequence[FfoProvider],
    ) -> None:
        """Inicializa o composto com as fontes na ordem de prioridade."""
        self._providers = tuple(providers)

    @property
    def providers(self: "CompositeFfoProvider") -> tuple[FfoProvider, ...]:
        """Retorna as fontes na ordem de prioridade configurada."""
        return self._providers

    def obter_ffo(
        self: "CompositeFfoProvider", ticker: str, reference_date: date
    ) -> FfoObservacao | None:
        """Retorna o FFO da primeira fonte que o fornecer."""
        for provider in self._providers:
            try:
                ffo = provider.obter_ffo(ticker, reference_date)
            except Exception:  # fonte indisponível: segue para o fallback
                logger.warning(
                    "Fonte de FFO %s indisponível para %s",
                    type(provider).__name__,
                    ticker,
                    exc_info=True,
                )
                continue
            if ffo is not None:
                return ffo
        return None
