"""Operação de busca textual lexical sobre a árvore de conhecimento."""

from __future__ import annotations


def buscar_textual_arvore(
    arvore: object,
    caminho: str,
    consulta: str,
    *,
    limite: int | None = None,
    deslocamento: int = 0,
) -> dict:
    """Delega a busca lexical ao backend FTS injetado, se disponível."""
    from flowscope.application.chat.arvore import (
        MOTIVO_SEM_INDICE,
        ErroNavegacao,
        _escopo_textual_suportado,
    )

    base = arvore._exigir(caminho)
    if not _escopo_textual_suportado(base.caminho):
        raise ErroNavegacao(
            "caminho_invalido",
            base.caminho,
            "use um dos escopos: /, /documentos, /documentos/<ticker>, "
            "/noticias ou /noticias/<grupo>",
        )
    backend = arvore._backend_lexical
    if backend is None:
        raise ErroNavegacao(
            MOTIVO_SEM_INDICE,
            "índice textual indisponível",
            "use buscar(caminho, regex, em=[...]) ou obter(caminho)",
        )
    disponivel = getattr(backend, "disponivel", None)
    if callable(disponivel) and not disponivel():
        raise ErroNavegacao(
            MOTIVO_SEM_INDICE,
            "índice textual indisponível para a fonte ativa",
            "use buscar(caminho, regex, em=[...]) ou obter(caminho)",
        )
    try:
        return backend.buscar(
            base.caminho,
            consulta,
            limite=limite or 20,
            deslocamento=deslocamento,
            arvore=arvore,
        )
    except ErroNavegacao:
        raise
    except Exception as exc:
        motivo = getattr(exc, "motivo", None)
        if motivo is not None:
            raise ErroNavegacao(
                str(motivo),
                str(getattr(exc, "detalhe", "")),
                str(getattr(exc, "dica", "")),
            ) from exc
        raise ErroNavegacao(
            MOTIVO_SEM_INDICE,
            "falha ao consultar o índice textual",
            "use buscar(caminho, regex, em=[...]) ou obter(caminho)",
        ) from exc


__all__ = ["buscar_textual_arvore"]
