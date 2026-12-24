"""Repositório SQLite de proventos e evidências."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date
from decimal import Decimal

from flowscope.domain.fii.dividends import DividendoConsolidado
from flowscope.domain.market import (
    PRIORIDADES_FONTE_PROVENTO,
    TIPO_ALIAS_TICKER,
    ProventoEvidencia,
    ProventoRegistro,
)
from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.decimals import (
    DecimalCodec,
    literal_text,
)
from flowscope.infrastructure.persistence.errors import (
    PersistenceValidationError,
)
from flowscope.infrastructure.persistence.market_decimals import market_codec
from flowscope.infrastructure.persistence.market_repository_common import (
    _agora,
    _data,
    _garantir_instrumento,
    _hash_json,
    _instrumento_por_alias_ativo,
    _iso,
)
from flowscope.infrastructure.persistence.sql import execute as execute_sql


class MarketProventoRepository:
    """Implementação SQLite de proventos estruturados e evidências."""

    def __init__(
        self: MarketProventoRepository, manager: DatabaseManager, codec: DecimalCodec | None = None
    ) -> None:
        """Recebe o gerenciador e o codec decimal central."""
        self._manager = manager
        self._codec = codec or market_codec()

    def salvar_provento(
        self: MarketProventoRepository,
        ticker: str,
        *,
        tipo: str,
        valor_por_unidade: Decimal | str,
        data_base: date | None = None,
        data_pagamento: date | None = None,
        data_informacao: date | None = None,
        periodo_referencia: str = "",
        isento_ir: bool = False,
        ano_referencia: int | None = None,
        nota_isencao: str | None = None,
        codigo_isin: str | None = None,
        codigo_negociacao: str | None = None,
        entidade_nome: str | None = None,
        entidade_cnpj: str | None = None,
        entidade_nome_administrador: str | None = None,
        entidade_cnpj_administrador: str | None = None,
        entidade_responsavel: str | None = None,
        entidade_telefone: str | None = None,
        fonte: str = "B3",
        prioridade: int | None = None,
        documento_relativo: str | None = None,
        documento_id: str | None = None,
        url: str | None = None,
        observado_em: str | None = None,
        fonte_instrumento: str | None = None,
    ) -> str:
        """Grava/deduplica um provento com evidência e prioridade."""
        with self._manager.write_transaction() as conn:
            return self.salvar_provento_em(
                conn,
                ticker,
                tipo=tipo,
                valor_por_unidade=valor_por_unidade,
                data_base=data_base,
                data_pagamento=data_pagamento,
                data_informacao=data_informacao,
                periodo_referencia=periodo_referencia,
                isento_ir=isento_ir,
                ano_referencia=ano_referencia,
                nota_isencao=nota_isencao,
                codigo_isin=codigo_isin,
                codigo_negociacao=codigo_negociacao,
                entidade_nome=entidade_nome,
                entidade_cnpj=entidade_cnpj,
                entidade_nome_administrador=entidade_nome_administrador,
                entidade_cnpj_administrador=entidade_cnpj_administrador,
                entidade_responsavel=entidade_responsavel,
                entidade_telefone=entidade_telefone,
                fonte=fonte,
                prioridade=prioridade,
                documento_relativo=documento_relativo,
                documento_id=documento_id,
                url=url,
                observado_em=observado_em,
                fonte_instrumento=fonte_instrumento,
            )

    def salvar_provento_em(
        self: MarketProventoRepository,
        connection: object,
        ticker: str,
        **dados: object,
    ) -> str:
        """Variante transacional de :meth:`salvar_provento`."""
        preparado = self._preparar_provento(connection, ticker, **dados)
        existente = connection.execute(  # type: ignore[attr-defined]
            "SELECT id, prioridade, fonte_principal, data_pagamento, "
            "data_informacao, isento_ir, ano_referencia, nota_isencao, "
            "codigo_isin, codigo_negociacao, entidade_nome, entidade_cnpj, "
            "entidade_nome_administrador, entidade_cnpj_administrador, "
            "entidade_responsavel, entidade_telefone FROM provento "
            "WHERE chave_natural = ?",
            (preparado["chave_natural"],),
        ).fetchone()
        if existente is None:
            return self._inserir_provento(connection, preparado)
        return self._atualizar_provento(connection, existente, preparado)

    def _preparar_provento(
        self: MarketProventoRepository,
        connection: object,
        ticker: str,
        **dados: object,
    ) -> dict[str, object]:
        """Normaliza campos e calcula chave natural/hash do provento."""
        tipo = _tipo_provento_obrigatorio(dados)
        valor = dados.get("valor_por_unidade")
        valor_canonico = str(
            self._codec.encode("provento", "valor_por_unidade", valor)
        )
        datas = _datas_provento(dados)
        momento = str(dados.get("observado_em") or _agora())
        instrumento_id = _garantir_instrumento(
            connection,
            ticker=ticker,
            fonte=str(dados.get("fonte_instrumento") or dados.get("fonte") or "B3"),
            observado_em=momento,
        )
        base = _campos_base_provento(
            instrumento_id=instrumento_id,
            tipo=tipo,
            valor=valor,
            valor_canonico=valor_canonico,
            datas=datas,
            dados=dados,
            momento=momento,
        )
        base.update(_campos_entidade_provento(dados))
        base["prioridade"] = _prioridade_fonte(
            str(dados.get("fonte") or "B3"), dados.get("prioridade")
        )
        base["hash_conteudo"] = _hash_provento_normalizado(
            instrumento_id, tipo, valor_canonico, datas
        )
        return base

    def _inserir_provento(
        self: MarketProventoRepository, connection: object, preparado: dict[str, object]
    ) -> str:
        """Insere um provento novo e sua evidência inicial."""
        campos = _campos_provento(preparado)
        marcas = ", ".join("?" for _ in campos)
        cursor = execute_sql(  # type: ignore[arg-type]
            connection,
            f"INSERT INTO provento ({', '.join(campos)}) VALUES ({marcas})",
            tuple(preparado[campo] for campo in campos),
        )
        provento_id = int(cursor.lastrowid)
        self._inserir_evidencia_if_ausente(
            connection, provento_id, preparado
        )
        return "inserted"

    def _atualizar_provento(
        self: MarketProventoRepository,
        connection: object,
        existente: Sequence[object],
        preparado: dict[str, object],
    ) -> str:
        """Deduplica provento existente, adicionando evidência/prioridade."""
        provento_id = int(existente[0])
        evidencia_nova = self._inserir_evidencia_if_ausente(
            connection, provento_id, preparado
        )
        alterado = self._mesclar_campos_provento(
            connection, provento_id, existente, preparado
        )
        return "updated" if evidencia_nova or alterado else "ignored"

    def _inserir_evidencia_if_ausente(
        self: MarketProventoRepository,
        connection: object,
        provento_id: int,
        preparado: dict[str, object],
    ) -> bool:
        """Insere evidência documental quando ainda não registrada."""
        fonte = str(preparado["fonte_principal"])
        existente = connection.execute(  # type: ignore[attr-defined]
            "SELECT 1 FROM provento_evidencia WHERE provento_id = ? "
            "AND fonte = ? AND documento_relativo IS ? AND documento_id IS ? "
            "AND url IS ?",
            (
                provento_id,
                fonte,
                preparado["documento_relativo"],
                preparado["documento_id"],
                preparado["url"],
            ),
        ).fetchone()
        if existente is not None:
            return False
        connection.execute(  # type: ignore[attr-defined]
            "INSERT INTO provento_evidencia "
            "(provento_id, fonte, prioridade, documento_relativo, documento_id, "
            "url, extraido_em) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                provento_id,
                fonte,
                preparado["prioridade"],
                preparado["documento_relativo"],
                preparado["documento_id"],
                preparado["url"],
                preparado["observado_em"],
            ),
        )
        return True

    def _mesclar_campos_provento(
        self: MarketProventoRepository,
        connection: object,
        provento_id: int,
        existente: Sequence[object],
        preparado: dict[str, object],
    ) -> bool:
        """Preenche campos ausentes e preserva fonte de maior prioridade."""
        atuais = {
            "prioridade": int(existente[1]),
            "fonte_principal": str(existente[2]),
            "data_pagamento": existente[3],
            "data_informacao": existente[4],
            "isento_ir": int(existente[5]),
            "ano_referencia": existente[6],
            "nota_isencao": existente[7],
            "codigo_isin": existente[8],
            "codigo_negociacao": existente[9],
            "entidade_nome": existente[10],
            "entidade_cnpj": existente[11],
            "entidade_nome_administrador": existente[12],
            "entidade_cnpj_administrador": existente[13],
            "entidade_responsavel": existente[14],
            "entidade_telefone": existente[15],
        }
        novos = {
            chave: preparado[chave]
            for chave in atuais
            if chave not in {"prioridade", "fonte_principal"}
        }
        alterado = _preencher_ausentes(atuais, novos)
        if int(preparado["prioridade"]) < atuais["prioridade"]:
            atuais["prioridade"] = int(preparado["prioridade"])
            atuais["fonte_principal"] = str(preparado["fonte_principal"])
            alterado = True
        if not alterado:
            return False
        connection.execute(  # type: ignore[attr-defined]
            "UPDATE provento SET data_pagamento = ?, data_informacao = ?, "
            "isento_ir = ?, ano_referencia = ?, nota_isencao = ?, "
            "codigo_isin = ?, codigo_negociacao = ?, entidade_nome = ?, "
            "entidade_cnpj = ?, entidade_nome_administrador = ?, "
            "entidade_cnpj_administrador = ?, entidade_responsavel = ?, "
            "entidade_telefone = ?, fonte_principal = ?, prioridade = ?, "
            "atualizado_em = ? WHERE id = ?",
            (
                atuais["data_pagamento"],
                atuais["data_informacao"],
                atuais["isento_ir"],
                atuais["ano_referencia"],
                atuais["nota_isencao"],
                atuais["codigo_isin"],
                atuais["codigo_negociacao"],
                atuais["entidade_nome"],
                atuais["entidade_cnpj"],
                atuais["entidade_nome_administrador"],
                atuais["entidade_cnpj_administrador"],
                atuais["entidade_responsavel"],
                atuais["entidade_telefone"],
                atuais["fonte_principal"],
                atuais["prioridade"],
                str(preparado["observado_em"]),
                provento_id,
            ),
        )
        return True

    def obter_proventos(self: MarketProventoRepository, ticker: str) -> list[ProventoRegistro]:
        """Retorna proventos estruturados do ticker com evidências."""
        with self._manager.connection() as conn:
            instrumento_id = _instrumento_por_alias_ativo(
                conn, TIPO_ALIAS_TICKER, ticker
            )
            if instrumento_id is None:
                return []
            linhas = conn.execute(
                "SELECT id, chave_natural, hash_conteudo, tipo, data_base, "
                "data_pagamento, data_informacao, valor_por_unidade, "
                "valor_por_unidade_literal, periodo_referencia, isento_ir, "
                "ano_referencia, nota_isencao, codigo_isin, codigo_negociacao, "
                "fonte_principal, prioridade, entidade_nome, entidade_cnpj, "
                "entidade_nome_administrador, entidade_cnpj_administrador, "
                "entidade_responsavel, entidade_telefone FROM provento "
                "WHERE instrumento_id = ? ORDER BY data_base, id",
                (instrumento_id,),
            ).fetchall()
            return [
                self._provento_de_linha(conn, ticker, instrumento_id, linha)
                for linha in linhas
            ]

    def _provento_de_linha(
        self: MarketProventoRepository,
        connection: object,
        ticker: str,
        instrumento_id: int,
        linha: Sequence[object],
    ) -> ProventoRegistro:
        """Mapeia uma linha e suas evidências para o modelo de domínio."""
        provento_id = int(linha[0])
        evidencias = connection.execute(  # type: ignore[attr-defined]
            "SELECT id, fonte, prioridade, documento_relativo, documento_id, "
            "url, extraido_em FROM provento_evidencia WHERE provento_id = ? "
            "ORDER BY id",
            (provento_id,),
        ).fetchall()
        return ProventoRegistro(
            id=provento_id,
            instrumento_id=instrumento_id,
            ticker=ticker.strip().upper(),
            chave_natural=str(linha[1]),
            hash_conteudo=str(linha[2]),
            tipo=str(linha[3]),
            data_base=_data(linha[4]),
            data_pagamento=_data(linha[5]),
            data_informacao=_data(linha[6]),
            valor_por_unidade=self._codec.decode(
                "provento", "valor_por_unidade", linha[7]
            ),
            valor_por_unidade_literal=str(linha[8]),
            periodo_referencia=str(linha[9]),
            isento_ir=bool(linha[10]),
            ano_referencia=_inteiro_opcional(linha[11]),
            nota_isencao=_texto_opcional(linha[12]),
            codigo_isin=_texto_opcional(linha[13]),
            codigo_negociacao=_texto_opcional(linha[14]),
            fonte_principal=str(linha[15]),
            prioridade=int(linha[16]),
            entidade_nome=_texto_opcional(linha[17]),
            entidade_cnpj=_texto_opcional(linha[18]),
            entidade_nome_administrador=_texto_opcional(linha[19]),
            entidade_cnpj_administrador=_texto_opcional(linha[20]),
            entidade_responsavel=_texto_opcional(linha[21]),
            entidade_telefone=_texto_opcional(linha[22]),
            evidencias=tuple(_evidencia_de_linha(item) for item in evidencias),
        )

    def obter_dividendos(
        self: MarketProventoRepository, ticker: str, reference_date: date
    ) -> list[DividendoConsolidado]:
        """Reconstrói dividendos consolidados até a data de referência."""
        dividendos = [
            DividendoConsolidado(
                data_base=provento.data_base,
                valor=provento.valor_por_unidade,
                fonte=provento.fonte_principal,
            )
            for provento in self.obter_proventos(ticker)
            if provento.tipo == "Rendimento"
            and provento.data_base is not None
            and provento.data_base <= reference_date
        ]
        dividendos.sort(key=lambda item: item.data_base or date.min)
        return dividendos


def _tipo_provento_obrigatorio(dados: Mapping[str, object]) -> str:
    """Valida e retorna o tipo do provento."""
    tipo = str(dados.get("tipo") or "").strip()
    if not tipo:
        raise PersistenceValidationError("Provento sem tipo")
    return tipo


def _datas_provento(
    dados: Mapping[str, object],
) -> tuple[object, object, object]:
    """Extrai as três datas semânticas do provento."""
    return (
        dados.get("data_base"),
        dados.get("data_pagamento"),
        dados.get("data_informacao"),
    )


def _campos_base_provento(
    *,
    instrumento_id: int,
    tipo: str,
    valor: object,
    valor_canonico: str,
    datas: tuple[object, object, object],
    dados: Mapping[str, object],
    momento: str,
) -> dict[str, object]:
    """Monta os campos escalares e decimais do provento."""
    data_base, data_pagamento, data_informacao = datas
    chave = _chave_provento(
        instrumento_id, tipo, data_base, data_pagamento, data_informacao,
        valor_canonico,
    )
    return {
        "instrumento_id": instrumento_id,
        "chave_natural": chave,
        "tipo": tipo,
        "data_base": _iso(data_base),
        "data_pagamento": _iso(data_pagamento),
        "data_informacao": _iso(data_informacao),
        "valor_por_unidade": valor_canonico,
        "valor_por_unidade_literal": _literal_provento(valor),
        "periodo_referencia": str(dados.get("periodo_referencia") or ""),
        "isento_ir": 1 if dados.get("isento_ir") else 0,
        "ano_referencia": dados.get("ano_referencia"),
        "nota_isencao": dados.get("nota_isencao"),
        "codigo_isin": dados.get("codigo_isin"),
        "codigo_negociacao": dados.get("codigo_negociacao"),
        "fonte_principal": str(dados.get("fonte") or "B3"),
        "documento_relativo": dados.get("documento_relativo"),
        "documento_id": dados.get("documento_id"),
        "url": dados.get("url"),
        "observado_em": momento,
        "criado_em": momento,
        "atualizado_em": momento,
    }


def _campos_entidade_provento(
    dados: Mapping[str, object],
) -> dict[str, object]:
    """Monta os campos opcionais da entidade do documento."""
    return {
        campo: dados.get(campo)
        for campo in (
            "entidade_nome",
            "entidade_cnpj",
            "entidade_nome_administrador",
            "entidade_cnpj_administrador",
            "entidade_responsavel",
            "entidade_telefone",
        )
    }


def _literal_provento(valor: object) -> str:
    """Preserva a literal decimal do provento quando presente."""
    return literal_text(valor) if valor is not None else ""


def _hash_provento_normalizado(
    instrumento_id: int,
    tipo: str,
    valor_canonico: str,
    datas: tuple[object, object, object],
) -> str:
    """Calcula o hash canônico do provento normalizado."""
    data_base, data_pagamento, data_informacao = datas
    return _hash_json(
        {
            "instrumento_id": instrumento_id,
            "tipo": tipo,
            "data_base": _iso(data_base),
            "data_pagamento": _iso(data_pagamento),
            "data_informacao": _iso(data_informacao),
            "valor": valor_canonico,
        }
    )


def _texto_opcional(valor: object) -> str | None:
    """Retorna valor opcional em texto ou ``None``."""
    return str(valor) if valor is not None else None


def _inteiro_opcional(valor: object) -> int | None:
    """Retorna valor opcional em inteiro ou ``None``."""
    return int(valor) if valor is not None else None


def _prioridade_fonte(fonte: str, prioridade: object | None) -> int:
    """Resolve a prioridade configurada da fonte."""
    if isinstance(prioridade, int) and not isinstance(prioridade, bool):
        return prioridade
    normalizada = fonte.strip().upper()
    return PRIORIDADES_FONTE_PROVENTO.get(normalizada, 99)


def _chave_provento(
    instrumento_id: int,
    tipo: str,
    data_base: object,
    data_pagamento: object,
    data_informacao: object,
    valor_canonico: str,
) -> str:
    """Monta a chave natural normalizada do provento.

    Usa instrumento+tipo+data-base+valor para deduplicar o mesmo provento entre
    fontes; sem data-base, usa a primeira data disponível como desempate.
    """
    data_principal = data_base or data_pagamento or data_informacao
    return "|".join(
        (
            str(instrumento_id),
            tipo.strip(),
            _iso(data_principal) or "",
            valor_canonico,
        )
    )


def _campos_provento(preparado: Mapping[str, object]) -> tuple[str, ...]:
    """Lista ordenada das colunas de inserção de provento."""
    return (
        "instrumento_id",
        "chave_natural",
        "hash_conteudo",
        "tipo",
        "data_base",
        "data_pagamento",
        "data_informacao",
        "valor_por_unidade",
        "valor_por_unidade_literal",
        "periodo_referencia",
        "isento_ir",
        "ano_referencia",
        "nota_isencao",
        "codigo_isin",
        "codigo_negociacao",
        "entidade_nome",
        "entidade_cnpj",
        "entidade_nome_administrador",
        "entidade_cnpj_administrador",
        "entidade_responsavel",
        "entidade_telefone",
        "fonte_principal",
        "prioridade",
        "criado_em",
        "atualizado_em",
    )


def _preencher_ausentes(
    atuais: dict[str, object], novos: Mapping[str, object]
) -> bool:
    """Preenche apenas campos ausentes/nulos; retorna se algo mudou."""
    alterado = False
    for chave, valor in novos.items():
        if atuais.get(chave) is None and valor is not None:
            atuais[chave] = valor
            alterado = True
    return alterado


def _evidencia_de_linha(linha: Sequence[object]) -> ProventoEvidencia:
    """Mapeia linha de evidência para o modelo de domínio."""
    return ProventoEvidencia(
        id=int(linha[0]),
        fonte=str(linha[1]),
        prioridade=int(linha[2]),
        documento_relativo=str(linha[3]) if linha[3] is not None else None,
        documento_id=str(linha[4]) if linha[4] is not None else None,
        url=str(linha[5]) if linha[5] is not None else None,
        extraido_em=str(linha[6]),
    )
