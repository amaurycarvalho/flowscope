from flowscope.infrastructure.b3.bdr.news import filtrar_avisos, titulo_e_aviso


class TestFiltroAvisos:
    def test_titulo_com_ticker_completo_e_plural(self):
        assert titulo_e_aviso(
            "EXXON MOBIL (EXXO34) - Avisos aos Acionistas", "EXXO"
        )
        itens = [
            {
                "idNoticia": 10,
                "titulo": "EXXON MOBIL (EXXO34) - Avisos aos Acionistas",
            }
        ]
        avisos = filtrar_avisos(itens, "EXXO34")
        assert [aviso.id_noticia for aviso in avisos] == ["10"]

    def test_titulo_com_raiz_sem_sufixo_e_singular(self):
        itens = [
            {
                "idNoticia": 11,
                "titulo": "EXXON MOBIL (EXXO) - Aviso aos Acionistas",
            }
        ]
        assert len(filtrar_avisos(itens, "EXXO34")) == 1

    def test_raiz_diferente_e_rejeitada(self):
        itens = [
            {
                "idNoticia": 12,
                "titulo": "EXXON MOBIL (EXXO34) - Aviso aos Acionistas",
            }
        ]
        assert filtrar_avisos(itens, "PETR4") == []
        assert filtrar_avisos(itens, "AURA33") == []

    def test_raiz_embutida_em_outra_palavra_e_rejeitada(self):
        assert not titulo_e_aviso(
            "DEXXOS PAR (DEXP-N1) - Aviso aos Acionistas", "EXXO"
        )
        assert not titulo_e_aviso(
            "DEXXOS PAR (DEXXO) - Aviso aos Acionistas", "EXXO"
        )
        itens = [
            {
                "idNoticia": 13,
                "titulo": "DEXXOS PAR (DEXP-N1) - Aviso aos Acionistas",
            }
        ]
        assert filtrar_avisos(itens, "EXXO34") == []

    def test_deduplicacao_por_id(self):
        itens = [
            {
                "idNoticia": 14,
                "titulo": "EXXON MOBIL (EXXO34) - Aviso aos Acionistas",
            },
            {
                "NwsMsg": {
                    "idNoticia": 14,
                    "titulo": "EXXON MOBIL (EXXO34) - Aviso aos Acionistas",
                }
            },
        ]
        assert len(filtrar_avisos(itens, "EXXO34")) == 1
