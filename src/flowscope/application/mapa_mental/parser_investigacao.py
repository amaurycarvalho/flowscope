"""Parsers das respostas do Questionador, do Respondedor e da triagem."""

from __future__ import annotations

from flowscope.application.mapa_mental.modelos import (
    PerguntaInvestigacao,
    RespostaInvestigacao,
)
from flowscope.application.mapa_mental.parser_base import (
    _enum,
    _evidencias,
    _lista,
    _texto,
    _texto_longo,
    extrair_json,
)
from flowscope.domain.mapa_mental import (
    Certeza,
    Classificacao,
    Evidencia,
    UnidadeInvestigacao,
    normalizar_id,
)

_DIMENSOES = frozenset(
    {
        "fatos",
        "impacto",
        "oportunidade_risco",
        "relacoes",
        "contexto",
        "perspectivas",
        "materialidade",
        "causal",
    }
)


def parse_triagem(texto: str) -> tuple[bool, str] | None:
    """Retorna a relevância e o motivo da triagem, ou ``None`` se inválida."""
    dados = extrair_json(texto)
    if not isinstance(dados, dict) or "relevante" not in dados:
        return None
    relevante = dados.get("relevante")
    if not isinstance(relevante, bool):
        return None
    return relevante, _texto(dados.get("motivo"))


def _pergunta_de_item(
    item: object, indice: int, vistos: set[str]
) -> PerguntaInvestigacao | None:
    """Retorna uma pergunta normalizada do item JSON."""
    if not isinstance(item, dict):
        return None
    pergunta = _texto(item.get("pergunta"))
    if not pergunta:
        return None
    ident = normalizar_id(_texto(item.get("id")) or f"q{indice}")
    if ident in vistos:
        ident = f"{ident}-{indice}"
    vistos.add(ident)
    dimensao = _texto(item.get("dimensao")).lower()
    return PerguntaInvestigacao(
        id=ident,
        dimensao=dimensao if dimensao in _DIMENSOES else "fatos",
        pergunta=pergunta,
        motivo=_texto(item.get("motivo")),
    )


def parse_perguntas(
    texto: str, maximo: int = 12
) -> list[PerguntaInvestigacao] | None:
    """Retorna as perguntas válidas do Questionador."""
    dados = extrair_json(texto)
    if not isinstance(dados, dict) or not isinstance(dados.get("perguntas"), list):
        return None
    vistas: set[str] = set()
    perguntas: list[PerguntaInvestigacao] = []
    for indice, item in enumerate(dados["perguntas"][:maximo], start=1):
        pergunta = _pergunta_de_item(item, indice, vistas)
        if pergunta is not None:
            perguntas.append(pergunta)
    return perguntas or None


def _resposta_de_item(
    item: object,
    perguntas_por_id: dict[str, PerguntaInvestigacao],
    perguntas_por_texto: dict[str, PerguntaInvestigacao],
) -> tuple[PerguntaInvestigacao, RespostaInvestigacao] | None:
    """Retorna pergunta e resposta validadas a partir de um item JSON."""
    if not isinstance(item, dict):
        return None
    ident = normalizar_id(_texto(item.get("pergunta_id")))
    pergunta_obj = perguntas_por_id.get(ident)
    if pergunta_obj is None:
        pergunta_obj = perguntas_por_texto.get(_texto(item.get("pergunta")))
    if pergunta_obj is None:
        return None
    resposta = _texto_longo(item.get("resposta"))
    if not resposta:
        return None
    perguntas = [
        _texto(q) for q in _lista(item.get("novas_perguntas")) if _texto(q)
    ]
    return pergunta_obj, RespostaInvestigacao(
        pergunta=pergunta_obj.pergunta,
        resposta=resposta,
        classificacao=_enum(
            item.get("classificacao"),
            Classificacao,
            Classificacao.INTERPRETACAO,
        ),
        certeza=_enum(item.get("certeza"), Certeza, Certeza.PROVAVEL),
        evidencias=(),
        lacunas=tuple(
            _texto(x) for x in _lista(item.get("lacunas")) if _texto(x)
        ),
        novas_perguntas=tuple(perguntas),
    )


def _resposta_convertida(
    item: object,
    perguntas_por_id: dict[str, PerguntaInvestigacao],
    perguntas_por_texto: dict[str, PerguntaInvestigacao],
    *,
    id_fonte: str,
    fontes_validas: set[str] | None,
    maximo_novas: int,
) -> RespostaInvestigacao | None:
    """Retorna a resposta convertida com evidências validadas e limite de novas perguntas."""
    convertido = _resposta_de_item(item, perguntas_por_id, perguntas_por_texto)
    if convertido is None:
        return None
    _, resposta = convertido
    evidencias = _evidencias(
        item.get("evidencias") if isinstance(item, dict) else None,
        fontes_validas,
    )
    if not evidencias and id_fonte and (
        fontes_validas is None or id_fonte in fontes_validas
    ):
        evidencias = (
            Evidencia(id_fonte=id_fonte, trecho=resposta.resposta[:200]),
        )
    return RespostaInvestigacao(
        pergunta=resposta.pergunta,
        resposta=resposta.resposta,
        classificacao=resposta.classificacao,
        certeza=resposta.certeza,
        evidencias=evidencias,
        lacunas=resposta.lacunas,
        novas_perguntas=resposta.novas_perguntas[:maximo_novas],
    )


def parse_respostas(
    texto: str,
    perguntas: list[PerguntaInvestigacao],
    *,
    id_fonte: str,
    hash_fonte: str,
    fontes_validas: set[str] | None,
    rodada: int = 1,
    maximo_novas_por_resposta: int = 4,
) -> list[RespostaInvestigacao] | None:
    """Retorna as respostas válidas do Respondedor com evidências rastreáveis."""
    del hash_fonte, rodada
    dados = extrair_json(texto)
    if not isinstance(dados, dict) or not isinstance(dados.get("respostas"), list):
        return None
    por_id = {p.id: p for p in perguntas}
    por_texto = {p.pergunta: p for p in perguntas}
    respostas: list[RespostaInvestigacao] = []
    for item in dados["respostas"]:
        resposta = _resposta_convertida(
            item,
            por_id,
            por_texto,
            id_fonte=id_fonte,
            fontes_validas=fontes_validas,
            maximo_novas=maximo_novas_por_resposta,
        )
        if resposta is not None:
            respostas.append(resposta)
    return respostas or None


def unidades_de_respostas(
    respostas: list[RespostaInvestigacao],
    *,
    id_fonte: str,
    hash_fonte: str,
    rodada: int = 1,
) -> tuple[UnidadeInvestigacao, ...]:
    """Retorna unidades persistíveis a partir das respostas."""
    return tuple(
        UnidadeInvestigacao(
            id=normalizar_id(
                f"{id_fonte}-{rodada}-{indice}-{resposta.pergunta[:40]}"
            ),
            id_fonte=id_fonte,
            hash_fonte=hash_fonte,
            pergunta=resposta.pergunta,
            resposta=resposta.resposta,
            classificacao=resposta.classificacao,
            certeza=resposta.certeza,
            evidencias=resposta.evidencias,
            lacunas=resposta.lacunas,
            novas_perguntas=resposta.novas_perguntas,
            rodada=rodada,
        )
        for indice, resposta in enumerate(respostas, start=1)
    )
