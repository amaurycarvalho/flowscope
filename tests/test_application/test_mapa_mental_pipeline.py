"""Testes do pipeline incremental dos três analistas."""

import json
from pathlib import Path

import pytest

from flowscope.application.cancellation import CancellationToken
from flowscope.application.mapa_mental.atualizar import AtualizarMapaMentalUseCase
from flowscope.application.mapa_mental.fontes import ColetorFontesMapa
from flowscope.application.mapa_mental.modelos import FonteColetada, StatusMapa
from flowscope.domain.llm import LLMResposta
from flowscope.domain.mapa_mental import (
    ElementoMapa,
    Evidencia,
    FonteMapa,
    GrupoMapa,
    MapaMental,
)


class _LLMSequencial:
    def __init__(self, respostas: dict[str, list[str]] | None = None) -> None:
        self.respostas = {k: list(v) for k, v in (respostas or {}).items()}
        self.chamadas: list[str] = []
        self.erro: Exception | None = None

    def complete(self, messages: list[dict], system_prompt: str | None = None) -> LLMResposta:
        prompt = system_prompt or ""
        if self.erro is not None:
            self.chamadas.append("erro")
            raise self.erro
        if "triagem" in prompt.lower():
            chave = "triagem"
        elif "Consolidador" in prompt:
            chave = "consolidador"
        elif "Respondedor" in prompt:
            chave = "respondedor"
        elif "Questionador" in prompt:
            chave = "questionador"
        else:
            chave = "outro"
        self.chamadas.append(chave)
        fila = self.respostas.get(chave, [])
        if fila:
            return LLMResposta(texto=fila.pop(0))
        return LLMResposta(texto=self._padrao(chave))

    @staticmethod
    def _padrao(chave: str) -> str:
        if chave == "triagem":
            return '{"relevante": true, "motivo": "relacionada"}'
        if chave == "questionador":
            return json.dumps(
                {
                    "perguntas": [
                        {"id": "q1", "dimensao": "fatos", "pergunta": "O que houve?"}
                    ]
                }
            )
        if chave == "respondedor":
            return json.dumps(
                {
                    "respostas": [
                        {
                            "pergunta_id": "q1",
                            "resposta": "Houve um fato relevante.",
                            "classificacao": "fato_documentado",
                            "certeza": "confirmada",
                            "evidencias": [{"id_fonte": "doc-1", "trecho": "fato"}],
                        }
                    ]
                }
            )
        return json.dumps(
            {
                "elementos": [
                    {
                        "id": "e1",
                        "grupo": "fatos-relevantes",
                        "titulo": "Fato relevante",
                        "texto": "Descrição do fato.",
                        "classificacao": "fato_documentado",
                        "confianca": 0.8,
                        "materialidade": "alta",
                        "horizonte": "imediato",
                        "evidencias": [{"id_fonte": "doc-1", "trecho": "fato"}],
                    }
                ],
                "relacoes": [],
                "questoes_abertas": ["Qual o impacto?"],
            }
        )


class _ColetorFake:
    def __init__(self, documentos: list[FonteColetada], noticias: list[FonteColetada] | None = None) -> None:
        self.documentos = list(documentos)
        self.noticias = list(noticias or [])

    def coletar_documentos(self, ticker: str, progress=None) -> list[FonteColetada]:
        return list(self.documentos)

    def coletar_noticias_candidatas(self, ticker: str, progress=None) -> list[FonteColetada]:
        return list(self.noticias)


class _StoreFake:
    def __init__(self) -> None:
        self.mapas: dict[str, MapaMental] = {}
        self.salvos: list[MapaMental] = []

    def obter(self, ticker: str) -> MapaMental | None:
        return self.mapas.get(ticker)

    def salvar(self, mapa: MapaMental) -> None:
        self.mapas[mapa.ticker] = mapa
        self.salvos.append(mapa)

    def tickers(self) -> list[str]:
        return sorted(self.mapas)

    def paths(self) -> list[Path]:
        return []

    def caminho(self, ticker: str) -> Path:
        return Path(f"{ticker}.json")


def _fonte(chave: str = "doc-1", hash_: str = "h1", conteudo: str = "Fato relevante.") -> FonteColetada:
    return FonteColetada(
        chave=chave,
        tipo="documento",
        titulo="Fato",
        caminho=f"/{chave}.pdf",
        data="2026-12-01",
        hash=hash_,
        conteudo=conteudo,
    )


def _use(
    store: _StoreFake,
    coletor: _ColetorFake,
    llm: _LLMSequencial,
    **kwargs: object,
) -> AtualizarMapaMentalUseCase:
    return AtualizarMapaMentalUseCase(
        store,
        ColetorFontesMapa() if False else coletor,  # type: ignore[arg-type]
        llm_factory=lambda: llm,
        llm_available=lambda: True,
        clock=lambda: "2026-12-18T10:00:00",
        **kwargs,
    )


def test_primeira_geracao_persiste_mapa_e_reporta_fases() -> None:
    store, coletor = _StoreFake(), _ColetorFake([_fonte()])
    llm = _LLMSequencial()
    fases: list[str] = []
    resultado = _use(store, coletor, llm).atualizar("petr4", progress=fases.append)
    assert resultado.status is StatusMapa.ATUALIZADO
    assert resultado.mapa is not None
    assert resultado.mapa.ticker == "PETR4"
    assert resultado.mapa.elementos[0].evidencias[0].id_fonte == "doc-1"
    assert store.salvos == [resultado.mapa]
    assert any("Coletando" in fase for fase in fases)
    assert any("Investigando" in fase for fase in fases)
    assert any("Consolidando" in fase for fase in fases)
    assert llm.chamadas == ["questionador", "respondedor", "consolidador"]


def test_sem_fontes_nao_gera_mapa() -> None:
    store, coletor = _StoreFake(), _ColetorFake([])
    llm = _LLMSequencial()
    resultado = _use(store, coletor, llm).atualizar("PETR4")
    assert resultado.status is StatusMapa.SEM_FONTES
    assert store.salvos == []
    assert llm.chamadas == []


def test_sem_ia_retorna_sem_ia_sem_alterar_cache() -> None:
    store, coletor = _StoreFake(), _ColetorFake([_fonte()])
    anterior = MapaMental(ticker="PETR4", modelo="m")
    store.mapas["PETR4"] = anterior
    uso = AtualizarMapaMentalUseCase(
        store,
        coletor,  # type: ignore[arg-type]
        llm_available=lambda: False,
    )
    resultado = uso.atualizar("PETR4")
    assert resultado.status is StatusMapa.SEM_IA
    assert store.salvos == []
    assert store.mapas["PETR4"] == anterior


def test_nada_mudou_retorna_ja_atualizado_sem_chamar_ia() -> None:
    store, coletor = _StoreFake(), _ColetorFake([_fonte()])
    llm = _LLMSequencial()
    uso = _use(store, coletor, llm)
    assert uso.atualizar("PETR4").status is StatusMapa.ATUALIZADO
    llm.chamadas.clear()
    resultado = uso.atualizar("PETR4")
    assert resultado.status is StatusMapa.JA_ATUALIZADO
    assert llm.chamadas == []
    assert len(store.salvos) == 1


def test_fonte_nova_e_incremental() -> None:
    store, coletor = _StoreFake(), _ColetorFake([_fonte()])
    llm = _LLMSequencial(
        {
            "respondedor": [
                json.dumps(
                    {
                        "respostas": [
                            {
                                "pergunta_id": "q1",
                                "resposta": "Houve fato.",
                                "evidencias": [{"id_fonte": "doc-1"}],
                            }
                        ]
                    }
                ),
                json.dumps(
                    {
                        "respostas": [
                            {
                                "pergunta_id": "q1",
                                "resposta": "Novo fato.",
                                "evidencias": [{"id_fonte": "doc-2"}],
                            }
                        ]
                    }
                ),
            ],
            "consolidador": [
                json.dumps(
                    {
                        "elementos": [
                            {
                                "id": "e1",
                                "grupo": "fatos-relevantes",
                                "titulo": "Fato 1",
                                "texto": "Descrição 1",
                                "evidencias": [{"id_fonte": "doc-1"}],
                            }
                        ]
                    }
                ),
                json.dumps(
                    {
                        "elementos": [
                            {
                                "id": "e1",
                                "grupo": "fatos-relevantes",
                                "titulo": "Fato 1",
                                "texto": "Descrição 1",
                                "evidencias": [{"id_fonte": "doc-1"}],
                            },
                            {
                                "id": "e2",
                                "grupo": "fatos-relevantes",
                                "titulo": "Fato 2",
                                "texto": "Descrição 2",
                                "evidencias": [{"id_fonte": "doc-2"}],
                            },
                        ]
                    }
                ),
            ],
        }
    )
    uso = _use(store, coletor, llm)
    assert uso.atualizar("PETR4").status is StatusMapa.ATUALIZADO
    coletor.documentos.append(_fonte("doc-2", "h2", "Outro fato."))
    llm.chamadas.clear()
    resultado = uso.atualizar("PETR4")
    assert resultado.status is StatusMapa.ATUALIZADO
    assert len(resultado.mapa.fontes) == 2
    assert resultado.mapa.fontes[0].processado_em == "2026-12-18T10:00:00"
    assert resultado.mapa.elementos[0].id == "e1"
    assert resultado.mapa.elementos[1].id == "e2"
    # Apenas a fonte nova deve gerar questionador + respondedor.
    assert llm.chamadas.count("questionador") == 1


def test_mudanca_de_modelo_em_atualizacao_explicita_reprocessa_tudo() -> None:
    store, coletor = _StoreFake(), _ColetorFake([_fonte()])
    anterior = MapaMental(
        ticker="PETR4",
        modelo="antigo",
        prompt_version="1",
        fontes=(
            FonteMapa(
                chave="doc-1",
                tipo="documento",
                titulo="Fato",
                caminho="/doc-1.pdf",
                data="2026-12-01",
                hash="h1",
            ),
        ),
        elementos=(
            ElementoMapa(
                id="e1",
                grupo=GrupoMapa.FATOS_RELEVANTES,
                titulo="Fato",
                texto="Texto",
                evidencias=(Evidencia(id_fonte="doc-1"),),
            ),
        ),
    )
    store.mapas["PETR4"] = anterior
    llm = _LLMSequencial()
    llm.modelo = "novo"  # type: ignore[attr-defined]
    resultado = _use(store, coletor, llm).atualizar("PETR4")
    assert resultado.status is StatusMapa.ATUALIZADO
    assert llm.chamadas.count("questionador") == 1
    assert store.mapas["PETR4"].modelo == "novo"


def test_falha_da_ia_preserva_mapa_anterior() -> None:
    store, coletor = _StoreFake(), _ColetorFake([_fonte()])
    llm = _LLMSequencial()
    uso = _use(store, coletor, llm)
    assert uso.atualizar("PETR4").status is StatusMapa.ATUALIZADO
    anterior = store.mapas["PETR4"]
    coletor.documentos.append(_fonte("doc-2", "h2", "Novo"))
    llm.erro = RuntimeError("falha")
    resultado = uso.atualizar("PETR4")
    assert resultado.status is StatusMapa.FALHA
    assert store.mapas["PETR4"] == anterior


def test_consolidacao_invalida_falha_preservando_cache() -> None:
    store, coletor = _StoreFake(), _ColetorFake([_fonte()])
    llm = _LLMSequencial({"consolidador": ["nao json", "tambem nao json"]})
    resultado = _use(store, coletor, llm).atualizar("PETR4")
    assert resultado.status is StatusMapa.FALHA
    assert store.salvos == []


def test_cancelamento_nao_persiste() -> None:
    store, coletor = _StoreFake(), _ColetorFake([_fonte()])
    llm = _LLMSequencial()
    token = CancellationToken()
    token.request()
    resultado = _use(store, coletor, llm).atualizar("PETR4", cancel_token=token)
    assert resultado.status is StatusMapa.CANCELADO
    assert store.salvos == []
    assert llm.chamadas == []


def test_pipeline_rejeita_elemento_sem_evidencia_e_usa_retry() -> None:
    store, coletor = _StoreFake(), _ColetorFake([_fonte()])
    sem_evidencia = json.dumps(
        {
            "elementos": [
                {"id": "e1", "grupo": "fatos-relevantes", "titulo": "X", "texto": "Y"}
            ]
        }
    )
    com_evidencia = json.dumps(
        {
            "elementos": [
                {
                    "id": "e1",
                    "grupo": "fatos-relevantes",
                    "titulo": "X",
                    "texto": "Y",
                    "evidencias": [{"id_fonte": "doc-1"}],
                }
            ]
        }
    )
    llm = _LLMSequencial({"consolidador": [sem_evidencia, com_evidencia]})
    resultado = _use(store, coletor, llm).atualizar("PETR4")
    assert resultado.status is StatusMapa.ATUALIZADO
    assert llm.chamadas.count("consolidador") == 2


def test_limite_de_rodadas_limita_chamadas() -> None:
    store, coletor = _StoreFake(), _ColetorFake([_fonte()])
    llm = _LLMSequencial(
        {
            "respondedor": [
                json.dumps(
                    {
                        "respostas": [
                            {
                                "pergunta_id": "q1",
                                "resposta": "Primeira.",
                                "evidencias": [{"id_fonte": "doc-1"}],
                                "novas_perguntas": ["Qual a consequência?"],
                            }
                        ]
                    }
                ),
                json.dumps(
                    {
                        "respostas": [
                            {
                                "pergunta_id": "follow-2-1",
                                "resposta": "Segunda.",
                                "evidencias": [{"id_fonte": "doc-1"}],
                            }
                        ]
                    }
                ),
            ]
        }
    )
    uso = _use(store, coletor, llm, max_rodadas=2)
    resultado = uso.atualizar("PETR4")
    assert resultado.status is StatusMapa.ATUALIZADO
    assert llm.chamadas.count("respondedor") == 2
    assert len(resultado.mapa.investigacao) == 2


def _lote_perguntas(chaves: list[str]) -> str:
    return json.dumps(
        {
            "fontes": [
                {
                    "id_fonte": c,
                    "perguntas": [
                        {"id": "q1", "dimensao": "fatos", "pergunta": "O que houve?"}
                    ],
                }
                for c in chaves
            ]
        }
    )


def _lote_respostas(
    chaves: list[str],
    novas: dict[str, list[str]] | None = None,
    pergunta_id: str = "q1",
) -> str:
    novas = novas or {}
    return json.dumps(
        {
            "fontes": [
                {
                    "id_fonte": c,
                    "respostas": [
                        {
                            "pergunta_id": pergunta_id,
                            "resposta": f"Resposta de {c}.",
                            "classificacao": "fato_documentado",
                            "certeza": "confirmada",
                            "evidencias": [{"id_fonte": c, "trecho": "trecho"}],
                            "novas_perguntas": novas.get(c, []),
                        }
                    ],
                }
                for c in chaves
            ]
        }
    )


def test_lotes_reduzem_chamadas_e_preservam_fontes() -> None:
    docs = [_fonte(f"doc-{i}", f"h{i}", f"Conteúdo {i}") for i in range(1, 8)]
    store, coletor = _StoreFake(), _ColetorFake(docs)
    chaves = [d.chave for d in docs]
    consolidador = json.dumps(
        {
            "elementos": [
                {
                    "id": "e1",
                    "grupo": "fatos-relevantes",
                    "titulo": "Fato",
                    "texto": "Descrição.",
                    "evidencias": [
                        {"id_fonte": chaves[0], "trecho": "trecho"},
                        {"id_fonte": chaves[-1], "trecho": "trecho"},
                    ],
                }
            ]
        }
    )
    llm = _LLMSequencial(
        {
            "questionador": [
                _lote_perguntas(chaves[:6]),
                _lote_perguntas(chaves[6:]),
            ],
            "respondedor": [
                _lote_respostas(chaves[:6]),
                _lote_respostas(chaves[6:]),
            ],
            "consolidador": [consolidador],
        }
    )
    resultado = _use(store, coletor, llm).atualizar("PETR4")
    assert resultado.status is StatusMapa.ATUALIZADO
    assert llm.chamadas.count("questionador") == 2
    assert llm.chamadas.count("respondedor") == 2
    assert llm.chamadas.count("consolidador") == 1
    assert len(resultado.mapa.investigacao) == 7
    assert {u.id_fonte for u in resultado.mapa.investigacao} == set(chaves)


def test_follow_up_roda_apenas_para_fontes_com_novas_perguntas() -> None:
    docs = [_fonte(f"doc-{i}", f"h{i}", f"Conteúdo {i}") for i in range(1, 4)]
    store, coletor = _StoreFake(), _ColetorFake(docs)
    chaves = [d.chave for d in docs]
    llm = _LLMSequencial(
        {
            "questionador": [_lote_perguntas(chaves)],
            "respondedor": [
                _lote_respostas(chaves, {"doc-1": ["Qual a consequência?"]}),
                _lote_respostas(chaves[:1], pergunta_id="follow-2-1"),
            ],
        }
    )
    # A primeira resposta do lote cobre somente doc-1; as demais ficam em lacuna.
    # Ainda assim, apenas doc-1 gerou follow-up, então há 2 chamadas de respondedor.
    resultado = _use(store, coletor, llm, max_rodadas=2).atualizar("PETR4")
    assert resultado.status is StatusMapa.ATUALIZADO
    assert llm.chamadas.count("respondedor") == 2


def test_follow_up_limita_fontes_do_lote() -> None:
    docs = [_fonte(f"doc-{i}", f"h{i}", f"Conteúdo {i}") for i in range(1, 7)]
    store, coletor = _StoreFake(), _ColetorFake(docs)
    chaves = [d.chave for d in docs]
    llm = _LLMSequencial(
        {
            "questionador": [_lote_perguntas(chaves)],
            "respondedor": [
                _lote_respostas(chaves, {"doc-1": ["Nova pergunta?"]}),
                _lote_respostas(["doc-1"], pergunta_id="follow-2-1"),
            ],
        }
    )
    resultado = _use(store, coletor, llm, max_rodadas=2).atualizar("PETR4")
    assert resultado.status is StatusMapa.ATUALIZADO
    assert llm.chamadas.count("respondedor") == 2


def test_respondedor_em_lote_se_divide_quando_resposta_e_invalida() -> None:
    docs = [_fonte("doc-1", "h1", "A"), _fonte("doc-2", "h2", "B")]
    store, coletor = _StoreFake(), _ColetorFake(docs)
    chaves = [d.chave for d in docs]
    llm = _LLMSequencial(
        {
            "questionador": [_lote_perguntas(chaves)],
            "respondedor": [
                "resposta inválida",
                "resposta inválida",
                _lote_respostas(["doc-1"]),
                _lote_respostas(["doc-2"]),
            ],
        }
    )
    resultado = _use(store, coletor, llm, max_rodadas=1).atualizar("PETR4")
    assert resultado.status is StatusMapa.ATUALIZADO
    assert {u.id_fonte for u in resultado.mapa.investigacao} == {"doc-1", "doc-2"}
    assert all(u.pergunta != "Lacuna de investigação" for u in resultado.mapa.investigacao)


def test_sem_descobertas_validas_nao_chama_consolidador_nem_grava() -> None:
    docs = [_fonte()]
    store, coletor = _StoreFake(), _ColetorFake(docs)
    llm = _LLMSequencial(
        {
            "questionador": ['{"perguntas": [{"id": "q1", "pergunta": "P?"}]}'],
            "respondedor": ["invalido", "invalido"],
        }
    )
    resultado = _use(store, coletor, llm).atualizar("PETR4")
    assert resultado.status is StatusMapa.FALHA
    assert llm.chamadas.count("consolidador") == 0
    assert store.salvos == []


def test_prompt_version_antiga_forca_reprocessamento() -> None:
    store, coletor = _StoreFake(), _ColetorFake([_fonte()])
    anterior = MapaMental(
        ticker="PETR4",
        modelo="desconhecido",
        prompt_version="1",
        fontes=(
            FonteMapa(
                chave="doc-1",
                tipo="documento",
                titulo="Fato",
                caminho="/doc-1.pdf",
                data="2026-12-01",
                hash="h1",
            ),
        ),
        elementos=(
            ElementoMapa(
                id="e1",
                grupo=GrupoMapa.FATOS_RELEVANTES,
                titulo="Fato",
                texto="Texto",
                evidencias=(Evidencia(id_fonte="doc-1"),),
            ),
        ),
    )
    store.mapas["PETR4"] = anterior
    llm = _LLMSequencial()
    resultado = _use(store, coletor, llm).atualizar("PETR4")
    assert resultado.status is StatusMapa.ATUALIZADO
    assert llm.chamadas.count("questionador") == 1
    assert store.mapas["PETR4"].prompt_version == "3"


def test_progresso_numerico_avanca_e_termina_em_cem() -> None:
    store, coletor = _StoreFake(), _ColetorFake([_fonte()])
    llm = _LLMSequencial()
    eventos: list[tuple[str, int, int]] = []

    def progresso(detalhe: str, atual: int, total: int) -> None:
        eventos.append((detalhe, atual, total))

    resultado = _use(store, coletor, llm).atualizar(
        "PETR4", progress=progresso
    )
    assert resultado.status is StatusMapa.ATUALIZADO
    assert eventos[0][1:] == (1, 100)
    assert eventos[-1][1:] == (100, 100)
    valores = [atual for _, atual, _ in eventos]
    assert valores == sorted(valores)
    assert any("Investigando" in detalhe for detalhe, _, _ in eventos)
