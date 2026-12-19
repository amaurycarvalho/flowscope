"""Colunas e montagem de linhas da tabela fundamentalista.

Define o layout de colunas (fixas, roláveis e alinhamento) e converte os
dados por ticker — análises completas ou apenas classificações sintáticas —
em linhas prontas para o ``ttk.Treeview`` e para exportação CSV.
"""

from collections.abc import Mapping
from datetime import date

from flowscope.application.fundamental.formatters import (
    NA,
    formatar_cnpj,
    formatar_data,
    formatar_dias,
    formatar_inteiro,
    formatar_margem,
    formatar_patrimonio,
    formatar_percentual,
    formatar_preco_tipico,
    formatar_quantidade,
    formatar_ratio,
    formatar_valor,
    rotulo_classe_cotistas,
    rotulo_classe_patrimonio,
    rotulo_classificacao_short,
    rotulo_tendencia,
)
from flowscope.application.fundamental.recomendacoes_tabela import (
    valores_recomendacoes,
)
from flowscope.domain.fii import (
    SUBTIPO_EXIBICAO_BDR,
    TIPO_EXIBICAO_FII,
    AnaliseFundamental,
    ClassificacaoExibicao,
    Guidance,
    MargensFii,
    MetricasShort,
    classificar_exibicao,
    classificar_ticker,
)

_LARGURA_PADRAO = 140


def _largura_coluna(
    widths: Mapping[str, object] | None, coluna_id: str
) -> int:
    """Resolve a largura inicial de uma coluna, com fallback para o padrão."""
    if not widths:
        return _LARGURA_PADRAO
    try:
        largura = int(widths.get(coluna_id, _LARGURA_PADRAO))
    except (TypeError, ValueError):
        return _LARGURA_PADRAO
    return largura if largura > 0 else _LARGURA_PADRAO


_COLUNAS = (
    ("ticker", "Ticker"),
    ("nome", "Nome"),
    ("tipo", "Tipo"),
    ("subtipo", "Sub-tipo"),
    ("p", "P (Cotação)"),
    ("preco_tipico", "Preço Típico"),
    ("p_pt", "P / PT"),
    ("graham", "Graham"),
    ("buffett", "Buffett"),
    ("vp", "VP (VP/Cota)"),
    ("p_vp", "P/VP"),
    ("p_l", "P/L"),
    ("dividend_yield", "Dividend Yield"),
    ("ultima_data_com", "Última data-com"),
    ("ultimo_dividendo", "Último dividendo"),
    ("dividendo_anterior", "Dividendo anterior"),
    ("tendencia_dividendo", "Tendência do dividendo"),
    ("shorts_pct", "Shorts%"),
    ("volume_shorts", "Volume de Shorts"),
    ("sir", "Fechamento Shorts"),
    ("risco_fechamento", "Risco Fechamento"),
    ("ffo_receita_12m", "FFO/Receita (12m)"),
    ("ffo_receita_3m", "FFO/Receita (3m)"),
    ("ffo_trend", "FFO Trend"),
    ("dividendos_receita_12m", "Dividendos/Receita (12m)"),
    ("dividendos_receita_3m", "Dividendos/Receita (3m)"),
    ("dividendos_ffo_12m", "Dividendos/FFO (12m)"),
    ("dividendos_ffo_3m", "Dividendos/FFO (3m)"),
    ("cotas", "Nº de cotas"),
    ("cotistas", "Nº de cotistas"),
    ("classe_cotistas", "Classe de cotistas"),
    ("patrimonio", "Patrimônio"),
    ("classe_patrimonio", "Classe de patrimônio"),
    ("data_referencia", "Data de referência"),
    ("informacoes_adicionais", "Informações adicionais"),
    ("dados_fiscais", "Dados fiscais"),
)

#: Colunas congeladas à esquerda da tabela (identidade da linha).
_COLUNAS_FIXAS = _COLUNAS[:2]

#: Colunas roláveis horizontalmente.
_COLUNAS_ROLANTES = _COLUNAS[2:]

#: Colunas cujo conteúdo é alinhado à direita.
_COLUNAS_DIREITA = frozenset(
    {
        "ultimo_dividendo",
        "dividendo_anterior",
        "dividend_yield",
        "shorts_pct",
        "sir",
        "ffo_receita_12m",
        "ffo_receita_3m",
        "dividendos_receita_12m",
        "dividendos_receita_3m",
        "dividendos_ffo_12m",
        "dividendos_ffo_3m",
        "p",
        "preco_tipico",
        "p_pt",
        "vp",
        "p_vp",
        "p_l",
        "cotas",
        "cotistas",
        "patrimonio",
    }
)

#: Separador dos itens concatenados nas colunas adicionais.
_SEPARADOR_ITENS = " | "


def _itens_imoveis(analise: AnaliseFundamental) -> list[str]:
    """Monta os itens de imóveis, omitindo-os quando não há quantidade."""
    if not analise.qtd_imoveis:
        return []
    itens = [f"Qtd Imóveis {formatar_inteiro(analise.qtd_imoveis)}"]
    if analise.cap_rate is not None:
        itens.append(f"Cap Rate {formatar_percentual(analise.cap_rate, 2)}")
    if analise.vacancia_media is not None:
        itens.append(
            f"Vacância Média {formatar_percentual(analise.vacancia_media, 2)}"
        )
    return itens


def _itens_indicadores_acao(analise: AnaliseFundamental) -> list[str]:
    """Monta os indicadores de ação exibidos em Informações adicionais."""
    itens: list[str] = []
    if analise.lpa is not None:
        itens.append(f"LPA {formatar_valor(analise.lpa)}")
    if analise.roe is not None:
        itens.append(f"ROE {formatar_percentual(analise.roe, 2)}")
    if analise.roic is not None:
        itens.append(f"ROIC {formatar_percentual(analise.roic, 2)}")
    return itens


def _itens_indexadores(analise: AnaliseFundamental) -> list[str]:
    """Monta os percentuais por indexador disponíveis do FII."""
    return [
        f"{rotulo} {formatar_percentual(valor, 2)}"
        for rotulo, valor in analise.indexadores.items()
        if valor is not None
    ]


#: Abreviações dos meses usadas no mês/ano do relatório de origem.
_MESES_ABREVIADOS = (
    "jan", "fev", "mar", "abr", "mai", "jun",
    "jul", "ago", "set", "out", "nov", "dez",
)


def mes_ano(data: date) -> str:
    """Formata a data como ``mmm/aa`` (ex.: ``ago/26``)."""
    return f"{_MESES_ABREVIADOS[data.month - 1]}/{data.year % 100:02d}"


def formatar_guidance(guidance: Guidance) -> str:
    """Formata o guidance no padrão da coluna ``Informações adicionais``.

    Um valor único (``valor_min == valor_max``) é exibido sem a faixa; caso
    contrário, exibe ``R$ mínimo a R$ máximo``. O período, quando presente, e o
    mês/ano do relatório de origem compõem os detalhes entre parênteses.
    """
    if guidance.valor_max == guidance.valor_min:
        valor = formatar_valor(guidance.valor_min)
    else:
        valor = (
            f"{formatar_valor(guidance.valor_min)} "
            f"a R$ {formatar_valor(guidance.valor_max)}"
        )
    detalhes = [
        parte
        for parte in (guidance.periodo.strip(), mes_ano(guidance.data_relatorio))
        if parte
    ]
    return f"Guidance R$ {valor}/cota ({', '.join(detalhes)})"


def _itens_guidance(analise: AnaliseFundamental) -> list[str]:
    """Monta o item de guidance lido do cache, ou lista vazia quando ausente."""
    guidance = analise.guidance
    if guidance is None:
        return []
    return [formatar_guidance(guidance)]


def _itens_bdr(analise: AnaliseFundamental) -> list[str]:
    """Monta o nível do programa e a observação fiscal de um BDR."""
    itens: list[str] = []
    if analise.bdr_nivel:
        itens.append(analise.bdr_nivel)
    if analise.bdr_observacao:
        itens.append(f"Obs.: {analise.bdr_observacao}")
    return itens


def _informacoes_adicionais(
    analise: AnaliseFundamental, exibicao: ClassificacaoExibicao
) -> str:
    """Concatena os itens de Informações adicionais, ou ``N/A`` quando vazio."""
    itens = _itens_bdr(analise)
    if exibicao.tipo == TIPO_EXIBICAO_FII:
        itens.extend(_itens_imoveis(analise))
        itens.extend(_itens_indexadores(analise))
        itens.extend(_itens_guidance(analise))
    else:
        itens.extend(_itens_indicadores_acao(analise))
    return _SEPARADOR_ITENS.join(itens) if itens else NA


def _item_identidade(
    rotulo: str, nome: str | None, cnpj: str | None
) -> str | None:
    """Monta ``Rótulo Nome (CNPJ)`` omitindo as partes ausentes."""
    partes: list[str] = []
    if nome:
        partes.append(nome)
    if cnpj:
        partes.append(f"({formatar_cnpj(cnpj)})")
    if not partes:
        return None
    return f"{rotulo} {' '.join(partes)}"


def _dados_fiscais(
    analise: AnaliseFundamental, exibicao: ClassificacaoExibicao
) -> str:
    """Concatena os itens de Dados fiscais, ou ``N/A`` quando vazio."""
    itens = _itens_fiscais(analise, exibicao)
    return _SEPARADOR_ITENS.join(itens) if itens else NA


def _itens_fiscais(
    analise: AnaliseFundamental, exibicao: ClassificacaoExibicao
) -> list[str]:
    """Reúne os itens de Dados fiscais aplicáveis ao tipo de ativo."""
    itens: list[str] = []
    if analise.cnpj:
        itens.append(f"CNPJ {formatar_cnpj(analise.cnpj)}")
    if analise.razao_social and exibicao.tipo != TIPO_EXIBICAO_FII:
        itens.append(f"Razão social {analise.razao_social}")
    if exibicao.tipo == TIPO_EXIBICAO_FII or _e_etf(analise, exibicao):
        itens.extend(_itens_administracao(analise))
    if _e_bdr(analise, exibicao):
        itens.extend(_itens_cvm_bdr(analise))
    itens.extend(_itens_identidade_bdr(analise))
    return itens


def _e_bdr(
    analise: AnaliseFundamental, exibicao: ClassificacaoExibicao
) -> bool:
    """Indica se a análise representa um BDR."""
    from flowscope.domain.fii import TipoAtivo

    return (
        analise.classificacao.tipo is TipoAtivo.BDR
        or (exibicao.sub_tipo or "").strip().upper() == SUBTIPO_EXIBICAO_BDR
    )


def _itens_cvm_bdr(analise: AnaliseFundamental) -> list[str]:
    """Monta os itens de enriquecimento CVM do BDR."""
    itens: list[str] = []
    if analise.pais_origem:
        itens.append(f"País de origem {analise.pais_origem}")
    if analise.setor:
        itens.append(f"Setor {analise.setor}")
    if analise.situacao_cadastral:
        itens.append(f"Situação cadastral {analise.situacao_cadastral}")
    if analise.auditor:
        itens.append(f"Auditor {analise.auditor}")
    return itens


def _e_etf(
    analise: AnaliseFundamental, exibicao: ClassificacaoExibicao
) -> bool:
    """Indica se a análise representa um ETF."""
    from flowscope.domain.fii import TipoAtivo

    return (
        analise.classificacao.tipo is TipoAtivo.ETF
        or (exibicao.sub_tipo or "").strip().upper() == "ETF"
    )


def _itens_administracao(analise: AnaliseFundamental) -> list[str]:
    """Monta os itens de Administrador e Gestor quando presentes."""
    itens: list[str] = []
    administrador = _item_identidade(
        "Administrador", analise.nome_administrador, analise.cnpj_administrador
    )
    if administrador is not None:
        itens.append(administrador)
    gestor = _item_identidade("Gestor", analise.nome_gestor, analise.cnpj_gestor)
    if gestor is not None:
        itens.append(gestor)
    return itens


def _tem_dados_fiscais(analise: AnaliseFundamental) -> bool:
    """Indica se há dados fiscais de FII/ação preenchidos."""
    return bool(
        analise.cnpj
        or analise.razao_social
        or analise.nome_administrador
        or analise.nome_gestor
    )


def _itens_identidade_bdr(analise: AnaliseFundamental) -> list[str]:
    """Monta os itens de identidade de BDR quando presentes."""
    itens: list[str] = []
    if analise.nome_depositario:
        itens.append(f"Depositário {analise.nome_depositario}")
    if analise.nome_empresa_bdr:
        itens.append(f"Empresa {analise.nome_empresa_bdr}")
    if analise.isin:
        itens.append(f"ISIN {analise.isin}")
    return itens


def _margem_ou_na(margens: MargensFii | None, atributo: str) -> str:
    """Formata uma razão sobre a receita, ou ``N/A`` quando ausente."""
    return formatar_margem(getattr(margens, atributo) if margens else None)


def _tendencia_ffo_ou_na(margens: MargensFii | None) -> str:
    """Retorna o rótulo da tendência do FFO, ou ``N/A`` quando ausente."""
    return rotulo_tendencia(margens.ffo_trend if margens else None)


def _shorts_pct_ou_na(short: MetricasShort | None) -> str:
    """Formata o Shorts% com uma casa decimal, ou ``N/A`` quando ausente."""
    return formatar_percentual(short.shorts_pct if short else None, 1)


def _volume_shorts_ou_na(short: MetricasShort | None) -> str:
    """Retorna o rótulo de volume de shorts (``Inexistente`` quando ausente)."""
    return rotulo_classificacao_short(short.volume_shorts if short else None)


def _sir_ou_na(short: MetricasShort | None) -> str:
    """Formata o Short Interest Ratio em dias com uma casa decimal, ou ``N/A``."""
    return formatar_dias(short.sir if short else None, 1)


def _risco_fechamento_ou_na(short: MetricasShort | None) -> str:
    """Retorna o rótulo de risco de fechamento (``Inexistente`` quando ausente)."""
    return rotulo_classificacao_short(short.risco_fechamento if short else None)














def _linha_analise(
    ticker: str,
    analise: AnaliseFundamental,
    graham: str = NA,
    buffett: str = NA,
) -> tuple[str, ...]:
    """Monta a linha de uma análise fundamentalista completa."""
    classificacao = analise.classificacao
    exibicao = analise.classificacao_exibicao
    if exibicao is None:
        exibicao = classificar_exibicao(discriminador=None, fallback=classificacao)
    tipo = exibicao.tipo
    sub_tipo = exibicao.sub_tipo
    dividendo = analise.ultimo_dividendo
    metricas = analise.metricas
    margens = analise.margens
    dy = metricas.dividend_yield if metricas else None
    p_vp = metricas.p_vp if metricas else None
    return (
        ticker,
        analise.nome or NA,
        tipo,
        sub_tipo or NA,
        formatar_valor(analise.cotacao),
        formatar_preco_tipico(analise.preco_tipico),
        formatar_percentual(analise.pct_preco_tipico, 2),
        graham,
        buffett,
        formatar_valor(analise.vp_cota),
        formatar_ratio(p_vp, 2),
        formatar_ratio(analise.p_l, 2),
        formatar_percentual(dy, 1),
        formatar_data(dividendo.data_com),
        formatar_valor(dividendo.valor),
        formatar_valor(dividendo.valor_anterior),
        rotulo_tendencia(dividendo.tendencia),
        _shorts_pct_ou_na(analise.short),
        _volume_shorts_ou_na(analise.short),
        _sir_ou_na(analise.short),
        _risco_fechamento_ou_na(analise.short),
        _margem_ou_na(margens, "ffo_receita_12m"),
        _margem_ou_na(margens, "ffo_receita_3m"),
        _tendencia_ffo_ou_na(margens),
        _margem_ou_na(margens, "dividendos_receita_12m"),
        _margem_ou_na(margens, "dividendos_receita_3m"),
        _margem_ou_na(margens, "dividendos_ffo_12m"),
        _margem_ou_na(margens, "dividendos_ffo_3m"),
        formatar_quantidade(analise.cotas),
        formatar_inteiro(analise.cotistas),
        rotulo_classe_cotistas(analise.classe_cotistas),
        formatar_patrimonio(analise.patrimonio),
        rotulo_classe_patrimonio(analise.classe_patrimonio),
        formatar_data(analise.data_referencia),
        _informacoes_adicionais(analise, exibicao),
        _dados_fiscais(analise, exibicao),
    )


def _linha_sintetica(
    ticker: str,
    dados: object,
    graham: str = NA,
    buffett: str = NA,
) -> tuple[str, ...]:
    """Monta uma linha apenas com a classificação sintática do ticker."""
    del dados
    classificacao = classificar_ticker(ticker)
    exibicao = classificar_exibicao(discriminador=None, fallback=classificacao)
    return (
        ticker,
        NA,
        exibicao.tipo,
        exibicao.sub_tipo or NA,
        NA,
        NA,
        NA,
        graham,
        buffett,
        *(NA for _ in range(len(_COLUNAS) - 9)),
    )


def montar_linhas(
    dados: Mapping[str, object],
    avaliacoes: Mapping[str, object] | object | None = None,
) -> list[tuple[str, ...]]:
    """Transforma os dados por ticker em linhas prontas para a tabela."""
    linhas: list[tuple[str, ...]] = []
    for ticker, payload in dados.items():
        graham, buffett = valores_recomendacoes(avaliacoes, ticker)
        if isinstance(payload, AnaliseFundamental):
            linhas.append(_linha_analise(ticker, payload, graham, buffett))
        else:
            linhas.append(_linha_sintetica(ticker, payload, graham, buffett))
    return linhas


def montar_csv(
    dados: Mapping[str, object],
    delimiter: str = ";",
    avaliacoes: Mapping[str, object] | object | None = None,
) -> str:
    """Monta o CSV da tabela fundamentalista, com cabeçalho e uma linha por ticker."""
    linhas = [delimiter.join(cabecalho for _coluna, cabecalho in _COLUNAS)]
    linhas.extend(
        delimiter.join(linha)
        for linha in montar_linhas(dados, avaliacoes=avaliacoes)
    )
    return "\n".join(linhas)
