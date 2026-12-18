"""Estado puro e validação do formulário do filtro de Fundamentos."""

from flowscope.application.fundamental.filtros import (
    CONECTOR_E,
    FiltroFundamental,
    RegraFiltro,
    validar_filtro,
)


class FormularioFiltroFundamental:
    """Estado puro e validável das regras do diálogo de filtro."""

    def __init__(
        self: "FormularioFiltroFundamental",
        filtro_inicial: FiltroFundamental | None = None,
    ) -> None:
        """Carrega o filtro inicial ou inicia com uma regra em branco."""
        self.linhas: list[RegraFiltro] = []
        self.carregar(filtro_inicial)

    def carregar(
        self: "FormularioFiltroFundamental",
        filtro: FiltroFundamental | None,
    ) -> None:
        """Restaura as regras do filtro aplicado, ou uma regra em branco."""
        regras = list(filtro.regras) if filtro is not None else []
        if not regras:
            self.linhas = [RegraFiltro("", "", "", CONECTOR_E)]
            return
        self.linhas = [
            _normalizar_primeira(regra, indice)
            for indice, regra in enumerate(regras)
        ]

    def adicionar_regra(self: "FormularioFiltroFundamental") -> int:
        """Acrescenta uma regra em branco e devolve seu índice."""
        self.linhas.append(RegraFiltro("", "", "", CONECTOR_E))
        return len(self.linhas) - 1

    def remover_regra(
        self: "FormularioFiltroFundamental", indice: int
    ) -> None:
        """Remove a regra do índice informado, se existir."""
        if 0 <= indice < len(self.linhas):
            del self.linhas[indice]
        if self.linhas:
            self.linhas[0] = _normalizar_primeira(self.linhas[0], 0)

    def limpar(self: "FormularioFiltroFundamental") -> None:
        """Remove todas as regras do formulário."""
        self.linhas = []

    def definir_regra(
        self: "FormularioFiltroFundamental",
        indice: int,
        *,
        coluna: str | None = None,
        operador: str | None = None,
        valor: str | None = None,
        conector: str | None = None,
    ) -> None:
        """Atualiza parcialmente uma regra existente do formulário."""
        if not 0 <= indice < len(self.linhas):
            return
        atual = self.linhas[indice]
        self.linhas[indice] = RegraFiltro(
            coluna=atual.coluna if coluna is None else coluna,
            operador=atual.operador if operador is None else operador,
            valor=atual.valor if valor is None else valor,
            conector=(
                CONECTOR_E
                if indice == 0
                else (atual.conector if conector is None else conector)
            ),
        )

    def filtro(
        self: "FormularioFiltroFundamental",
    ) -> FiltroFundamental:
        """Devolve o filtro montado a partir das linhas atuais."""
        regras = tuple(
            _normalizar_primeira(regra, indice)
            for indice, regra in enumerate(self.linhas)
        )
        return FiltroFundamental(regras)

    def validar(self: "FormularioFiltroFundamental") -> list[str]:
        """Valida o filtro montado e devolve as mensagens de erro."""
        return validar_filtro(self.filtro())

    def aplicar(
        self: "FormularioFiltroFundamental",
    ) -> FiltroFundamental | None:
        """Devolve o filtro se válido, ou ``None`` com os erros preservados."""
        if self.validar():
            return None
        return self.filtro()


def _normalizar_primeira(regra: RegraFiltro, indice: int) -> RegraFiltro:
    """Garante que a primeira regra ignore o conector."""
    if indice > 0:
        return regra
    return RegraFiltro(
        coluna=regra.coluna,
        operador=regra.operador,
        valor=regra.valor,
        conector=CONECTOR_E,
    )
