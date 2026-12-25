"""Serviço de read-through e invalidação de cache por fingerprint.

A renderização apenas lê resultados persistidos; o cálculo de novos resultados
ocorre pelo serviço chamado em background. O serviço reutiliza o persistido
somente em acerto de fingerprint compatível com tipo, perfil e versão, preserva
o histórico em qualquer divergência e nunca trata resultado importado sem
fingerprint como acerto de cache.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import date

from flowscope.application.analytics_ports import (
    CACHE_HIT,
    ORIGEM_CALCULO,
    AnaliseResultadoStorePort,
    AnalyticsCodecPort,
    RegistroResultado,
    ResultadoValidacaoCache,
)


@dataclass(frozen=True)
class ResultadoReadThrough:
    """Desfecho de uma atualização de cache analítico em background."""

    estado: str
    registro: RegistroResultado | None = None
    calculado: bool = False
    ultimo_conhecido: RegistroResultado | None = None

    @property
    def acerto_cache(self: ResultadoReadThrough) -> bool:
        """Indica reutilização de resultado persistido sem novo cálculo."""
        return self.estado == CACHE_HIT and not self.calculado


class ServicoReadThroughAnalitico:
    """Orquestra validação de cache e cálculo de novos resultados."""

    def __init__(
        self: ServicoReadThroughAnalitico,
        store: AnaliseResultadoStorePort,
        codec: AnalyticsCodecPort,
    ) -> None:
        """Recebe a porta de persistência e o codec de preparação de registro."""
        self._store = store
        self._codec = codec

    def ler_para_exibicao(
        self: ServicoReadThroughAnalitico,
        ticker: str,
        *,
        tipo_analise: str,
        perfil: str,
        versao_algoritmo: str,
        data_referencia: date | None = None,
    ) -> RegistroResultado | None:
        """Lê somente o resultado persistido, sem validar fingerprint nem calcular."""
        return self._store.obter_corrente(
            ticker,
            tipo_analise=tipo_analise,
            perfil=perfil,
            versao_algoritmo=versao_algoritmo,
            data_referencia=data_referencia,
        )

    def ultimo_conhecido(
        self: ServicoReadThroughAnalitico,
        ticker: str,
        *,
        tipo_analise: str,
        perfil: str,
        versao_algoritmo: str,
        data_referencia: date | None = None,
    ) -> RegistroResultado | None:
        """Retorna o último resultado conhecido para exibição/evolução."""
        return self.ler_para_exibicao(
            ticker,
            tipo_analise=tipo_analise,
            perfil=perfil,
            versao_algoritmo=versao_algoritmo,
            data_referencia=data_referencia,
        )

    def validar_leitura(
        self: ServicoReadThroughAnalitico,
        ticker: str,
        *,
        tipo_analise: str,
        perfil: str,
        versao_algoritmo: str,
        fingerprint_corrente: str | None,
        data_referencia: date | None = None,
    ) -> ResultadoValidacaoCache:
        """Valida a leitura corrente pelo fingerprint atual das entradas."""
        return self._store.validar_por_fingerprint(
            ticker,
            tipo_analise=tipo_analise,
            perfil=perfil,
            versao_algoritmo=versao_algoritmo,
            fingerprint_corrente=fingerprint_corrente,
            data_referencia=data_referencia,
        )

    def atualizar_em_background(
        self: ServicoReadThroughAnalitico,
        ticker: str,
        *,
        tipo_analise: str,
        perfil: str,
        versao_algoritmo: str,
        fingerprint_corrente: str | None,
        data_referencia: date | None,
        calcular: Callable[[], object],
        status: str | None = None,
        snapshot_hash: str | None = None,
        origem: str = ORIGEM_CALCULO,
    ) -> ResultadoReadThrough:
        """Reutiliza o cache compatível ou calcula e anexa novo resultado."""
        validacao = self.validar_leitura(
            ticker,
            tipo_analise=tipo_analise,
            perfil=perfil,
            versao_algoritmo=versao_algoritmo,
            fingerprint_corrente=fingerprint_corrente,
            data_referencia=data_referencia,
        )
        if validacao.acerto:
            return ResultadoReadThrough(
                estado=validacao.estado,
                registro=validacao.registro,
                calculado=False,
                ultimo_conhecido=validacao.registro,
            )
        resultado = calcular()
        registro = self._codec.registro_de_resultado(
            resultado,
            origem=origem,
            status=status,
            snapshot_hash=snapshot_hash,
            ticker=ticker,
        )
        registro = self._com_fingerprint(registro, fingerprint_corrente)
        identificador = self._store.anexar(registro)
        salvo = replace(registro, id=identificador)
        return ResultadoReadThrough(
            estado=validacao.estado,
            registro=salvo,
            calculado=True,
            ultimo_conhecido=validacao.registro,
        )

    @staticmethod
    def _com_fingerprint(
        registro: RegistroResultado, fingerprint_corrente: str | None
    ) -> RegistroResultado:
        """Garante que o resultado calculado registre o fingerprint corrente."""
        if fingerprint_corrente is None:
            return registro
        return replace(registro, fingerprint_entradas=fingerprint_corrente)


__all__ = ["ResultadoReadThrough", "ServicoReadThroughAnalitico"]
