"""Validação de equivalência entre o legado JSONL e o SQLite analítico.

Compara contagens, instrumentos/tickers, históricos, perfis/versões,
fingerprints existentes, payload decodificado e distinção entre ausência e zero.
Divergências reprovam e bloqueiam o cutover do domínio ``motores_analiticos``.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import replace
from pathlib import Path

from flowscope.application.analytics_ports import (
    TIPO_GB_SIMPLE,
    TIPO_GRAHAM_BUFFETT,
    RegistroResultado,
)
from flowscope.infrastructure.persistence.analytics_codecs import AnalyticsCodec
from flowscope.infrastructure.persistence.analytics_importers import (
    DATASET_COMPLETO,
    DATASET_SIMPLIFICADO,
)
from flowscope.infrastructure.persistence.analytics_repository import (
    AnalyticsRepository,
    LinhaAnalitica,
)
from flowscope.infrastructure.persistence.cutover import (
    EquivalenceCheck,
    EquivalenceReport,
    validate_equivalence,
)
from flowscope.infrastructure.persistence.errors import PersistenceError
from flowscope.infrastructure.persistence.paths import DataPaths

_DIRETORIOS_LEGADOS = (
    ("fundamental-ratings", TIPO_GRAHAM_BUFFETT, DATASET_COMPLETO),
    ("fundamental-ratings-simple", TIPO_GB_SIMPLE, DATASET_SIMPLIFICADO),
)
_Chave = tuple[str, str]


class AnalyticsEquivalenceValidator:
    """Compara os históricos JSONL legados com os resultados persistidos."""

    def __init__(
        self: AnalyticsEquivalenceValidator,
        repo: AnalyticsRepository,
        paths: DataPaths,
        *,
        codec: AnalyticsCodec | None = None,
    ) -> None:
        """Recebe o repositório analítico, caminhos e codec."""
        self._repo = repo
        self._paths = paths
        self._codec = codec or repo.codec
        self._root = Path(paths.legacy_root)

    def validar(self: AnalyticsEquivalenceValidator) -> EquivalenceReport:
        """Executa todas as verificações e devolve o relatório consolidado."""
        legado, falhas_leitura, corrompidas = self._legado()
        if not legado and not falhas_leitura:
            return validate_equivalence(
                [
                    EquivalenceCheck(
                        "motores_vazio",
                        True,
                        "nenhum store legado de motores analíticos encontrado",
                    )
                ]
            )
        banco = self._banco()
        checks = [
            EquivalenceCheck(
                "motores_leitura",
                not falhas_leitura,
                "; ".join(falhas_leitura[:5])
                or f"linhas corrompidas ignoradas: {corrompidas}",
            ),
            self._check_contagem(legado, banco),
            self._check_instrumentos(legado, banco),
            self._check_historicos(legado, banco),
            self._check_perfis_versoes(legado, banco),
            self._check_fingerprints(legado, banco),
            self._check_payload(legado, banco),
            self._check_ausencia_zero(legado, banco),
        ]
        return validate_equivalence(checks)

    def _legado(
        self: AnalyticsEquivalenceValidator,
    ) -> tuple[dict[_Chave, list[RegistroResultado]], list[str], int]:
        """Lê os dois stores JSONL e indexa registros válidos por chave."""
        legado: dict[_Chave, list[RegistroResultado]] = defaultdict(list)
        falhas: list[str] = []
        corrompidas = 0
        for diretorio, tipo_analise, _dataset in _DIRETORIOS_LEGADOS:
            base = self._root / diretorio
            if not base.is_dir():
                continue
            for path in sorted(base.glob("*.jsonl")):
                corrompidas += self._ler_arquivo(
                    path, tipo_analise, legado, falhas
                )
        return dict(legado), falhas, corrompidas

    def _ler_arquivo(
        self: AnalyticsEquivalenceValidator,
        path: Path,
        tipo_analise: str,
        legado: dict[_Chave, list[RegistroResultado]],
        falhas: list[str],
    ) -> int:
        """Lê as linhas válidas de um arquivo legado, reportando ilegibilidade."""
        try:
            linhas = path.read_text(encoding="utf-8").splitlines()
        except OSError as exc:
            falhas.append(f"{path.name}: {exc}")
            return 0
        ticker = path.stem.strip().upper()
        corrompidas = 0
        for linha in linhas:
            if not linha.strip():
                continue
            registro = self._decodificar_linha(ticker, tipo_analise, linha)
            if registro is None:
                corrompidas += 1
                continue
            legado[(ticker, tipo_analise)].append(registro)
        return corrompidas

    def _decodificar_linha(
        self: AnalyticsEquivalenceValidator,
        ticker: str,
        tipo_analise: str,
        linha: str,
    ) -> RegistroResultado | None:
        """Decodifica e valida uma linha sem recalcular o motor."""
        try:
            registro = self._codec.serializar_para_tipo(tipo_analise, linha)
            self._codec.validar_resultado(registro.resultado)
        except (PersistenceError, ValueError, TypeError, KeyError):
            return None
        return replace(registro, ticker=ticker, origem="importado")

    def _banco(self: AnalyticsEquivalenceValidator) -> dict[_Chave, list[LinhaAnalitica]]:
        """Indexa as linhas persistidas dos tipos legados por ticker/tipo."""
        banco: dict[_Chave, list[LinhaAnalitica]] = defaultdict(list)
        for linha in self._repo.listar_linhas():
            if linha.tipo_analise not in (
                TIPO_GRAHAM_BUFFETT,
                TIPO_GB_SIMPLE,
            ):
                continue
            chave = (linha.ticker_observado.upper(), linha.tipo_analise)
            banco[chave].append(linha)
        return dict(banco)

    def _check_contagem(
        self: AnalyticsEquivalenceValidator,
        legado: dict[_Chave, list[RegistroResultado]],
        banco: dict[_Chave, list[LinhaAnalitica]],
    ) -> EquivalenceCheck:
        """Compara a contagem total de execuções legadas e persistidas."""
        total_legado = sum(len(itens) for itens in legado.values())
        total_banco = sum(len(itens) for itens in banco.values())
        return EquivalenceCheck(
            "motores_contagem",
            total_legado == total_banco,
            f"legado={total_legado} banco={total_banco}",
        )

    def _check_instrumentos(
        self: AnalyticsEquivalenceValidator,
        legado: dict[_Chave, list[RegistroResultado]],
        banco: dict[_Chave, list[LinhaAnalitica]],
    ) -> EquivalenceCheck:
        """Compara os tickers/instrumentos com histórico legado."""
        tickers_legado = sorted({ticker for ticker, _ in legado})
        tickers_banco = sorted({ticker for ticker, _ in banco})
        if tickers_legado != tickers_banco:
            return EquivalenceCheck(
                "motores_instrumentos",
                False,
                f"legado={tickers_legado} banco={tickers_banco}",
            )
        faltantes = [
            ticker
            for ticker in tickers_legado
            if self._repo.identificar(ticker) is None
        ]
        return EquivalenceCheck(
            "motores_instrumentos",
            not faltantes,
            (
                f"instrumentos sem identidade: {faltantes[:5]}"
                if faltantes
                else f"instrumentos={len(tickers_legado)}"
            ),
        )

    def _check_historicos(
        self: AnalyticsEquivalenceValidator,
        legado: dict[_Chave, list[RegistroResultado]],
        banco: dict[_Chave, list[LinhaAnalitica]],
    ) -> EquivalenceCheck:
        """Compara os históricos por ticker/tipo, incluindo a ordem."""
        falhas: list[str] = []
        for chave in sorted(set(legado) | set(banco)):
            esperado = len(legado.get(chave, ()))
            atual = len(banco.get(chave, ()))
            if esperado != atual:
                falhas.append(f"{chave[0]}|{chave[1]}: {esperado}!={atual}")
        return EquivalenceCheck(
            "motores_historicos",
            not falhas,
            "; ".join(falhas[:5]) or "históricos com contagem equivalente",
        )

    def _check_perfis_versoes(
        self: AnalyticsEquivalenceValidator,
        legado: dict[_Chave, list[RegistroResultado]],
        banco: dict[_Chave, list[LinhaAnalitica]],
    ) -> EquivalenceCheck:
        """Compara perfil, versão de algoritmo, schema e origem por execução."""
        falhas = self._comparar_por_execucao(
            legado,
            banco,
            lambda esperado, atual: (
                atual.perfil == esperado.perfil
                and atual.versao_algoritmo == esperado.versao_algoritmo
                and atual.schema_version == esperado.schema_version
                and atual.tipo_analise == esperado.tipo_analise
                and atual.origem == "importado"
            ),
            "perfil/versão/schema divergente",
        )
        return EquivalenceCheck(
            "motores_perfis_versoes",
            not falhas,
            "; ".join(falhas[:5]) or "perfis e versões preservados",
        )

    def _check_fingerprints(
        self: AnalyticsEquivalenceValidator,
        legado: dict[_Chave, list[RegistroResultado]],
        banco: dict[_Chave, list[LinhaAnalitica]],
    ) -> EquivalenceCheck:
        """Compara os fingerprints existentes e ausências preservadas."""
        falhas = self._comparar_por_execucao(
            legado,
            banco,
            lambda esperado, atual: (
                atual.fingerprint_entradas == esperado.fingerprint_entradas
            ),
            "fingerprint divergente",
        )
        return EquivalenceCheck(
            "motores_fingerprints",
            not falhas,
            "; ".join(falhas[:5]) or "fingerprints preservados",
        )

    def _check_payload(
        self: AnalyticsEquivalenceValidator,
        legado: dict[_Chave, list[RegistroResultado]],
        banco: dict[_Chave, list[LinhaAnalitica]],
    ) -> EquivalenceCheck:
        """Compara o payload decodificado do banco com o legado."""
        falhas: list[str] = []
        for chave, esperados in legado.items():
            atuais = banco.get(chave, [])
            for indice, esperado in enumerate(esperados):
                if indice >= len(atuais):
                    break
                atual = atuais[indice]
                try:
                    decodificado = self._codec.decodificar_payload(
                        atual.tipo_analise, atual.payload_json
                    )
                except (PersistenceError, ValueError, TypeError, KeyError) as exc:
                    falhas.append(f"{chave[0]}|{chave[1]}#{indice}: {exc}")
                    continue
                if decodificado != esperado.resultado:
                    falhas.append(
                        f"{chave[0]}|{chave[1]}#{indice}: payload divergente"
                    )
        return EquivalenceCheck(
            "motores_payload",
            not falhas,
            "; ".join(falhas[:5]) or "payloads decodificados equivalentes",
        )

    def _check_ausencia_zero(
        self: AnalyticsEquivalenceValidator,
        legado: dict[_Chave, list[RegistroResultado]],
        banco: dict[_Chave, list[LinhaAnalitica]],
    ) -> EquivalenceCheck:
        """Compara a projeção escalada de preço preservando NULL e zero."""
        falhas: list[str] = []
        for chave, esperados in legado.items():
            atuais = banco.get(chave, [])
            for indice, esperado in enumerate(esperados):
                if indice >= len(atuais):
                    break
                esperado_coluna = self._codec.codificar_preco(
                    esperado.preco_referencia
                )
                if atuais[indice].preco_referencia != esperado_coluna:
                    falhas.append(
                        f"{chave[0]}|{chave[1]}#{indice}: preco_referencia"
                    )
        return EquivalenceCheck(
            "motores_ausencia_zero",
            not falhas,
            "; ".join(falhas[:5]) or "ausência e zero preservados",
        )

    def _comparar_por_execucao(
        self: AnalyticsEquivalenceValidator,
        legado: dict[_Chave, list[RegistroResultado]],
        banco: dict[_Chave, list[LinhaAnalitica]],
        comparador: object,
        mensagem: str,
    ) -> list[str]:
        """Aplica um comparador linha a linha e reúne divergências."""
        falhas: list[str] = []
        for chave, esperados in legado.items():
            atuais = banco.get(chave, [])
            for indice, esperado in enumerate(esperados):
                if indice >= len(atuais):
                    break
                if not comparador(esperado, atuais[indice]):  # type: ignore[operator]
                    falhas.append(
                        f"{chave[0]}|{chave[1]}#{indice}: {mensagem}"
                    )
        return falhas


def validar_motores_analiticos(
    repo: AnalyticsRepository, paths: DataPaths
) -> EquivalenceReport:
    """Atalho de validação de equivalência do domínio de motores analíticos."""
    return AnalyticsEquivalenceValidator(repo, paths).validar()


__all__ = [
    "AnalyticsEquivalenceValidator",
    "validar_motores_analiticos",
]
