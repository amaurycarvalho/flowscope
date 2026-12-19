"""Consolidação determinística de limitações da avaliação."""

from flowscope.domain.fundamental.dados import DadosAvaliacao
from flowscope.domain.fundamental.models import (
    ClasseEconomica,
    ComposicaoFiagro,
    Filosofia,
)

_LIMITACOES_ECONOMIA = {
    ClasseEconomica.CICLICA: (
        "Empresa cíclica: contexto do ciclo registrado na interpretação."
    ),
    ClasseEconomica.INTENSIVA_CAPITAL: (
        "Empresa intensiva em capital: caixa e dívida lidos na natureza de capital."
    ),
    ClasseEconomica.BANCO: (
        "Banco: critérios regulatórios substituem liquidez corrente e FCF."
    ),
    ClasseEconomica.SEGURADORA: (
        "Seguradora: solvência e reservas substituem FCF tradicional."
    ),
}


def _limitacoes_economia(dados: DadosAvaliacao) -> list[str]:
    """Retorna limitações econômicas aplicáveis à classe do ativo."""
    if dados.classe not in ("ACAO", "BDR"):
        return []
    mensagem = _LIMITACOES_ECONOMIA.get(dados.economia())
    return [mensagem] if mensagem is not None else []

def _limitacoes_classe(dados: DadosAvaliacao) -> list[str]:
    """Retorna limitações específicas da classe e subtipo."""
    itens: list[str] = []
    if dados.classe == "ETF":
        itens.append(
            "ETF: desconto/prêmio ao NAV não é tratado como margem de segurança fundamentalista."
        )
    if (
        dados.classe == "FII"
        and dados.sub_tipo == "fiagro"
        and dados.composicao() is ComposicaoFiagro.DESCONHECIDA
    ):
        itens.append("FIAGRO sem composição predominante identificada.")
    if dados.classe == "FII" and dados.sub_tipo == "fiinfra":
        itens.append(
            "FIINFRA avaliado por sua natureza própria, sem regras de FII imobiliário."
        )
    if dados.classe == "BDR" and _sem_fundamentos_subjacente(dados):
        itens.append("BDR sem fundamentos da companhia subjacente.")
    return itens

def _limitacoes(dados: DadosAvaliacao, filosofia: Filosofia) -> tuple[str, ...]:
    """Consolida limitações declaradas e específicas da classe."""
    limitacoes = [
        *dados.limitacoes,
        *_limitacoes_economia(dados),
        *_limitacoes_classe(dados),
    ]
    if (
        filosofia is Filosofia.BUFFETT
        and dados.roic is not None
        and dados.wacc is None
    ):
        limitacoes.append(
            "WACC ausente: limiar explícito de ROIC de 12% usado como proxy."
        )
    return tuple(dict.fromkeys(limitacoes))

def _sem_fundamentos_subjacente(dados: DadosAvaliacao) -> bool:
    """Indica ausência de fundamentos da subjacente de BDR."""
    if dados.classe != "BDR":
        return False
    if dados.fundamentos_subjacente is False:
        return True
    return all(
        getattr(dados, campo) is None
        for campo in ("pl", "pvp", "lpa", "vpa", "lucro_liquido")
    )
