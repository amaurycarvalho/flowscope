"""Equivalência entre mapas mentais legados e o repositório SQLite."""

from __future__ import annotations

import json
from pathlib import Path

from flowscope.domain.mapa_mental import MapaMental
from flowscope.infrastructure.persistence.cutover import (
    EquivalenceCheck,
    EquivalenceReport,
    validate_equivalence,
)
from flowscope.infrastructure.persistence.mapa_mental_codecs import (
    MindMapCodec,
)
from flowscope.infrastructure.persistence.mapa_mental_equivalence_common import (
    ERROS_LEITURA,
    comparar_chaves,
)
from flowscope.infrastructure.persistence.mapa_mental_equivalence_projecoes import (
    comparar_metadado,
    projecoes_esperadas,
)
from flowscope.infrastructure.persistence.mapa_mental_repository import (
    LinhaMapaMental,
    MindMapRepository,
)
from flowscope.infrastructure.persistence.paths import DataPaths

_DIRETORIO_MAPAS = "mind-maps"
_CHECKS_MAPA = (
    ("mapas_fontes", "fontes"),
    ("mapas_elementos", "elementos"),
    ("mapas_relacoes", "relacoes"),
    ("mapas_evidencias", "evidencias"),
    ("mapas_questoes", "questoes"),
    ("mapas_evolucao", "evolucao"),
)


class MindMapEquivalenceValidator:
    """Compara os mapas legados com o repositório SQLite do mapa mental."""

    def __init__(
        self: MindMapEquivalenceValidator,
        repo: MindMapRepository,
        paths: DataPaths,
        *,
        codec: MindMapCodec | None = None,
    ) -> None:
        """Recebe repositório, caminhos e codec do mapa mental."""
        self._repo = repo
        self._paths = paths
        self._codec = codec or repo.codec
        self._root = Path(paths.legacy_root)

    def validar(self: MindMapEquivalenceValidator) -> EquivalenceReport:
        """Executa todas as verificações e devolve o relatório consolidado."""
        legado, falhas, corrompidos = self._legado()
        linhas = {
            linha.ticker: linha for linha in self._repo.listar_mapas_brutos()
        }
        decodificados = {
            ticker: self._codec.decodificar(
                linha.payload_json, ticker=ticker
            )
            for ticker, linha in linhas.items()
        }
        checks = [
            EquivalenceCheck(
                "mapas_leitura",
                not falhas,
                "; ".join(falhas[:5])
                or f"arquivos corrompidos ignorados: {corrompidos}",
            ),
            self._check_contagem(legado, linhas),
            self._check_metadados(legado, linhas, decodificados),
            self._check_payload(legado, decodificados),
            self._check_triagem(legado, decodificados),
            self._check_investigacao(legado, decodificados),
        ]
        checks.extend(self._checks_projecoes(legado, linhas))
        return validate_equivalence(checks)

    def _legado(
        self: MindMapEquivalenceValidator,
    ) -> tuple[dict[str, MapaMental], list[str], int]:
        """Lê os arquivos legados e indexa os mapas válidos por ticker."""
        legado: dict[str, MapaMental] = {}
        falhas: list[str] = []
        corrompidos = 0
        base = self._root / _DIRETORIO_MAPAS
        if not base.is_dir():
            return legado, falhas, corrompidos
        for path in sorted(base.glob("*.json")):
            try:
                texto = path.read_text(encoding="utf-8")
            except ERROS_LEITURA as exc:
                falhas.append(f"{path.name}: {exc}")
                continue
            ticker = path.stem.strip().upper()
            mapa = self._codec.decodificar(texto, ticker=ticker)
            if mapa is None:
                corrompidos += 1
                continue
            legado[mapa.ticker] = mapa
        return legado, falhas, corrompidos

    def _check_contagem(
        self: MindMapEquivalenceValidator,
        legado: dict[str, MapaMental],
        linhas: dict[str, LinhaMapaMental],
    ) -> EquivalenceCheck:
        """Compara a quantidade de tickers legados e persistidos."""
        return EquivalenceCheck(
            "mapas_contagem",
            len(legado) == len(linhas),
            f"legado={len(legado)} banco={len(linhas)}",
        )

    def _check_metadados(
        self: MindMapEquivalenceValidator,
        legado: dict[str, MapaMental],
        linhas: dict[str, LinhaMapaMental],
        decodificados: dict[str, MapaMental | None],
    ) -> EquivalenceCheck:
        """Compara tickers, metadados de linha, hash e payload decodificável."""
        falhas = comparar_chaves(legado, linhas)
        for ticker, esperado in legado.items():
            linha = linhas.get(ticker)
            mapa = decodificados.get(ticker)
            if linha is None or mapa is None:
                falhas.append(f"{ticker}: ausente/corrompido")
                continue
            comparar_metadado(
                falhas,
                ticker,
                linha,
                esperado,
                self._codec.hash_conteudo(esperado),
            )
        return EquivalenceCheck(
            "mapas_metadados",
            not falhas,
            "; ".join(falhas[:5]) or "metadados equivalentes",
        )

    def _normalizado(
        self: MindMapEquivalenceValidator, mapa: MapaMental
    ) -> dict[str, object]:
        """Serializa o mapa com coleções ordenadas de forma canônica."""
        return _ordenar_colecoes(  # type: ignore[return-value]
            self._codec.serializar_dict(mapa)
        )

    def _check_payload(
        self: MindMapEquivalenceValidator,
        legado: dict[str, MapaMental],
        decodificados: dict[str, MapaMental | None],
    ) -> EquivalenceCheck:
        """Compara o payload decodificado do banco com o mapa legado."""
        falhas = [
            ticker
            for ticker, esperado in legado.items()
            if (mapa := decodificados.get(ticker)) is None
            or self._normalizado(mapa) != self._normalizado(esperado)
        ]
        return EquivalenceCheck(
            "mapas_payload",
            not falhas,
            (
                f"payload divergente: {falhas[:5]}"
                if falhas
                else "payload decodificado equivalente"
            ),
        )

    def _check_triagem(
        self: MindMapEquivalenceValidator,
        legado: dict[str, MapaMental],
        decodificados: dict[str, MapaMental | None],
    ) -> EquivalenceCheck:
        """Compara as triagens de notícias mantidas no payload."""
        falhas = [
            ticker
            for ticker, esperado in legado.items()
            if (mapa := decodificados.get(ticker)) is None
            or self._normalizado(mapa).get("triagem_noticias")
            != self._normalizado(esperado).get("triagem_noticias")
        ]
        return EquivalenceCheck(
            "mapas_triagem",
            not falhas,
            "; ".join(falhas[:5]) or "triagem equivalente",
        )

    def _check_investigacao(
        self: MindMapEquivalenceValidator,
        legado: dict[str, MapaMental],
        decodificados: dict[str, MapaMental | None],
    ) -> EquivalenceCheck:
        """Compara as unidades de investigação mantidas no payload."""
        falhas = [
            ticker
            for ticker, esperado in legado.items()
            if (mapa := decodificados.get(ticker)) is None
            or self._normalizado(mapa).get("investigacao")
            != self._normalizado(esperado).get("investigacao")
        ]
        return EquivalenceCheck(
            "mapas_investigacao",
            not falhas,
            "; ".join(falhas[:5]) or "investigação equivalente",
        )

    def _checks_projecoes(
        self: MindMapEquivalenceValidator,
        legado: dict[str, MapaMental],
        linhas: dict[str, LinhaMapaMental],
    ) -> list[EquivalenceCheck]:
        """Compara cada projeção derivada e o conjunto completo delas."""
        checks = [
            self._check_projecao(nome, campo, legado, linhas)
            for nome, campo in _CHECKS_MAPA
        ]
        falhas = [
            f"{ticker}: projeções divergentes"
            for ticker, mapa in legado.items()
            if ticker not in linhas
            or self._esperadas(ticker, mapa)
            != self._repo.listar_projecoes(linhas[ticker].id)
        ]
        checks.append(
            EquivalenceCheck(
                "mapas_projecoes",
                not falhas,
                "; ".join(falhas[:5]) or "projeções equivalentes",
            )
        )
        return checks

    def _check_projecao(
        self: MindMapEquivalenceValidator,
        nome: str,
        campo: str,
        legado: dict[str, MapaMental],
        linhas: dict[str, LinhaMapaMental],
    ) -> EquivalenceCheck:
        """Compara uma projeção específica por ticker."""
        falhas: list[str] = []
        for ticker, mapa in legado.items():
            linha = linhas.get(ticker)
            if linha is None:
                falhas.append(f"{ticker}: ausente no banco")
                continue
            esperado = self._esperadas(ticker, mapa)[campo]
            atual = self._repo.listar_projecoes(linha.id)[campo]
            if atual != esperado:
                falhas.append(f"{ticker}: {campo} divergente")
        return EquivalenceCheck(
            nome,
            not falhas,
            "; ".join(falhas[:5]) or f"{campo} equivalentes",
        )

    def _esperadas(
        self: MindMapEquivalenceValidator, ticker: str, mapa: MapaMental
    ) -> dict[str, tuple[tuple[object, ...], ...]]:
        """Deriva as projeções esperadas do ticker com o codec corrente."""
        return projecoes_esperadas(
            self._repo, ticker, mapa, self._codec
        )


def _ordenar_colecoes(valor: object) -> object:
    """Torna listas semanticamente equivalentes independentes de ordem."""
    if isinstance(valor, dict):
        return {
            chave: _ordenar_colecoes(item)
            for chave, item in valor.items()
        }
    if isinstance(valor, (list, tuple)):
        itens = [_ordenar_colecoes(item) for item in valor]
        return sorted(
            itens,
            key=lambda item: json.dumps(
                item, ensure_ascii=False, sort_keys=True, default=str
            ),
        )
    return valor


__all__ = ["MindMapEquivalenceValidator"]
