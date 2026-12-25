from __future__ import annotations

import json
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from flowscope.application.busca_textual_port import BuscaTextualError
from flowscope.application.chat.arvore import (
    ArvoreConhecimento,
    no_folha,
    no_interno,
)
from flowscope.application.chat.documentos import chave_curta_documento
from flowscope.application.navegacao.core import NavegacaoCore
from flowscope.domain.fii.guidance import (
    METODO_DETERMINISTICO,
    AvaliacaoGuidance,
    Guidance,
)
from flowscope.domain.persistence import DOMINIO_DOCUMENTOS_NOTICIAS
from flowscope.domain.renda_fixa import (
    CarteiraInferencias,
    InferenciaTitulo,
    PapelTitulo,
    TipoTitulo,
)
from flowscope.infrastructure.persistence.bootstrap import initialize_persistence
from flowscope.infrastructure.persistence.cutover import CutoverService
from flowscope.infrastructure.persistence.documents_busca import (
    BuscaTextualSQLite,
)
from flowscope.infrastructure.persistence.documents_codecs import (
    DocumentosCodec,
)
from flowscope.infrastructure.persistence.documents_decimals import (
    default_documentos_inventory,
    documentos_codec,
    verificar_campos_obrigatorios,
)
from flowscope.infrastructure.persistence.documents_equivalence import (
    DocumentsEquivalenceValidator,
)
from flowscope.infrastructure.persistence.documents_gate import (
    GatedDocumentTextStore,
    SQLiteDocumentTextStore,
)
from flowscope.infrastructure.persistence.documents_importers import (
    DocumentsLegacyImporter,
)
from flowscope.infrastructure.persistence.documents_migration import (
    DocumentosNoticiasMigrationService,
)
from flowscope.infrastructure.persistence.documents_repository import (
    DocumentsRepository,
    escopo_para_ticker,
    normalizar_consulta,
    validar_caminho_relativo,
)
from flowscope.infrastructure.persistence.errors import (
    PersistenceDecimalError,
    PersistenceValidationError,
)
from flowscope.infrastructure.persistence.import_framework import (
    ImportFramework,
)
from flowscope.infrastructure.persistence.paths import DataPaths


@pytest.fixture
def repo(tmp_path: Path) -> DocumentsRepository:
    paths = DataPaths.for_injected_cache(tmp_path)
    runtime = initialize_persistence(paths, app_version="test")
    return DocumentsRepository(runtime.manager)


class TestMatrizDecimal:
    def test_campos_classificados(self) -> None:
        inventory = default_documentos_inventory()
        verificar_campos_obrigatorios(inventory)
        assert {item["field"] for item in inventory.matrix()} >= {
            "valor_min",
            "valor_max",
            "confianca",
        }

    def test_guidance_roundtrip_exato(self, repo: DocumentsRepository) -> None:
        avaliacao = AvaliacaoGuidance(
            metodo=METODO_DETERMINISTICO,
            data_relatorio=date(2026, 2, 1),
            caminho_pdf="bdr/PETR4/2026/02/10.pdf",
            guidance=Guidance(
                valor_min=Decimal("0.0830"),
                valor_max=Decimal("0.090"),
                periodo="2026",
                data_relatorio=date(2026, 2, 1),
                caminho_pdf="bdr/PETR4/2026/02/10.pdf",
            ),
        )
        repo.salvar_guidance_avaliacao("PETR4", "h1", avaliacao)
        lido = repo.guidance_corrente("PETR4")
        assert lido is not None
        assert lido.valor_min == Decimal("0.083")
        assert lido.valor_max == Decimal("0.09")

    def test_float_rejeitado_em_guidance(self) -> None:
        codec = DocumentosCodec(documentos_codec())
        with pytest.raises(PersistenceDecimalError):
            codec.codificar_valor_guidance(0.1)

    def test_confianca_real_aproximada_persistida(self, repo: DocumentsRepository) -> None:
        item = InferenciaTitulo(
            tipo=TipoTitulo.CRI,
            papel=PapelTitulo.DIREITO,
            descricao="d",
            chave_documento="bdr/PETR4/2026/02/10.pdf",
            hash_resumo="h",
            trecho="t",
            confianca=0.85,
        )
        repo.gravar_inferencias(
            CarteiraInferencias(
                ticker="PETR4",
                parser_version="v1",
                adquirido_em="agora",
                itens=(item,),
            )
        )
        lida = repo.ler_inferencias("PETR4")
        assert lida is not None and lida.itens[0].confianca == pytest.approx(0.85)


class TestIdentidadeEPath:
    def test_texto_e_resumo_preservados_na_substituicao(
        self, repo: DocumentsRepository
    ) -> None:
        chave = "bdr/PETR4/2026/02/10.pdf"
        repo.salvar_texto("PETR4", chave, "texto antigo")
        repo.salvar_resumo("PETR4", chave, "curto", "longo")
        repo.registrar_conteudo(
            escopo=escopo_para_ticker("PETR4"), chave=chave, hash_sha256="h1"
        )
        repo.registrar_conteudo(
            escopo=escopo_para_ticker("PETR4"), chave=chave, hash_sha256="h2"
        )
        assert repo.obter_texto("PETR4", chave) == "texto antigo"
        assert repo.obter_resumo("PETR4", chave) == ("curto", "longo")

    @pytest.mark.parametrize(
        "chave", ["/abs/10.pdf", "../fora.pdf", "bdr/../../fora.pdf", "a\\b"]
    )
    def test_traversal_rejeitado(self, chave: str) -> None:
        with pytest.raises(PersistenceValidationError):
            validar_caminho_relativo(chave)

    def test_hash_primeiro_vence_e_poda(self, repo: DocumentsRepository) -> None:
        escopo = escopo_para_ticker("PETR4")
        repo.registrar_hash(escopo, "h", "bdr/PETR4/2026/02/a.pdf")
        repo.registrar_hash(escopo, "h", "bdr/PETR4/2026/02/b.pdf")
        repo.registrar_url(escopo, "http://u", "bdr/PETR4/2026/02/a.pdf")
        assert repo.canonico_hash(escopo, "h") == "bdr/PETR4/2026/02/a.pdf"
        assert repo.canonico_url(escopo, "http://u") == (
            "bdr/PETR4/2026/02/a.pdf"
        )
        repo.remover_documento(escopo=escopo, chave="bdr/PETR4/2026/02/a.pdf")
        assert repo.canonico_hash(escopo, "h") is None
        assert repo.canonico_url(escopo, "http://u") is None

    def test_indice_noticias_marcadores(self, repo: DocumentsRepository) -> None:
        relativo = "noticias/2026/02/abc.html"
        repo.registrar_noticia(
            relativo,
            secao="Geral",
            titulo="Notícia PETR4",
            data_publicacao="2026-02-01",
            categoria="Fato",
            url="http://x",
        )
        repo.definir_marcador_noticias("geral_referencia", "2026-02-01")
        assert repo.itens_noticias()[relativo]["secao"] == "Geral"
        assert repo.marcador_noticias("geral_referencia") == "2026-02-01"
        repo.remover_noticia(relativo)
        assert relativo not in repo.itens_noticias()

    def test_guidance_v1_legado_importado_como_deterministico(
        self, tmp_path: Path
    ) -> None:
        base = tmp_path
        (base / "guidance").mkdir()
        (base / "guidance" / "PETR4.json").write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "guidance": {
                        "valor_min": "0.10",
                        "valor_max": "0.20",
                        "periodo": "2026",
                        "data_relatorio": "2026-02-01",
                        "caminho_pdf": "bdr/PETR4/2026/02/10.pdf",
                    },
                }
            ),
            encoding="utf-8",
        )
        paths = DataPaths.for_injected_cache(base)
        runtime = initialize_persistence(paths, app_version="test")
        repo = DocumentsRepository(runtime.manager)
        DocumentsLegacyImporter(
            ImportFramework(runtime.manager, app_version="test"),
            repo,
            paths,
        ).importar()
        avaliacoes = repo.avaliacoes_guidance("PETR4")
        assert set(avaliacoes) == {"legacy"}
        assert avaliacoes["legacy"].metodo == METODO_DETERMINISTICO
        assert repo.guidance_corrente("PETR4") is not None

    def test_inferencia_ausente_vs_vazia(self, repo: DocumentsRepository) -> None:
        assert repo.ler_inferencias("PETR4") is None
        repo.gravar_inferencias(
            CarteiraInferencias(
                ticker="PETR4", parser_version="v1", adquirido_em="t"
            )
        )
        vazia = repo.ler_inferencias("PETR4")
        assert vazia is not None and vazia.itens == ()


class TestCatalogo:
    def test_sincroniza_somente_documentos_novos(
        self, repo: DocumentsRepository
    ) -> None:
        escopo = escopo_para_ticker("PETR4")
        itens = [
            {
                "chave": "bdr/PETR4/2026/02/10.pdf",
                "categoria": "Aviso",
                "ano": 2026,
                "mes": 2,
                "tipo_arquivo": "pdf",
            },
            {
                "chave": "bdr/PETR4/2026/03/11.pdf",
                "categoria": "Aviso",
                "ano": 2026,
                "mes": 3,
                "tipo_arquivo": "pdf",
            },
        ]
        repo.sincronizar_catalogo(
            escopo=escopo, ticker="PETR4", documentos=itens
        )
        assert len(repo.listar_documentos(escopo=escopo)) == 2
        assert (
            repo.metadados(
                escopo=escopo, chave="bdr/PETR4/2026/02/10.pdf"
            )["categoria"]
            == "Aviso"
        )
        repo.sincronizar_catalogo(
            escopo=escopo, ticker="PETR4", documentos=itens
        )
        assert len(repo.listar_documentos(escopo=escopo)) == 2

class TestFTS:
    def test_acentos_caixa_e_operadores(self, repo: DocumentsRepository) -> None:
        repo.salvar_texto(
            "PETR4",
            "bdr/PETR4/2026/02/10.pdf",
            "Informação sobre petr4; NEAR OR * aspas",
        )
        assert repo.buscar_lexical(consulta="informacao")
        assert repo.buscar_lexical(consulta="PETR4")
        assert repo.buscar_lexical(consulta="NEAR OR * aspas")

    def test_consulta_invalida(self) -> None:
        with pytest.raises(BuscaTextualError) as exc:
            normalizar_consulta("")
        assert exc.value.motivo == "consulta_invalida"
        with pytest.raises(BuscaTextualError):
            normalizar_consulta("x" * 501)
        with pytest.raises(BuscaTextualError):
            normalizar_consulta("***")

    def test_remocao_e_rebuild(self, repo: DocumentsRepository) -> None:
        repo.salvar_texto("PETR4", "bdr/PETR4/2026/02/10.pdf", "lucro")
        assert repo.buscar_lexical(consulta="lucro")
        repo.remover_documento(
            escopo=escopo_para_ticker("PETR4"),
            chave="bdr/PETR4/2026/02/10.pdf",
        )
        assert not repo.buscar_lexical(consulta="lucro")
        repo.salvar_texto("PETR4", "bdr/PETR4/2026/02/10.pdf", "lucro")
        repo.reconstruir_fts()
        assert repo.buscar_lexical(consulta="lucro")

    def test_snippet_e_limite_20_pelo_nucleo(self, repo: DocumentsRepository) -> None:
        for indice in range(25):
            repo.salvar_texto(
                "PETR4",
                f"bdr/PETR4/2026/02/{indice}.pdf",
                "lucro " + ("x" * 300),
            )
        raiz = no_interno("/", "/")
        documentos = no_interno("/documentos", "documentos")
        ticker = no_interno("/documentos/PETR4", "PETR4")
        for indice in range(25):
            chave = chave_curta_documento(
                f"bdr/PETR4/2026/02/{indice}.pdf"
            )
            item = no_interno(f"/documentos/PETR4/{chave}", str(indice))
            item.filho(
                no_folha(
                    f"/documentos/PETR4/{chave}/texto",
                    "texto",
                    conteudo="lucro " + ("x" * 300),
                )
            )
            ticker.filho(item)
        documentos.filho(ticker)
        raiz.filho(documentos)
        arvore = ArvoreConhecimento(
            raiz, backend_lexical=BuscaTextualSQLite(repo)
        )
        core = NavegacaoCore(arvore)
        resposta = core.executar(
            "buscar_textual", {"caminho": "/documentos/PETR4", "consulta": "lucro"}
        )
        assert resposta.erro is None
        assert len(resposta.dados["resultados"]) == 20
        assert resposta.dados["truncado"] is True
        assert "nextCursor" in resposta.dados
        assert all(len(r["trecho"]) <= 200 for r in resposta.dados["resultados"])
        segunda = core.executar(
            "buscar_textual",
            {
                "caminho": "/documentos/PETR4",
                "consulta": "lucro",
                "cursor": resposta.dados["nextCursor"],
            },
        )
        assert segunda.erro is None and len(segunda.dados["resultados"]) == 5



class TestGate:
    def test_sem_dual_write_e_leitura_apos_cutover(self, tmp_path: Path) -> None:
        paths = DataPaths.for_injected_cache(tmp_path)
        runtime = initialize_persistence(paths, app_version="test")
        repo = DocumentsRepository(runtime.manager)
        legacy_text = tmp_path / "legacy-text"
        sqlite_text = SQLiteDocumentTextStore(repo)
        gate = CutoverService(runtime.manager, paths, runtime.backup)
        gate.validate_domain(
            DOMINIO_DOCUMENTOS_NOTICIAS,
            [__import__(
                "flowscope.infrastructure.persistence.cutover",
                fromlist=["EquivalenceCheck"],
            ).EquivalenceCheck(name="ok", passed=True)],
        )
        gated = GatedDocumentTextStore(
            gate=gate, legacy=_FakeText(), sqlite=sqlite_text
        )
        gated.salvar("PETR4", "bdr/PETR4/2026/02/10.pdf", "antes")
        assert sqlite_text.obter("PETR4", "bdr/PETR4/2026/02/10.pdf") is None
        gate.cutover(DOMINIO_DOCUMENTOS_NOTICIAS)
        gated.salvar("PETR4", "bdr/PETR4/2026/02/10.pdf", "depois")
        assert sqlite_text.obter("PETR4", "bdr/PETR4/2026/02/10.pdf") == "depois"
        assert legacy_text.exists() is False


class _FakeText:
    def __init__(self) -> None:
        self._dados: dict[tuple[str, str], str] = {}

    def obter(self, ticker, chave):
        return self._dados.get((ticker, chave))

    def salvar(self, ticker, chave, texto):
        self._dados[(ticker, chave)] = texto

    def remover(self, ticker, chave):
        self._dados.pop((ticker, chave), None)

    def textos(self, ticker):
        return {k[1]: v for k, v in self._dados.items() if k[0] == ticker}


class TestImportacaoECutover:
    def _criar_legado(self, base: Path) -> None:
        (base / "document-summaries").mkdir()
        (base / "document-summaries" / "PETR4.json").write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "resumos": {
                        "bdr/PETR4/2026/02/10.pdf": {
                            "short_summary": "curto",
                            "long_summary": "longo",
                        }
                    },
                }
            ),
            encoding="utf-8",
        )
        (base / "document-texts").mkdir()
        (base / "document-texts" / "PETR4.json").write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "textos": {"bdr/PETR4/2026/02/10.pdf": "texto PETR4"},
                }
            ),
            encoding="utf-8",
        )
        (base / "guidance").mkdir()
        (base / "guidance" / "PETR4.json").write_text(
            json.dumps(
                {
                    "schema_version": 2,
                    "avaliacoes": {
                        "h1": {
                            "metodo": "ia",
                            "data_relatorio": "2026-02-01",
                            "caminho_pdf": "bdr/PETR4/2026/02/10.pdf",
                            "guidance": {
                                "valor_min": "0.080",
                                "valor_max": "0.090",
                                "periodo": "2026",
                            },
                            "avaliado_em": "2026-02-02T00:00:00+00:00",
                            "prompt_version": "1",
                            "modelo": "m",
                        }
                    },
                }
            ),
            encoding="utf-8",
        )
        (base / "noticias").mkdir()
        (base / "noticias" / "index.json").write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "itens": {
                        "noticias/2026/02/abc.html": {
                            "secao": "Geral",
                            "titulo": "Notícia PETR4",
                            "data_publicacao": "2026-02-01",
                            "categoria": "X",
                            "url": "http://x",
                        }
                    },
                }
            ),
            encoding="utf-8",
        )

    def test_importacao_idempotente_equivalencia_e_rollback(
        self, tmp_path: Path
    ) -> None:
        self._criar_legado(tmp_path)
        paths = DataPaths.for_injected_cache(tmp_path)
        runtime = initialize_persistence(paths, app_version="test")
        repo = DocumentsRepository(runtime.manager)
        framework = ImportFramework(runtime.manager, app_version="test")
        importer = DocumentsLegacyImporter(framework, repo, paths)
        primeiro = importer.importar()
        segundo = importer.importar()
        assert sum(r.records_inserted for r in segundo) == 0
        assert sum(r.records_ignored for r in segundo) == sum(
            r.records_inserted for r in primeiro
        )
        # A fonte legada permanece intacta.
        assert (tmp_path / "document-texts" / "PETR4.json").exists()
        service = DocumentosNoticiasMigrationService(
            runtime.manager, paths, runtime.backup, repo=repo, app_version="test"
        )
        assert service.validar_equivalencia().passed is True
        assert service.executar_cutover()["active_source"] == "sqlite"
        service.executar_rollback()
        assert service.active_source() == "sqlite"

    def test_divergencia_bloqueia_cutover(self, tmp_path: Path) -> None:
        self._criar_legado(tmp_path)
        paths = DataPaths.for_injected_cache(tmp_path)
        runtime = initialize_persistence(paths, app_version="test")
        repo = DocumentsRepository(runtime.manager)
        DocumentsLegacyImporter(
            ImportFramework(runtime.manager, app_version="test"),
            repo,
            paths,
        ).importar()
        repo.salvar_texto("PETR4", "bdr/PETR4/2026/02/10.pdf", "divergente")
        validador = DocumentsEquivalenceValidator(repo, paths)
        assert validador.validar().passed is False


class TestFTSBuscaTextual:
    def test_indisponivel_e_caminho_invalido(self, repo: DocumentsRepository) -> None:
        raiz = no_interno("/", "/")
        raiz.filho(no_interno("/documentos", "documentos"))
        arvore = ArvoreConhecimento(raiz)
        core = NavegacaoCore(arvore)
        sem = core.executar(
            "buscar_textual", {"caminho": "/documentos", "consulta": "lucro"}
        )
        assert sem.erro is not None
        assert sem.erro["motivo"] == "indice_indisponivel"
        invalido = core.executar(
            "buscar_textual",
            {"caminho": "/documentos/PETR4", "consulta": "lucro"},
        )
        assert invalido.erro is not None
        assert invalido.erro["motivo"] == "caminho_invalido"
