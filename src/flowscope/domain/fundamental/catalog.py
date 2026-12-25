"""Catálogo versionado de critérios, pesos e parâmetros do motor."""

import hashlib
from collections.abc import Iterator
from dataclasses import dataclass, replace
from decimal import Decimal

from flowscope.domain.fundamental.models import (
    CriterioDefinicao,
    Dimensao,
    Filosofia,
    ParametrosGB,
)

_ZERO = Decimal(0)

GB_PARAMS_V1 = ParametrosGB(versao="GB_PARAMS_V1")

GB_PARAMS_V2 = ParametrosGB(
    versao="GB_PARAMS_V2",
    cobertura_minima_ponderada=Decimal("0.50"),
    cobertura_minima_confianca_alta=Decimal("0.75"),
)


def _d(
    id_: str,
    nome: str,
    filosofia: Filosofia,
    dimensao: Dimensao,
    peso: int,
    critico: bool,
    formula: str,
    justificativa: str,
    classes: tuple[str, ...],
) -> CriterioDefinicao:
    """Constrói uma definição de critério com peso inteiro convertido."""
    return CriterioDefinicao(
        id=id_,
        nome=nome,
        filosofia=filosofia,
        dimensao=dimensao,
        peso=Decimal(peso),
        critico=critico,
        formula=formula,
        justificativa=justificativa,
        classes=classes,
        versao="GB_CRITERIA_V1",
    )


_ACOES = ("ACAO", "BDR")
_GRAHAM = Filosofia.GRAHAM
_BUFFETT = Filosofia.BUFFETT
_QUALIDADE = Dimensao.QUALIDADE
_PRECO = Dimensao.PRECO


def _criterios_acoes() -> tuple[CriterioDefinicao, ...]:
    """Retorna as definições de ações para Graham e Buffett."""
    return (
        _d("g_solidez", "Solidez financeira", _GRAHAM, _QUALIDADE, 25, True,
           "liquidez corrente e dívida bruta/PL", "proteção contra insolvência", _ACOES),
        _d("g_estabilidade_lucros", "Estabilidade dos lucros", _GRAHAM, _QUALIDADE, 20, False,
           "anos com lucro positivo", "lucros persistentes", _ACOES),
        _d("g_historico_dividendos", "Histórico de dividendos", _GRAHAM, _QUALIDADE, 15, False,
           "anos consecutivos com dividendo", "disciplina de distribuição", _ACOES),
        _d("g_crescimento_lpa", "Crescimento do LPA", _GRAHAM, _QUALIDADE, 15, False,
           "CAGR do LPA em 10 anos", "crescimento real do lucro por ação", _ACOES),
        _d("g_qualidade_ativos", "Qualidade dos ativos", _GRAHAM, _QUALIDADE, 15, False,
           "VPA positivo e ROIC", "rentabilidade sobre o capital investido", _ACOES),
        _d("g_tamanho_liquidez", "Tamanho e liquidez", _GRAHAM, _QUALIDADE, 10, False,
           "valor de mercado e volume médio", "liquidez para entrada e saída", _ACOES),
        _d("g_pl", "P/L", _GRAHAM, _PRECO, 20, False,
           "preço / lucro por ação", "Graham clássico limita P/L a 15", _ACOES),
        _d("g_pvp", "P/VP", _GRAHAM, _PRECO, 20, False,
           "preço / valor patrimonial", "Graham clássico limita P/VP a 1,5", _ACOES),
        _d("g_margem_seguranca", "Margem de segurança Graham", _GRAHAM, _PRECO, 45, True,
           "(GrahamNumber - preço) / GrahamNumber",
           "margem de segurança clássica contra perda permanente", _ACOES),
        _d("g_dy_cobertura", "Dividend yield com cobertura", _GRAHAM, _PRECO, 15, False,
           "DY 12m com cobertura confirmada", "evita premiar dividendo insustentável", _ACOES),
        _d("b_moat", "Moat", _BUFFETT, _QUALIDADE, 20, True,
           "rubrica estruturada", "vantagem competitiva duradoura", _ACOES),
        _d("b_gestao", "Gestão e alocação de capital", _BUFFETT, _QUALIDADE, 15, False,
           "rubrica estruturada", "qualidade da gestão e do capital alocado", _ACOES),
        _d("b_compreensibilidade", "Compreensibilidade do negócio", _BUFFETT, _QUALIDADE, 10, False,
           "rubrica estruturada", "entender modelo de negócio e riscos", _ACOES),
        _d("b_roe", "ROE consistente", _BUFFETT, _QUALIDADE, 12, False,
           "média e consistência do ROE em 5 anos", "retorno consistente sobre patrimônio", _ACOES),
        _d("b_roic", "ROIC acima do custo de capital", _BUFFETT, _QUALIDADE, 12, True,
           "ROIC - WACC ou ROIC >= limiar", "geração de valor sobre o capital", _ACOES),
        _d("b_margens", "Margens operacionais e estabilidade", _BUFFETT, _QUALIDADE, 8, False,
           "margem operacional média e dispersão", "poder de precificação e estabilidade", _ACOES),
        _d("b_endividamento", "Endividamento sustentável", _BUFFETT, _QUALIDADE, 8, False,
           "dívida líquida/PL e dívida líquida/EBITDA", "solidez do balanço", _ACOES),
        _d("b_conversao_caixa", "Conversão de lucro em caixa", _BUFFETT, _QUALIDADE, 5, False,
           "FCF / lucro líquido", "lucro convertido em caixa", _ACOES),
        _d("b_crescimento", "Crescimento econômico sustentável", _BUFFETT, _QUALIDADE, 5, False,
           "CAGR de receita/LPA", "crescimento compatível com ROIC", _ACOES),
        _d("b_previsibilidade", "Previsibilidade dos resultados", _BUFFETT, _QUALIDADE, 5, False,
           "regularidade de lucro e margem", "resultados previsíveis", _ACOES),
        _d("b_valor_intrinseco", "Valor intrínseco e margem de segurança", _BUFFETT, _PRECO, 70, True,
           "(valor intrínseco - preço) / valor intrínseco",
           "margem de segurança sobre valor intrínseco", _ACOES),
        _d("b_multiplos_sanidade", "Múltiplos de sanidade", _BUFFETT, _PRECO, 30, False,
           "P/L, P/VP e EV/EBIT como sanity check", "consistência com o valuation", _ACOES),
    )


def _criterios_etf() -> tuple[CriterioDefinicao, ...]:
    """Retorna as definições específicas de ETF."""
    classes = ("ETF",)
    return (
        _d("e_ativos_subjacentes", "Qualidade dos ativos subjacentes", _GRAHAM, _QUALIDADE, 25, True,
           "look-through da carteira", "qualidade depende da carteira subjacente", classes),
        _d("e_concentracao", "Concentração e diversificação", _GRAHAM, _QUALIDADE, 15, False,
           "concentração da carteira", "diversificação efetiva", classes),
        _d("e_custos", "Custos de administração", _GRAHAM, _QUALIDADE, 15, False,
           "taxa de administração", "custo reduz retorno de longo prazo", classes),
        _d("e_tracking", "Tracking error e difference", _GRAHAM, _QUALIDADE, 15, False,
           "tracking error e difference", "aderência ao índice", classes),
        _d("e_liquidez", "Liquidez e spread", _GRAHAM, _QUALIDADE, 10, False,
           "volume e spread", "custo de negociação", classes),
        _d("e_replicacao_custodia", "Replicação, custódia e contraparte", _GRAHAM, _QUALIDADE, 15, False,
           "método de replicação e custódia", "risco operacional e de contraparte", classes),
        _d("e_governanca", "Qualidade das informações e governança", _GRAHAM, _QUALIDADE, 5, False,
           "transparência e governança", "qualidade da informação ao investidor", classes),
        _d("e_valuation_agregado", "Valuation agregado com margem de segurança", _GRAHAM, _PRECO, 70, True,
           "look-through e margem de segurança sobre valor intrínseco",
           "desconto de NAV não é margem de segurança fundamentalista", classes),
        _d("e_sanity_custos", "Sanity check de custos e desvios", _GRAHAM, _PRECO, 30, False,
           "custos e desvios frente ao índice", "consistência do preço", classes),
    )


def _criterios_fii_papel() -> tuple[CriterioDefinicao, ...]:
    """Retorna as definições de FII de papel."""
    classes = ("FII.Papel", "FII.Hibrido")
    return (
        _d("fp_credito", "Qualidade dos CRIs/devedores e garantias", _GRAHAM, _QUALIDADE, 25, True,
           "qualidade de crédito e garantias", "risco de crédito é central no papel", classes),
        _d("fp_ltv_concentracao", "LTV e concentração", _GRAHAM, _QUALIDADE, 15, False,
           "LTV e concentração", "mitigação de perdas", classes),
        _d("fp_inadimplencia", "Inadimplência e renegociações", _GRAHAM, _QUALIDADE, 20, False,
           "inadimplência e renegociação", "qualidade da carteira de crédito", classes),
        _d("fp_distribuicoes", "Sustentabilidade das distribuições", _GRAHAM, _QUALIDADE, 20, False,
           "distribuições sobre geração de caixa", "distribuição coberta", classes),
        _d("fp_alavancagem", "Endividamento e alavancagem", _GRAHAM, _QUALIDADE, 10, False,
           "endividamento", "alavancagem limitada", classes),
        _d("fp_tamanho_liquidez", "Tamanho e liquidez", _GRAHAM, _QUALIDADE, 10, False,
           "patrimônio e liquidez", "escala e negociabilidade", classes),
        _d("fp_nav_margem", "Desconto sobre NAV ajustado ao crédito", _GRAHAM, _PRECO, 40, True,
           "(NAV ajustado - preço) / NAV ajustado", "margem sobre valor econômico realizável", classes),
        _d("fp_rendimento", "Rendimento sustentável com cobertura", _GRAHAM, _PRECO, 30, False,
           "rendimento com cobertura", "rendimento não é prêmio sem cobertura", classes),
        _d("fp_multiplos", "Múltiplos de sanidade P/VP e P/FFO", _GRAHAM, _PRECO, 30, False,
           "P/VP e P/FFO", "consistência de preço", classes),
        _d("fb_credito", "Qualidade de crédito e garantias", _BUFFETT, _QUALIDADE, 25, True,
           "qualidade de crédito e garantias", "qualidade dos ativos", classes),
        _d("fb_gestao", "Gestão e alocação de capital", _BUFFETT, _QUALIDADE, 15, False,
           "rubrica estruturada", "gestão qualificada", classes),
        _d("fb_previsibilidade", "Previsibilidade e cobertura das distribuições", _BUFFETT, _QUALIDADE, 20, False,
           "regularidade e cobertura", "fluxo previsível", classes),
        _d("fb_indexadores", "Indexadores, spreads e concentração", _BUFFETT, _QUALIDADE, 15, False,
           "indexadores, spreads e concentração", "proteção e diversificação", classes),
        _d("fb_alavancagem", "Alavancagem", _BUFFETT, _QUALIDADE, 10, False,
           "endividamento", "balanço conservador", classes),
        _d("fb_governanca", "Governança e transparência", _BUFFETT, _QUALIDADE, 15, False,
           "rubrica estruturada", "alinhamento de interesses", classes),
        _d("fb_valor_intrinseco", "Valor intrínseco/NAV ajustado com margem", _BUFFETT, _PRECO, 70, True,
           "(NAV ajustado - preço) / NAV ajustado", "margem sobre valor econômico", classes),
        _d("fb_sanity", "Sanity check de rendimento e múltiplos", _BUFFETT, _PRECO, 30, False,
           "rendimento e múltiplos", "consistência de preço", classes),
    )


def _criterios_fii_tijolo() -> tuple[CriterioDefinicao, ...]:
    """Retorna as definições de FII de tijolo e híbrido."""
    classes = ("FII.Tijolo", "FII.Hibrido")
    return (
        _d("ft_imoveis", "Qualidade, localização e laudos", _GRAHAM, _QUALIDADE, 25, True,
           "qualidade dos imóveis e atualidade dos laudos", "qualidade dos ativos reais", classes),
        _d("ft_vacancia", "Vacância física e financeira", _GRAHAM, _QUALIDADE, 15, False,
           "vacância física e financeira", "ocupação da carteira", classes),
        _d("ft_concentracao", "Concentração por imóvel/região/locatário", _GRAHAM, _QUALIDADE, 15, False,
           "concentração", "diversificação de riscos", classes),
        _d("ft_contratos", "Contratos e garantias", _GRAHAM, _QUALIDADE, 15, False,
           "duração e garantias contratuais", "previsibilidade contratual", classes),
        _d("ft_cobertura_ffo", "Cobertura e sustentabilidade via FFO", _GRAHAM, _QUALIDADE, 20, False,
           "dividendos/FFO", "distribuição coberta pelo FFO", classes),
        _d("ft_endividamento", "Endividamento", _GRAHAM, _QUALIDADE, 10, False,
           "dívida líquida/PL e/ou ativos", "alavancagem imobiliária", classes),
        _d("ft_nav_desconto", "Desconto sobre NAV ajustado", _GRAHAM, _PRECO, 40, True,
           "(NAV ajustado - preço) / NAV ajustado", "margem sobre valor econômico realizável", classes),
        _d("ft_p_ffo", "P/FFO", _GRAHAM, _PRECO, 30, False,
           "preço / FFO por cota", "múltiplo operacional", classes),
        _d("ft_rendimento_cobertura", "Rendimento com cobertura", _GRAHAM, _PRECO, 20, False,
           "rendimento com cobertura", "distribuição sustentável", classes),
        _d("ft_sanity_pvp", "Sanity check P/VP", _GRAHAM, _PRECO, 10, False,
           "P/VP contábil", "consistência de preço", classes),
        _d("fb_ativos_contratos", "Qualidade dos ativos e contratos", _BUFFETT, _QUALIDADE, 25, True,
           "qualidade dos imóveis e contratos", "ativos de qualidade", classes),
        _d("fb_vantagem_localizacao", "Vantagem de localização e barreiras", _BUFFETT, _QUALIDADE, 15, False,
           "localização e barreiras", "vantagem competitiva", classes),
        _d("fb_gestao_fii", "Gestão e alocação", _BUFFETT, _QUALIDADE, 15, False,
           "rubrica estruturada", "gestão e alocação", classes),
        _d("fb_previsibilidade_fii", "Previsibilidade e cobertura", _BUFFETT, _QUALIDADE, 15, False,
           "regularidade e cobertura via FFO", "distribuições previsíveis", classes),
        _d("fb_endividamento_fii", "Endividamento", _BUFFETT, _QUALIDADE, 10, False,
           "endividamento", "balanço conservador", classes),
        _d("fb_rentabilidade_ffo", "Rentabilidade/FFO consistente", _BUFFETT, _QUALIDADE, 10, False,
           "FFO e rentabilidade consistente", "retorno consistente", classes),
        _d("fb_liquidez_governanca", "Liquidez e governança", _BUFFETT, _QUALIDADE, 10, False,
           "liquidez e governança", "negociabilidade e alinhamento", classes),
        _d("fb_valor_fii", "Valor intrínseco/NAV ajustado com margem", _BUFFETT, _PRECO, 70, True,
           "(NAV ajustado - preço) / NAV ajustado", "margem sobre valor econômico", classes),
        _d("fb_multiplos_fii", "Sanity check de P/FFO e P/VP", _BUFFETT, _PRECO, 30, False,
           "P/FFO e P/VP", "consistência de preço", classes),
    )


def _criterios_fiagro() -> tuple[CriterioDefinicao, ...]:
    """Retorna definições adaptadas para FIAGRO e FIINFRA."""
    classes = ("FII.FIAGRO", "FII.FIINFRA")
    return (
        _d("fg_credito", "Qualidade do crédito, garantias e LTV", _GRAHAM, _QUALIDADE, 30, True,
           "crédito, garantias e LTV", "risco de crédito rural ou dos ativos", classes),
        _d("fg_producao", "Safra, clima e commodities", _GRAHAM, _QUALIDADE, 20, False,
           "riscos de safra, clima e commodities", "riscos específicos do agronegócio", classes),
        _d("fg_distribuicoes", "Cobertura das distribuições", _GRAHAM, _QUALIDADE, 20, False,
           "distribuições sobre geração de caixa", "sustentabilidade da distribuição", classes),
        _d("fg_concentracao", "Concentração e governança", _GRAHAM, _QUALIDADE, 30, False,
           "concentração e governança", "diversificação e alinhamento", classes),
        _d("fg_valuation", "Valuation com margem de segurança", _GRAHAM, _PRECO, 50, True,
           "valor intrínseco/NAV ajustado", "margem sobre valor econômico", classes),
        _d("fg_rendimento", "Rendimento com cobertura", _GRAHAM, _PRECO, 30, False,
           "rendimento com cobertura", "rendimento sustentável", classes),
        _d("fg_sanity", "Múltiplos de sanidade", _GRAHAM, _PRECO, 20, False,
           "múltiplos", "consistência de preço", classes),
        _d("fb_fg_qualidade", "Qualidade dos ativos subjacentes", _BUFFETT, _QUALIDADE, 30, True,
           "qualidade dos ativos e contrapartes", "qualidade econômica dos ativos", classes),
        _d("fb_fg_gestao", "Gestão e governança", _BUFFETT, _QUALIDADE, 20, False,
           "rubrica estruturada", "gestão qualificada", classes),
        _d("fb_fg_previsibilidade", "Previsibilidade e cobertura", _BUFFETT, _QUALIDADE, 20, False,
           "previsibilidade e cobertura", "fluxo previsível", classes),
        _d("fb_fg_riscos", "Riscos de produção e concentração", _BUFFETT, _QUALIDADE, 15, False,
           "riscos de safra, clima, commodities e concentração", "riscos específicos", classes),
        _d("fb_fg_alavancagem", "Alavancagem", _BUFFETT, _QUALIDADE, 15, False,
           "endividamento", "balanço conservador", classes),
        _d("fb_fg_valor", "Valor intrínseco/NAV ajustado com margem", _BUFFETT, _PRECO, 70, True,
           "(valor intrínseco - preço) / valor intrínseco", "margem de segurança", classes),
        _d("fb_fg_sanity", "Sanity check de rendimento e múltiplos", _BUFFETT, _PRECO, 30, False,
           "rendimento e múltiplos", "consistência de preço", classes),
    )


def _criterios_bdr_overlay() -> tuple[CriterioDefinicao, ...]:
    """Retorna o overlay de critérios específicos de BDR."""
    classes = ("BDR",)
    return (
        _d("bdr_cambio", "Moeda funcional e exposição cambial", _GRAHAM, _QUALIDADE, 10, False,
           "exposição cambial", "risco cambial adicional", classes),
        _d("bdr_proporcao", "Proporção BDR/ativo subjacente", _GRAHAM, _QUALIDADE, 5, False,
           "proporção de conversão", "transparência da proporção", classes),
        _d("bdr_jurisdicao", "Jurisdição e ambiente regulatório", _GRAHAM, _QUALIDADE, 10, False,
           "jurisdição e regulação", "risco regulatório estrangeiro", classes),
        _d("bdr_governanca", "Governança", _BUFFETT, _QUALIDADE, 10, False,
           "rubrica estruturada", "governança da companhia subjacente", classes),
        _d("bdr_liquidez", "Liquidez e spread no mercado brasileiro", _GRAHAM, _QUALIDADE, 10, False,
           "liquidez e spread", "custo de negociação local", classes),
        _d("bdr_qualidade_info", "Disponibilidade e qualidade da informação", _BUFFETT, _QUALIDADE, 10, False,
           "qualidade da informação financeira", "transparência ao investidor brasileiro", classes),
    )


@dataclass(frozen=True)
class CatalogoGB:
    """Catálogo imutável e versionado de definições de critérios."""

    versao: str
    criterios: tuple[CriterioDefinicao, ...]

    def por_id(self: "CatalogoGB", id_: str) -> CriterioDefinicao | None:
        """Retorna a definição pelo identificador, se existente."""
        return next((c for c in self.criterios if c.id == id_), None)

    def por_classe(
        self: "CatalogoGB",
        classe: str,
        filosofia: Filosofia | None = None,
    ) -> tuple[CriterioDefinicao, ...]:
        """Filtra critérios pela classe e, opcionalmente, filosofia."""
        return tuple(
            c
            for c in self.criterios
            if classe in c.classes
            and (filosofia is None or c.filosofia is filosofia)
        )

    def fingerprint(self: "CatalogoGB") -> str:
        """Calcula impressão digital determinística do catálogo."""
        partes = [
            self.versao,
            *(
                f"{c.id}:{c.filosofia.value}:{c.dimensao.value}:{c.peso}:"
                f"{c.critico}:{c.formula}:{c.justificativa}:{c.pontos!r}:"
                f"{','.join(c.classes)}"
                for c in sorted(self.criterios, key=lambda item: item.id)
            ),
        ]
        return hashlib.sha256("|".join(partes).encode("utf-8")).hexdigest()

    def __iter__(self: "CatalogoGB") -> Iterator[CriterioDefinicao]:
        """Itera sobre as definições do catálogo."""
        return iter(self.criterios)

    def __getitem__(self: "CatalogoGB", id_: str) -> CriterioDefinicao:
        """Permite acesso direto à definição pelo id."""
        definicao = self.por_id(id_)
        if definicao is None:
            raise KeyError(id_)
        return definicao


GB_CRITERIA_V1 = CatalogoGB(
    versao="GB_CRITERIA_V1",
    criterios=(
        *_criterios_acoes(),
        *_criterios_etf(),
        *_criterios_fii_papel(),
        *_criterios_fii_tijolo(),
        *_criterios_fiagro(),
        *_criterios_bdr_overlay(),
    ),
)

_AJUSTES_V2_ACOES_BUFFETT = {
    "b_moat": {"critico": False},
    "b_gestao": {"peso": Decimal(10)},
    "b_compreensibilidade": {"peso": Decimal(5)},
    "b_roe": {"peso": Decimal(15)},
    "b_roic": {"peso": Decimal(15)},
    "b_margens": {"peso": Decimal(10)},
    "b_endividamento": {"peso": Decimal(10)},
}


def _criterios_v2() -> tuple[CriterioDefinicao, ...]:
    """Aplica os ajustes versionados do modo quantitativo inicial."""
    return tuple(
        replace(
            criterio,
            versao="GB_CRITERIA_V2",
            **_AJUSTES_V2_ACOES_BUFFETT.get(criterio.id, {}),
        )
        for criterio in GB_CRITERIA_V1.criterios
    )


GB_CRITERIA_V2 = CatalogoGB(
    versao="GB_CRITERIA_V2",
    criterios=_criterios_v2(),
)


def calibrar_parametros(
    base: ParametrosGB,
    nova_versao: str,
    **mudancas: object,
) -> ParametrosGB:
    """Cria uma versão calibrada, exigindo nova versão quando algo muda."""
    novo = replace(base, versao=nova_versao, **mudancas)
    validar_calibracao(base, novo)
    return novo


def calibrar_catalogo(
    base: CatalogoGB,
    nova_versao: str,
    criterios: tuple[CriterioDefinicao, ...],
) -> CatalogoGB:
    """Cria um catálogo calibrado, exigindo nova versão quando algo muda."""
    novo = CatalogoGB(versao=nova_versao, criterios=tuple(criterios))
    if base.versao == novo.versao and base.fingerprint() != novo.fingerprint():
        raise ValueError("Mudança de parâmetro exige nova versão")
    return novo


def validar_calibracao(
    base: ParametrosGB, novo: ParametrosGB
) -> None:
    """Impede mudança de parâmetros sem uma nova versão explícita."""
    if base.versao == novo.versao and base.fingerprint() != novo.fingerprint():
        raise ValueError("Mudança de parâmetro exige nova versão")


def mudar_parametro_em_nova_versao(
    base: ParametrosGB, **mudancas: object
) -> ParametrosGB:
    """Deriva sufixo de versão e aplica mudanças de parâmetros."""
    versao = f"{base.versao}_CALIBRADA_{hashlib.sha256(repr(sorted(mudancas.items())).encode()).hexdigest()[:8]}"
    return calibrar_parametros(base, versao, **mudancas)
