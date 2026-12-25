"""Conversão entre modelos de domínio e registros SQLite de documentos/notícias."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal, InvalidOperation

from flowscope.domain.fii.guidance import (
    METODO_DETERMINISTICO,
    AvaliacaoGuidance,
    Guidance,
)
from flowscope.domain.renda_fixa.inferencias import (
    FONTE_INFERENCIA,
    InferenciaTitulo,
)
from flowscope.domain.renda_fixa.models import PapelTitulo, TipoTitulo
from flowscope.infrastructure.persistence.decimal_inventory import DecimalCodec
from flowscope.infrastructure.persistence.documents_decimals import (
    TABLE_GUIDANCE,
    TABLE_INFERENCIA,
)
from flowscope.infrastructure.persistence.errors import PersistenceDecimalError

#: Chave da entrada migrada do formato v1 do ledger de guidance.
CHAVE_LEGADA = "legacy"


def texto_opcional(valor: object) -> str | None:
    """Retorna o texto persistido, ou ``None`` quando ausente/inválido."""
    return valor if isinstance(valor, str) else None


def data_de(valor: object) -> date | None:
    """Interpreta uma data ISO persistida, ou ``None``."""
    if not valor:
        return None
    try:
        return date.fromisoformat(str(valor))
    except ValueError:
        return None


def datetime_de(valor: object) -> datetime | None:
    """Interpreta um instante ISO persistido, ou ``None``."""
    if not valor:
        return None
    try:
        momento = datetime.fromisoformat(str(valor))
    except ValueError:
        return None
    if momento.tzinfo is None:
        return momento.replace(tzinfo=UTC)
    return momento


def _decimal_texto(valor: object) -> Decimal | None:
    """Lê um decimal financeiro persistido, tolerando ausência/invalidez."""
    if valor is None:
        return None
    try:
        return Decimal(str(valor))
    except (InvalidOperation, ValueError):
        return None


class DocumentosCodec:
    """Codec de guidance e inferências usando o componente decimal central."""

    def __init__(
        self: DocumentosCodec,
        decimal_codec: DecimalCodec,
        *,
        now: object | None = None,
    ) -> None:
        """Recebe o codec decimal central e um relógio opcional."""
        self._decimal = decimal_codec
        self._now = now

    @property
    def decimal_codec(self: DocumentosCodec) -> DecimalCodec:
        """Retorna o codec decimal central associado."""
        return self._decimal

    def codificar_valor_guidance(self: DocumentosCodec, valor: object) -> str:
        """Codifica um valor financeiro de guidance sem arredondamento."""
        codificado = self._decimal.encode(TABLE_GUIDANCE, "valor_min", valor)
        if not isinstance(codificado, str):
            raise PersistenceDecimalError("Guidance deve usar texto canônico")
        return codificado

    def decodificar_valor_guidance(
        self: DocumentosCodec, stored: object
    ) -> Decimal:
        """Decodifica um valor financeiro de guidance armazenado."""
        return self._decimal.decode(TABLE_GUIDANCE, "valor_min", stored)

    def codificar_confianca(self: DocumentosCodec, valor: object) -> float:
        """Codifica a confiança aproximada da inferência (REAL justificado)."""
        return float(
            self._decimal.encode(TABLE_INFERENCIA, "confianca", valor)
        )

    def decodificar_confianca(
        self: DocumentosCodec, stored: object
    ) -> float:
        """Decodifica a confiança aproximada persistida."""
        return float(
            self._decimal.decode(TABLE_INFERENCIA, "confianca", stored)
        )

    def avaliacao_para_valores(
        self: DocumentosCodec, avaliacao: AvaliacaoGuidance
    ) -> dict[str, object]:
        """Monta colunas preparadas de uma avaliação de guidance."""
        guidance = avaliacao.guidance
        return {
            "metodo": avaliacao.metodo,
            "data_relatorio": avaliacao.data_relatorio.isoformat(),
            "caminho_pdf": avaliacao.caminho_pdf,
            "valor_min": (
                self.codificar_valor_guidance(guidance.valor_min)
                if guidance is not None
                else None
            ),
            "valor_max": (
                self.codificar_valor_guidance(guidance.valor_max)
                if guidance is not None
                else None
            ),
            "periodo": guidance.periodo if guidance is not None else None,
            "guidance_presente": 1 if guidance is not None else 0,
            "avaliado_em": (
                avaliacao.avaliado_em.isoformat()
                if avaliacao.avaliado_em is not None
                else None
            ),
            "prompt_version": avaliacao.prompt_version,
            "modelo": avaliacao.modelo,
        }

    def avaliacao_de_linha(
        self: DocumentosCodec, linha: tuple
    ) -> AvaliacaoGuidance | None:
        """Reconstrói uma avaliação a partir da linha persistida."""
        (
            metodo,
            data_relatorio_bruta,
            caminho_pdf,
            valor_min_bruto,
            valor_max_bruto,
            periodo,
            guidance_presente,
            avaliado_em,
            prompt_version,
            modelo,
        ) = linha[:10]
        data_relatorio = data_de(data_relatorio_bruta)
        if data_relatorio is None:
            return None
        guidance: Guidance | None = None
        if guidance_presente:
            try:
                valor_min = self.decodificar_valor_guidance(valor_min_bruto)
                valor_max = self.decodificar_valor_guidance(valor_max_bruto)
            except (PersistenceDecimalError, InvalidOperation):
                return None
            guidance = Guidance(
                valor_min=valor_min,
                valor_max=valor_max,
                periodo=periodo if isinstance(periodo, str) else "",
                data_relatorio=data_relatorio,
                caminho_pdf=(
                    caminho_pdf if isinstance(caminho_pdf, str) else None
                ),
            )
        return AvaliacaoGuidance(
            metodo=(
                metodo if isinstance(metodo, str) else METODO_DETERMINISTICO
            ),
            data_relatorio=data_relatorio,
            caminho_pdf=(
                caminho_pdf if isinstance(caminho_pdf, str) else None
            ),
            guidance=guidance,
            avaliado_em=datetime_de(avaliado_em),
            prompt_version=texto_opcional(prompt_version),
            modelo=texto_opcional(modelo),
        )

    def inferencia_para_valores(
        self: DocumentosCodec,
        item: InferenciaTitulo,
        *,
        ticker: str,
        parser_version: str,
        adquirido_em: str,
    ) -> dict[str, object]:
        """Monta colunas preparadas de um item inferido."""
        return {
            "ticker": ticker.strip().upper(),
            "documento_origem": item.documento,
            "chave_documento": item.chave_documento,
            "hash_resumo": item.hash_resumo,
            "parser_version": parser_version,
            "adquirido_em": adquirido_em,
            "tipo": item.tipo.value,
            "papel": item.papel.value,
            "descricao": item.descricao,
            "trecho": item.trecho,
            "confianca": self.codificar_confianca(item.confianca),
            "data_referencia": (
                item.data_referencia.isoformat()
                if item.data_referencia is not None
                else None
            ),
            "fonte": item.fonte or FONTE_INFERENCIA,
            "identificacao": item.identificacao,
        }

    def inferencia_de_linha(
        self: DocumentosCodec, linha: tuple
    ) -> InferenciaTitulo | None:
        """Reconstrói um item inferido, descartando registro inválido."""
        campos = _campos_inferencia(linha)
        if campos is None:
            return None
        try:
            tipo = TipoTitulo(campos[0])
            papel = PapelTitulo(campos[1])
            confianca = self.decodificar_confianca(campos[7])
        except (ValueError, TypeError, PersistenceDecimalError):
            return None
        return InferenciaTitulo(
            tipo=tipo,
            papel=papel,
            descricao=campos[2],
            documento=campos[3],
            chave_documento=campos[4],
            hash_resumo=campos[5],
            trecho=campos[6],
            confianca=confianca,
            data_referencia=data_de(campos[8]),
            fonte=campos[9] or FONTE_INFERENCIA,
            identificacao=campos[10],
        )


def _campos_inferencia(linha: tuple) -> tuple | None:
    """Normaliza os campos tipados de uma linha de inferência."""
    (
        tipo_bruto,
        papel_bruto,
        descricao,
        documento,
        chave_documento,
        hash_resumo,
        trecho,
        confianca_bruta,
        data_referencia_bruta,
        fonte,
        identificacao,
    ) = linha[:11]
    if not isinstance(descricao, str) or not isinstance(trecho, str):
        return None
    return (
        tipo_bruto,
        papel_bruto,
        descricao,
        documento if isinstance(documento, str) else "",
        chave_documento if isinstance(chave_documento, str) else "",
        hash_resumo if isinstance(hash_resumo, str) else "",
        trecho,
        confianca_bruta,
        data_referencia_bruta,
        fonte if isinstance(fonte, str) and fonte else "",
        identificacao if isinstance(identificacao, str) else "",
    )


def avaliacao_de_dict(avaliacao: AvaliacaoGuidance) -> dict[str, object]:
    """Serializa uma avaliação para o formato legado v2."""
    return {
        "metodo": avaliacao.metodo,
        "data_relatorio": avaliacao.data_relatorio.isoformat(),
        "caminho_pdf": avaliacao.caminho_pdf,
        "guidance": (
            {
                "valor_min": str(avaliacao.guidance.valor_min),
                "valor_max": str(avaliacao.guidance.valor_max),
                "periodo": avaliacao.guidance.periodo,
            }
            if avaliacao.guidance is not None
            else None
        ),
        "avaliado_em": (
            avaliacao.avaliado_em.isoformat()
            if avaliacao.avaliado_em is not None
            else None
        ),
        "prompt_version": avaliacao.prompt_version,
        "modelo": avaliacao.modelo,
    }


def avaliacao_de_registro_legado(
    dados: object,
) -> AvaliacaoGuidance | None:
    """Reconstrói uma avaliação do JSON v1/v2 legado (tolerante)."""
    if not isinstance(dados, dict):
        return None
    data_relatorio = data_de(dados.get("data_relatorio"))
    if data_relatorio is None:
        return None
    caminho_pdf = texto_opcional(dados.get("caminho_pdf"))
    bruto = dados.get("guidance")
    guidance: Guidance | None = None
    if bruto is not None:
        if not isinstance(bruto, dict):
            return None
        valor_min = _decimal_texto(bruto.get("valor_min"))
        valor_max = _decimal_texto(bruto.get("valor_max"))
        if valor_min is None or valor_max is None:
            return None
        periodo = bruto.get("periodo")
        guidance = Guidance(
            valor_min=valor_min,
            valor_max=valor_max,
            periodo=periodo if isinstance(periodo, str) else "",
            data_relatorio=data_relatorio,
            caminho_pdf=caminho_pdf,
        )
    metodo = texto_opcional(dados.get("metodo"))
    return AvaliacaoGuidance(
        metodo=metodo or METODO_DETERMINISTICO,
        data_relatorio=data_relatorio,
        caminho_pdf=caminho_pdf,
        guidance=guidance,
        avaliado_em=datetime_de(dados.get("avaliado_em")),
        prompt_version=texto_opcional(dados.get("prompt_version")),
        modelo=texto_opcional(dados.get("modelo")),
    )


__all__ = [
    "CHAVE_LEGADA",
    "DocumentosCodec",
    "avaliacao_de_dict",
    "avaliacao_de_registro_legado",
    "data_de",
    "datetime_de",
    "texto_opcional",
]
