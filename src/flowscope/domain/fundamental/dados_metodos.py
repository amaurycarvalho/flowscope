"""Métodos e propriedades derivadas dos dados de avaliação."""

from decimal import Decimal

from flowscope.domain.fundamental.classificacao_fundamental import (
    classificar_economica,
    normalizar_composicao_fiagro,
)
from flowscope.domain.fundamental.models import ClasseEconomica, ComposicaoFiagro


class DadosMetodos:
    """Métodos auxiliares compartilhados por ``DadosAvaliacao``."""

    def obter(
        self: "DadosMetodos", campo: str, padrao: object | None = None
    ) -> object | None:
        """Lê um campo declarado ou uma entrada extra normalizada."""
        if hasattr(self, campo):
            return getattr(self, campo)
        return self.extras.get(campo, padrao)

    @property
    def classe(self: "DadosMetodos") -> str:
        """Retorna o tipo de ativo em maiúsculas."""
        return self.tipo.strip().upper()

    @property
    def sub_tipo(self: "DadosMetodos") -> str:
        """Retorna o subtipo em minúsculas."""
        return self.subtipo.strip().lower()

    def economia(self: "DadosMetodos") -> ClasseEconomica:
        """Classifica a empresa economicamente para ajuste de critérios."""
        return classificar_economica(
            self.setor,
            self.subsetor,
            self.classificacao_economica,
        )

    def composicao(self: "DadosMetodos") -> ComposicaoFiagro:
        """Normaliza a composição predominante de FIAGRO."""
        return normalizar_composicao_fiagro(self.composicao_fiagro)

    def contagem_lucro_positivo(self: "DadosMetodos") -> int | None:
        """Retorna os anos com lucro positivo em 10 anos, se disponíveis."""
        if self.serie_lucros_10a:
            return sum(
                1
                for valor in self.serie_lucros_10a
                if valor is not None and valor > 0
            )
        return self.anos_lucro_positivo_10

    def contagem_dividendos(self: "DadosMetodos") -> int | None:
        """Retorna os anos consecutivos com dividendo, se disponíveis."""
        if self.serie_dividendos_10a:
            consecutivos = 0
            for valor in self.serie_dividendos_10a:
                if valor is not None and valor > 0:
                    consecutivos += 1
                else:
                    break
            return consecutivos
        return self.anos_dividendos_consecutivos

    def roe_5a(self: "DadosMetodos") -> Decimal | None:
        """Calcula a média de ROE dos 5 anos quando a série está presente."""
        if self.roe_medio_5a is not None:
            return self.roe_medio_5a
        valores = [v for v in self.serie_roe_5a if v is not None]
        if valores:
            return sum(valores, Decimal(0)) / Decimal(len(valores))
        if self._usa_proxy_corrente():
            return self.roe
        return None

    def margem_operacional_5a(self: "DadosMetodos") -> Decimal | None:
        """Calcula a média de margem operacional de 5 anos."""
        if self.margem_operacional_media_5a is not None:
            return self.margem_operacional_media_5a
        valores = [v for v in self.serie_margem_operacional_5a if v is not None]
        if valores:
            return sum(valores, Decimal(0)) / Decimal(len(valores))
        if self._usa_proxy_corrente():
            return self.margem_operacional
        return None

    def _usa_proxy_corrente(self: "DadosMetodos") -> bool:
        """Indica se o pacote autoriza proxies correntes versionados."""
        extras = getattr(self, "extras", None)
        return bool(isinstance(extras, dict) and extras.get("proxy_corrente"))

    def cagr_receita(self: "DadosMetodos") -> Decimal | None:
        """Retorna o CAGR de receita/LPA quando informado ou calculável."""
        if self.cagr_receita_lpa is not None:
            return self.cagr_receita_lpa
        valores = [v for v in self.serie_receita_10a if v is not None]
        if len(valores) < 2:
            return None
        inicial, final = valores[0], valores[-1]
        if inicial <= 0 or final <= 0:
            return None
        anos = len(valores) - 1
        return (final / inicial) ** (Decimal(1) / Decimal(anos)) - Decimal(1)
