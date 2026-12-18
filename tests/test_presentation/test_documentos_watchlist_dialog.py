"""Testes do modelo de seleção e do diálogo de "Atualizar tudo"."""

import tkinter as tk

from flowscope.presentation.gui.documentos_watchlist_dialog import (
    AtualizarTudoDialog,
)
from flowscope.presentation.gui.documentos_watchlist_selecao import (
    OPCOES_ATUALIZAR_TUDO,
    SelecaoAtualizarTudo,
)


class TestSelecaoAtualizarTudo:
    def test_defaults_leves_na_ordem_de_exibicao(self):
        selecao = SelecaoAtualizarTudo()
        assert selecao.documentos is True
        assert selecao.noticias is True
        assert selecao.resumos is False
        assert selecao.mapas_mentais is False
        assert selecao.etapas_ativas() == ("documentos", "noticias")
        assert selecao.vazia is False

    def test_vazia_quando_nada_marcado(self):
        selecao = SelecaoAtualizarTudo(
            documentos=False, noticias=False, resumos=False, mapas_mentais=False
        )
        assert selecao.vazia is True
        assert selecao.etapas_ativas() == ()

    def test_ordem_das_opcoes_e_labels(self):
        assert [chave for chave, _rotulo, _ia in OPCOES_ATUALIZAR_TUDO] == [
            "documentos",
            "noticias",
            "resumos",
            "mapas_mentais",
        ]
        labels = [rotulo for _chave, rotulo, _ia in OPCOES_ATUALIZAR_TUDO]
        assert labels == [
            "Documentos — custo leve",
            "Notícias — custo leve",
            "Resumos — custo médio (requer IA)",
            "Mapas mentais — custo alto (requer IA, demorado)",
        ]

    def test_sem_ia_desmarca_etapas_de_ia(self):
        selecao = SelecaoAtualizarTudo(resumos=True, mapas_mentais=True)
        limitada = selecao.limitar_por_ia(False)
        assert limitada.documentos is True
        assert limitada.noticias is True
        assert limitada.resumos is False
        assert limitada.mapas_mentais is False

    def test_com_ia_preserva_etapas_de_ia(self):
        selecao = SelecaoAtualizarTudo(resumos=True, mapas_mentais=True)
        assert selecao.limitar_por_ia(True) == selecao


class _VarFake:
    def __init__(self, valor: bool) -> None:
        self.valor = valor

    def get(self) -> bool:
        return self.valor

    def set(self, valor: bool) -> None:
        self.valor = valor


class _BotaoFake:
    def __init__(self) -> None:
        self.estado = tk.NORMAL

    def config(self, **kwargs: object) -> None:
        self.estado = kwargs.get("state", self.estado)

    def instate(self, estados: list[str]) -> bool:
        return self.estado in estados


def _dialogo(
    ia_disponivel: bool,
    on_confirm=None,
) -> tuple[AtualizarTudoDialog, list[bool]]:
    dialogo = object.__new__(AtualizarTudoDialog)
    dialogo._ia_disponivel = AtualizarTudoDialog._consultar_ia(
        lambda: ia_disponivel
    )
    dialogo._on_confirm = on_confirm
    dialogo._resultado = None
    base = SelecaoAtualizarTudo().limitar_por_ia(dialogo._ia_disponivel)
    dialogo._vars = {
        chave: _VarFake(bool(getattr(base, chave)))
        for chave, _rotulo, _ia in OPCOES_ATUALIZAR_TUDO
    }
    dialogo._checkboxes = {}
    dialogo._btn_ok = _BotaoFake()
    destruido: list[bool] = []
    dialogo.destroy = lambda: destruido.append(True)
    return dialogo, destruido


class TestDialogoAtualizarTudo:
    def test_consultar_ia_tolera_falha(self) -> None:
        def falhar() -> bool:
            raise RuntimeError("falha")

        assert AtualizarTudoDialog._consultar_ia(falhar) is False
        assert AtualizarTudoDialog._consultar_ia(None) is False

    def test_selecao_respeita_ia_indisponivel(self) -> None:
        dialogo, _ = _dialogo(False)
        dialogo._vars["resumos"].set(True)
        dialogo._vars["mapas_mentais"].set(True)
        selecao = dialogo.selecao()
        assert selecao.documentos is True
        assert selecao.noticias is True
        assert selecao.resumos is False
        assert selecao.mapas_mentais is False

        dialogo_ia, _ = _dialogo(True)
        dialogo_ia._vars["resumos"].set(True)
        dialogo_ia._vars["mapas_mentais"].set(True)
        assert dialogo_ia.selecao().resumos is True
        assert dialogo_ia.selecao().mapas_mentais is True

    def test_ok_desabilita_sem_selecao_e_nao_confirma(self) -> None:
        recebidas: list[SelecaoAtualizarTudo] = []
        dialogo, destruido = _dialogo(False, recebidas.append)
        dialogo._vars["documentos"].set(False)
        dialogo._vars["noticias"].set(False)
        dialogo._atualizar_ok()
        assert dialogo._btn_ok.instate(["disabled"])
        dialogo._confirmar()
        assert recebidas == []
        assert dialogo.resultado is None
        assert destruido == []

    def test_confirmar_entrega_selecao_e_fecha(self) -> None:
        recebidas: list[SelecaoAtualizarTudo] = []
        dialogo, destruido = _dialogo(True, recebidas.append)
        dialogo._vars["noticias"].set(False)
        dialogo._vars["resumos"].set(True)
        dialogo._confirmar()
        assert recebidas == [
            SelecaoAtualizarTudo(
                documentos=True,
                noticias=False,
                resumos=True,
                mapas_mentais=False,
            )
        ]
        assert dialogo.resultado == recebidas[0]
        assert destruido == [True]

    def test_cancelar_fecha_sem_executar(self) -> None:
        chamadas: list[SelecaoAtualizarTudo] = []
        dialogo, destruido = _dialogo(True, chamadas.append)
        dialogo._cancelar()
        assert chamadas == []
        assert dialogo.resultado is None
        assert destruido == [True]

    def test_falha_ao_iniciar_fecha_e_avisa_status(self) -> None:
        from types import SimpleNamespace

        def falhar(_selecao):
            raise RuntimeError("falha inesperada")

        avisos: list[tuple[str, str]] = []
        dialogo, destruido = _dialogo(
            True, falhar
        )
        dialogo.master = SimpleNamespace(
            _set_status=lambda msg, icone="": avisos.append((msg, icone))
        )
        dialogo._confirmar()
        assert dialogo.resultado is None
        assert destruido == [True]
        assert avisos and "Não foi possível iniciar Atualizar tudo" in avisos[0][0]
