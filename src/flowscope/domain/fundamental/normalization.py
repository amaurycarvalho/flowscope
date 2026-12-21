"""Normalização determinística de insumos antes da pontuação."""

import hashlib
import json
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from enum import Enum

_UM = Decimal(1)
_MESES_POR_PERIODO = {"3m": 3, "6m": 6, "12m": 12}
_FATORES_UNIDADE = {
    "unidade": Decimal(1),
    "mil": Decimal(10) ** 3,
    "milhao": Decimal(10) ** 6,
    "bilhao": Decimal(10) ** 9,
}


class ClassificacaoRecorrencia(str, Enum):
    """Classificação de recorrência de um resultado."""

    RECORRENTE = "RECORRENTE"
    NAO_RECORRENTE = "NAO_RECORRENTE"
    INDETERMINADO = "INDETERMINADO"


@dataclass(frozen=True)
class EvidenciaRecorrencia:
    """Evidência registrada sobre a recorrência de um resultado."""

    recorrente: bool | None
    descricao: str = ""
    fonte: str = ""
    data: date | None = None


@dataclass(frozen=True)
class ResultadoNormalizado:
    """Par original/normalizado com a regra e a evidência aplicadas."""

    original: Decimal
    normalizado: Decimal
    evidencias: tuple[EvidenciaRecorrencia, ...] = ()
    regra: str = ""
    classificacao_recorrencia: ClassificacaoRecorrencia = (
        ClassificacaoRecorrencia.INDETERMINADO
    )
    limitacoes: tuple[str, ...] = ()


def normalizar_unidade(
    valor: Decimal,
    unidade_origem: str,
    unidade_destino: str = "unidade",
) -> Decimal:
    """Retorna valores convertidos entre unidade, mil, milhão e bilhão."""
    origem = _FATORES_UNIDADE.get(unidade_origem.strip().lower())
    destino = _FATORES_UNIDADE.get(unidade_destino.strip().lower())
    if origem is None or destino is None:
        raise ValueError("Unidade desconhecida")
    return valor * origem / destino


def normalizar_periodicidade(
    valor: Decimal, periodo_origem: str, periodo_destino: str = "12m"
) -> Decimal:
    """Anualiza ou converte um valor entre janelas de 3, 6 e 12 meses."""
    meses_origem = _MESES_POR_PERIODO.get(periodo_origem.strip().lower())
    meses_destino = _MESES_POR_PERIODO.get(periodo_destino.strip().lower())
    if meses_origem is None or meses_destino is None:
        raise ValueError("Periodicidade desconhecida")
    return valor * Decimal(meses_destino) / Decimal(meses_origem)


def ajustar_por_split(valor: Decimal, fator_split: Decimal) -> Decimal:
    """Ajusta um valor por ação por um fator de split/grupamento."""
    if fator_split <= 0:
        raise ValueError("Fator de split deve ser positivo")
    return valor / fator_split


def normalizar_quantidade_acoes(
    quantidade: Decimal, fator_split: Decimal = _UM
) -> Decimal:
    """Normaliza a quantidade de ações/cotas por fator de split."""
    if fator_split <= 0:
        raise ValueError("Fator de split deve ser positivo")
    return quantidade * fator_split


@dataclass(frozen=True)
class ResultadoBaseNormalizada:
    """Valor por ação com base de quantidade normalizada."""

    valor_original: Decimal
    valor_por_acao: Decimal
    quantidade_inicial: Decimal
    quantidade_normalizada: Decimal
    fator_split: Decimal
    regra: str


def valor_por_acao_normalizado(
    valor_total: Decimal,
    quantidade_acoes: Decimal,
    fator_split: Decimal = _UM,
) -> ResultadoBaseNormalizada:
    """Calcula valor por ação sobre a quantidade normalizada de ações."""
    quantidade = normalizar_quantidade_acoes(quantidade_acoes, fator_split)
    if quantidade <= 0:
        raise ValueError("Quantidade de ações positiva é obrigatória")
    return ResultadoBaseNormalizada(
        valor_original=valor_total,
        valor_por_acao=valor_total / quantidade,
        quantidade_inicial=quantidade_acoes,
        quantidade_normalizada=quantidade,
        fator_split=fator_split,
        regra="valor_total / (quantidade_acoes * fator_split)",
    )


def _resultado_indeterminado(
    valor_original: Decimal,
    lista: tuple[EvidenciaRecorrencia, ...],
    regra: str,
    limitacoes: tuple[str, ...] = (),
) -> ResultadoNormalizado:
    """Monta resultado indeterminado preservando o valor original."""
    return ResultadoNormalizado(
        original=valor_original,
        normalizado=valor_original,
        evidencias=lista,
        regra=regra,
        classificacao_recorrencia=ClassificacaoRecorrencia.INDETERMINADO,
        limitacoes=limitacoes,
    )


def _evidencias_indefinidas(
    lista: tuple[EvidenciaRecorrencia, ...],
) -> bool:
    """Indica ausência de evidências ou recorrência não informada."""
    if not lista:
        return True
    return any(item.recorrente is None for item in lista)


def _normalizar_com_ajuste(
    valor_original: Decimal,
    ajuste: Decimal,
    lista: tuple[EvidenciaRecorrencia, ...],
) -> ResultadoNormalizado:
    """Aplica ajuste quando as evidências sustentam não recorrência."""
    nao_recorrentes = [e for e in lista if e.recorrente is False]
    recorrentes = [e for e in lista if e.recorrente is True]
    if nao_recorrentes and recorrentes:
        return _resultado_indeterminado(
            valor_original,
            lista,
            "evidências conflitantes; sem ajuste",
            ("Evidências contraditórias sobre recorrência.",),
        )
    if recorrentes:
        return ResultadoNormalizado(
            original=valor_original,
            normalizado=valor_original,
            evidencias=lista,
            regra="resultado recorrente confirmado; sem ajuste",
            classificacao_recorrencia=ClassificacaoRecorrencia.RECORRENTE,
        )
    return ResultadoNormalizado(
        original=valor_original,
        normalizado=valor_original - ajuste,
        evidencias=lista,
        regra="valor_original - ajuste_extraordinario_evidenciado",
        classificacao_recorrencia=ClassificacaoRecorrencia.NAO_RECORRENTE,
    )


def normalizar_resultado_extraordinario(
    valor_original: Decimal,
    *,
    ajuste: Decimal | None = None,
    evidencias: Iterable[EvidenciaRecorrencia] = (),
) -> ResultadoNormalizado:
    """Normaliza resultado extraordinário somente com evidência registrada.

    Sem evidência, o valor original é preservado e a recorrência fica
    ``INDETERMINADO``; o sistema não trata o resultado como recorrente nem
    como extraordinário automaticamente.
    """
    lista = tuple(evidencias)
    sem_evidencia = _evidencias_indefinidas(lista)
    if sem_evidencia or ajuste is None:
        limitacao = (
            ("Resultado atípico sem evidência suficiente de recorrência.",)
            if sem_evidencia
            else ()
        )
        return _resultado_indeterminado(
            valor_original, lista, "sem ajuste sem evidência", limitacao
        )
    return _normalizar_com_ajuste(valor_original, ajuste, lista)


def canonicalizar_valor(valor: object) -> object:
    """Retorna tipos de domínio convertidos em JSON determinístico para hash."""
    if isinstance(valor, Decimal):
        return {"$tipo": "decimal", "valor": str(valor)}
    if isinstance(valor, datetime):
        return {"$tipo": "datetime", "valor": valor.isoformat()}
    if isinstance(valor, date):
        return {"$tipo": "date", "valor": valor.isoformat()}
    if isinstance(valor, Enum):
        return {"$tipo": "enum", "valor": valor.value}
    if isinstance(valor, Mapping):
        return {
            str(chave): canonicalizar_valor(valor[chave])
            for chave in sorted(valor, key=str)
        }
    if isinstance(valor, (list, tuple, set, frozenset)):
        itens = [canonicalizar_valor(item) for item in valor]
        if isinstance(valor, (set, frozenset)):
            itens.sort(key=lambda item: json.dumps(item, sort_keys=True))
        return itens
    return valor


def serializar_canonico(entradas: Mapping[str, object]) -> str:
    """Serializa entradas com chaves e coleções ordenadas."""
    return json.dumps(
        canonicalizar_valor(entradas),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )


def hash_entradas(entradas: Mapping[str, object]) -> str:
    """Calcula SHA-256 determinístico das entradas normalizadas."""
    return hashlib.sha256(
        serializar_canonico(entradas).encode("utf-8")
    ).hexdigest()
