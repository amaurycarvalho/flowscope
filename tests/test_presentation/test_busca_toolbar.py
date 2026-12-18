"""Testes headless do estado e dos modos do cluster de busca."""

from flowscope.presentation.gui.widgets.busca_toolbar import (
    busca_habilitada,
    deve_limpar_filtro,
    modo_botao,
)


class TestEstadoBuscaToolbar:
    """Decisões puras de habilitação e fallback textual."""

    def test_campo_vazio_desabilita_busca(self) -> None:
        assert busca_habilitada("") is False

    def test_espaco_habilitacao_nao_aplica_strip(self) -> None:
        assert busca_habilitada(" ") is True

    def test_texto_habilitacao(self) -> None:
        assert busca_habilitada("abc") is True

    def test_sem_loader_usa_fallback_textual(self) -> None:
        assert modo_botao(None) == "texto"

    def test_loader_usa_icone(self) -> None:
        assert modo_botao(lambda _nome: object()) == "icone"


class TestLimpezaPorCampoVazio:
    """Esvaziar o campo por completo aciona a limpeza uma única vez."""

    def test_transicao_de_texto_para_vazio_limpa(self) -> None:
        assert deve_limpar_filtro("", False) is True

    def test_campo_ja_vazio_nao_dispara_limpeza(self) -> None:
        assert deve_limpar_filtro("", True) is False

    def test_campo_com_texto_nao_limpa(self) -> None:
        assert deve_limpar_filtro("abc", False) is False
        assert deve_limpar_filtro("abc", True) is False
