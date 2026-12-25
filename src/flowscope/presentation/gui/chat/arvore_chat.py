"""Montagem da árvore de conhecimento do painel de Chat AI."""

from __future__ import annotations

from flowscope.application.chat import performance as performance_chat
from flowscope.application.chat.direitos_obrigacoes import FonteDireitosObrigacoes
from flowscope.application.chat.documentos import FonteDocumentos
from flowscope.application.chat.fundamentos import FonteFundamentos
from flowscope.application.chat.guidance import FonteGuidance
from flowscope.application.chat.mapa_mental import anexar_mapa_mental
from flowscope.application.chat.montar import MontarArvore
from flowscope.application.chat.noticias import FonteNoticias


def montar_arvore_chat(painel: object, fundamentos: dict, watchlist: list[str]) -> object:
    """Monta a árvore do chat a partir dos snapshots e fontes do painel."""
    get = getattr
    fontes = [
        get(painel, "_fonte_conhecimento"),
        FonteFundamentos(
            fundamentos,
            watchlist=watchlist,
            data_referencia=get(painel, "_data_referencia")(),
        ),
        FonteDocumentos(
            catalog=get(painel, "_catalogo"),
            rg_chaves=get(painel, "_rg_chaves"),
        ),
        FonteDireitosObrigacoes(
            get(painel, "_titulos", None),
            watchlist,
            inferencias=get(painel, "_inferencias", None),
        ),
    ]
    noticias_catalog = get(painel, "_noticias_catalog", None)
    if noticias_catalog is not None:
        fontes.append(FonteNoticias(catalog=noticias_catalog))
    guidance_service = get(painel, "_guidance_service", None)
    if guidance_service is not None:
        fontes.append(
            FonteGuidance(
                watchlist, guidance_service, get(painel, "_catalogo")
            )
        )
    fontes.append(
        performance_chat.FontePerformance(
            performance_chat.carregar_snapshot_performance(
                get(painel, "_performance_snapshot_provider", None)
            )
        )
    )
    caminhos = [
        *get(painel, "_caminhos_guidance")(watchlist),
        *get(painel, "_caminhos_titulos")(watchlist),
    ]
    tokens: list[tuple[str, str]] = []
    anexar_mapa_mental(
        fontes, caminhos, get(painel, "_mapa_mental", None), tokens
    )
    return MontarArvore(
        fontes, backend_lexical=get(painel, "_backend_lexical", None)
    ).montar(
        caminhos=caminhos, watchlist=watchlist, tokens_estado=tokens
    )


__all__ = ["montar_arvore_chat"]
