"""Entrada estruturada e validação de avaliações qualitativas assistidas por IA."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import Enum

MAPA_QUALITATIVO_VERSION = "GB_QUAL_V1"
_ZERO = Decimal(0)
_CEM = Decimal(100)


class EstadoQualitativa(str, Enum):
    """Resultado da validação de uma avaliação qualitativa."""

    VALIDA = "VALIDA"
    REJEITADA = "REJEITADA"
    CONFLITANTE = "CONFLITANTE"
    DESATUALIZADA = "DESATUALIZADA"


@dataclass(frozen=True)
class EvidenciaQualitativa:
    """Referência documental rastreável de uma avaliação qualitativa."""

    id_fonte: str
    fonte: str = ""
    trecho: str = ""
    data: date | None = None


@dataclass(frozen=True)
class AvaliacaoQualitativaIA:
    """Avaliação qualitativa produzida por IA, como entrada estruturada."""

    criterio: str
    conclusao: str
    evidencias: tuple[EvidenciaQualitativa, ...]
    fontes: tuple[str, ...]
    data_referencia: date | None
    premissas: tuple[str, ...] = ()
    confianca: Decimal | None = None
    limitacoes: tuple[str, ...] = ()
    modelo: str = ""
    prompt_version: str = ""
    valor_rubrica: Decimal | None = None
    recomendacao: str | None = None
    contraditoria: bool = False
    valido_ate: date | None = None


@dataclass(frozen=True)
class ResultadoValidacaoQualitativa:
    """Desfecho validado e seguro para a entrada qualitativa."""

    estado: EstadoQualitativa
    avaliacao: AvaliacaoQualitativaIA | None
    motivo: str = ""
    recomendacao_ignorada: str | None = None
    valor_rubrica: Decimal | None = None
    versao_mapeamento: str = MAPA_QUALITATIVO_VERSION

    @property
    def valida(self: "ResultadoValidacaoQualitativa") -> bool:
        """Indica se a avaliação foi aceita para uso como insumo."""
        return self.estado is EstadoQualitativa.VALIDA


def _evidencia_rastreavel(
    evidencia: EvidenciaQualitativa, fontes: tuple[str, ...]
) -> bool:
    """Indica se a evidência tem id de fonte e fonte rastreável."""
    if not evidencia.id_fonte.strip():
        return False
    return bool(evidencia.fonte.strip() or fontes)


def _motivo_conteudo(avaliacao: AvaliacaoQualitativaIA) -> str:
    """Retorna motivo de rejeição de conclusão, evidência ou fontes."""
    if not avaliacao.conclusao.strip():
        return "Conclusão ausente."
    if not avaliacao.evidencias or any(
        not _evidencia_rastreavel(item, avaliacao.fontes)
        for item in avaliacao.evidencias
    ):
        return "Evidência ou fonte rastreável ausente."
    if not avaliacao.fontes:
        return "Fontes ausentes."
    return ""


def _motivo_metadados(avaliacao: AvaliacaoQualitativaIA) -> str:
    """Retorna motivo de rejeição de data, confiança, modelo ou rubrica."""
    if avaliacao.data_referencia is None:
        return "Data de referência ausente."
    if avaliacao.confianca is None or not (
        _ZERO <= avaliacao.confianca <= Decimal(1)
    ):
        return "Nível de confiança ausente ou inválido."
    if not avaliacao.modelo.strip() or not avaliacao.prompt_version.strip():
        return "Modelo ou versão de prompt ausente."
    if avaliacao.valor_rubrica is not None and not (
        _ZERO <= avaliacao.valor_rubrica <= _CEM
    ):
        return "Valor de rubrica fora do intervalo 0-100."
    return ""


def _campos_obrigatorios_validos(avaliacao: AvaliacaoQualitativaIA) -> str:
    """Retorna motivo de rejeição por campo obrigatório, ou string vazia."""
    return _motivo_conteudo(avaliacao) or _motivo_metadados(avaliacao)


def _desatualizada(
    avaliacao: AvaliacaoQualitativaIA,
    data_referencia: date | None,
    validade_dias: int,
) -> bool:
    """Indica se a avaliação está fora da janela de validade."""
    limite = avaliacao.valido_ate
    if limite is not None and data_referencia is not None:
        return data_referencia > limite
    if data_referencia is None or avaliacao.data_referencia is None:
        return False
    return (data_referencia - avaliacao.data_referencia).days > validade_dias


def _sem_recomendacao(avaliacao: AvaliacaoQualitativaIA) -> AvaliacaoQualitativaIA:
    """Remove qualquer recomendação direta da saída de IA."""
    if avaliacao.recomendacao is None:
        return avaliacao
    from dataclasses import replace

    return replace(avaliacao, recomendacao=None)


def validar_avaliacao_qualitativa(
    avaliacao: AvaliacaoQualitativaIA,
    *,
    data_referencia: date | None = None,
    validade_dias: int = 365,
    contradicoes: tuple[str, ...] = (),
) -> ResultadoValidacaoQualitativa:
    """Valida a entrada qualitativa, rejeitando evidência não rastreável."""
    recomendacao_ignorada = avaliacao.recomendacao
    motivo = _campos_obrigatorios_validos(avaliacao)
    if motivo:
        return ResultadoValidacaoQualitativa(
            estado=EstadoQualitativa.REJEITADA,
            avaliacao=None,
            motivo=motivo,
            recomendacao_ignorada=recomendacao_ignorada,
        )
    if contradicoes or avaliacao.contraditoria:
        return ResultadoValidacaoQualitativa(
            estado=EstadoQualitativa.CONFLITANTE,
            avaliacao=_sem_recomendacao(avaliacao),
            motivo="Evidência contraditória.",
            recomendacao_ignorada=recomendacao_ignorada,
            valor_rubrica=None,
        )
    if _desatualizada(avaliacao, data_referencia, validade_dias):
        return ResultadoValidacaoQualitativa(
            estado=EstadoQualitativa.DESATUALIZADA,
            avaliacao=_sem_recomendacao(avaliacao),
            motivo="Avaliação fora da janela de validade.",
            recomendacao_ignorada=recomendacao_ignorada,
            valor_rubrica=None,
        )
    limpa = _sem_recomendacao(avaliacao)
    return ResultadoValidacaoQualitativa(
        estado=EstadoQualitativa.VALIDA,
        avaliacao=limpa,
        motivo="",
        recomendacao_ignorada=recomendacao_ignorada,
        valor_rubrica=limpa.valor_rubrica,
    )


def converter_qualitativa_em_rubrica(
    resultado: ResultadoValidacaoQualitativa,
) -> Decimal | None:
    """Retorna a rubrica validada; jamais usa recomendação direta."""
    if not resultado.valida:
        return None
    return resultado.valor_rubrica
