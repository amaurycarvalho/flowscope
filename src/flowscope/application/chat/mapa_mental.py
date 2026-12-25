"""Ramo ``/mapa-mental`` da árvore de conhecimento, somente leitura de cache."""

from __future__ import annotations

import logging

from flowscope.application.chat import chat_mapa_mental_helpers as _helpers
from flowscope.application.chat.arvore import No, no_folha, no_interno
from flowscope.application.mapa_mental.portas import MindMapStore
from flowscope.domain.mapa_mental import (
    ROTULOS_GRUPO,
    ElementoMapa,
    GrupoMapa,
    MapaMental,
    RelacaoMapa,
)

logger = logging.getLogger("flowscope")


class FonteMapaMental:
    """Provedor do ramo ``/mapa-mental`` a partir dos mapas em cache."""

    def __init__(self: FonteMapaMental, store: MindMapStore | None) -> None:
        """Guarda a porta de leitura dos mapas mentais."""
        self._store = store

    def construir(self: FonteMapaMental) -> No | None:
        """Constrói o ramo com os tickers que possuem mapa válido."""
        if self._store is None:
            return None
        try:
            tickers = self._store.tickers()
        except Exception:
            logger.warning("Falha ao listar mapas mentais para o chat", exc_info=True)
            return None
        raiz = no_interno("/mapa-mental", "mapa-mental")
        for ticker in tickers:
            mapa = self._obter(ticker)
            if mapa is None:
                continue
            raiz.filho(self._ramo_ticker(mapa))
        return raiz if raiz.filhos else None

    def tokens_estado(self: FonteMapaMental) -> list[tuple[str, str]]:
        """Retorna tokens determinísticos de estado dos mapas, tolerando falhas."""
        if self._store is None:
            return []
        obter = getattr(self._store, "tokens_estado", None)
        if not callable(obter):
            return []
        try:
            return list(obter())
        except Exception:
            logger.warning(
                "Falha ao obter tokens de estado do mapa mental", exc_info=True
            )
            return []

    def _obter(self: FonteMapaMental, ticker: str) -> MapaMental | None:
        """Lê um mapa tolerando falhas, omitindo o ticker quando inválido."""
        try:
            mapa = self._store.obter(ticker)
        except Exception:
            logger.warning("Falha ao ler mapa mental de %s", ticker, exc_info=True)
            return None
        return mapa if isinstance(mapa, MapaMental) else None

    def _ramo_ticker(self: FonteMapaMental, mapa: MapaMental) -> No:
        """Monta o ramo de um ticker com meta, índice, grupos e relações."""
        base = f"/mapa-mental/{mapa.ticker}"
        no = no_interno(base, mapa.ticker)
        no.filho(self._meta(base, mapa))
        no.filho(self._indice(base, mapa))
        no.filho(self._grupos(base, mapa))
        no.filho(self._relacoes(base, mapa))
        no.filho(self._questoes(base, mapa))
        return no

    @staticmethod
    def _meta(base: str, mapa: MapaMental) -> No:
        """Monta a folha de metadados do mapa."""
        return _helpers.meta(base, mapa)

    @staticmethod
    def _indice(base: str, mapa: MapaMental) -> No:
        """Monta um índice compacto dos agrupamentos e elementos."""
        return _helpers.indice(base, mapa)

    def _grupos(self: FonteMapaMental, base: str, mapa: MapaMental) -> No:
        """Monta o ramo de agrupamentos com um nó por elemento."""
        grupos = no_interno(f"{base}/grupos", "grupos")
        for grupo in GrupoMapa.valores():
            slug = grupo.value
            no_grupo = no_interno(
                f"{base}/grupos/{slug}", slug,
                metadado=ROTULOS_GRUPO[grupo],
            )
            no_elementos = no_interno(
                f"{base}/grupos/{slug}/elementos", "elementos"
            )
            for elemento in mapa.elementos_do_grupo(grupo):
                no_elementos.filho(
                    self._elemento(
                        f"{base}/grupos/{slug}/elementos/{elemento.id}",
                        elemento,
                        mapa.relacoes,
                    )
                )
            no_grupo.filho(no_elementos)
            grupos.filho(no_grupo)
        return grupos

    @staticmethod
    def _elemento(
        caminho: str,
        elemento: ElementoMapa,
        relacoes: tuple[RelacaoMapa, ...],
    ) -> No:
        """Monta o nó interno de um elemento com campos e folhas."""
        evidencias = _helpers.evidencias_texto(elemento)
        premissas = "\n".join(f"- {p}" for p in elemento.premissas)
        invalida = "\n".join(
            f"- {c}" for c in elemento.condicoes_invalidacao
        )
        relacionadas = _helpers.relacoes_do_elemento(elemento, relacoes)
        no = no_interno(
            caminho,
            elemento.id,
            metadado=elemento.titulo,
        )
        no.campos = {
            "titulo": elemento.titulo,
            "texto": elemento.texto,
            "classificacao": elemento.classificacao.value,
            "confianca": f"{elemento.confianca:.2f}",
            "materialidade": elemento.materialidade.value,
            "horizonte": elemento.horizonte.value,
            "grupo": elemento.grupo.value,
            "evidencias": evidencias,
            "premissas": premissas,
            "origem": "; ".join(e.id_fonte for e in elemento.evidencias),
            "tags": ", ".join(elemento.tags),
        }
        no.filho(
            no_folha(
                f"{caminho}/conteudo",
                "conteudo",
                conteudo=(
                    f"{elemento.titulo}\n\n{_helpers.conteudo_elemento(elemento)}"
                ),
                campos={
                    "titulo": elemento.titulo,
                    "texto": elemento.texto,
                    "classificacao": elemento.classificacao.value,
                    "confianca": f"{elemento.confianca:.2f}",
                    "materialidade": elemento.materialidade.value,
                    "horizonte": elemento.horizonte.value,
                },
            )
        )
        if elemento.premissas or elemento.condicoes_invalidacao:
            no.filho(
                no_folha(
                    f"{caminho}/premissas",
                    "premissas",
                    conteudo=(
                        f"Premissas:\n{premissas}\n"
                        f"Condições de invalidação:\n{invalida}"
                    ),
                    campos={"premissas": premissas},
                )
            )
        no.filho(
            no_folha(
                f"{caminho}/evidencias",
                "evidencias",
                conteudo=evidencias or "Sem evidências.",
                campos={"evidencias": evidencias},
            )
        )
        no.filho(
            no_folha(
                f"{caminho}/relacoes",
                "relacoes",
                conteudo=_helpers.relacoes_texto(relacionadas) or "Sem relações.",
                campos={"relacoes": _helpers.relacoes_texto(relacionadas)},
            )
        )
        return no

    @staticmethod
    def _relacoes(base: str, mapa: MapaMental) -> No:
        """Monta o ramo de relações transversais do mapa."""
        return _helpers.relacoes(base, mapa)

    @staticmethod
    def _questoes(base: str, mapa: MapaMental) -> No:
        """Monta o ramo de questões em aberto."""
        return _helpers.questoes(base, mapa)



def caminhos_mapa(provider: object | None) -> list:
    """Retorna os caminhos dos mapas mentais para a assinatura de estado."""
    if provider is None:
        return []
    try:
        return list(provider())
    except Exception:
        logger.warning(
            "Falha ao resolver caminhos de mapas mentais", exc_info=True
        )
        return []


def anexar_mapa_mental(
    fontes: list[object],
    caminhos: list,
    adaptadores: object | None,
    tokens: list[tuple[str, str]] | None = None,
) -> None:
    """Anexa fonte, caminhos e tokens de estado do mapa às listas da árvore."""
    store = getattr(adaptadores, "store", None)
    fonte = FonteMapaMental(store)
    fontes.append(fonte)
    provider = getattr(adaptadores, "paths", None)
    caminhos.extend(caminhos_mapa(provider))
    if tokens is not None:
        tokens.extend(fonte.tokens_estado())
