from datetime import date
from decimal import Decimal

from flowscope.infrastructure.b3.bdr import (
    parse_dividendo,
    parse_dividendos,
    parse_identidade,
)


class TestMultiplosEventos:
    def test_dois_eventos_no_mesmo_aviso(self):
        texto = (
            "O Banco B3 S.A. , na qualidade de depositário, informa dois "
            "pagamentos de Dividendos. Evento 1: valor prévio de R$ 0,10 por "
            "BDR, aos titulares de BDRs em 10/02/2026. Evento 2: valor prévio "
            "de R$ 0,20 por BDR, aos titulares de BDRs em 10/03/2026."
        )
        eventos = parse_dividendos(texto)
        assert len(eventos) == 2
        assert [evento.valor for evento in eventos] == [
            Decimal("0.10"),
            Decimal("0.20"),
        ]
        assert [evento.data_com for evento in eventos] == [
            date(2026, 2, 10),
            date(2026, 3, 10),
        ]
        assert all(evento.fonte == "BDR" for evento in eventos)
        assert parse_dividendo(texto).valor == Decimal("0.10")

    def test_evento_invalido_e_ignorado_sem_descartar_valido(self):
        texto = (
            "Evento sem data: valor prévio de R$ 0,10 por BDR. "
            "Evento válido: valor prévio de R$ 0,20 por BDR, aos titulares "
            "de BDRs em 10/02/2026."
        )
        eventos = parse_dividendos(texto)
        assert len(eventos) == 1
        assert eventos[0].valor == Decimal("0.20")
        assert eventos[0].data_com == date(2026, 2, 10)

    def test_evento_com_data_sem_valor_e_ignorado(self):
        texto = (
            "Sem valor: titulares de BDRs em 05/02/2026. "
            "Válido: valor prévio de R$ 0,30 por BDR, titulares de BDRs em "
            "10/02/2026."
        )
        eventos = parse_dividendos(texto)
        assert len(eventos) == 1
        assert eventos[0].valor == Decimal("0.30")
        assert eventos[0].data_com == date(2026, 2, 10)


class TestVariantesValorData:
    def test_record_date_em_ingles_e_valor_com_muitas_casas(self):
        texto = (
            "O Banco B3 S.A. , na qualidade de depositário, informa "
            "record date February 10, 2026 e valor prévio de "
            "R$ 0,455484428 por BDR."
        )
        evento = parse_dividendo(texto)
        assert evento is not None
        assert evento.data_com == date(2026, 2, 10)
        assert evento.valor == Decimal("0.455484428")

    def test_data_com_em_portugues_por_extenso(self):
        texto = (
            "valor prévio de R$ 0,50 por BDR, data-com "
            "10 de fevereiro de 2026."
        )
        evento = parse_dividendo(texto)
        assert evento is not None
        assert evento.data_com == date(2026, 2, 10)
        assert evento.valor == Decimal("0.50")

    def test_variantes_de_valor_por_bdr_e_pagamento(self):
        texto = (
            "The Bank of New York Mellon, as Depositary, informs payment "
            "will be completed on March 16, 2026. Valor de R$ 0,25 per BDR, "
            "record date February 10, 2026."
        )
        evento = parse_dividendo(texto)
        assert evento is not None
        assert evento.valor == Decimal("0.25")
        assert evento.data_com == date(2026, 2, 10)
        assert evento.data_pagamento == date(2026, 3, 16)

    def test_isin_ancorado_em_codigo_isin(self):
        texto = (
            "Outro código ABCDEF123456. Empresa: Exxon Mobil Corporation, "
            "código ISIN BREXXOBDR006. Valor prévio de R$ 0,50 por BDR, "
            "aos titulares de BDRs em 10/02/2026."
        )
        identidade = parse_identidade(texto)
        assert identidade.isin == "BREXXOBDR006"
