"""Consultas de leitura corrente, histórico e validação por fingerprint."""

from __future__ import annotations

from datetime import date

from flowscope.application.analytics_ports import (
    CACHE_AUSENTE,
    CACHE_FINGERPRINT_DIVERGENTE,
    CACHE_HIT,
    CACHE_PERFIL_DIVERGENTE,
    CACHE_SEM_FINGERPRINT,
    CACHE_VERSAO_DIVERGENTE,
    RegistroResultado,
    ResultadoValidacaoCache,
)
from flowscope.infrastructure.persistence.analytics_repository_rows import (
    SELECT_RESULTADO,
    decodificar_registro,
)
from flowscope.infrastructure.persistence.fundamental_identity import (
    resolver_instrumento_existente,
)
from flowscope.infrastructure.persistence.sql import fetch_all


class AnalyticsQueryMixin:
    """Mixin com as operações de leitura do repositório analítico."""

    def obter_corrente(
        self: AnalyticsQueryMixin,
        ticker: str,
        *,
        tipo_analise: str,
        perfil: str,
        versao_algoritmo: str,
        data_referencia: date | None = None,
    ) -> RegistroResultado | None:
        """Retorna a execução mais recente compatível com a identidade."""
        return self.obter_ultimo(
            ticker,
            tipo_analise=tipo_analise,
            perfil=perfil,
            versao_algoritmo=versao_algoritmo,
            data_referencia=data_referencia,
        )

    def obter_ultimo(
        self: AnalyticsQueryMixin,
        ticker: str,
        *,
        tipo_analise: str,
        perfil: str | None = None,
        versao_algoritmo: str | None = None,
        data_referencia: date | None = None,
    ) -> RegistroResultado | None:
        """Retorna o último resultado por tipo, com filtros opcionais."""
        instrumento_id = self.identificar(ticker)
        if instrumento_id is None:
            return None
        return self._registro_por_identidade(
            instrumento_id,
            tipo_analise=tipo_analise,
            perfil=perfil,
            versao_algoritmo=versao_algoritmo,
            data_referencia=data_referencia,
        )

    def historico(
        self: AnalyticsQueryMixin,
        ticker: str,
        *,
        tipo_analise: str | None = None,
        perfil: str | None = None,
    ) -> list[RegistroResultado]:
        """Retorna todo o histórico válido em ordem de append."""
        instrumento_id = self.identificar(ticker)
        if instrumento_id is None:
            return []
        consulta = f"{SELECT_RESULTADO} WHERE instrumento_id = ?"
        parametros: list[object] = [instrumento_id]
        if tipo_analise is not None:
            consulta += " AND tipo_analise = ?"
            parametros.append(tipo_analise)
        if perfil is not None:
            consulta += " AND perfil = ?"
            parametros.append(perfil)
        consulta += " ORDER BY id ASC"
        with self._manager.connection() as conn:  # type: ignore[attr-defined]
            linhas = fetch_all(conn, consulta, parametros)
        return [
            registro
            for linha in linhas
            if (
                registro := decodificar_registro(
                    self._codec, linha  # type: ignore[attr-defined]
                )
            )
            is not None
        ]

    def validar_por_fingerprint(
        self: AnalyticsQueryMixin,
        ticker: str,
        *,
        tipo_analise: str,
        perfil: str,
        versao_algoritmo: str,
        fingerprint_corrente: str | None,
        data_referencia: date | None = None,
    ) -> ResultadoValidacaoCache:
        """Valida acerto de cache e distingue os tipos de divergência."""
        instrumento_id = self.identificar(ticker)
        if instrumento_id is None:
            return ResultadoValidacaoCache(CACHE_AUSENTE)
        registro = self._registro_por_identidade(
            instrumento_id,
            tipo_analise=tipo_analise,
            perfil=perfil,
            versao_algoritmo=versao_algoritmo,
            data_referencia=data_referencia,
        )
        if registro is not None:
            return self._validar_fingerprint(registro, fingerprint_corrente)
        return ResultadoValidacaoCache(
            self._divergencia_identidade(
                instrumento_id,
                tipo_analise=tipo_analise,
                perfil=perfil,
                versao_algoritmo=versao_algoritmo,
            )
        )

    def tickers(
        self: AnalyticsQueryMixin,
        *,
        tipo_analise: str | None = None,
        perfil: str | None = None,
    ) -> list[str]:
        """Lista tickers observados com resultados persistidos."""
        consulta = "SELECT DISTINCT ticker_observado FROM analise_resultado"
        clausulas: list[str] = []
        parametros: list[object] = []
        if tipo_analise is not None:
            clausulas.append("tipo_analise = ?")
            parametros.append(tipo_analise)
        if perfil is not None:
            clausulas.append("perfil = ?")
            parametros.append(perfil)
        if clausulas:
            consulta += " WHERE " + " AND ".join(clausulas)
        consulta += " ORDER BY ticker_observado"
        with self._manager.connection() as conn:  # type: ignore[attr-defined]
            linhas = fetch_all(conn, consulta, parametros)
        return [str(linha[0]) for linha in linhas]

    def listar_registros(
        self: AnalyticsQueryMixin,
        *,
        tipo_analise: str | None = None,
    ) -> list[RegistroResultado]:
        """Lista registros válidos para consultas de consumidores/testes."""
        with self._manager.connection() as conn:  # type: ignore[attr-defined]
            linhas = fetch_all(conn, f"{SELECT_RESULTADO} ORDER BY id ASC")
        registros = [
            registro
            for linha in linhas
            if (
                registro := decodificar_registro(
                    self._codec, linha  # type: ignore[attr-defined]
                )
            )
            is not None
        ]
        if tipo_analise is None:
            return registros
        return [
            registro
            for registro in registros
            if registro.tipo_analise == tipo_analise
        ]

    def identificar(self: AnalyticsQueryMixin, ticker: str) -> int | None:
        """Resolve o instrumento existente pelo ticker, sem criar identidade."""
        with self._manager.connection() as conn:  # type: ignore[attr-defined]
            instrumento_id, _ = resolver_instrumento_existente(conn, ticker)
        return instrumento_id

    def _registro_por_identidade(
        self: AnalyticsQueryMixin,
        instrumento_id: int,
        *,
        tipo_analise: str,
        perfil: str | None,
        versao_algoritmo: str | None,
        data_referencia: date | None,
    ) -> RegistroResultado | None:
        """Seleciona o registro compatível mais recente por data/id."""
        base = f"{SELECT_RESULTADO} WHERE instrumento_id = ? AND tipo_analise = ?"
        parametros_base: list[object] = [instrumento_id, tipo_analise]
        if perfil is not None:
            base += " AND perfil = ?"
            parametros_base.append(perfil)
        if versao_algoritmo is not None:
            base += " AND versao_algoritmo = ?"
            parametros_base.append(versao_algoritmo)
        if data_referencia is None:
            return self._primeiro_valido(
                base + " ORDER BY id DESC", parametros_base
            )
        exatos = self._primeiro_valido(
            base + " AND data_referencia = ? ORDER BY id DESC",
            [*parametros_base, data_referencia.isoformat()],
        )
        if exatos is not None:
            return exatos
        return self._primeiro_valido(
            base
            + " AND data_referencia IS NOT NULL AND data_referencia <= ? "
            "ORDER BY id DESC",
            [*parametros_base, data_referencia.isoformat()],
        )

    def _primeiro_valido(
        self: AnalyticsQueryMixin,
        sql: str,
        parametros: list[object],
    ) -> RegistroResultado | None:
        """Retorna o primeiro registro decodificável da consulta."""
        with self._manager.connection() as conn:  # type: ignore[attr-defined]
            linhas = conn.execute(sql, parametros).fetchall()
        for linha in linhas:
            registro = decodificar_registro(
                self._codec, linha  # type: ignore[attr-defined]
            )
            if registro is not None:
                return registro
        return None

    @staticmethod
    def _validar_fingerprint(
        registro: RegistroResultado,
        fingerprint_corrente: str | None,
    ) -> ResultadoValidacaoCache:
        """Classifica o resultado compatível como hit ou divergência."""
        if registro.fingerprint_entradas is None:
            return ResultadoValidacaoCache(CACHE_SEM_FINGERPRINT, registro)
        if (
            fingerprint_corrente is not None
            and registro.fingerprint_entradas == fingerprint_corrente
        ):
            return ResultadoValidacaoCache(CACHE_HIT, registro)
        return ResultadoValidacaoCache(
            CACHE_FINGERPRINT_DIVERGENTE, registro
        )

    def _divergencia_identidade(
        self: AnalyticsQueryMixin,
        instrumento_id: int,
        *,
        tipo_analise: str,
        perfil: str,
        versao_algoritmo: str,
    ) -> str:
        """Identifica divergência de versão ou perfil no histórico."""
        with self._manager.connection() as conn:  # type: ignore[attr-defined]
            versao = conn.execute(
                "SELECT 1 FROM analise_resultado WHERE instrumento_id = ? "
                "AND tipo_analise = ? AND perfil = ? AND versao_algoritmo <> ? "
                "LIMIT 1",
                (instrumento_id, tipo_analise, perfil, versao_algoritmo),
            ).fetchone()
            perfil_outro = conn.execute(
                "SELECT 1 FROM analise_resultado WHERE instrumento_id = ? "
                "AND tipo_analise = ? AND perfil <> ? LIMIT 1",
                (instrumento_id, tipo_analise, perfil),
            ).fetchone()
        if versao is not None:
            return CACHE_VERSAO_DIVERGENTE
        if perfil_outro is not None:
            return CACHE_PERFIL_DIVERGENTE
        return CACHE_AUSENTE


__all__ = ["AnalyticsQueryMixin"]
