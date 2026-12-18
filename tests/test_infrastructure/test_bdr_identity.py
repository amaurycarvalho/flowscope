from datetime import date

from flowscope.infrastructure.b3.bdr import parse_dividendo, parse_dividendos
from flowscope.infrastructure.b3.bdr.parser import parse_identidade
from flowscope.infrastructure.b3.bdr.provider import BdrDividendProvider

REFERENCIA = date(2026, 12, 18)

_IDENTIDADE_SEM_DIVIDENDO = (
    "O Banco B3 S.A. , na qualidade de depositário e emissor do Programa de "
    "BDR Nível I Não Patrocinado da Exxon Mobil Corporation , código ISIN "
    "BREXXOBDR006, comunica a alteração do programa."
)


class _Cliente:
    def __init__(self, itens, pdfs):
        self._itens = itens
        self._pdfs = pdfs

    def coletar_noticias(self, agencia, palavra, inicio, fim):
        return list(self._itens)

    def obter_pdf_de_aviso(self, id_noticia, data_noticia):
        return self._pdfs.get(id_noticia)


class TestIdentidadeSeparada:
    def test_parse_identidade_sem_valor_nem_data(self):
        identidade = parse_identidade(_IDENTIDADE_SEM_DIVIDENDO)
        assert identidade is not None
        assert identidade.valor is None
        assert identidade.data_com is None
        assert identidade.depositario == "Banco B3 S.A."
        assert identidade.empresa == "Exxon Mobil Corporation"
        assert identidade.isin == "BREXXOBDR006"
        assert identidade.nivel_programa == "Nível I Não Patrocinado"
        assert parse_dividendo(_IDENTIDADE_SEM_DIVIDENDO) is None
        assert parse_dividendos(_IDENTIDADE_SEM_DIVIDENDO) == []

    def test_provider_preenche_identidade_mesmo_sem_dividendo(self, tmp_path):
        cliente = _Cliente(
            [
                {
                    "idNoticia": 1,
                    "titulo": "EXXON MOBIL (EXXO) - Aviso aos Acionistas",
                    "dataPublicacao": "10/11/2025",
                }
            ],
            {"1": b"pdf-identidade"},
        )
        provider = BdrDividendProvider(
            client=cliente,
            cache_dir=tmp_path,
            extractor=lambda _d: _IDENTIDADE_SEM_DIVIDENDO,
        )
        dados = provider.obter_dados_bdr("EXXO34", REFERENCIA)
        assert dados is not None
        assert dados.dividendos == ()
        assert dados.nome_depositario == "Banco B3 S.A."
        assert dados.nome_empresa == "Exxon Mobil Corporation"
        assert dados.isin == "BREXXOBDR006"
        assert dados.nivel_programa == "Nível I Não Patrocinado"

    def test_identidade_mais_recente_prevalece(self, tmp_path):
        textos = {
            b"antigo": (
                "Programa de BDR Nível I da Exxon Mobil Corporation, "
                "código ISIN BREXXOBDR006. Valor prévio de R$ 0,40 por BDR, "
                "aos titulares de BDRs em 10/08/2025."
            ),
            b"novo": (
                "Programa de BDR Nível II da Exxon Mobil Corporation, "
                "código ISIN BREXXOBDR006. Valor prévio de R$ 0,50 por BDR, "
                "aos titulares de BDRs em 10/11/2025."
            ),
        }
        cliente = _Cliente(
            [
                {
                    "idNoticia": 1,
                    "titulo": "EXXON MOBIL (EXXO) - Aviso aos Acionistas",
                    "dataPublicacao": "10/08/2025",
                },
                {
                    "idNoticia": 2,
                    "titulo": "EXXON MOBIL (EXXO) - Aviso aos Acionistas",
                    "dataPublicacao": "10/11/2025",
                },
            ],
            {"1": b"antigo", "2": b"novo"},
        )
        provider = BdrDividendProvider(
            client=cliente,
            cache_dir=tmp_path,
            extractor=lambda dados: textos[dados],
        )
        resultado = provider.obter_dados_bdr("EXXO34", REFERENCIA)
        assert resultado is not None
        assert resultado.nivel_programa == "Nível II"
        assert len(resultado.dividendos) == 2

    def test_campo_ausente_no_aviso_novo_usa_anterior(self, tmp_path):
        textos = {
            b"antigo": (
                "Depositário: Banco B3 S.A. Empresa: Exxon Mobil Corporation. "
                "Valor prévio de R$ 0,40 por BDR, aos titulares de BDRs em "
                "10/08/2025."
            ),
            b"novo": (
                "Programa de BDR Nível II da Exxon Mobil Corporation. "
                "Valor prévio de R$ 0,50 por BDR, aos titulares de BDRs em "
                "10/11/2025."
            ),
        }
        cliente = _Cliente(
            [
                {
                    "idNoticia": 2,
                    "titulo": "EXXON MOBIL (EXXO) - Aviso aos Acionistas",
                    "dataPublicacao": "10/11/2025",
                },
                {
                    "idNoticia": 1,
                    "titulo": "EXXON MOBIL (EXXO) - Aviso aos Acionistas",
                    "dataPublicacao": "10/08/2025",
                },
            ],
            {"1": b"antigo", "2": b"novo"},
        )
        provider = BdrDividendProvider(
            client=cliente,
            cache_dir=tmp_path,
            extractor=lambda dados: textos[dados],
        )
        resultado = provider.obter_dados_bdr("EXXO34", REFERENCIA)
        assert resultado is not None
        assert resultado.nivel_programa == "Nível II"
        assert resultado.nome_depositario == "Banco B3 S.A."
