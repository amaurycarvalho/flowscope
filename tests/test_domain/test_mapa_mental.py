"""Testes do domínio do mapa mental."""

from flowscope.domain.mapa_mental import (
    Certeza,
    Classificacao,
    ElementoMapa,
    Evidencia,
    EvolucaoMapa,
    FonteMapa,
    GrupoMapa,
    Horizonte,
    MapaMental,
    Materialidade,
    RelacaoMapa,
    TipoRelacao,
    derivar_arvore,
    normalizar_id,
    renderizar_markdown,
    rotulo_grupo,
    validar_mapa,
)


def _evidencia(fonte: str = "doc-1") -> Evidencia:
    return Evidencia(
        id_fonte=fonte,
        tipo_fonte="documento",
        titulo="Fato Relevante",
        caminho_ou_url="bdr/PETR4/2026/12/fato.pdf",
        data="2026-12-01",
        trecho="A companhia anunciou investimento.",
    )


def _elemento(
    ident: str = "elemento-1",
    grupo: GrupoMapa = GrupoMapa.FATOS_RELEVANTES,
    evidencias: tuple[Evidencia, ...] | None = None,
) -> ElementoMapa:
    return ElementoMapa(
        id=ident,
        grupo=grupo,
        titulo="Investimento anunciado",
        texto="Investimento relevante aprovado.",
        classificacao=Classificacao.FATO_DOCUMENTADO,
        confianca=0.8,
        materialidade=Materialidade.ALTA,
        horizonte=Horizonte.IMEDIATO,
        premissas=("Aprovação do conselho",),
        condicoes_invalidacao=("Cancelamento do projeto",),
        evidencias=(_evidencia(),) if evidencias is None else evidencias,
    )


def test_enums_e_rotulos_dos_grupos() -> None:
    assert len(GrupoMapa.valores()) == 9
    assert rotulo_grupo(GrupoMapa.EMPRESA_E_CONTEXTO) == "Empresa e contexto"
    assert rotulo_grupo(GrupoMapa.ANALISE_SWOT) == "Análise SWOT"
    assert normalizar_id("Fato Relevante — 15/07/2026") == "fato-relevante-15-07-2026"
    assert normalizar_id("!!!") == "item"


def test_validar_mapa_descarta_elemento_sem_evidencia_e_relacao_invalida() -> None:
    valido = _elemento("valido")
    sem_evidencia = _elemento("sem-evidencia", evidencias=())
    relacao_valida = RelacaoMapa(
        id="r1",
        origem_id="valido",
        destino_id="valido",
        tipo=TipoRelacao.CAUSAL,
        descricao="Causa",
        certeza=Certeza.PROVAVEL,
        evidencias=(_evidencia(),),
    )
    relacao_invalida = RelacaoMapa(
        id="r2",
        origem_id="valido",
        destino_id="ausente",
        descricao="Inválida",
        evidencias=(_evidencia(),),
    )
    mapa = validar_mapa(
        MapaMental(
            ticker=" petr4 ",
            elementos=(valido, sem_evidencia, valido),
            relacoes=(relacao_valida, relacao_invalida),
            questoes_abertas=("Qual o impacto?", "Qual o impacto?", ""),
        ),
        fontes_validas={"doc-1"},
    )
    assert mapa.ticker == "PETR4"
    assert [e.id for e in mapa.elementos] == ["valido"]
    assert [r.id for r in mapa.relacoes] == ["r1"]
    assert mapa.questoes_abertas == ("Qual o impacto?",)


def test_validar_mapa_descarta_evidencia_de_fonte_inexistente() -> None:
    mapa = validar_mapa(
        MapaMental(
            ticker="PETR4",
            elementos=(_elemento("a", evidencias=(_evidencia("outra"),)),),
        ),
        fontes_validas={"doc-1"},
    )
    assert mapa.elementos == ()


def test_validar_mapa_normaliza_confianca_e_ordena_por_grupo() -> None:
    alto = _elemento("b", GrupoMapa.RISCOS_E_AMEACAS)
    baixo = _elemento("a", GrupoMapa.EMPRESA_E_CONTEXTO)
    mapa = validar_mapa(
        MapaMental(
            ticker="PETR4",
            elementos=(
                ElementoMapa(
                    id="b",
                    grupo=GrupoMapa.RISCOS_E_AMEACAS,
                    titulo="Risco",
                    texto="Texto",
                    confianca=2.0,
                    evidencias=(_evidencia(),),
                ),
                baixo,
                alto,
            ),
        )
    )
    assert [e.id for e in mapa.elementos] == ["a", "b"]
    assert mapa.elementos[1].confianca == 1.0


def test_derivar_arvore_inclui_grupos_vazios_e_detalhes() -> None:
    mapa = validar_mapa(
        MapaMental(
            ticker="PETR4",
            elementos=(
                _elemento("fato"),
                _elemento("risco", GrupoMapa.RISCOS_E_AMEACAS),
            ),
            relacoes=(
                RelacaoMapa(
                    id="r1",
                    origem_id="fato",
                    destino_id="risco",
                    tipo=TipoRelacao.INFLUENCIA,
                    descricao="Pode elevar risco",
                    evidencias=(_evidencia(),),
                ),
            ),
        )
    )
    arvore = derivar_arvore(mapa)
    assert arvore.rotulo == "PETR4"
    assert [filho.rotulo for filho in arvore.filhos] == [
        rotulo_grupo(grupo) for grupo in GrupoMapa.valores()
    ]
    grupo_fato = arvore.filhos[1]
    assert grupo_fato.rotulo == "Fatos relevantes"
    elemento = grupo_fato.filhos[0]
    assert elemento.tags == ("fato_documentado", "alta-materialidade")
    assert elemento.filhos == ()
    assert not any(
        filho.rotulo in {"Descrição", "Premissas", "Evidências", "Conexões"}
        for filho in elemento.filhos
    )
    assert elemento.detalhe.startswith("### Investimento anunciado")
    assert "Descrição:" in elemento.detalhe
    assert "Investimento relevante aprovado." in elemento.detalhe
    assert "Premissas:" in elemento.detalhe
    assert "Evidências:" in elemento.detalhe
    assert "Conexões:" in elemento.detalhe
    assert "→ risco" in elemento.detalhe
    assert grupo_fato.detalhe.startswith("## Fatos relevantes")
    assert "### Investimento anunciado" in grupo_fato.detalhe
    assert "_Sem elementos._" in arvore.filhos[0].detalhe
    assert arvore.detalhe == renderizar_markdown(mapa)


def test_renderizar_markdown_e_deterministico_e_contem_secoes() -> None:
    mapa = validar_mapa(
        MapaMental(
            ticker="PETR4",
            modelo="modelo-x",
            atualizado_em="2026-12-18T10:00:00",
            fontes=(
                FonteMapa(
                    chave="doc-1",
                    tipo="documento",
                    titulo="Fato",
                    caminho="fato.pdf",
                    data="2026-12-01",
                    hash="abc",
                ),
            ),
            elementos=(
                _elemento("fato"),
                _elemento("risco", GrupoMapa.RISCOS_E_AMEACAS),
            ),
            relacoes=(
                RelacaoMapa(
                    id="r1",
                    origem_id="fato",
                    destino_id="risco",
                    tipo=TipoRelacao.CAUSAL,
                    descricao="Eleva risco",
                    evidencias=(_evidencia(),),
                ),
            ),
            questoes_abertas=("Qual o impacto futuro?",),
            evolucao=(
                EvolucaoMapa(
                    data="2026-12-18",
                    elemento_id="fato",
                    interpretacao_anterior="Antes",
                    nova_evidencia="Agora",
                    motivo="Nova fonte",
                ),
            ),
        )
    )
    md = renderizar_markdown(mapa)
    assert md == renderizar_markdown(mapa)
    assert "# Mapa Mental — PETR4" in md
    assert "## Fatos relevantes" in md
    assert "## Riscos e ameaças" in md
    assert "## Análise SWOT" in md
    assert "Classificação: fato_documentado" in md
    assert "Evidências:" in md
    assert "Relações" in md
    assert "fato → risco" in md
    assert "Qual o impacto futuro?" in md
    assert "Nova fonte" in md
