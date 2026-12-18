"""Testes da orientação sobre a busca nas sub-abas Notícias e Documentos."""

from flowscope.presentation.gui.app_tabs import TAB_CONTENT


def _texto(chave: tuple[str, str]) -> str:
    return "".join(parte for parte, _formato in TAB_CONTENT[chave][1])


class TestOrientacaoBusca:
    """As duas orientações devem mencionar os controles e o modo de busca."""

    def test_noticias_menciona_busca_e_regex(self) -> None:
        texto = _texto(("Análise Geral", "Notícias"))
        for trecho in (
            "campo de busca",
            "Regex",
            "edit-find.png",
            "só ocorre após pressionar o botão",
            "cache",
            "Apague todo o conteúdo do campo de busca",
            "restaurar a árvore completa",
        ):
            assert trecho in texto

    def test_documentos_menciona_busca_regex_e_cache(self) -> None:
        texto = _texto(("Análise do Ticker", "Documentos"))
        for trecho in (
            "campo de busca",
            "Regex",
            "edit-find.png",
            "só ocorre após pressionar o botão",
            "cache",
            "sem baixar nem extrair",
            "Apague todo o conteúdo do campo de busca",
            "restaurar a árvore completa",
        ):
            assert trecho in texto
