"""Caso de uso de geração e atualização incremental do mapa mental."""

from __future__ import annotations

import logging
from collections.abc import Callable, Sequence

from flowscope.application.cancellation import OperacaoCancelada
from flowscope.application.mapa_mental.completions import (
    cancelado,
    modelo_de,
)
from flowscope.application.mapa_mental.consolidacao import (
    consolidar,
    ha_descobertas,
)
from flowscope.application.mapa_mental.fontes import ColetorFontesMapa
from flowscope.application.mapa_mental.investigacao import investigar
from flowscope.application.mapa_mental.modelos import (
    FonteColetada,
    ResultadoMapa,
    StatusMapa,
    agora_iso,
)
from flowscope.application.mapa_mental.portas import MindMapStore
from flowscope.application.mapa_mental.progresso import (
    ProgressoCallback,
    notificar,
)
from flowscope.application.mapa_mental.prompts import PROMPT_VERSION
from flowscope.application.mapa_mental.triagem import triar_noticias
from flowscope.domain.llm import LLMError, LLMPort, LLMRateLimitError
from flowscope.domain.mapa_mental import MapaMental, TriagemNoticia

logger = logging.getLogger("flowscope")

MAX_FONTES_PIPELINE = 40
MAX_PERGUNTAS_FONTE = 8
MAX_RODADAS_PADRAO = 2
MAX_PERGUNTAS_EXTRAS = 8


class AtualizarMapaMentalUseCase:
    """Orquestra os três analistas e persiste o mapa mental incrementalmente."""

    def __init__(
        self: AtualizarMapaMentalUseCase,
        store: MindMapStore,
        coletor: ColetorFontesMapa,
        *,
        llm_factory: Callable[[], LLMPort] | None = None,
        llm_available: Callable[[], bool] | None = None,
        modelo_provider: Callable[[], str] | None = None,
        prompt_version: str = PROMPT_VERSION,
        max_fontes: int = MAX_FONTES_PIPELINE,
        max_perguntas_fonte: int = MAX_PERGUNTAS_FONTE,
        max_rodadas: int = MAX_RODADAS_PADRAO,
        max_perguntas_extras: int = MAX_PERGUNTAS_EXTRAS,
        clock: Callable[[], str] = agora_iso,
    ) -> None:
        """Injeta store, coletor, estratégia de IA e orçamentos."""
        self._store = store
        self._coletor = coletor
        self._llm_factory = llm_factory
        self._llm_available = llm_available
        self._modelo_provider = modelo_provider
        self.prompt_version = prompt_version
        self._max_fontes = max(max_fontes, 1)
        self._max_perguntas = max(max_perguntas_fonte, 1)
        self._max_rodadas = max(max_rodadas, 1)
        self._max_extras = max(max_perguntas_extras, 1)
        self._clock = clock

    def disponivel(self: AtualizarMapaMentalUseCase) -> bool:
        """Indica se a IA está configurada para gerar o mapa."""
        if self._llm_available is not None:
            try:
                return bool(self._llm_available())
            except Exception:
                logger.warning(
                    "Falha ao verificar disponibilidade de IA", exc_info=True
                )
                return False
        return self._llm_factory is not None

    def atualizar(
        self: AtualizarMapaMentalUseCase,
        ticker: str,
        *,
        cancel_token: object | None = None,
        progress: ProgressoCallback | None = None,
    ) -> ResultadoMapa:
        """Gera ou atualiza o mapa do ticker, preservando o cache em falha."""
        codigo = ticker.strip().upper()
        anterior = self._store.obter(codigo)
        if not self.disponivel():
            return ResultadoMapa(
                codigo, StatusMapa.SEM_IA, detalhe="IA não configurada"
            )
        try:
            return self._executar(
                codigo,
                anterior,
                cancel_token=cancel_token,
                progress=progress,
            )
        except OperacaoCancelada:
            return ResultadoMapa(codigo, StatusMapa.CANCELADO, anterior)
        except LLMRateLimitError as exc:
            logger.warning(
                "Cota da IA esgotada no mapa mental de %s: %s", codigo, exc
            )
            return ResultadoMapa(
                codigo, StatusMapa.FALHA, detalhe="Cota da IA esgotada"
            )
        except LLMError as exc:
            logger.warning("Falha de IA no mapa mental de %s: %s", codigo, exc)
            return ResultadoMapa(codigo, StatusMapa.FALHA, detalhe=str(exc))
        except Exception as exc:
            logger.exception("Falha ao atualizar mapa mental de %s", codigo)
            return ResultadoMapa(codigo, StatusMapa.FALHA, detalhe=str(exc))

    def _executar(
        self: AtualizarMapaMentalUseCase,
        ticker: str,
        anterior: MapaMental | None,
        *,
        cancel_token: object | None,
        progress: ProgressoCallback | None,
    ) -> ResultadoMapa:
        """Executa coleta, triagem, investigação e consolidação."""
        llm = self._criar_llm()
        if llm is None:
            return ResultadoMapa(
                ticker, StatusMapa.SEM_IA, detalhe="IA indisponível"
            )
        modelo = self._resolver_modelo(llm)
        self._reportar(progress, "Coletando fontes", 1, 100)
        fontes, triagens = self._coletar(
            ticker, anterior, llm, modelo, progress
        )
        if not fontes:
            return ResultadoMapa(ticker, StatusMapa.SEM_FONTES, anterior)
        pendentes, reprocessar = self._pendentes(
            ticker, anterior, fontes, modelo
        )
        if not pendentes:
            return ResultadoMapa(
                ticker,
                StatusMapa.JA_ATUALIZADO,
                anterior,
                "Mapa já está atualizado",
            )
        if cancelado(cancel_token):
            raise OperacaoCancelada()
        unidades = investigar(
            ticker,
            fontes,
            pendentes,
            llm,
            max_perguntas=self._max_perguntas,
            max_rodadas=self._max_rodadas,
            max_extras=self._max_extras,
            cancel_token=cancel_token,
            progress=progress,
        )
        if cancelado(cancel_token):
            raise OperacaoCancelada()
        if not ha_descobertas(unidades):
            logger.warning(
                "Mapa mental de %s sem descobertas válidas na investigação",
                ticker,
            )
            return ResultadoMapa(
                ticker,
                StatusMapa.FALHA,
                detalhe="Nenhuma descoberta válida na investigação",
            )
        self._reportar(progress, "Consolidando mapa", 90, 100)
        agora = self._clock()
        consolidado = consolidar(
            ticker,
            anterior,
            fontes,
            triagens,
            unidades,
            llm,
            modelo,
            prompt_version=self.prompt_version,
            criado_em=anterior.criado_em if anterior is not None else agora,
            atualizado_em=agora,
            reprocessar=reprocessar,
        )
        if consolidado is None:
            logger.warning(
                "Mapa mental de %s: consolidação retornou resposta inválida",
                ticker,
            )
            return ResultadoMapa(
                ticker, StatusMapa.FALHA, detalhe="Consolidação inválida"
            )
        self._store.salvar(consolidado)
        self._reportar(progress, "Mapa mental atualizado", 100, 100)
        return ResultadoMapa(ticker, StatusMapa.ATUALIZADO, consolidado)

    def _criar_llm(self: AtualizarMapaMentalUseCase) -> LLMPort | None:
        """Cria a porta de IA tolerando indisponibilidade."""
        if self._llm_factory is None:
            return None
        try:
            return self._llm_factory()
        except LLMError:
            return None
        except Exception:
            logger.warning("Falha ao criar LLM para mapa mental", exc_info=True)
            return None

    def _resolver_modelo(
        self: AtualizarMapaMentalUseCase, llm: LLMPort
    ) -> str:
        """Resolve o nome do modelo atual, com fallback para o adaptador."""
        if self._modelo_provider is not None:
            try:
                valor = self._modelo_provider()
                if isinstance(valor, str) and valor.strip():
                    return valor
            except Exception:
                logger.warning("Falha ao resolver modelo de IA", exc_info=True)
        return modelo_de(llm)

    @staticmethod
    def _reportar(
        progress: ProgressoCallback | None,
        detalhe: str,
        atual: int,
        total: int,
    ) -> None:
        """Publica progresso tolerando ausência de callback."""
        notificar(progress, detalhe, atual, total)

    def _coletar(
        self: AtualizarMapaMentalUseCase,
        ticker: str,
        anterior: MapaMental | None,
        llm: LLMPort,
        modelo: str,
        progress: ProgressoCallback | None = None,
    ) -> tuple[list[FonteColetada], tuple[TriagemNoticia, ...]]:
        """Coleta documentos e notícias relevantes com triagem cacheada."""
        documentos = self._coletor.coletar_documentos(
            ticker, progress=progress
        )
        candidatas = self._coletor.coletar_noticias_candidatas(
            ticker, progress=progress
        )
        cache = anterior.triagem_por_hash if anterior is not None else {}
        self._reportar(progress, "Triagem de notícias", 5, 100)
        selecionadas, triagens = triar_noticias(
            ticker,
            candidatas,
            cache,
            llm,
            prompt_version=self.prompt_version,
            modelo=modelo,
            agora=self._clock(),
            progress=progress,
        )
        restantes = max(self._max_fontes - len(documentos), 0)
        return [*documentos, *selecionadas[:restantes]], triagens

    def _pendentes(
        self: AtualizarMapaMentalUseCase,
        ticker: str,
        anterior: MapaMental | None,
        fontes: Sequence[FonteColetada],
        modelo: str,
    ) -> tuple[list[FonteColetada], bool]:
        """Determina as fontes pendentes e se houve reprocessamento total."""
        del ticker
        if anterior is None:
            return list(fontes), True
        reprocessar = (
            anterior.prompt_version != self.prompt_version
            or anterior.modelo != modelo
        )
        if reprocessar:
            return list(fontes), True
        processadas = anterior.fontes_por_chave
        pendentes = [
            fonte
            for fonte in fontes
            if fonte.chave not in processadas
            or processadas[fonte.chave].hash != fonte.hash
        ]
        return pendentes, False
