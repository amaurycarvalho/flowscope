"""Testes da validação e do casamento das consultas de busca."""

import pytest

from flowscope.application.chat.seguranca_regex import BuscaRegex, TimeoutRegex
from flowscope.application.documentos.busca import (
    BuscaInvalida,
    TempoBuscaExcedido,
    validar_consulta,
)


class TestValidacaoBusca:
    """Validação de campo vazio, mínimo de caracteres e expressão regular."""

    def test_campo_vazio_bloqueia_sem_regex(self) -> None:
        with pytest.raises(BuscaInvalida, match="Digite"):
            validar_consulta("", regex=False)

    def test_campo_vazio_bloqueia_com_regex(self) -> None:
        with pytest.raises(BuscaInvalida, match="Digite"):
            validar_consulta("", regex=True)

    def test_menos_de_tres_caracteres_sem_regex(self) -> None:
        with pytest.raises(BuscaInvalida, match="3 caracteres"):
            validar_consulta("ab", regex=False)

    def test_dois_espacos_nao_atingem_o_minimo(self) -> None:
        with pytest.raises(BuscaInvalida, match="3 caracteres"):
            validar_consulta("  ", regex=False)

    def test_tres_espacos_sao_consulta_valida(self) -> None:
        consulta = validar_consulta("   ", regex=False)
        assert consulta.corresponde("a   b")

    def test_regex_valida_preserva_case(self) -> None:
        consulta = validar_consulta("PETR", regex=True)
        assert consulta.regex is True
        assert consulta.corresponde("PETR4") is True
        assert consulta.corresponde("petr4") is False

    def test_regex_invalida_e_rejeitada(self) -> None:
        with pytest.raises(BuscaInvalida, match="inválida"):
            validar_consulta("(", regex=True)

    def test_regex_catastrofica_e_rejeitada(self) -> None:
        with pytest.raises(BuscaInvalida, match="insegura"):
            validar_consulta("(a+)+", regex=True)


class TestCasamentoBusca:
    """Casamento literal case-insensitive e timeout de regex."""

    def test_sem_regex_ignora_maiusculas_e_minusculas(self) -> None:
        consulta = validar_consulta("petr", regex=False)
        assert consulta.corresponde("Relatório PETR4") is True

    def test_sem_regex_exige_correspondencia_literal(self) -> None:
        consulta = validar_consulta("xyz", regex=False)
        assert consulta.corresponde("Relatório PETR4") is False

    def test_timeout_de_regex_e_sinalizado(self, monkeypatch) -> None:
        def _estourar(self, texto: str) -> bool:
            raise TimeoutRegex("tempo")

        monkeypatch.setattr(BuscaRegex, "buscar", _estourar)
        consulta = validar_consulta("abc", regex=True)
        with pytest.raises(TempoBuscaExcedido, match="tempo limite"):
            consulta.corresponde("abc")
