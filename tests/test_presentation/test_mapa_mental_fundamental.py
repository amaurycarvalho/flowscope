"""Testes headless da seção determinística no painel do Mapa Mental."""

from datetime import date
from decimal import Decimal
from pathlib import Path
from unittest.mock import MagicMock

from flowscope.application.fundamental.mapa_mental import (
    SECAO_AVALIACAO_TITULO,
    construir_secao_avaliacao,
)
from flowscope.domain.fundamental import DadosAvaliacao, avaliar_dados
from flowscope.domain.mapa_mental import (
    Classificacao,
    ElementoMapa,
    Evidencia,
    GrupoMapa,
    MapaMental,
)
from flowscope.presentation.gui.charts.mapa_mental_panel import (
    TEXTO_SEM_MAPA,
    MapaMentalPanel,
    MapaMentalTreeView,
)

REF = date(2026, 12, 19)


class _Botao:
    def __init__(self) -> None:
        self.state = "disabled"

    def config(self, **kwargs: object) -> None:
        self.state = kwargs.get("state", self.state)


class _ViewFake:
    def __init__(self) -> None:
        self.chamadas: list[tuple] = []

    def popular(self, raiz, ticker, texto_vazio):
        self.chamadas.append((raiz, ticker, texto_vazio))


class _MindStore:
    def __init__(self, mapas: dict[str, MapaMental] | None = None) -> None:
        self.mapas = mapas or {}
        self.salvos: list[MapaMental] = []

    def obter(self, ticker: str):
        return self.mapas.get(ticker)

    def salvar(self, mapa: MapaMental) -> None:
        self.salvos.append(mapa)
        self.mapas[mapa.ticker] = mapa

    def tickers(self):
        return sorted(self.mapas)

    def paths(self):
        return []

    def caminho(self, ticker: str):
        return Path(f"{ticker}.json")


class _RatingStore:
    def __init__(self, resultado=None, historico=None) -> None:
        self.resultado = resultado
        self._historico = historico or []

    def obter(self, ticker: str, data_referencia=None):
        return self.resultado

    def historico(self, ticker: str):
        return list(self._historico)


def _dados() -> DadosAvaliacao:
    return DadosAvaliacao(
        ticker="TEST3",
        tipo="ACAO",
        setor="Comércio",
        data_referencia=REF,
        preco=Decimal("10"),
        pl=Decimal("10"),
        pvp=Decimal("1"),
        lpa=Decimal("1"),
        vpa=Decimal("10"),
        roe=Decimal("0.15"),
        roic=Decimal("0.15"),
        liquidez_corrente=Decimal("2"),
        div_bruta_pl=Decimal("0.3"),
        valor_mercado=Decimal("1000000000"),
        volume_medio=Decimal("5000000"),
        dy=Decimal("0.06"),
        dy_cobertura_confirmada=True,
        anos_lucro_positivo_10=10,
        anos_dividendos_consecutivos=20,
        cagr_lpa_10a=Decimal("0.05"),
        moat=Decimal(85),
        gestao=Decimal(80),
        compreensibilidade=Decimal(90),
        roe_medio_5a=Decimal("0.15"),
        margem_operacional_media_5a=Decimal("0.15"),
        fcf_lucro_ratio=Decimal("0.9"),
        cagr_receita_lpa=Decimal("0.08"),
        previsibilidade=Decimal(80),
        valor_intrinseco=Decimal("20"),
        fontes=("DOC-1",),
    )


def _mapa() -> MapaMental:
    return MapaMental(
        ticker="TEST3",
        atualizado_em="2026-12-18T10:00:00",
        elementos=(
            ElementoMapa(
                id="e1",
                grupo=GrupoMapa.FATOS_RELEVANTES,
                titulo="Fato relevante",
                texto="Descrição.",
                classificacao=Classificacao.FATO_DOCUMENTADO,
                evidencias=(
                    Evidencia(
                        id_fonte="DOC-1",
                        titulo="Documento",
                        caminho_ou_url="doc.pdf",
                    ),
                ),
            ),
        ),
    )


def _painel(store, rating_store, ia: bool = False):
    painel = object.__new__(MapaMentalPanel)
    painel._store = store
    painel._ticker = None
    painel._mapa_markdown = ""
    painel._atualizando = False
    painel._llm_available = lambda: ia
    painel._atualizar_btn = _Botao()
    painel._copiar_btn = _Botao()
    painel._view = _ViewFake()
    painel._update_callback = MagicMock()
    painel._copy_callback = MagicMock()
    painel._avaliacao_store = rating_store
    return painel


def test_secao_visivel_sem_mapa_e_sem_ia_com_orientacao():
    resultado = avaliar_dados(_dados())
    painel = _painel(_MindStore(), _RatingStore(resultado, [resultado]), ia=False)
    painel.carregar("TEST3")
    raiz, ticker, texto_vazio = painel._view.chamadas[-1]
    assert ticker == "TEST3"
    assert raiz is not None
    assert raiz.filhos[0].rotulo == SECAO_AVALIACAO_TITULO
    assert raiz.filhos[1].rotulo == TEXTO_SEM_MAPA
    assert painel.texto_markdown().startswith("## Análise fundamentalista")
    assert painel.copiar_habilitado() is True
    assert painel._copiar_btn.state == "normal"
    assert painel.atualizar_habilitado() is False
    assert painel._atualizar_btn.state == "disabled"


def test_sem_mapa_e_sem_avaliacao_mostra_apenas_orientacao():
    painel = _painel(_MindStore(), _RatingStore(None, []), ia=True)
    painel.carregar("TEST3")
    raiz, _ticker, _texto = painel._view.chamadas[-1]
    assert raiz is None
    assert painel.texto_markdown() == ""
    assert painel.copiar_habilitado() is False
    assert painel._copiar_btn.state == "disabled"
    assert painel.atualizar_habilitado() is True


def test_mapa_e_avaliacao_compoem_copia_deterministica_sem_ia():
    mapa = _mapa()
    resultado = avaliar_dados(_dados())
    store = _MindStore({"TEST3": mapa})
    painel = _painel(store, _RatingStore(resultado, [resultado]), ia=False)
    painel.carregar("TEST3")
    raiz = painel._view.chamadas[-1][0]
    assert raiz.filhos[-1].rotulo == SECAO_AVALIACAO_TITULO
    rotulos = [filho.rotulo for filho in raiz.filhos]
    assert rotulos.index("Análise SWOT") < rotulos.index(SECAO_AVALIACAO_TITULO)
    assert any(filho.rotulo == "Fatos relevantes" for filho in raiz.filhos)
    markdown = painel.texto_markdown()
    assert markdown.startswith("# Mapa Mental — TEST3")
    assert "## Análise fundamentalista" in markdown
    assert store.salvos == []
    painel._on_copiar()
    painel._copy_callback.assert_called_once_with(markdown)
    painel.carregar("TEST3")
    assert painel.texto_markdown() == markdown


def test_copia_apenas_secao_sem_mapa_usa_callback():
    resultado = avaliar_dados(_dados())
    painel = _painel(_MindStore(), _RatingStore(resultado, [resultado]), ia=False)
    painel.carregar("TEST3")
    painel._on_copiar()
    texto = painel._copy_callback.call_args.args[0]
    assert texto.startswith("## Análise fundamentalista")
    assert "### Graham" in texto and "### Buffett" in texto


def test_cache_do_mapa_de_ia_permanece_inalterado(tmp_path):
    from flowscope.infrastructure.mind_map_store import JsonMindMapStore

    store = JsonMindMapStore(tmp_path)
    store.salvar(_mapa())
    caminho = store.caminho("TEST3")
    antes = caminho.read_bytes()
    resultado = avaliar_dados(_dados())
    painel = _painel(store, _RatingStore(resultado, [resultado]), ia=False)
    painel.carregar("TEST3")
    assert caminho.read_bytes() == antes
    assert store.obter("TEST3") == _mapa()


class _TreeFake:
    def __init__(self) -> None:
        self.itens: dict[str, dict] = {}
        self._contador = 0

    def get_children(self, iid: str = "") -> tuple:
        if not iid:
            return tuple(k for k, v in self.itens.items() if v["pai"] == "")
        return tuple(k for k, v in self.itens.items() if v["pai"] == iid)

    def insert(self, pai: str, index: str, **kwargs: object) -> str:
        iid = kwargs.get("iid")
        if not iid:
            self._contador += 1
            iid = f"i{self._contador}"
        self.itens[str(iid)] = {
            "pai": pai,
            "text": kwargs.get("text"),
            "tags": kwargs.get("tags", ()),
            "open": kwargs.get("open", False),
        }
        return str(iid)

    def column(self, iid: str, **kwargs: object) -> None:
        pass


def test_treeview_renderiza_secao_com_dois_nucleos_folha():
    resultado = avaliar_dados(_dados())
    from flowscope.application.fundamental.mapa_mental import (
        montar_arvore_mapa_com_avaliacao,
    )

    raiz, _ = montar_arvore_mapa_com_avaliacao(
        None, resultado, [resultado], "TEST3", TEXTO_SEM_MAPA
    )
    view = object.__new__(MapaMentalTreeView)
    view.tree = _TreeFake()
    view._configurar_tags = lambda: None
    view.popular(raiz, "TEST3", TEXTO_SEM_MAPA)
    textos = [item["text"] for item in view.tree.itens.values()]
    assert SECAO_AVALIACAO_TITULO in textos
    assert "Graham" in textos and "Buffett" in textos
    assert TEXTO_SEM_MAPA in textos
    graham_iid = next(
        iid for iid, item in view.tree.itens.items() if item["text"] == "Graham"
    )
    assert view._detalhes[graham_iid].startswith("### Graham")


class _PerfilProvider:
    def __init__(self, simplificado, completo, perfil_padrao="gb_simple_v1") -> None:
        self._simplificado = simplificado
        self._completo = completo
        self.perfil_padrao = perfil_padrao

    def obter_perfil(self, ticker: str, perfil: str):
        del ticker
        if perfil == "gb_complete_v1":
            return self._completo
        return self._simplificado

    def historico_perfil(self, ticker: str, perfil: str):
        del ticker
        if perfil == "gb_complete_v1":
            return [self._completo]
        return [self._simplificado]

    def obter(self, ticker: str):
        del ticker
        if self.perfil_padrao == "gb_complete_v1":
            return self._completo
        return self._simplificado

    def historico(self, ticker: str):
        del ticker
        if self.perfil_padrao == "gb_complete_v1":
            return [self._completo]
        return [self._simplificado]


def _painel_mapa_com_provider(provider):
    painel = object.__new__(MapaMentalPanel)
    painel._store = _MindStore()
    painel._ticker = None
    painel._mapa_markdown = ""
    painel._atualizando = False
    painel._llm_available = lambda: False
    painel._atualizar_btn = _Botao()
    painel._copiar_btn = _Botao()
    painel._view = _ViewFake()
    painel._update_callback = MagicMock()
    painel._copy_callback = MagicMock()
    painel._avaliacao_store = provider
    return painel


def test_agro3_equivalente_exibe_secao_na_primeira_carga(tmp_path):
    from datetime import datetime, timezone

    from flowscope.application.fundamental_simplificado.perfis import (
        ProvedorPerfisFundamental,
    )
    from flowscope.domain.fundamental_simplificado import (
        DadosSimplificado,
        avaliar_simplificado,
    )
    from flowscope.infrastructure.fundamental.rating_store import (
        JsonFundamentalRatingStore,
    )
    from flowscope.infrastructure.fundamental_simplificado.rating_store import (
        JsonFundamentalSimplificadoStore,
    )
    from flowscope.presentation.gui.charts.mapa_mental_carregamento import (
        carregar_conteudo_mapa,
    )

    simplificado = JsonFundamentalSimplificadoStore(tmp_path)
    provedor = ProvedorPerfisFundamental(
        simplificado_store=simplificado,
        completo_store=JsonFundamentalRatingStore(tmp_path),
    )
    resultado = avaliar_simplificado(
        DadosSimplificado(
            ticker="AGRO3",
            classe="ACAO",
            data_referencia=REF,
            preco=Decimal("10"),
            pl=Decimal("10"),
            pvp=Decimal("1"),
            lpa=Decimal("1"),
            vpa=Decimal("10"),
            roe=Decimal("0.15"),
            roic=Decimal("0.15"),
            liquidez_corrente=Decimal("2"),
            div_liquida_pl=Decimal("0.3"),
            ebit=Decimal("100"),
            receita=Decimal("500"),
            lucro_liquido=Decimal("50"),
            fontes=("FUNDAMENTUS",),
        ),
        data_avaliacao=datetime(2026, 12, 20, 12, tzinfo=timezone.utc),
    )
    simplificado.registrar(resultado)
    raiz, markdown = carregar_conteudo_mapa(
        "AGRO3", _MindStore(), provedor, TEXTO_SEM_MAPA
    )
    assert raiz is not None
    assert raiz.filhos[0].rotulo == SECAO_AVALIACAO_TITULO
    assert "Graham" in markdown and "Buffett" in markdown
    assert "GB_SIMPLE" not in markdown.upper()


def test_painel_usa_perfil_configurado_sem_exibir_identificador():
    from datetime import datetime, timezone

    from flowscope.domain.fundamental_simplificado import (
        DadosSimplificado,
        avaliar_simplificado,
    )

    simplificado = avaliar_simplificado(
        DadosSimplificado(
            ticker="TEST3",
            classe="ACAO",
            data_referencia=REF,
            preco=Decimal("10"),
            pl=Decimal("10"),
            pvp=Decimal("1"),
            lpa=Decimal("1"),
            vpa=Decimal("10"),
            roe=Decimal("0.15"),
            roic=Decimal("0.15"),
            liquidez_corrente=Decimal("2"),
            div_liquida_pl=Decimal("0.3"),
            ebit=Decimal("100"),
            receita=Decimal("500"),
            lucro_liquido=Decimal("50"),
            fontes=("DOC-1",),
        ),
        data_avaliacao=datetime(2026, 12, 20, 12, tzinfo=timezone.utc),
    )
    completo = avaliar_dados(_dados())
    provider = _PerfilProvider(simplificado, completo)
    painel = _painel_mapa_com_provider(provider)
    painel.carregar("TEST3")
    assert "GB_SIMPLE" not in painel.texto_markdown().upper()
    assert "Perfil ativo" not in painel.texto_markdown()
    assert "Oportunidade · confiança" in painel.texto_markdown()

    provider_completo = _PerfilProvider(
        simplificado, completo, perfil_padrao="gb_complete_v1"
    )
    painel_completo = _painel_mapa_com_provider(provider_completo)
    painel_completo.carregar("TEST3")
    assert "GB_SIMPLE" not in painel_completo.texto_markdown().upper()
    assert "Qualidade" in painel_completo.texto_markdown()
