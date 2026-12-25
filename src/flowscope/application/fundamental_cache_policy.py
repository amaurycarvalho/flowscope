"""Política pura de cache e fallback do histórico de fundamentos.

Decide, a partir da data pedida, da data local de hoje, do estado da
observação e do desfecho da aquisição, entre servir cache, recomputar,
exibir cache defasado com aviso, sugerir uma data alternativa ou reportar
erro sem sugestão.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from enum import Enum

from flowscope.application.fundamental_aquisicao import DesfechoAquisicao

#: TTL de segurança compartilhado com o provider do Fundamentus.
TTL_SEGURANCA_FUNDAMENTOS = timedelta(hours=24)

#: Janela de retenção das observações consideradas válidas.
RETENCAO_FUNDAMENTOS_DIAS = 365


class AcaoCacheFundamental(Enum):
    """Decisão de leitura/fallback para a observação de um ticker."""

    SERVIR_CACHE = "servir_cache"
    RECOMPUTAR = "recomputar"
    SERVIR_CACHE_STALE_COM_AVISO = "servir_cache_stale_com_aviso"
    SUGERIR_DATA = "sugerir_data"
    ERRO_CONEXAO = "erro_conexao"
    USAR_RESULTADO = "usar_resultado"


@dataclass(frozen=True)
class EstadoCacheObservacao:
    """Metadados da observação armazenada para a data pedida."""

    existe: bool
    completa: bool = False
    schema_atual: bool = False
    fetched_at: datetime | str | None = None


@dataclass(frozen=True)
class DecisaoCacheFundamental:
    """Ação decidida e dados auxiliares para o caso de uso."""

    acao: AcaoCacheFundamental
    data_sugerida: date | None = None
    substituir_observacao_existente: bool = False


@dataclass(frozen=True)
class DesfechoFundamental:
    """Desfecho agregado de uma carga para transporte até a apresentação."""

    erro_conexao: bool = False
    aviso_cache_existente: bool = False
    data_sugerida: date | None = None


def hoje_local(agora: datetime | None = None) -> date:
    """Retorna a data local do processo para o instante informado."""
    if agora is None:
        return datetime.now().astimezone().date()
    if agora.tzinfo is None:
        return agora.date()
    return agora.astimezone().date()


def normalizar_instante(valor: datetime | str | None) -> datetime | None:
    """Interpreta ``fetched_at`` e normaliza para UTC-aware, ou ``None``."""
    if valor is None:
        return None
    if isinstance(valor, datetime):
        instante = valor
    elif isinstance(valor, str):
        try:
            instante = datetime.fromisoformat(valor)
        except ValueError:
            return None
    else:
        return None
    if instante.tzinfo is None:
        instante = instante.replace(tzinfo=UTC)
    return instante.astimezone(UTC)


def cache_valido(
    data: date,
    hoje: date,
    observacao: EstadoCacheObservacao | None,
) -> bool:
    """Aplica o critério de cache válido (completo, atual, retido, <= hoje)."""
    if observacao is None or not observacao.existe:
        return False
    if not observacao.completa or not observacao.schema_atual:
        return False
    if data > hoje:
        return False
    limite = hoje - timedelta(days=RETENCAO_FUNDAMENTOS_DIAS)
    return data >= limite


def dentro_do_ttl(
    observacao: EstadoCacheObservacao | None,
    agora: datetime,
    *,
    ttl: timedelta = TTL_SEGURANCA_FUNDAMENTOS,
) -> bool:
    """Indica se a observação de hoje está dentro do TTL de segurança."""
    if observacao is None:
        return False
    instante = normalizar_instante(observacao.fetched_at)
    if instante is None:
        return False
    referencia = agora if agora.tzinfo is not None else agora.replace(tzinfo=UTC)
    idade = referencia.astimezone(UTC) - instante
    return idade <= ttl


def decidir_cache_fundamental(
    *,
    data_pedida: date,
    hoje: date,
    agora: datetime,
    observacao: EstadoCacheObservacao | None = None,
    aquisicao: DesfechoAquisicao | None = None,
    datas_validas: Iterable[date] = (),
    force_refresh: bool = False,
) -> DecisaoCacheFundamental:
    """Decide a ação de cache para a data pedida antes ou após a aquisição."""
    if aquisicao is None:
        return _decidir_leitura(
            data_pedida=data_pedida,
            hoje=hoje,
            agora=agora,
            observacao=observacao,
            force_refresh=force_refresh,
        )
    if aquisicao.indisponibilidade_total_conexao:
        return _decidir_indisponibilidade(
            data_pedida=data_pedida,
            hoje=hoje,
            observacao=observacao,
            datas_validas=datas_validas,
        )
    return DecisaoCacheFundamental(
        acao=AcaoCacheFundamental.USAR_RESULTADO,
        substituir_observacao_existente=_deve_substituir(
            data_pedida, hoje, observacao
        ),
    )


def _decidir_leitura(
    *,
    data_pedida: date,
    hoje: date,
    agora: datetime,
    observacao: EstadoCacheObservacao | None,
    force_refresh: bool,
) -> DecisaoCacheFundamental:
    """Decide entre servir cache válido e recomputar antes da aquisição."""
    if force_refresh:
        return DecisaoCacheFundamental(AcaoCacheFundamental.RECOMPUTAR)
    valido = cache_valido(data_pedida, hoje, observacao)
    if data_pedida < hoje:
        acao = (
            AcaoCacheFundamental.SERVIR_CACHE
            if valido
            else AcaoCacheFundamental.RECOMPUTAR
        )
        return DecisaoCacheFundamental(acao)
    if data_pedida == hoje and valido and dentro_do_ttl(observacao, agora):
        return DecisaoCacheFundamental(AcaoCacheFundamental.SERVIR_CACHE)
    return DecisaoCacheFundamental(AcaoCacheFundamental.RECOMPUTAR)


def _decidir_indisponibilidade(
    *,
    data_pedida: date,
    hoje: date,
    observacao: EstadoCacheObservacao | None,
    datas_validas: Iterable[date],
) -> DecisaoCacheFundamental:
    """Decide aviso de cache, sugestão de data ou erro em falha de conexão."""
    if data_pedida == hoje and _cache_stale_existe(observacao):
        return DecisaoCacheFundamental(
            AcaoCacheFundamental.SERVIR_CACHE_STALE_COM_AVISO
        )
    candidato = _escolher_data(
        data_pedida, hoje, observacao, datas_validas
    )
    if candidato is not None:
        return DecisaoCacheFundamental(
            AcaoCacheFundamental.SUGERIR_DATA,
            data_sugerida=candidato,
        )
    return DecisaoCacheFundamental(AcaoCacheFundamental.ERRO_CONEXAO)


def _cache_stale_existe(
    observacao: EstadoCacheObservacao | None,
) -> bool:
    """Indica se há observação completa e atual para exibir como defasada."""
    return bool(
        observacao is not None
        and observacao.existe
        and observacao.completa
        and observacao.schema_atual
    )


def _deve_substituir(
    data_pedida: date,
    hoje: date,
    observacao: EstadoCacheObservacao | None,
) -> bool:
    """Indica substituição explícita de observação completa do mesmo dia."""
    return bool(
        data_pedida == hoje and _cache_stale_existe(observacao)
    )


def _escolher_data(
    data_pedida: date,
    hoje: date,
    observacao: EstadoCacheObservacao | None,
    datas_validas: Iterable[date],
) -> date | None:
    """Escolhe a data válida mais próxima segundo a regra da data pedida."""
    limite = hoje - timedelta(days=RETENCAO_FUNDAMENTOS_DIAS)
    candidatas = sorted(
        {
            data
            for data in datas_validas
            if limite <= data <= hoje and not _observacao_valida(
                data, data_pedida, hoje, observacao
            )
        }
    )
    if data_pedida == hoje:
        anteriores = [data for data in candidatas if data < hoje]
        return anteriores[-1] if anteriores else None
    if not candidatas:
        return None
    return min(
        candidatas,
        key=lambda data: (abs((data - data_pedida).days), data),
    )


def _observacao_valida(
    data: date,
    data_pedida: date,
    hoje: date,
    observacao: EstadoCacheObservacao | None,
) -> bool:
    """Exclui a própria data pedida quando ela já seria cache válido."""
    return data == data_pedida and cache_valido(data_pedida, hoje, observacao)


__all__ = [
    "RETENCAO_FUNDAMENTOS_DIAS",
    "TTL_SEGURANCA_FUNDAMENTOS",
    "AcaoCacheFundamental",
    "DecisaoCacheFundamental",
    "DesfechoFundamental",
    "EstadoCacheObservacao",
    "cache_valido",
    "decidir_cache_fundamental",
    "dentro_do_ttl",
    "hoje_local",
    "normalizar_instante",
]
