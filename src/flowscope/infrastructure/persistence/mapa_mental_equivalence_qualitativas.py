"""Equivalência entre avaliações qualitativas legadas e o SQLite."""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

from flowscope.domain.fundamental.qualitative import AvaliacaoQualitativaIA
from flowscope.infrastructure.persistence.cutover import (
    EquivalenceCheck,
    EquivalenceReport,
    validate_equivalence,
)
from flowscope.infrastructure.persistence.mapa_mental_equivalence_common import (
    ERROS_LEITURA,
    comparar_chaves,
)
from flowscope.infrastructure.persistence.mapa_mental_equivalence_qualitativas_helpers import (
    campos_iguais,
    datas_iguais,
    decimais_iguais,
    projecao_evidencias_esperada,
)
from flowscope.infrastructure.persistence.paths import DataPaths
from flowscope.infrastructure.persistence.qualitativas_codecs import (
    QualitativeCodec,
)
from flowscope.infrastructure.persistence.qualitativas_repository import (
    LinhaAvaliacaoQualitativa,
    QualitativeEvaluationRepository,
)

_DIRETORIO_QUALITATIVAS = "fundamental-qualitative"


class QualitativeEquivalenceValidator:
    """Compara as avaliações qualitativas legadas com o SQLite."""

    def __init__(
        self: QualitativeEquivalenceValidator,
        repo: QualitativeEvaluationRepository,
        paths: DataPaths,
        *,
        codec: QualitativeCodec | None = None,
    ) -> None:
        """Recebe repositório, caminhos e codec das qualitativas."""
        self._repo = repo
        self._paths = paths
        self._codec = codec or repo.codec
        self._root = Path(paths.legacy_root)

    def validar(self: QualitativeEquivalenceValidator) -> EquivalenceReport:
        """Executa todas as verificações e devolve o relatório consolidado."""
        legado, falhas, corrompidos = self._legado()
        linhas = {
            (linha.ticker, linha.criterio): linha
            for linha in self._repo.listar_registros()
        }
        decodificadas = {
            chave: self._codec.decodificar_payload(
                linha.payload_json, ticker=f"{chave[0]}|{chave[1]}"
            )
            for chave, linha in linhas.items()
        }
        checks = [
            EquivalenceCheck(
                "qualitativas_leitura",
                not falhas,
                "; ".join(falhas[:5])
                or f"arquivos corrompidos ignorados: {corrompidos}",
            ),
            self._check_contagem(legado, linhas),
            self._check_chaves(legado, linhas),
            self._check_payload(legado, decodificadas),
            self._check_campos(legado, decodificadas, linhas),
            self._check_datas(legado, decodificadas, linhas),
            self._check_decimais(legado, decodificadas, linhas),
            self._check_evidencias(legado, decodificadas, linhas),
            self._check_projecoes(legado, linhas),
        ]
        return validate_equivalence(checks)

    def _legado(
        self: QualitativeEquivalenceValidator,
    ) -> tuple[dict[tuple[str, str], AvaliacaoQualitativaIA], list[str], int]:
        """Lê os arquivos legados e indexa as avaliações válidas."""
        legado: dict[tuple[str, str], AvaliacaoQualitativaIA] = {}
        falhas: list[str] = []
        corrompidos = 0
        base = self._root / _DIRETORIO_QUALITATIVAS
        if not base.is_dir():
            return legado, falhas, corrompidos
        for path in sorted(base.glob("*.json")):
            corrompidos += self._ler_arquivo(path, legado, falhas)
        return legado, falhas, corrompidos

    def _ler_arquivo(
        self: QualitativeEquivalenceValidator,
        path: Path,
        legado: dict[tuple[str, str], AvaliacaoQualitativaIA],
        falhas: list[str],
    ) -> int:
        """Lê um arquivo qualitativo legado, contando itens corrompidos."""
        try:
            dados = json.loads(
                path.read_text(encoding="utf-8"), parse_float=Decimal
            )
        except ERROS_LEITURA as exc:
            falhas.append(f"{path.name}: {exc}")
            return 0
        if not isinstance(dados, dict) or not isinstance(
            dados.get("avaliacoes"), dict
        ):
            return 1
        ticker = path.stem.strip().upper()
        corrompidos = 0
        for criterio, item in dados["avaliacoes"].items():
            try:
                avaliacao = self._codec.decodificar_legado(
                    item, criterio=str(criterio)
                )
            except ERROS_LEITURA:
                corrompidos += 1
                continue
            legado[(ticker, str(criterio))] = avaliacao
        return corrompidos

    def _check_contagem(
        self: QualitativeEquivalenceValidator, legado: dict, linhas: dict
    ) -> EquivalenceCheck:
        """Compara a quantidade de avaliações legadas e persistidas."""
        return EquivalenceCheck(
            "qualitativas_contagem",
            len(legado) == len(linhas),
            f"legado={len(legado)} banco={len(linhas)}",
        )

    def _check_chaves(
        self: QualitativeEquivalenceValidator, legado: dict, linhas: dict
    ) -> EquivalenceCheck:
        """Compara tickers e critérios legados e persistidos."""
        falhas = comparar_chaves(legado, linhas)
        return EquivalenceCheck(
            "qualitativas_tickers_criterios",
            not falhas,
            "; ".join(falhas[:5]) or "tickers/critérios equivalentes",
        )

    def _check_payload(
        self: QualitativeEquivalenceValidator,
        legado: dict[tuple[str, str], AvaliacaoQualitativaIA],
        decodificadas: dict[tuple[str, str], AvaliacaoQualitativaIA | None],
    ) -> EquivalenceCheck:
        """Compara o payload decodificado do banco com o legado."""
        falhas = [
            f"{chave[0]}|{chave[1]}"
            for chave, esperado in legado.items()
            if decodificadas.get(chave) != esperado
        ]
        return EquivalenceCheck(
            "qualitativas_payload",
            not falhas,
            "; ".join(falhas[:5]) or "payloads equivalentes",
        )

    def _check_campos(
        self: QualitativeEquivalenceValidator,
        legado: dict[tuple[str, str], AvaliacaoQualitativaIA],
        decodificadas: dict[tuple[str, str], AvaliacaoQualitativaIA | None],
        linhas: dict[tuple[str, str], LinhaAvaliacaoQualitativa],
    ) -> EquivalenceCheck:
        """Compara campos textuais, listas e indicadores."""
        falhas = [
            f"{chave[0]}|{chave[1]}: campos divergentes"
            for chave, esperado in legado.items()
            if not campos_iguais(
                esperado, decodificadas.get(chave), linhas.get(chave)
            )
        ]
        return EquivalenceCheck(
            "qualitativas_campos",
            not falhas,
            "; ".join(falhas[:5]) or "campos equivalentes",
        )

    def _check_datas(
        self: QualitativeEquivalenceValidator,
        legado: dict[tuple[str, str], AvaliacaoQualitativaIA],
        decodificadas: dict[tuple[str, str], AvaliacaoQualitativaIA | None],
        linhas: dict[tuple[str, str], LinhaAvaliacaoQualitativa],
    ) -> EquivalenceCheck:
        """Compara datas de referência e validade no payload e colunas."""
        falhas = [
            f"{chave[0]}|{chave[1]}"
            for chave, esperado in legado.items()
            if not datas_iguais(
                esperado, decodificadas.get(chave), linhas.get(chave)
            )
        ]
        return EquivalenceCheck(
            "qualitativas_datas",
            not falhas,
            "; ".join(falhas[:5]) or "datas equivalentes",
        )

    def _check_decimais(
        self: QualitativeEquivalenceValidator,
        legado: dict[tuple[str, str], AvaliacaoQualitativaIA],
        decodificadas: dict[tuple[str, str], AvaliacaoQualitativaIA | None],
        linhas: dict[tuple[str, str], LinhaAvaliacaoQualitativa],
    ) -> EquivalenceCheck:
        """Compara confiança e rubrica exatas, sem float nem arredondamento."""
        falhas = [
            f"{chave[0]}|{chave[1]}"
            for chave, esperado in legado.items()
            if not decimais_iguais(
                self._codec,
                esperado,
                decodificadas.get(chave),
                linhas.get(chave),
            )
        ]
        return EquivalenceCheck(
            "qualitativas_decimais",
            not falhas,
            "; ".join(falhas[:5]) or "decimais exatos equivalentes",
        )

    def _check_evidencias(
        self: QualitativeEquivalenceValidator,
        legado: dict[tuple[str, str], AvaliacaoQualitativaIA],
        decodificadas: dict[tuple[str, str], AvaliacaoQualitativaIA | None],
        linhas: dict[tuple[str, str], LinhaAvaliacaoQualitativa],
    ) -> EquivalenceCheck:
        """Compara evidências no payload decodificado."""
        falhas = [
            f"{chave[0]}|{chave[1]}"
            for chave, esperado in legado.items()
            if (atual := decodificadas.get(chave)) is None
            or atual.evidencias != esperado.evidencias
            or chave not in linhas
        ]
        return EquivalenceCheck(
            "qualitativas_evidencias",
            not falhas,
            "; ".join(falhas[:5]) or "evidências equivalentes",
        )

    def _check_projecoes(
        self: QualitativeEquivalenceValidator,
        legado: dict[tuple[str, str], AvaliacaoQualitativaIA],
        linhas: dict[tuple[str, str], LinhaAvaliacaoQualitativa],
    ) -> EquivalenceCheck:
        """Compara as evidências projetadas no SQLite com o legado."""
        falhas: list[str] = []
        for chave, esperado in legado.items():
            linha = linhas.get(chave)
            if linha is None:
                falhas.append(f"{chave[0]}|{chave[1]}: ausente")
                continue
            if (
                self._repo.listar_evidencias(linha.id)
                != projecao_evidencias_esperada(esperado)
            ):
                falhas.append(f"{chave[0]}|{chave[1]}: projeção divergente")
        return EquivalenceCheck(
            "qualitativas_projecoes",
            not falhas,
            "; ".join(falhas[:5]) or "projeções de evidência equivalentes",
        )


__all__ = ["QualitativeEquivalenceValidator"]
