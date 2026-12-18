"""Parser da consolidação do mapa mental pelo Consolidador."""

from __future__ import annotations

from flowscope.application.mapa_mental.parser_base import (
    _enum,
    _evidencias,
    _lista,
    _texto,
    _texto_longo,
    extrair_json,
    extrair_lista_parcial,
)
from flowscope.domain.mapa_mental import (
    Certeza,
    Classificacao,
    ElementoMapa,
    EvolucaoMapa,
    FonteMapa,
    GrupoMapa,
    Horizonte,
    MapaMental,
    Materialidade,
    RelacaoMapa,
    TipoRelacao,
    TriagemNoticia,
    UnidadeInvestigacao,
    normalizar_id,
    validar_mapa,
)


def _confianca(valor: object) -> float:
    """Retorna o valor de confiança normalizado para [0, 1]."""
    if isinstance(valor, (int, float)) and not isinstance(valor, bool):
        return min(max(float(valor), 0.0), 1.0)
    return 0.5


def _textos_de_lista(valor: object) -> tuple[str, ...]:
    """Retorna textos limpos de uma lista JSON."""
    return tuple(_texto(x) for x in _lista(valor) if _texto(x))


def _elemento_de_dados(
    item: object, indice: int, fontes_validas: set[str] | None
) -> ElementoMapa | None:
    """Retorna um elemento validado a partir de um item JSON."""
    if not isinstance(item, dict):
        return None
    ident = normalizar_id(_texto(item.get("id")) or f"e{indice}")
    grupo = _enum(item.get("grupo"), GrupoMapa, None)
    titulo = _texto(item.get("titulo"))
    texto = _texto_longo(item.get("texto"))
    evidencias = _evidencias(item.get("evidencias"), fontes_validas)
    if grupo is None or not titulo or not texto or not evidencias:
        return None
    return ElementoMapa(
        id=ident,
        grupo=grupo,
        subgrupo=_texto(item.get("subgrupo")),
        titulo=titulo,
        texto=texto,
        classificacao=_enum(
            item.get("classificacao"),
            Classificacao,
            Classificacao.INTERPRETACAO,
        ),
        confianca=_confianca(item.get("confianca")),
        materialidade=_enum(
            item.get("materialidade"), Materialidade, Materialidade.MEDIA
        ),
        horizonte=_enum(
            item.get("horizonte"), Horizonte, Horizonte.MEDIO_PRAZO
        ),
        evidencias=evidencias,
        premissas=_textos_de_lista(item.get("premissas")),
        condicoes_invalidacao=_textos_de_lista(
            item.get("condicoes_invalidacao")
        ),
        tags=_textos_de_lista(item.get("tags")),
    )


def _elementos_de_dados(
    itens: object, fontes_validas: set[str] | None
) -> tuple[ElementoMapa, ...]:
    """Retorna elementos do mapa válidos da resposta do Consolidador."""
    resultado: list[ElementoMapa] = []
    for indice, item in enumerate(_lista(itens), start=1):
        elemento = _elemento_de_dados(item, indice, fontes_validas)
        if elemento is not None:
            resultado.append(elemento)
    return tuple(resultado)


def _relacao_de_dados(
    item: object, indice: int, fontes_validas: set[str] | None
) -> RelacaoMapa | None:
    """Retorna uma relação validada a partir de um item JSON."""
    if not isinstance(item, dict):
        return None
    origem = normalizar_id(_texto(item.get("origem_id")))
    destino = normalizar_id(_texto(item.get("destino_id")))
    if not origem or not destino:
        return None
    evidencias = _evidencias(item.get("evidencias"), fontes_validas)
    if not evidencias:
        return None
    return RelacaoMapa(
        id=normalizar_id(_texto(item.get("id")) or f"r{indice}"),
        origem_id=origem,
        destino_id=destino,
        tipo=_enum(item.get("tipo"), TipoRelacao, TipoRelacao.ASSOCIACAO),
        sentido=_texto(item.get("sentido")),
        descricao=_texto(item.get("descricao")),
        certeza=_enum(item.get("certeza"), Certeza, Certeza.HIPOTETICA),
        evidencias=evidencias,
    )


def _relacoes_de_dados(
    itens: object, fontes_validas: set[str] | None
) -> tuple[RelacaoMapa, ...]:
    """Retorna relações do mapa válidas da resposta do Consolidador."""
    resultado: list[RelacaoMapa] = []
    for indice, item in enumerate(_lista(itens), start=1):
        relacao = _relacao_de_dados(item, indice, fontes_validas)
        if relacao is not None:
            resultado.append(relacao)
    return tuple(resultado)


def _evolucao_de_dados(
    itens: object, atualizado_em: str
) -> tuple[EvolucaoMapa, ...]:
    """Retorna registros de evolução a partir da resposta do Consolidador."""
    resultado: list[EvolucaoMapa] = []
    for item in _lista(itens):
        if not isinstance(item, dict):
            continue
        elemento_id = normalizar_id(_texto(item.get("elemento_id")))
        if not elemento_id:
            continue
        resultado.append(
            EvolucaoMapa(
                data=_texto(item.get("data")) or atualizado_em,
                elemento_id=elemento_id,
                interpretacao_anterior=_texto(
                    item.get("interpretacao_anterior")
                ),
                nova_evidencia=_texto(item.get("nova_evidencia")),
                motivo=_texto(item.get("motivo")),
            )
        )
    return tuple(resultado)


def parse_consolidado(
    texto: str,
    *,
    ticker: str,
    fontes: tuple[FonteMapa, ...],
    triagem: tuple[TriagemNoticia, ...] = (),
    investigacao: tuple[UnidadeInvestigacao, ...] = (),
    prompt_version: str,
    modelo: str,
    criado_em: str,
    atualizado_em: str,
) -> MapaMental | None:
    """Retorna o mapa validado da consolidação do Consolidador."""
    dados = extrair_json(texto)
    if not isinstance(dados, dict) or not isinstance(dados.get("elementos"), list):
        elementos = extrair_lista_parcial(texto, "elementos")
        if not elementos:
            return None
        dados = {
            "elementos": elementos,
            "relacoes": extrair_lista_parcial(texto, "relacoes"),
        }
    fontes_validas = {fonte.chave for fonte in fontes}
    mapa = MapaMental(
        ticker=ticker,
        prompt_version=prompt_version,
        modelo=modelo,
        criado_em=criado_em,
        atualizado_em=atualizado_em,
        fontes=fontes,
        triagem_noticias=triagem,
        investigacao=investigacao,
        elementos=_elementos_de_dados(
            dados.get("elementos"), fontes_validas
        ),
        relacoes=_relacoes_de_dados(dados.get("relacoes"), fontes_validas),
        questoes_abertas=_textos_de_lista(dados.get("questoes_abertas")),
        evolucao=_evolucao_de_dados(dados.get("evolucao"), atualizado_em),
    )
    validado = validar_mapa(mapa, fontes_validas)
    return validado if validado.elementos else None
