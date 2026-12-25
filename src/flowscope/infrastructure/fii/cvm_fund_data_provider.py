"""Provedores de identidade fiscal e indexadores a partir da CVM.

O Informe Anual Estruturado (INF_ANUAL) fornece gestor e administrador do FII;
o Formulário Cadastral (FCA) resolve o CNPJ de companhias abertas (Papel); e o
Informe Trimestral (INF_TRIMESTRAL) fornece os percentuais por indexador.
Todos atuam como fallback das fontes primárias, preservando a proveniência.
"""

import logging
from collections.abc import Callable
from datetime import date
from decimal import Decimal

from flowscope.application.fundamental_aquisicao import (
    DesfechoAquisicao,
    desfecho_de_campos,
)
from flowscope.application.fundamental_ports import (
    CAMPO_ADMINISTRADOR,
    CAMPO_CNPJ,
    CAMPO_CNPJ_ADMINISTRADOR,
    CAMPO_CNPJ_GESTOR,
    CAMPO_DATA_REFERENCIA,
    CAMPO_GESTOR,
    CAMPO_NOME,
    CAMPO_PATRIMONIO,
    CAMPO_RAZAO_SOCIAL,
    CampoFundamental,
    OrigemDados,
)
from flowscope.domain.cvm import AnnualReport, FundIdentity, normalizar_cnpj
from flowscope.infrastructure.cvm.annual import CvmAnnualRepository
from flowscope.infrastructure.cvm.identity import resolver_identidade
from flowscope.infrastructure.cvm.quarterly import CvmQuarterlyRepository
from flowscope.infrastructure.cvm.registro_fundo import (
    CvmRegistroFundoRepository,
)
from flowscope.infrastructure.fundamental_falhas import (
    classificar_falha_excecao,
)

logger = logging.getLogger("flowscope")

#: Fonte registrada nos valores produzidos por estes provedores.
FONTE_CVM = "CVM"


class CvmAnnualFundDataProvider:
    """Emite gestor e administrador a partir do Informe Anual da CVM."""

    def __init__(
        self: "CvmAnnualFundDataProvider",
        repository: CvmAnnualRepository | None = None,
        resolver: Callable[[str], FundIdentity | None] | None = None,
    ) -> None:
        """Inicializa o provedor com o repositório anual e o resolvedor."""
        self._repository = repository or CvmAnnualRepository()
        self._resolver = resolver or resolver_identidade

    def obter(
        self: "CvmAnnualFundDataProvider", ticker: str, reference_date: date
    ) -> dict[str, CampoFundamental]:
        """Retorna a identidade fiscal do fundo, ou vazio quando indisponível."""
        campos, _, _ = self.obter_com_desfecho(ticker, reference_date)
        return campos

    def obter_com_desfecho(
        self: "CvmAnnualFundDataProvider", ticker: str, reference_date: date
    ) -> tuple[dict[str, CampoFundamental], OrigemDados, DesfechoAquisicao]:
        """Retorna a identidade fiscal e o desfecho neutro da aquisição."""
        try:
            relatorio = self._obter_relatorio(ticker, reference_date)
        except Exception as exc:  # aquisição tolerante por ticker
            logger.warning(
                "Falha ao obter informe anual CVM de %s", ticker, exc_info=True
            )
            return (
                {},
                OrigemDados.REDE,
                DesfechoAquisicao.falha(
                    FONTE_CVM, classificar_falha_excecao(exc)
                ),
            )
        if relatorio is None:
            return {}, OrigemDados.REDE, desfecho_de_campos({}, FONTE_CVM)
        campos: dict[str, CampoFundamental] = {}
        _adicionar(campos, CAMPO_CNPJ, relatorio.cnpj_fundo_classe)
        _adicionar(campos, CAMPO_GESTOR, relatorio.nome_gestor)
        _adicionar(campos, CAMPO_CNPJ_GESTOR, relatorio.cnpj_gestor)
        _adicionar(campos, CAMPO_ADMINISTRADOR, relatorio.nome_administrador)
        _adicionar(
            campos, CAMPO_CNPJ_ADMINISTRADOR, relatorio.cnpj_administrador
        )
        return (
            campos,
            OrigemDados.REDE,
            desfecho_de_campos(campos, FONTE_CVM),
        )

    def _obter_relatorio(
        self: "CvmAnnualFundDataProvider", ticker: str, reference_date: date
    ) -> AnnualReport | None:
        """Resolve o CNPJ do fundo e busca o Informe Anual."""
        identidade = self._resolver(ticker)
        if identidade is None:
            return None
        return self._repository.get(
            identidade.cnpj_fundo_classe, reference_date, ticker
        )


class CvmPapelCnpjProvider:
    """Emite CNPJ e razão social de companhias abertas (Papel)."""

    def __init__(
        self: "CvmPapelCnpjProvider",
        resolver: Callable[[str, date], str | None] | None = None,
        resolver_identidade: (
            Callable[[str, date], tuple[str | None, str | None]] | None
        ) = None,
    ) -> None:
        """Inicializa o provedor com o resolvedor de CNPJ/identidade por ticker."""
        self._resolver = resolver
        self._resolver_identidade = resolver_identidade

    def obter(
        self: "CvmPapelCnpjProvider", ticker: str, reference_date: date
    ) -> dict[str, CampoFundamental]:
        """Retorna CNPJ e razão social do Papel, ou vazio quando indisponível."""
        campos, _, _ = self.obter_com_desfecho(ticker, reference_date)
        return campos

    def obter_com_desfecho(
        self: "CvmPapelCnpjProvider", ticker: str, reference_date: date
    ) -> tuple[dict[str, CampoFundamental], OrigemDados, DesfechoAquisicao]:
        """Retorna CNPJ/razão social e o desfecho neutro da aquisição."""
        try:
            campos = self._obter_campos(ticker, reference_date)
        except Exception as exc:  # aquisição tolerante por ticker
            logger.warning(
                "Falha ao resolver CNPJ CVM de %s", ticker, exc_info=True
            )
            return (
                {},
                OrigemDados.REDE,
                DesfechoAquisicao.falha(
                    FONTE_CVM, classificar_falha_excecao(exc)
                ),
            )
        return (
            campos,
            OrigemDados.REDE,
            desfecho_de_campos(campos, FONTE_CVM),
        )

    def _obter_campos(
        self: "CvmPapelCnpjProvider", ticker: str, reference_date: date
    ) -> dict[str, CampoFundamental]:
        """Resolve CNPJ e razão social conforme os resolvedores configurados."""
        if self._resolver_identidade is not None:
            return self._obter_identidade(ticker, reference_date)
        if self._resolver is None:
            return {}
        cnpj = self._resolver(ticker, reference_date)
        if not cnpj:
            return {}
        return {CAMPO_CNPJ: CampoFundamental(cnpj, FONTE_CVM)}

    def _obter_identidade(
        self: "CvmPapelCnpjProvider", ticker: str, reference_date: date
    ) -> dict[str, CampoFundamental]:
        """Retorna CNPJ e razão social pela identidade de Papel da CVM."""
        cnpj, razao_social = self._resolver_identidade(ticker, reference_date)
        campos: dict[str, CampoFundamental] = {}
        _adicionar(campos, CAMPO_CNPJ, cnpj)
        _adicionar(campos, CAMPO_RAZAO_SOCIAL, razao_social)
        return campos


class CvmIndexadoresProvider:
    """Emite os percentuais de patrimônio por indexador do FII."""

    def __init__(
        self: "CvmIndexadoresProvider",
        repository: CvmQuarterlyRepository | None = None,
        resolver: Callable[[str], FundIdentity | None] | None = None,
    ) -> None:
        """Inicializa o provedor com o repositório trimestral e o resolvedor."""
        self._repository = repository or CvmQuarterlyRepository()
        self._resolver = resolver or resolver_identidade

    def obter_indexadores(
        self: "CvmIndexadoresProvider", ticker: str, reference_date: date
    ) -> dict[str, Decimal]:
        """Retorna os percentuais por indexador, ou vazio quando indisponível."""
        try:
            identidade = self._resolver(ticker)
            if identidade is None:
                return {}
            return self._repository.get_indexadores(
                identidade.cnpj_fundo_classe, reference_date
            )
        except Exception:  # aquisição tolerante por ticker
            logger.warning(
                "Falha ao obter indexadores CVM de %s", ticker, exc_info=True
            )
            return {}


class CvmRegistroFundDataProvider:
    """Enriquece ETFs com nome, patrimônio e administração do registro CVM."""

    def __init__(
        self: "CvmRegistroFundDataProvider",
        repository: CvmRegistroFundoRepository | None = None,
        resolver: Callable[[str], object] | None = None,
    ) -> None:
        """Inicializa o provedor com o repositório do registro e o resolvedor."""
        self._repository = repository or CvmRegistroFundoRepository()
        self._resolver = resolver or resolver_identidade

    def obter(
        self: "CvmRegistroFundDataProvider", ticker: str, reference_date: date
    ) -> dict[str, CampoFundamental]:
        """Retorna os campos disponíveis no registro CVM, tolerando falhas."""
        campos, _, _ = self.obter_com_desfecho(ticker, reference_date)
        return campos

    def obter_com_desfecho(
        self: "CvmRegistroFundDataProvider",
        ticker: str,
        reference_date: date,
    ) -> tuple[dict[str, CampoFundamental], OrigemDados, DesfechoAquisicao]:
        """Retorna campos do registro CVM e o desfecho neutro da aquisição."""
        try:
            cnpj = self._resolver_cnpj(ticker)
            if not cnpj:
                return {}, OrigemDados.REDE, desfecho_de_campos({}, FONTE_CVM)
            registro = self._repository.get(cnpj, reference_date)
            if registro is None or not registro.ativo:
                return {}, OrigemDados.REDE, desfecho_de_campos({}, FONTE_CVM)
        except Exception as exc:  # aquisição tolerante por ticker
            logger.warning(
                "Falha ao obter registro CVM de %s", ticker, exc_info=True
            )
            return (
                {},
                OrigemDados.REDE,
                DesfechoAquisicao.falha(
                    FONTE_CVM, classificar_falha_excecao(exc)
                ),
            )
        campos = _campos_do_registro(registro)
        return (
            campos,
            OrigemDados.REDE,
            desfecho_de_campos(campos, FONTE_CVM),
        )

    def _resolver_cnpj(
        self: "CvmRegistroFundDataProvider", ticker: str
    ) -> str | None:
        """Resolve o CNPJ do fundo a partir da identidade retornada."""
        identidade = self._resolver(ticker)
        if identidade is None:
            return None
        if isinstance(identidade, str):
            return normalizar_cnpj(identidade) or None
        for atributo in ("cnpj_fundo_classe", "cnpj", "trading_name"):
            valor = getattr(identidade, atributo, None)
            if isinstance(valor, str) and valor.strip():
                cnpj = normalizar_cnpj(valor)
                if cnpj:
                    return cnpj
        return None


def _campos_do_registro(
    registro: object,
) -> dict[str, CampoFundamental]:
    """Mapeia a classe/registro CVM para os campos fundamentalistas."""
    campos: dict[str, CampoFundamental] = {}
    _adicionar(campos, CAMPO_NOME, getattr(registro, "nome", None))
    _adicionar(campos, CAMPO_CNPJ, getattr(registro, "cnpj", None))
    _adicionar(
        campos, CAMPO_ADMINISTRADOR, getattr(registro, "administrador", None)
    )
    _adicionar(
        campos,
        CAMPO_CNPJ_ADMINISTRADOR,
        getattr(registro, "cnpj_administrador", None),
    )
    _adicionar(campos, CAMPO_GESTOR, getattr(registro, "gestor", None))
    _adicionar(campos, CAMPO_CNPJ_GESTOR, getattr(registro, "cnpj_gestor", None))
    _adicionar(
        campos,
        CAMPO_PATRIMONIO,
        getattr(registro, "patrimonio_liquido", None),
    )
    _adicionar(
        campos,
        CAMPO_DATA_REFERENCIA,
        getattr(registro, "data_patrimonio", None),
    )
    return campos


#: Alias de compatibilidade para o provedor do registro de fundos CVM.
CvmFundRegistryDataProvider = CvmRegistroFundDataProvider


def _adicionar(
    campos: dict[str, CampoFundamental], chave: str, valor: object
) -> None:
    """Adiciona um campo com a fonte CVM quando o valor existe."""
    if valor is not None:
        campos[chave] = CampoFundamental(valor, FONTE_CVM)
