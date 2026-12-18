"""Serializadores JSON dos itens internos do mapa mental."""

from __future__ import annotations

from flowscope.domain.mapa_mental import (
    Certeza,
    Classificacao,
    ElementoMapa,
    EvolucaoMapa,
    FonteMapa,
    GrupoMapa,
    Horizonte,
    Materialidade,
    RelacaoMapa,
    TipoRelacao,
    TriagemNoticia,
    UnidadeInvestigacao,
)
from flowscope.infrastructure.mind_map_codec_base import (
    _enum,
    _evidencia_para_dict,
    _evidencias_de_lista,
    _float,
    _lista_textos,
    _texto,
)


def _fonte_para_dict(fonte: FonteMapa) -> dict:
    """Serializa uma fonte processada."""
    return {
        "chave": fonte.chave,
        "tipo": fonte.tipo,
        "titulo": fonte.titulo,
        "caminho": fonte.caminho,
        "data": fonte.data,
        "hash": fonte.hash,
        "processado_em": fonte.processado_em,
    }


def _fonte_de_dict(chave: object, dados: object) -> FonteMapa | None:
    """Reconstrói uma fonte processada do dicionário."""
    if not isinstance(chave, str) or not chave or not isinstance(dados, dict):
        return None
    return FonteMapa(
        chave=chave,
        tipo=_texto(dados.get("tipo")),
        titulo=_texto(dados.get("titulo")),
        caminho=_texto(dados.get("caminho")),
        data=_texto(dados.get("data")),
        hash=_texto(dados.get("hash")),
        processado_em=_texto(dados.get("processado_em")),
    )


def _fontes_para_dict(fontes: tuple[FonteMapa, ...]) -> dict:
    """Serializa as fontes indexadas pela chave."""
    return {fonte.chave: _fonte_para_dict(fonte) for fonte in fontes}


def _fontes_de_dict(dados: object) -> tuple[FonteMapa, ...]:
    """Reconstrói as fontes processadas da lista JSON."""
    if isinstance(dados, dict):
        itens = [
            _fonte_de_dict(chave, valor) for chave, valor in dados.items()
        ]
    elif isinstance(dados, list):
        itens = [
            _fonte_de_dict(item.get("chave"), item)
            for item in dados
            if isinstance(item, dict)
        ]
    else:
        itens = []
    return tuple(item for item in itens if item is not None)


def _triagem_para_dict(item: TriagemNoticia) -> dict:
    """Serializa uma triagem de notícia."""
    return {
        "hash_noticia": item.hash_noticia,
        "relevante": item.relevante,
        "motivo": item.motivo,
        "triado_em": item.triado_em,
        "prompt_version": item.prompt_version,
        "modelo": item.modelo,
    }


def _triagem_de_dict(chave: object, dados: object) -> TriagemNoticia | None:
    """Reconstrói uma triagem de notícia."""
    if not isinstance(chave, str) or not chave or not isinstance(dados, dict):
        return None
    return TriagemNoticia(
        hash_noticia=chave,
        relevante=bool(dados.get("relevante")),
        motivo=_texto(dados.get("motivo")),
        triado_em=_texto(dados.get("triado_em")),
        prompt_version=_texto(dados.get("prompt_version")),
        modelo=_texto(dados.get("modelo")),
    )


def _triagens_de_dict(dados: object) -> tuple[TriagemNoticia, ...]:
    """Reconstrói as triagens de notícias de um dicionário."""
    if not isinstance(dados, dict):
        return ()
    itens = [_triagem_de_dict(chave, valor) for chave, valor in dados.items()]
    return tuple(item for item in itens if item is not None)


def _unidade_para_dict(unidade: UnidadeInvestigacao) -> dict:
    """Serializa uma unidade de investigação."""
    return {
        "id": unidade.id,
        "id_fonte": unidade.id_fonte,
        "hash_fonte": unidade.hash_fonte,
        "pergunta": unidade.pergunta,
        "resposta": unidade.resposta,
        "classificacao": unidade.classificacao.value,
        "certeza": unidade.certeza.value,
        "evidencias": [_evidencia_para_dict(e) for e in unidade.evidencias],
        "lacunas": list(unidade.lacunas),
        "novas_perguntas": list(unidade.novas_perguntas),
        "rodada": unidade.rodada,
    }


def _unidade_de_dict(dados: object) -> UnidadeInvestigacao | None:
    """Reconstrói uma unidade de investigação."""
    if not isinstance(dados, dict):
        return None
    pergunta = _texto(dados.get("pergunta")).strip()
    if not pergunta:
        return None
    return UnidadeInvestigacao(
        id=_texto(dados.get("id")),
        id_fonte=_texto(dados.get("id_fonte")),
        hash_fonte=_texto(dados.get("hash_fonte")),
        pergunta=pergunta,
        resposta=_texto(dados.get("resposta")),
        classificacao=_enum(
            dados.get("classificacao"),
            Classificacao,
            Classificacao.INTERPRETACAO,
        ),
        certeza=_enum(
            dados.get("certeza"), Certeza, Certeza.PROVAVEL
        ),
        evidencias=_evidencias_de_lista(dados.get("evidencias")),
        lacunas=_lista_textos(dados.get("lacunas")),
        novas_perguntas=_lista_textos(dados.get("novas_perguntas")),
        rodada=int(dados.get("rodada") or 1),
    )


def _elemento_para_dict(elemento: ElementoMapa) -> dict:
    """Serializa um elemento do mapa."""
    return {
        "id": elemento.id,
        "grupo": elemento.grupo.value,
        "subgrupo": elemento.subgrupo,
        "titulo": elemento.titulo,
        "texto": elemento.texto,
        "classificacao": elemento.classificacao.value,
        "confianca": elemento.confianca,
        "materialidade": elemento.materialidade.value,
        "horizonte": elemento.horizonte.value,
        "evidencias": [_evidencia_para_dict(e) for e in elemento.evidencias],
        "premissas": list(elemento.premissas),
        "condicoes_invalidacao": list(elemento.condicoes_invalidacao),
        "tags": list(elemento.tags),
        "atualizado_em": elemento.atualizado_em,
    }


def _elemento_de_dict(dados: object) -> ElementoMapa | None:
    """Reconstrói um elemento do mapa."""
    if not isinstance(dados, dict):
        return None
    ident = _texto(dados.get("id")).strip()
    grupo = _enum(dados.get("grupo"), GrupoMapa, None)
    if not ident or grupo is None:
        return None
    return ElementoMapa(
        id=ident,
        grupo=grupo,
        subgrupo=_texto(dados.get("subgrupo")),
        titulo=_texto(dados.get("titulo")),
        texto=_texto(dados.get("texto")),
        classificacao=_enum(
            dados.get("classificacao"),
            Classificacao,
            Classificacao.INTERPRETACAO,
        ),
        confianca=_float(dados.get("confianca"), 0.5),
        materialidade=_enum(
            dados.get("materialidade"), Materialidade, Materialidade.MEDIA
        ),
        horizonte=_enum(
            dados.get("horizonte"), Horizonte, Horizonte.MEDIO_PRAZO
        ),
        evidencias=_evidencias_de_lista(dados.get("evidencias")),
        premissas=_lista_textos(dados.get("premissas")),
        condicoes_invalidacao=_lista_textos(
            dados.get("condicoes_invalidacao")
        ),
        tags=_lista_textos(dados.get("tags")),
        atualizado_em=_texto(dados.get("atualizado_em")),
    )


def _relacao_para_dict(relacao: RelacaoMapa) -> dict:
    """Serializa uma relação entre elementos."""
    return {
        "id": relacao.id,
        "origem_id": relacao.origem_id,
        "destino_id": relacao.destino_id,
        "tipo": relacao.tipo.value,
        "sentido": relacao.sentido,
        "descricao": relacao.descricao,
        "certeza": relacao.certeza.value,
        "evidencias": [_evidencia_para_dict(e) for e in relacao.evidencias],
    }


def _relacao_de_dict(dados: object) -> RelacaoMapa | None:
    """Reconstrói uma relação entre elementos."""
    if not isinstance(dados, dict):
        return None
    ident = _texto(dados.get("id")).strip()
    origem = _texto(dados.get("origem_id")).strip()
    destino = _texto(dados.get("destino_id")).strip()
    if not ident or not origem or not destino:
        return None
    return RelacaoMapa(
        id=ident,
        origem_id=origem,
        destino_id=destino,
        tipo=_enum(dados.get("tipo"), TipoRelacao, TipoRelacao.ASSOCIACAO),
        sentido=_texto(dados.get("sentido")),
        descricao=_texto(dados.get("descricao")),
        certeza=_enum(dados.get("certeza"), Certeza, Certeza.HIPOTETICA),
        evidencias=_evidencias_de_lista(dados.get("evidencias")),
    )


def _evolucao_para_dict(item: EvolucaoMapa) -> dict:
    """Serializa um registro de evolução."""
    return {
        "data": item.data,
        "elemento_id": item.elemento_id,
        "interpretacao_anterior": item.interpretacao_anterior,
        "nova_evidencia": item.nova_evidencia,
        "motivo": item.motivo,
    }


def _evolucao_de_dict(dados: object) -> EvolucaoMapa | None:
    """Reconstrói um registro de evolução."""
    if not isinstance(dados, dict):
        return None
    elemento_id = _texto(dados.get("elemento_id")).strip()
    if not elemento_id:
        return None
    return EvolucaoMapa(
        data=_texto(dados.get("data")),
        elemento_id=elemento_id,
        interpretacao_anterior=_texto(dados.get("interpretacao_anterior")),
        nova_evidencia=_texto(dados.get("nova_evidencia")),
        motivo=_texto(dados.get("motivo")),
    )
