"""Testes dos prompts e parsers JSON do mapa mental."""

import json

from flowscope.application.mapa_mental.parser import (
    extrair_json,
    parse_consolidado,
    parse_perguntas,
    parse_respostas,
    parse_triagem,
)
from flowscope.application.mapa_mental.prompts import (
    PROMPT_VERSION,
    SYSTEM_PROMPT_CONSOLIDADOR,
    SYSTEM_PROMPT_QUESTIONADOR,
    SYSTEM_PROMPT_RESPONDEDOR,
    prompt_fonte,
)
from flowscope.domain.mapa_mental import FonteMapa, GrupoMapa, normalizar_id


def test_prompts_versionados_contem_orientacoes_e_nao_recomendam_compra_venda() -> None:
    assert PROMPT_VERSION == "3"
    for prompt in (
        SYSTEM_PROMPT_QUESTIONADOR,
        SYSTEM_PROMPT_RESPONDEDOR,
        SYSTEM_PROMPT_CONSOLIDADOR,
    ):
        assert "evidência" in prompt.lower() or "evidencia" in prompt.lower()
        assert "compra" in prompt.lower() and "venda" in prompt.lower()
        assert "JSON" in prompt
    assert "RCA" in SYSTEM_PROMPT_QUESTIONADOR
    assert "5 Whys" in SYSTEM_PROMPT_QUESTIONADOR
    assert "Ishikawa" in SYSTEM_PROMPT_QUESTIONADOR
    assert "A3" in SYSTEM_PROMPT_CONSOLIDADOR
    assert "classifique" in SYSTEM_PROMPT_RESPONDEDOR.lower()
    assert "ticker" in prompt_fonte("PETR4", type("F", (), {"tipo": "documento", "titulo": "T", "data": "2026", "id_fonte": "d1", "conteudo": "texto"})()).lower()


def test_extrair_json_aceita_cercado_cru_e_invalido() -> None:
    assert extrair_json('{"a": 1}') == {"a": 1}
    assert extrair_json('texto\n```json\n{"a": 2}\n```\nfim') == {"a": 2}
    assert extrair_json('pre {"a": 3} pos') == {"a": 3}
    assert extrair_json("sem json") is None
    assert extrair_json("") is None
    assert extrair_json("[1,2]") is None


def test_normalizar_id_e_parse_triagem() -> None:
    assert normalizar_id("Fato — Ação 1") == "fato-acao-1"
    assert parse_triagem('{"relevante": true, "motivo": "ok"}') == (True, "ok")
    assert parse_triagem('{"relevante": "sim"}') is None
    assert parse_triagem("texto") is None


def test_parse_perguntas_limita_e_normaliza() -> None:
    bruto = json.dumps(
        {
            "perguntas": [
                {"id": "Q 1", "dimensao": "impacto", "pergunta": "Impacto?"},
                {"id": "q-2", "dimensao": "desconhecida", "pergunta": "Outra?"},
                {"id": "vazia", "pergunta": ""},
            ]
        }
    )
    perguntas = parse_perguntas(bruto, maximo=1)
    assert perguntas is not None
    assert len(perguntas) == 1
    assert perguntas[0].id == "q-1"
    assert perguntas[0].dimensao == "impacto"
    perguntas2 = parse_perguntas(bruto, maximo=10)
    assert perguntas2 is not None
    assert perguntas2[1].dimensao == "fatos"
    assert parse_perguntas("{}") is None


def test_parse_respostas_mapeia_pergunta_e_filtra_evidencias() -> None:
    perguntas = parse_perguntas(
        '{"perguntas": [{"id": "q1", "dimensao": "fatos", "pergunta": "O que houve?"}]}'
    )
    assert perguntas is not None
    texto = json.dumps(
        {
            "respostas": [
                {
                    "pergunta_id": "q1",
                    "resposta": "Houve X.",
                    "classificacao": "fato_documentado",
                    "certeza": "confirmada",
                    "evidencias": [
                        {"id_fonte": "doc-1", "trecho": "X"},
                        {"id_fonte": "desconhecida", "trecho": "Y"},
                    ],
                    "lacunas": ["l1"],
                    "novas_perguntas": ["p1", "p2", "p3", "p4", "p5"],
                },
                {"pergunta_id": "nao-existe", "resposta": "Ignorar"},
            ]
        }
    )
    respostas = parse_respostas(
        texto,
        perguntas,
        id_fonte="doc-1",
        hash_fonte="h1",
        fontes_validas={"doc-1"},
    )
    assert respostas is not None
    assert len(respostas) == 1
    assert respostas[0].evidencias[0].id_fonte == "doc-1"
    assert len(respostas[0].evidencias) == 1
    assert len(respostas[0].novas_perguntas) == 4
    assert parse_respostas("{}", perguntas, id_fonte="doc-1", hash_fonte="h1", fontes_validas=None) is None


def test_parse_consolidado_valida_grupo_relacao_e_evidencias() -> None:
    fontes = (
        FonteMapa(
            chave="doc-1",
            tipo="documento",
            titulo="Fato",
            caminho="fato.pdf",
            data="2026-12-01",
            hash="h1",
        ),
    )
    base = {
        "elementos": [
            {
                "id": "E 1",
                "grupo": "fatos-relevantes",
                "titulo": "Fato",
                "texto": "Descrição do fato.",
                "classificacao": "fato_documentado",
                "confianca": 0.9,
                "materialidade": "alta",
                "horizonte": "imediato",
                "evidencias": [{"id_fonte": "doc-1", "trecho": "trecho"}],
            },
            {
                "id": "sem-fonte",
                "grupo": "riscos-e-ameacas",
                "titulo": "Risco",
                "texto": "Sem fonte.",
                "evidencias": [],
            },
            {
                "id": "grupo-invalido",
                "grupo": "nao-existe",
                "titulo": "X",
                "texto": "X",
                "evidencias": [{"id_fonte": "doc-1"}],
            },
        ],
        "relacoes": [
            {
                "id": "R 1",
                "origem_id": "E 1",
                "destino_id": "sem-fonte",
                "tipo": "causal",
                "descricao": "Invalida",
                "evidencias": [{"id_fonte": "doc-1"}],
            }
        ],
        "questoes_abertas": ["Q1?", "Q1?"],
    }
    mapa = parse_consolidado(
        json.dumps(base),
        ticker="PETR4",
        fontes=fontes,
        prompt_version="1",
        modelo="m",
        criado_em="2026-12-18",
        atualizado_em="2026-12-18",
    )
    assert mapa is not None
    assert [e.id for e in mapa.elementos] == ["e-1"]
    assert mapa.elementos[0].grupo is GrupoMapa.FATOS_RELEVANTES
    assert mapa.relacoes == ()
    assert mapa.questoes_abertas == ("Q1?",)
    assert (
        parse_consolidado(
            "{}",
            ticker="PETR4",
            fontes=fontes,
            prompt_version="1",
            modelo="m",
            criado_em="2026-12-18",
            atualizado_em="2026-12-18",
        )
        is None
    )


def test_parse_lote_perguntas_e_respostas_por_fonte() -> None:
    from flowscope.application.mapa_mental.parser import (
        parse_perguntas_lote,
        parse_respostas_lote,
    )

    perguntas = parse_perguntas_lote(
        json.dumps(
            {
                "fontes": [
                    {
                        "id_fonte": "a",
                        "perguntas": [{"id": "q1", "pergunta": "P?"}],
                    },
                    {
                        "id_fonte": "b",
                        "perguntas": [{"id": "q1", "pergunta": "Q?"}],
                    },
                    {"id_fonte": "fora", "perguntas": [{"id": "q1", "pergunta": "X?"}]},
                ]
            }
        ),
        {"a", "b"},
        10,
    )
    assert perguntas is not None and set(perguntas) == {"a", "b"}
    respostas = parse_respostas_lote(
        json.dumps(
            {
                "fontes": [
                    {
                        "id_fonte": "a",
                        "respostas": [
                            {
                                "pergunta_id": "q1",
                                "resposta": "R.",
                                "evidencias": [{"id_fonte": "a"}],
                            }
                        ],
                    },
                    {"id_fonte": "fora", "respostas": []},
                ]
            }
        ),
        perguntas,
        fontes_validas={"a", "b"},
    )
    assert respostas is not None and list(respostas) == ["a"]
    assert parse_perguntas_lote("{}", {"a"}, 10) is None
    assert parse_respostas_lote("{}", perguntas, fontes_validas=None) is None


def test_parse_consolidado_recupera_elementos_de_json_truncado() -> None:
    fontes = (
        FonteMapa(
            chave="doc-1",
            tipo="documento",
            titulo="Fato",
            caminho="fato.pdf",
            data="2026-12-01",
            hash="h1",
        ),
    )
    completo = {
        "elementos": [
            {
                "id": "e1",
                "grupo": "fatos-relevantes",
                "titulo": "Fato",
                "texto": "Descrição válida.",
                "evidencias": [{"id_fonte": "doc-1", "trecho": "trecho"}],
            }
        ]
    }
    texto = json.dumps(completo)
    truncado = texto[:-2] + ', {"id": "e2", "grupo": "riscos-e-ameacas", "titulo": "Cortado'
    mapa = parse_consolidado(
        truncado,
        ticker="PETR4",
        fontes=fontes,
        prompt_version="3",
        modelo="m",
        criado_em="2026-12-18",
        atualizado_em="2026-12-18",
    )
    assert mapa is not None
    assert [e.id for e in mapa.elementos] == ["e1"]
