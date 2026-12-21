"""Constantes e avaliações comuns de FIIs, FIAGROs e FIINFRAs."""

from decimal import Decimal

from flowscope.domain.fii.metrics import dividendos_ffo
from flowscope.domain.fundamental.catalog import CatalogoGB
from flowscope.domain.fundamental.criteria_common import (
    criterio_mapeado,
    desconto,
    montar_resultado,
    sem_dados,
)
from flowscope.domain.fundamental.dados import DadosAvaliacao
from flowscope.domain.fundamental.models import EstadoCriterio, ResultadoCriterio
from flowscope.domain.fundamental.nav import nav_ajustado_de_dados
from flowscope.domain.fundamental.scoring import media_disponiveis

_ZERO = Decimal(0)
_RUBRICA = ((Decimal(0), Decimal(0)), (Decimal(100), Decimal(100)))
_MARGEM = (
    (Decimal(-1), Decimal(0)),
    (Decimal(0), Decimal(0)),
    (Decimal("0.15"), Decimal(50)),
    (Decimal("0.30"), Decimal(100)),
    (Decimal(10), Decimal(100)),
)
_COBERTURA_FFO = (
    (Decimal(0), Decimal(100)),
    (Decimal("0.8"), Decimal(100)),
    (Decimal(1), Decimal(50)),
    (Decimal("1.5"), Decimal(0)),
    (Decimal(10), Decimal(0)),
)
_LTV = (
    (Decimal(0), Decimal(100)),
    (Decimal("0.5"), Decimal(100)),
    (Decimal("0.8"), Decimal(0)),
    (Decimal(1), Decimal(0)),
)
_CONCENTRACAO = (
    (Decimal(0), Decimal(100)),
    (Decimal("0.25"), Decimal(100)),
    (Decimal("0.5"), Decimal(40)),
    (Decimal(1), Decimal(0)),
)
_VACANCIA = (
    (Decimal(0), Decimal(100)),
    (Decimal("0.05"), Decimal(70)),
    (Decimal("0.15"), Decimal(30)),
    (Decimal("0.3"), Decimal(0)),
)
_PVP = (
    (Decimal(0), Decimal(100)),
    (Decimal(1), Decimal(100)),
    (Decimal("1.5"), Decimal(75)),
    (Decimal(3), Decimal(0)),
    (Decimal(1000), Decimal(0)),
)
_P_FFO = (
    (Decimal(0), Decimal(100)),
    (Decimal(8), Decimal(100)),
    (Decimal(12), Decimal(60)),
    (Decimal(20), Decimal(0)),
    (Decimal(1000), Decimal(0)),
)
_DY = (
    (Decimal(0), Decimal(0)),
    (Decimal("0.03"), Decimal(60)),
    (Decimal("0.06"), Decimal(100)),
    (Decimal(1), Decimal(100)),
)

def _sub(valor: Decimal | None, pontos: tuple[tuple[Decimal, Decimal], ...]) -> Decimal | None:
    """Mapeia um subitem opcional sem criar critério independente."""
    from flowscope.domain.fundamental.scoring import mapear_escore

    return mapear_escore(valor, pontos)

def _rubrica(
    id_: str,
    dados: DadosAvaliacao,
    valor: Decimal | None,
    catalogo: CatalogoGB,
    motivo: str = "Dado do fundo ausente.",
) -> ResultadoCriterio:
    """Avalia uma rubrica 0-100 ou marca SEM_DADOS."""
    return criterio_mapeado(
        id_,
        dados,
        valor,
        _RUBRICA,
        formula="Rubrica estruturada 0-100.",
        unidade="pontos",
        justificativa_sem_dados=motivo,
        catalogo=catalogo,
    )

def _combinar(
    id_: str,
    dados: DadosAvaliacao,
    valores: tuple[Decimal | None, ...],
    catalogo: CatalogoGB,
    *,
    motivo: str,
    resultado_regra: str,
) -> ResultadoCriterio:
    """Combina rubricas disponíveis pela média sem esconder ausência total."""
    presentes = [v for v in valores if v is not None]
    if not presentes:
        return sem_dados(id_, dados, motivo=motivo, catalogo=catalogo)
    escore = media_disponiveis(presentes)
    return montar_resultado(
        id_,
        estado=EstadoCriterio.AVALIADO,
        escore=escore,
        dados=dados,
        valor_observado={"componentes": presentes},
        resultado_regra=resultado_regra,
        catalogo=catalogo,
    )

def _cobertura_ffo(dados: DadosAvaliacao) -> Decimal | None:
    """Calcula cobertura dividendos/FFO reutilizando o motor FII existente."""
    if dados.distribuicoes_cobertura is not None:
        valor = dados.distribuicoes_cobertura
        if valor > Decimal(2) and valor <= Decimal(100):
            return valor / Decimal(100)
        return valor
    if dados.ffo_12m is None or dados.dividendos_12m is None:
        return None
    resultado = dividendos_ffo(dados.dividendos_12m, dados.ffo_12m)
    return resultado.valor

def _criterio_cobertura(
    id_: str,
    dados: DadosAvaliacao,
    catalogo: CatalogoGB,
    *,
    motivo: str,
) -> ResultadoCriterio:
    """Avalia cobertura de distribuições por FFO/geração de caixa."""
    cobertura = _cobertura_ffo(dados)
    return criterio_mapeado(
        id_,
        dados,
        cobertura,
        _COBERTURA_FFO,
        formula="dividendos/FFO ou cobertura de geração de caixa",
        unidade="x",
        justificativa_sem_dados=motivo,
        catalogo=catalogo,
    )

def _criterio_nav(
    id_: str,
    dados: DadosAvaliacao,
    catalogo: CatalogoGB,
    *,
    motivo: str,
) -> ResultadoCriterio:
    """Avalia margem sobre NAV ajustado, nunca sobre contábil bruto."""
    nav = nav_ajustado_de_dados(dados)
    if nav is None or dados.preco is None:
        return sem_dados(
            id_,
            dados,
            motivo=motivo,
            formula="(NAV ajustado - preço) / NAV ajustado",
            catalogo=catalogo,
        )
    if nav.nav_ajustado <= 0:
        return criterio_mapeado(
            id_,
            dados,
            None,
            (),
            reprovado=True,
            formula="(NAV ajustado - preço) / NAV ajustado",
            resultado_extra="NAV ajustado não positivo.",
            catalogo=catalogo,
        )
    margem = desconto(nav.nav_ajustado, dados.preco)
    return criterio_mapeado(
        id_,
        dados,
        margem,
        _MARGEM,
        formula="(NAV ajustado - preço) / NAV ajustado",
        unidade="fração",
        valor_observado={
            "nav_contabil": nav.nav_contabil,
            "nav_ajustado": nav.nav_ajustado,
            "preco": dados.preco,
        },
        catalogo=catalogo,
    )

def _criterio_endividamento_fii(
    id_: str,
    dados: DadosAvaliacao,
    catalogo: CatalogoGB,
) -> ResultadoCriterio:
    """Avalia alavancagem do fundo."""
    valor = dados.alavancagem
    if valor is None and dados.div_liquida_pl is not None:
        return criterio_mapeado(
            id_,
            dados,
            dados.div_liquida_pl,
            (
                (Decimal(0), Decimal(100)),
                (Decimal("0.3"), Decimal(100)),
                (Decimal("0.5"), Decimal(80)),
                (Decimal(1), Decimal(40)),
                (Decimal("1.5"), Decimal(0)),
                (Decimal(100), Decimal(0)),
            ),
            formula="Dívida líquida/PL",
            unidade="x",
            catalogo=catalogo,
        )
    return _rubrica(id_, dados, valor, catalogo, motivo="Alavancagem ausente.")

def _criterio_multiplos_fii(
    id_: str,
    dados: DadosAvaliacao,
    catalogo: CatalogoGB,
    *,
    motivo: str,
) -> ResultadoCriterio:
    """Combina P/VP e P/FFO como sanity check."""
    pvp = _sub(dados.pvp, _PVP)
    pffo = _sub(dados.p_ffo, _P_FFO)
    if pvp is None and pffo is None:
        return sem_dados(id_, dados, motivo=motivo, catalogo=catalogo)
    return montar_resultado(
        id_,
        estado=EstadoCriterio.AVALIADO,
        escore=media_disponiveis((pvp, pffo)),
        dados=dados,
        valor_observado={"pvp": dados.pvp, "p_ffo": dados.p_ffo},
        resultado_regra="Sanity check de múltiplos.",
        catalogo=catalogo,
    )

def _criterio_rendimento_fii(
    id_: str,
    dados: DadosAvaliacao,
    catalogo: CatalogoGB,
) -> ResultadoCriterio:
    """Avalia rendimento apenas com cobertura confirmada."""
    cobertura = _cobertura_ffo(dados)
    coberto = dados.dy_cobertura_confirmada is True or (
        cobertura is not None and cobertura <= Decimal(1)
    )
    if dados.dy is None or not coberto:
        return sem_dados(
            id_,
            dados,
            motivo="Rendimento sem cobertura confirmada.",
            catalogo=catalogo,
        )
    return criterio_mapeado(
        id_,
        dados,
        dados.dy,
        _DY,
        formula="rendimento com cobertura",
        unidade="fração",
        catalogo=catalogo,
    )

def _todos_sem_dados(
    ids: tuple[str, ...],
    dados: DadosAvaliacao,
    catalogo: CatalogoGB,
    motivo: str,
) -> tuple[ResultadoCriterio, ...]:
    """Marca todos os ids como SEM_DADOS com o mesmo motivo."""
    return tuple(
        sem_dados(id_, dados, motivo=motivo, catalogo=catalogo) for id_ in ids
    )
