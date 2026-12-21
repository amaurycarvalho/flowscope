"""Motor determinístico da modalidade Graham/Buffett Simplificados."""

from __future__ import annotations

import hashlib
from dataclasses import fields
from datetime import datetime, time, timezone

from flowscope.domain.fundamental.models_base import (
    Bloqueio,
    Dimensao,
    Filosofia,
    Recomendacao,
)
from flowscope.domain.fundamental_simplificado.aggregation import agregar_dimensao
from flowscope.domain.fundamental_simplificado.config import (
    GB_SIMPLE_V1,
    ParametrosSimplificados,
)
from flowscope.domain.fundamental_simplificado.contexto import (
    classificar_caso as _classificar_caso,
)
from flowscope.domain.fundamental_simplificado.contexto import (
    criterios_por_caso as _criterios_por_caso,
)
from flowscope.domain.fundamental_simplificado.contexto import (
    pendencias_por_caso as _pendencias_por_caso,
)
from flowscope.domain.fundamental_simplificado.contexto_aproximacoes import (
    aproximacoes_limitacoes as _aproximacoes_limitacoes,
)
from flowscope.domain.fundamental_simplificado.contexto_aproximacoes import (
    dados_desatualizados as _dados_desatualizados,
)
from flowscope.domain.fundamental_simplificado.contexto_riscos import (
    bloqueios_risco as _bloqueios_risco,
)
from flowscope.domain.fundamental_simplificado.decision import (
    CONFIANCA_BAIXA,
    aplicar_tetos_confianca,
    classificar_confianca_base,
    decidir_recomendacao_simplificada,
)
from flowscope.domain.fundamental_simplificado.fingerprint import hash_entradas
from flowscope.domain.fundamental_simplificado.models import (
    AvaliacaoSimplificada,
    DadosSimplificado,
    DimensaoResultadoSimplificada,
    PendenciaEssencial,
    ResultadoFilosofiaSimplificado,
)


def _motivos_dimensoes(
    qualidade: DimensaoResultadoSimplificada | None,
    preco: DimensaoResultadoSimplificada | None,
) -> str:
    """Reúne motivos de dimensões não conclusivas."""
    motivos = [
        d.motivo
        for d in (qualidade, preco)
        if d is not None and not d.conclusiva and d.motivo
    ]
    return " ".join(motivos) or "Dados insuficientes para conclusão."


def _interpretacao_conclusiva(
    filosofia: Filosofia,
    recomendacao: Recomendacao,
    qualidade: DimensaoResultadoSimplificada | None,
    preco: DimensaoResultadoSimplificada | None,
    confianca: str,
) -> str:
    """Monta justificativa de uma recomendação conclusiva."""
    qual = qualidade.classificacao if qualidade else "N/A"
    prec = preco.classificacao if preco else "N/A"
    qual_p = qualidade.pontuacao if qualidade else None
    prec_p = preco.pontuacao if preco else None
    return (
        f"{filosofia.value} simplificado: Qualidade {qual} ({qual_p}) e "
        f"Preço {prec} ({prec_p}) produzem {recomendacao.value} com "
        f"confiança {confianca.lower()}."
    )


def _risco_ou_pendencia(
    bloqueios: tuple[Bloqueio, ...],
    pendencias: tuple[PendenciaEssencial, ...],
) -> str | None:
    """Retorna justificativa de risco ou pendência impeditiva, se houver."""
    confirmados = [
        b for b in bloqueios if b.aplicavel and b.confirmado and b.critico
    ]
    if confirmados:
        return f"Evitar por risco grave confirmado: {confirmados[0].descricao}."
    impeditivas = [p for p in pendencias if p.impeditiva]
    if impeditivas:
        return f"Inconclusivo: {impeditivas[0].descricao}"
    return None


def _interpretacao(
    filosofia: Filosofia,
    recomendacao: Recomendacao,
    motivo: str,
    qualidade: DimensaoResultadoSimplificada | None,
    preco: DimensaoResultadoSimplificada | None,
    confianca: str,
    bloqueios: tuple[Bloqueio, ...],
    pendencias: tuple[PendenciaEssencial, ...],
) -> str:
    """Produz justificativa textual determinística da recomendação."""
    causa = _risco_ou_pendencia(bloqueios, pendencias)
    if causa is not None:
        return causa
    if recomendacao is Recomendacao.INCONCLUSIVO:
        detalhe = _motivos_dimensoes(qualidade, preco)
        prefixo = (
            "Inconclusivo por dados insuficientes"
            if motivo == "dados_insuficientes"
            else "Inconclusivo"
        )
        return f"{prefixo}: {detalhe}"
    return _interpretacao_conclusiva(
        filosofia, recomendacao, qualidade, preco, confianca
    )


def _avaliar_filosofia(
    dados: DadosSimplificado,
    filosofia: Filosofia,
    caso: str,
    parametros: ParametrosSimplificados,
    data_avaliacao: datetime,
) -> ResultadoFilosofiaSimplificado:
    """Avalia uma filosofia independente no perfil simplificado."""
    criterios = _criterios_por_caso(dados, filosofia, caso, parametros)
    qualidade_c = tuple(
        c for c in criterios if c.dimensao is Dimensao.QUALIDADE
    )
    preco_c = tuple(c for c in criterios if c.dimensao is Dimensao.PRECO)
    qualidade = agregar_dimensao(Dimensao.QUALIDADE, qualidade_c, parametros)
    preco = agregar_dimensao(Dimensao.PRECO, preco_c, parametros)
    confianca = classificar_confianca_base(qualidade, preco, parametros)
    aproximacoes, limitacoes, tetos = _aproximacoes_limitacoes(
        dados, filosofia, caso
    )
    if _dados_desatualizados(dados, data_avaliacao, parametros):
        tetos = (*tetos, CONFIANCA_BAIXA)
        limitacoes = (
            *limitacoes,
            (
                "Data de referência ausente ou fora da janela de validade de "
                f"{parametros.validade_dias} dias."
            ),
        )
    confianca = aplicar_tetos_confianca(confianca, tetos)
    pendencias = _pendencias_por_caso(caso)
    bloqueios = _bloqueios_risco(dados, caso, parametros)
    recomendacao, motivo = decidir_recomendacao_simplificada(
        filosofia,
        qualidade,
        preco,
        confianca,
        bloqueios,
        pendencias,
        parametros,
    )
    interpretacao = _interpretacao(
        filosofia,
        recomendacao,
        motivo,
        qualidade,
        preco,
        confianca,
        bloqueios,
        pendencias,
    )
    return ResultadoFilosofiaSimplificado(
        filosofia=filosofia,
        recomendacao=recomendacao,
        confianca=confianca,
        dimensoes=(qualidade, preco),
        bloqueios=bloqueios,
        pendencias_essenciais=pendencias,
        aproximacoes=aproximacoes,
        limitacoes=limitacoes,
        interpretacao=interpretacao,
        motivo_inconclusivo=motivo,
    )


def _entradas_de_dados(dados: DadosSimplificado) -> dict[str, object]:
    """Retorna os campos do pacote de entrada em dicionário auditável."""
    return {
        campo.name: getattr(dados, campo.name)
        for campo in fields(DadosSimplificado)
    }


def _execution_id(
    dados: DadosSimplificado,
    hash_dados: str,
    parametros: ParametrosSimplificados,
    data_avaliacao: datetime,
) -> str:
    """Calcula identificador determinístico da execução."""
    conteudo = (
        f"{dados.ticker}|{hash_dados}|{parametros.fingerprint()}|"
        f"{data_avaliacao.isoformat()}"
    )
    return hashlib.sha256(conteudo.encode("utf-8")).hexdigest()


def _data_avaliacao_efetiva(
    dados: DadosSimplificado, data_avaliacao: datetime | None
) -> datetime:
    """Retorna data/hora explícita ou fallback determinístico pela referência."""
    if data_avaliacao is not None:
        return data_avaliacao
    if dados.data_referencia is None:
        raise ValueError("data_avaliacao explícita é obrigatória sem referência")
    return datetime.combine(
        dados.data_referencia, time.min, tzinfo=timezone.utc
    )


def avaliar_simplificado(
    dados: DadosSimplificado,
    *,
    parametros: ParametrosSimplificados = GB_SIMPLE_V1,
    data_avaliacao: datetime | None = None,
    execution_id: str | None = None,
) -> AvaliacaoSimplificada:
    """Executa a avaliação simplificada de um ativo."""
    momento = _data_avaliacao_efetiva(dados, data_avaliacao)
    caso = _classificar_caso(dados)
    graham = _avaliar_filosofia(
        dados, Filosofia.GRAHAM, caso, parametros, momento
    )
    buffett = _avaliar_filosofia(
        dados, Filosofia.BUFFETT, caso, parametros, momento
    )
    entradas = _entradas_de_dados(dados)
    hash_dados = hash_entradas(entradas)
    exec_id = execution_id or _execution_id(
        dados, hash_dados, parametros, momento
    )
    pendencias = tuple(
        {
            p.id: p
            for p in (
                *graham.pendencias_essenciais,
                *buffett.pendencias_essenciais,
            )
        }.values()
    )
    return AvaliacaoSimplificada(
        ticker=dados.ticker,
        classe=dados.classe_normalizada,
        subtipo=dados.sub_tipo,
        perfil=parametros.perfil,
        setor=dados.setor,
        subsetor=dados.subsetor,
        data_referencia=dados.data_referencia,
        data_avaliacao=momento,
        preco_referencia=dados.preco,
        execution_id=exec_id,
        hash_entradas=hash_dados,
        config_fingerprint=parametros.fingerprint(),
        entradas=entradas,
        fontes=dados.fontes,
        resultado_graham=graham,
        resultado_buffett=buffett,
        limitacoes=tuple(
            dict.fromkeys(
                (*dados.limitacoes, *graham.limitacoes, *buffett.limitacoes)
            )
        ),
        aproximacoes=tuple(
            dict.fromkeys(
                (*dados.aproximacoes, *graham.aproximacoes, *buffett.aproximacoes)
            )
        ),
        pendencias_essenciais=pendencias,
        created_at=momento,
    )


__all__ = ["avaliar_simplificado"]
