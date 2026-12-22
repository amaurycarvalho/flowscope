"""Repositório fundamentalista apoiado na camada B3 (RFC-008).

Fornece nome, proventos e patrimônio a partir da identidade e dos documentos da
B3. O patrimônio usa o Informe Mensal Estruturado (B3) como fonte primária e a
CVM como fallback.
"""

import logging
from calendar import monthrange
from datetime import UTC, date, datetime

from flowscope.application.market_ports import (
    MarketProventosPort,
    MarketSourceGate,
)
from flowscope.domain.b3 import B3Fund, B3InformeMensal
from flowscope.domain.cvm import normalizar_cnpj
from flowscope.domain.fii.analysis import PatrimonioFii
from flowscope.domain.market import DOMINIO_MERCADO, ProventoRegistro
from flowscope.domain.structured import ISIN, Provento, ValorProvento
from flowscope.infrastructure.b3.fund_repository import B3FundRepository
from flowscope.infrastructure.b3.funds_client import PARSER_VERSION
from flowscope.infrastructure.b3.funds_client.constants import (
    _PREFIXO_DOCUMENTO_HTML,
)
from flowscope.infrastructure.b3.reports_repository import B3ReportsRepository

logger = logging.getLogger("flowscope")

_MESES_JANELA = 24

_DIGITOS_CNPJ = 14


class B3FundamentalRepository:
    """Implementa ``FiiFundamentalRepository`` com dados da B3."""

    def __init__(
        self: "B3FundamentalRepository",
        fund_repository: B3FundRepository | None = None,
        reports_repository: B3ReportsRepository | None = None,
        patrimonio_source: object | None = None,
        *,
        proventos_port: MarketProventosPort | None = None,
        gate: MarketSourceGate | None = None,
    ) -> None:
        """Inicializa o repositório com as fontes B3 e a fonte de patrimônio."""
        self._fundos = fund_repository or B3FundRepository()
        self._relatorios = reports_repository or B3ReportsRepository()
        self._patrimonio_source = patrimonio_source
        self._proventos_port = proventos_port
        self._gate = gate
        self._fundos_cache: dict[str, B3Fund | None] = {}
        self._informes_cache: dict[tuple[str, date], B3InformeMensal | None] = {}
        self._patrimonio_cache: dict[
            tuple[str, date], PatrimonioFii | None
        ] = {}

    def obter_identidade(
        self: "B3FundamentalRepository", ticker: str
    ) -> B3Fund | None:
        """Retorna a identidade B3 do ticker, usando o store persistido se preciso."""
        return self._resolver(ticker)

    def obter_cnpj(
        self: "B3FundamentalRepository", ticker: str
    ) -> str | None:
        """Retorna o CNPJ da identidade B3 persistida, ou ``None`` sem dados."""
        fundo = self._resolver(ticker)
        if fundo is None:
            return None
        cnpj = normalizar_cnpj(fundo.trading_name)
        return cnpj if len(cnpj) == _DIGITOS_CNPJ else None

    def obter_nome(self: "B3FundamentalRepository", ticker: str) -> str | None:
        """Retorna o nome do ativo a partir da identidade B3.

        Para FII, usa o ``fundName`` da listagem de fundos; para ações/BDR, cai
        para o nome de negociação do cadastro de empresas listadas, sem acionar
        fonte nova.
        """
        fundo = self._resolver(ticker)
        if fundo is not None:
            nome = str(fundo.name) or None
            if nome:
                return nome
        return self._nome_negociacao(ticker)

    def _nome_negociacao(
        self: "B3FundamentalRepository", ticker: str
    ) -> str | None:
        """Obtém o nome de exibição (ação/BDR) da identidade B3, tolerando falha."""
        obter = getattr(self._fundos, "obter_nome_negociacao", None)
        if not callable(obter):
            return None
        try:
            nome = obter(ticker.strip().upper())
        except Exception:  # identidade indisponível: nome permanece ausente
            logger.warning(
                "Falha ao obter nome de negociação B3 de %s", ticker, exc_info=True
            )
            return None
        return str(nome) if nome else None

    def obter_proventos(
        self: "B3FundamentalRepository", ticker: str, reference_date: date
    ) -> list[Provento]:
        """Retorna os proventos do ticker disponíveis até a data de referência."""
        inicio = _subtrair_meses(reference_date, _MESES_JANELA)
        if self._sqlite_ativo():
            return self._obter_proventos_sqlite(
                ticker, reference_date, inicio
            )
        fundo = self._resolver(ticker)
        if fundo is None:
            return []
        documentos = self._relatorios.extrair_proventos(
            str(fundo.fnet_id), inicio, reference_date, ticker
        )
        return [documento.provento for documento in documentos]

    def _sqlite_ativo(self: "B3FundamentalRepository") -> bool:
        """Indica se o domínio de mercado está em SQLite."""
        return (
            self._proventos_port is not None
            and self._gate is not None
            and self._gate.active_source(DOMINIO_MERCADO) == "sqlite"
        )

    def _obter_proventos_sqlite(
        self: "B3FundamentalRepository", ticker: str, reference_date: date, inicio: date
    ) -> list[Provento]:
        """Pós-cutover: lê proventos persistidos e persiste nova extração."""
        persistidos = self._proventos_port.obter_proventos(ticker)
        if persistidos:
            return _proventos_dos_registros(
                persistidos, inicio, reference_date
            )
        fundo = self._resolver(ticker)
        if fundo is None:
            return []
        documentos = self._relatorios.extrair_proventos(
            str(fundo.fnet_id), inicio, reference_date, ticker
        )
        self._persistir_documentos(ticker, documentos)
        return _proventos_dos_registros(
            self._proventos_port.obter_proventos(ticker),
            inicio,
            reference_date,
        )

    def _persistir_documentos(
        self: "B3FundamentalRepository", ticker: str, documentos: list[object]
    ) -> None:
        """Grava documentos estruturados como proventos com evidência."""
        agora = datetime.now(UTC).isoformat()
        for documento in documentos:
            provento = documento.provento
            entidade = documento.entidade
            relativo = (
                f"{_PREFIXO_DOCUMENTO_HTML}_{PARSER_VERSION}_"
                f"{documento.id_documento}.json"
            )
            self._proventos_port.salvar_provento(
                ticker,
                tipo=provento.tipo,
                valor_por_unidade=provento.valor_por_unidade.value,
                data_base=provento.data_base,
                data_pagamento=provento.data_pagamento,
                data_informacao=provento.data_informacao,
                periodo_referencia=provento.periodo_referencia,
                isento_ir=provento.isento_ir,
                ano_referencia=provento.ano_referencia,
                nota_isencao=provento.nota_isencao,
                codigo_isin=provento.codigo_isin.value,
                codigo_negociacao=provento.codigo_negociacao,
                entidade_nome=entidade.nome,
                entidade_cnpj=entidade.cnpj.value,
                entidade_nome_administrador=entidade.nome_administrador,
                entidade_cnpj_administrador=entidade.cnpj_administrador.value,
                entidade_responsavel=entidade.responsavel,
                entidade_telefone=entidade.telefone,
                fonte="B3",
                documento_relativo=relativo,
                documento_id=documento.id_documento,
                url=documento.url_documento,
                observado_em=agora,
            )

    def obter_patrimonio(
        self: "B3FundamentalRepository", ticker: str, reference_date: date
    ) -> PatrimonioFii | None:
        """Retorna o patrimônio consolidando B3 (primário) e CVM (fallback).

        O resultado é memorizado por ``(ticker, reference_date)`` para evitar
        a dupla busca entre o provider B3 e o caso de uso.
        """
        chave = (ticker.strip().upper(), reference_date)
        if chave not in self._patrimonio_cache:
            self._patrimonio_cache[chave] = self._buscar_patrimonio(
                ticker, reference_date
            )
        return self._patrimonio_cache[chave]

    def _buscar_patrimonio(
        self: "B3FundamentalRepository", ticker: str, reference_date: date
    ) -> PatrimonioFii | None:
        """Busca o patrimônio na B3 (primário) e, na ausência, na CVM."""
        b3 = self._obter_patrimonio_b3(ticker, reference_date)
        if b3 is not None:
            return b3
        return self._obter_patrimonio_cvm(ticker, reference_date)

    def obter_informe(
        self: "B3FundamentalRepository", ticker: str, reference_date: date
    ) -> B3InformeMensal | None:
        """Retorna o informe mensal do ticker, memorizado por data de referência."""
        chave = (ticker.strip().upper(), reference_date)
        if chave not in self._informes_cache:
            self._informes_cache[chave] = self._buscar_informe(ticker, reference_date)
        return self._informes_cache[chave]

    def _buscar_informe(
        self: "B3FundamentalRepository", ticker: str, reference_date: date
    ) -> B3InformeMensal | None:
        """Busca o Informe Mensal Estruturado da B3, tolerando indisponibilidade."""
        extrair = getattr(self._relatorios, "extrair_informe", None)
        if not callable(extrair):
            return None
        fundo = self._resolver(ticker)
        if fundo is None:
            return None
        inicio = _subtrair_meses(reference_date, _MESES_JANELA)
        try:
            return extrair(
                str(fundo.fnet_id), inicio, reference_date, reference_date
            )
        except Exception:  # indisponibilidade da B3, distinta de ausência
            logger.warning(
                "Falha ao obter informe mensal B3 de %s", ticker, exc_info=True
            )
            return None

    def _obter_patrimonio_b3(
        self: "B3FundamentalRepository", ticker: str, reference_date: date
    ) -> PatrimonioFii | None:
        """Obtém o patrimônio do Informe Mensal Estruturado da B3."""
        return _informe_para_patrimonio(self.obter_informe(ticker, reference_date))

    def _obter_patrimonio_cvm(
        self: "B3FundamentalRepository", ticker: str, reference_date: date
    ) -> PatrimonioFii | None:
        """Obtém o patrimônio da fonte CVM configurada."""
        if self._patrimonio_source is None:
            return None
        try:
            return self._patrimonio_source.patrimonio(ticker, reference_date)
        except Exception:  # aquisição tolerante
            logger.warning(
                "Falha ao obter patrimônio de %s", ticker, exc_info=True
            )
            return None

    def _resolver(
        self: "B3FundamentalRepository", ticker: str
    ) -> B3Fund | None:
        """Resolve e memoriza a identidade do fundo para o ticker."""
        chave = ticker.strip().upper()
        if chave not in self._fundos_cache:
            try:
                self._fundos_cache[chave] = self._fundos.find_by_ticker(chave)
            except Exception:  # resolução tolerante
                logger.warning(
                    "Falha ao resolver fundo B3 de %s", chave, exc_info=True
                )
                self._fundos_cache[chave] = None
        return self._fundos_cache[chave]


def _proventos_dos_registros(
    registros: list[ProventoRegistro], inicio: date, reference_date: date
) -> list[Provento]:
    """Reconstrói ``Provento`` de domínio a partir das linhas persistidas."""
    resultado: list[Provento] = []
    for registro in registros:
        if registro.data_base is not None and not (
            inicio <= registro.data_base <= reference_date
        ):
            continue
        isin = _isin_seguro(registro.codigo_isin)
        resultado.append(
            Provento(
                codigo_isin=isin,
                codigo_negociacao=registro.codigo_negociacao or "",
                tipo=registro.tipo,
                data_base=registro.data_base,
                valor_por_unidade=ValorProvento(registro.valor_por_unidade),
                data_pagamento=registro.data_pagamento,
                periodo_referencia=registro.periodo_referencia,
                isento_ir=registro.isento_ir,
                data_informacao=registro.data_informacao,
                ano_referencia=registro.ano_referencia,
                nota_isencao=registro.nota_isencao,
            )
        )
    return resultado


def _isin_seguro(valor: str | None) -> ISIN:
    """Constrói ISIN, usando placeholder válido quando ausente."""
    try:
        return ISIN(valor or "")
    except ValueError:
        return ISIN("BRAAAAAAAAAA")



def _informe_para_patrimonio(
    informe: B3InformeMensal | None,
) -> PatrimonioFii | None:
    """Retorna uma observação de patrimônio a partir de um informe, ou ``None``."""
    if informe is None or informe.reference_date is None:
        return None
    if informe.patrimonio_liquido is None or informe.cotas_emitidas is None:
        return None
    return PatrimonioFii(
        reference_date=informe.reference_date,
        net_asset_value=informe.patrimonio_liquido,
        shares_outstanding=informe.cotas_emitidas,
        cotistas=informe.cotistas,
        fonte=informe.fonte,
        vp_cota=informe.valor_patrimonial_cota,
    )


def _subtrair_meses(data: date, meses: int) -> date:
    """Subtrai um número de meses de uma data, ajustando o dia ao mês."""
    total = data.year * 12 + (data.month - 1) - meses
    ano, mes = divmod(total, 12)
    dia = min(data.day, monthrange(ano, mes + 1)[1])
    return date(ano, mes + 1, dia)
