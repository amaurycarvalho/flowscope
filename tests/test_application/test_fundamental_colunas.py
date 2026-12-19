"""Testes puros da seleção de colunas visíveis de Fundamentos."""

from flowscope.application.fundamental.colunas import (
    COLUNAS_FIXAS,
    COLUNAS_SELECIONAVEIS,
    PreferenciaColunasFundamental,
    colunas_com_conteudo,
    colunas_efetivas,
    preferencia_de_selecao,
)
from flowscope.application.fundamental.linhas import montar_linhas


def _linhas_sinteticas() -> list[tuple[str, ...]]:
    return montar_linhas({"PETR4": {}})


class TestColunasComConteudo:
    def test_sem_linhas_considera_todas_visiveis(self):
        ids = {coluna_id for coluna_id, _ in COLUNAS_SELECIONAVEIS}
        assert colunas_com_conteudo([]) == frozenset(ids)

    def test_oculta_colunas_todas_na_e_mantem_as_com_conteudo(self):
        conteudo = colunas_com_conteudo(_linhas_sinteticas())
        assert "tipo" in conteudo
        assert "p" not in conteudo
        assert "ffo_receita_12m" not in conteudo

    def test_coluna_com_um_valor_nao_na_permanece_com_conteudo(self):
        linhas = _linhas_sinteticas()
        indice_p = 4
        linhas[0] = linhas[0][:indice_p] + ("10,00",) + linhas[0][indice_p + 1:]
        assert "p" in colunas_com_conteudo(linhas)


class TestColunasEfetivas:
    def test_padrao_mantem_fixas_e_oculta_todas_na(self):
        visiveis = colunas_efetivas(
            PreferenciaColunasFundamental(), _linhas_sinteticas()
        )
        assert set(COLUNAS_FIXAS) <= visiveis
        assert "tipo" in visiveis
        assert "p" not in visiveis

    def test_fixas_visiveis_mesmo_com_nome_na(self):
        visiveis = colunas_efetivas(
            PreferenciaColunasFundamental(), _linhas_sinteticas()
        )
        assert "ticker" in visiveis
        assert "nome" in visiveis

    def test_forcadas_visiveis_reexibem_coluna_na(self):
        preferencia = PreferenciaColunasFundamental(
            forcadas_visiveis=frozenset({"p"})
        )
        visiveis = colunas_efetivas(preferencia, _linhas_sinteticas())
        assert "p" in visiveis

    def test_forcadas_ocultas_escondem_coluna_com_conteudo(self):
        preferencia = PreferenciaColunasFundamental(
            forcadas_ocultas=frozenset({"tipo"})
        )
        visiveis = colunas_efetivas(preferencia, _linhas_sinteticas())
        assert "tipo" not in visiveis

    def test_preferencia_ignora_colunas_fixas_e_desconhecidas(self):
        preferencia = PreferenciaColunasFundamental(
            forcadas_ocultas=frozenset({"ticker", "nome", "inexistente"})
        )
        visiveis = colunas_efetivas(preferencia, _linhas_sinteticas())
        assert "ticker" in visiveis
        assert "nome" in visiveis


class TestPreferenciaDeSelecao:
    def test_selecao_igual_ao_padrao_nao_cria_overrides(self):
        linhas = _linhas_sinteticas()
        padrao = colunas_efetivas(PreferenciaColunasFundamental(), linhas)
        preferencia = preferencia_de_selecao(padrao, linhas)
        assert preferencia == PreferenciaColunasFundamental()

    def test_reexibir_coluna_na_cria_override_visivel(self):
        linhas = _linhas_sinteticas()
        padrao = colunas_efetivas(PreferenciaColunasFundamental(), linhas)
        preferencia = preferencia_de_selecao(padrao | {"p"}, linhas)
        assert preferencia.forcadas_visiveis == frozenset({"p"})
        assert preferencia.forcadas_ocultas == frozenset()

    def test_ocultar_coluna_com_conteudo_cria_override_oculto(self):
        linhas = _linhas_sinteticas()
        padrao = colunas_efetivas(PreferenciaColunasFundamental(), linhas)
        preferencia = preferencia_de_selecao(padrao - {"tipo"}, linhas)
        assert preferencia.forcadas_visiveis == frozenset()
        assert preferencia.forcadas_ocultas == frozenset({"tipo"})

    def test_round_trip_da_selecao_preserva_colunas_efetivas(self):
        linhas = _linhas_sinteticas()
        selecionadas = frozenset(
            {"ticker", "nome", "tipo", "p", "dividend_yield"}
        )
        preferencia = preferencia_de_selecao(selecionadas, linhas)
        efetivas = colunas_efetivas(preferencia, linhas)
        assert efetivas == selecionadas
