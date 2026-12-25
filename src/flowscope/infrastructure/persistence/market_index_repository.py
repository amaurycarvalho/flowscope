"""Repositório SQLite de carteiras, listagens e fechamentos."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date

from flowscope.domain.index_history import IndexClose
from flowscope.domain.market import (
    TIPO_ALIAS_TICKER_RAIZ,
    CarteiraItem,
    ListagemFundosItem,
    SnapshotCarteira,
    SnapshotListagem,
)
from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.decimals import (
    DecimalCodec,
)
from flowscope.infrastructure.persistence.market_codecs import (
    index_close_de_linha,
)
from flowscope.infrastructure.persistence.market_decimals import market_codec
from flowscope.infrastructure.persistence.market_repository_common import (
    _agora,
    _data,
    _garantir_instrumento,
    _hash_json,
    _iso,
)


def _normalizar_itens_carteira(
    itens: Sequence[CarteiraItem | str],
) -> list[CarteiraItem]:
    """Normaliza itens de carteira a partir de tickers ou objetos."""
    resultado: list[CarteiraItem] = []
    for item in itens:
        if isinstance(item, str):
            resultado.append(CarteiraItem(ticker=item.strip().upper()))
        else:
            resultado.append(
                CarteiraItem(
                    ticker=item.ticker.strip().upper(),
                    qtd_teorica=item.qtd_teorica,
                    participacao=item.participacao,
                )
            )
    return resultado


class MarketIndexRepository:
    """Implementação SQLite de carteiras, listagens e fechamentos."""

    def __init__(
        self: MarketIndexRepository, manager: DatabaseManager, codec: DecimalCodec | None = None
    ) -> None:
        """Recebe o gerenciador e o codec decimal central."""
        self._manager = manager
        self._codec = codec or market_codec()

    def salvar_snapshot_carteira(
        self: MarketIndexRepository,
        indice: str,
        itens: Sequence[CarteiraItem | str],
        *,
        observado_em: str | None = None,
        data_referencia: date | None = None,
        fonte: str = "B3",
    ) -> tuple[int, bool]:
        """Grava um snapshot quando o conteúdo muda."""
        normalizados = _normalizar_itens_carteira(itens)
        with self._manager.write_transaction() as conn:
            return self._salvar_snapshot_carteira_em(
                conn,
                indice=indice,
                itens=normalizados,
                observado_em=observado_em or _agora(),
                data_referencia=data_referencia,
                fonte=fonte,
            )

    def _salvar_snapshot_carteira_em(
        self: MarketIndexRepository,
        connection: object,
        *,
        indice: str,
        itens: Sequence[CarteiraItem],
        observado_em: str,
        data_referencia: date | None,
        fonte: str,
    ) -> tuple[int, bool]:
        """Implementação transacional do snapshot de carteira."""
        chave = indice.strip().upper()
        hash_conteudo = self._hash_carteira(itens)
        ultimo = connection.execute(  # type: ignore[attr-defined]
            "SELECT id, hash_conteudo FROM indice_carteira_snapshot "
            "WHERE indice = ? ORDER BY observado_em DESC, id DESC LIMIT 1",
            (chave,),
        ).fetchone()
        if ultimo is not None and str(ultimo[1]) == hash_conteudo:
            return int(ultimo[0]), False
        cursor = connection.execute(  # type: ignore[attr-defined]
            "INSERT INTO indice_carteira_snapshot "
            "(indice, observado_em, data_referencia, hash_conteudo, criado_em) "
            "VALUES (?, ?, ?, ?, ?)",
            (
                chave,
                observado_em,
                _iso(data_referencia),
                hash_conteudo,
                _agora(),
            ),
        )
        snapshot_id = int(cursor.lastrowid)
        for ordem, item in enumerate(itens):
            self._inserir_item_carteira(
                connection,
                snapshot_id=snapshot_id,
                ordem=ordem,
                item=item,
                fonte=fonte,
                observado_em=observado_em,
            )
        return snapshot_id, True

    def _hash_carteira(self: MarketIndexRepository, itens: Sequence[CarteiraItem]) -> str:
        """Calcula o hash canônico da composição da carteira."""
        payload = sorted(
            (
                {
                    "ticker": item.ticker.strip().upper(),
                    "qtd_teorica": item.qtd_teorica,
                    "participacao": (
                        str(
                            self._codec.encode(
                                "indice_carteira_item",
                                "participacao",
                                item.participacao,
                            )
                        )
                        if item.participacao is not None
                        else None
                    ),
                }
                for item in itens
            ),
            key=lambda entrada: (
                entrada["ticker"],
                str(entrada["qtd_teorica"]),
                str(entrada["participacao"]),
            ),
        )
        return _hash_json(payload)

    def _inserir_item_carteira(
        self: MarketIndexRepository,
        connection: object,
        *,
        snapshot_id: int,
        ordem: int,
        item: CarteiraItem,
        fonte: str,
        observado_em: str,
    ) -> None:
        """Insere um item de carteira e garante o instrumento correspondente."""
        instrumento_id = _garantir_instrumento(
            connection,
            ticker=item.ticker,
            fonte=fonte,
            observado_em=observado_em,
        )
        qtd = self._codificar_opcional("qtd_teorica", item.qtd_teorica)
        participacao = (
            str(
                self._codec.encode(
                    "indice_carteira_item", "participacao", item.participacao
                )
            )
            if item.participacao is not None
            else None
        )
        connection.execute(  # type: ignore[attr-defined]
            "INSERT INTO indice_carteira_item "
            "(snapshot_id, instrumento_id, ticker, ordem, qtd_teorica, "
            "participacao) VALUES (?, ?, ?, ?, ?, ?)",
            (
                snapshot_id,
                instrumento_id,
                item.ticker,
                ordem,
                qtd,
                participacao,
            ),
        )

    def _codificar_opcional(self: MarketIndexRepository, campo: str, valor: int | None) -> int | None:
        """Codifica inteiro opcional da carteira."""
        if valor is None:
            return None
        return int(self._codec.encode("indice_carteira_item", campo, valor))

    def obter_snapshot_carteira(self: MarketIndexRepository, indice: str) -> SnapshotCarteira | None:
        """Retorna o snapshot válido mais recente do índice."""
        with self._manager.connection() as conn:
            linha = conn.execute(
                "SELECT id, indice, observado_em, data_referencia, hash_conteudo "
                "FROM indice_carteira_snapshot WHERE indice = ? "
                "ORDER BY observado_em DESC, id DESC LIMIT 1",
                (indice.strip().upper(),),
            ).fetchone()
            if linha is None:
                return None
            itens = self._itens_carteira(conn, int(linha[0]))
        return SnapshotCarteira(
            id=int(linha[0]),
            indice=str(linha[1]),
            observado_em=str(linha[2]),
            data_referencia=_data(linha[3]),
            hash_conteudo=str(linha[4]),
            itens=itens,
        )

    def _itens_carteira(
        self: MarketIndexRepository, connection: object, snapshot_id: int
    ) -> tuple[CarteiraItem, ...]:
        """Lê os itens ordenados de um snapshot de carteira."""
        linhas = connection.execute(  # type: ignore[attr-defined]
            "SELECT ticker, qtd_teorica, participacao FROM indice_carteira_item "
            "WHERE snapshot_id = ? ORDER BY ordem",
            (snapshot_id,),
        ).fetchall()
        itens: list[CarteiraItem] = []
        for ticker, qtd, participacao in linhas:
            itens.append(
                CarteiraItem(
                    ticker=str(ticker),
                    qtd_teorica=(
                        int(
                            self._codec.decode(
                                "indice_carteira_item", "qtd_teorica", qtd
                            )
                        )
                        if qtd is not None
                        else None
                    ),
                    participacao=(
                        self._codec.decode(
                            "indice_carteira_item", "participacao", participacao
                        )
                        if participacao is not None
                        else None
                    ),
                )
            )
        return tuple(itens)

    def obter_carteira_corrente(self: MarketIndexRepository, indice: str) -> list[str]:
        """Retorna os tickers do snapshot corrente do índice."""
        snapshot = self.obter_snapshot_carteira(indice)
        if snapshot is None:
            return []
        return [item.ticker for item in snapshot.itens]

    def salvar_listagem_fundos(
        self: MarketIndexRepository,
        tipo_fundo: str,
        fundos: Sequence[Mapping[str, object]],
        *,
        completa: bool,
        total_records: int,
        observado_em: str | None = None,
        fonte: str = "B3",
    ) -> tuple[int, bool]:
        """Grava um snapshot de listagem de fundos."""
        itens = _normalizar_listagem(fundos)
        with self._manager.write_transaction() as conn:
            return self._salvar_listagem_em(
                conn,
                tipo_fundo=tipo_fundo,
                itens=itens,
                completa=completa,
                total_records=total_records,
                observado_em=observado_em or _agora(),
                fonte=fonte,
            )

    def _salvar_listagem_em(
        self: MarketIndexRepository,
        connection: object,
        *,
        tipo_fundo: str,
        itens: Sequence[ListagemFundosItem],
        completa: bool,
        total_records: int,
        observado_em: str,
        fonte: str,
    ) -> tuple[int, bool]:
        """Implementação transacional do snapshot de listagem."""
        tipo = tipo_fundo.strip().upper()
        hash_conteudo = _hash_listagem(itens, completa, total_records)
        ultimo = connection.execute(  # type: ignore[attr-defined]
            "SELECT id, hash_conteudo FROM listagem_fundos_snapshot "
            "WHERE tipo_fundo = ? ORDER BY observado_em DESC, id DESC LIMIT 1",
            (tipo,),
        ).fetchone()
        if ultimo is not None and str(ultimo[1]) == hash_conteudo:
            return int(ultimo[0]), False
        cursor = connection.execute(  # type: ignore[attr-defined]
            "INSERT INTO listagem_fundos_snapshot "
            "(tipo_fundo, total_records, completa, observado_em, "
            "hash_conteudo, criado_em) VALUES (?, ?, ?, ?, ?, ?)",
            (
                tipo,
                int(total_records),
                1 if completa else 0,
                observado_em,
                hash_conteudo,
                _agora(),
            ),
        )
        snapshot_id = int(cursor.lastrowid)
        for ordem, item in enumerate(itens):
            instrumento_id = _garantir_instrumento(
                connection,
                ticker=item.acronym,
                tipo=TIPO_ALIAS_TICKER_RAIZ,
                categoria=tipo,
                fonte=fonte,
                observado_em=observado_em,
            )
            connection.execute(  # type: ignore[attr-defined]
                "INSERT INTO listagem_fundos_item "
                "(snapshot_id, instrumento_id, ordem, acronym, id_primario, "
                "fund_name, trading_name) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    snapshot_id,
                    instrumento_id,
                    ordem,
                    item.acronym,
                    item.id_primario,
                    item.fund_name,
                    item.trading_name,
                ),
            )
        return snapshot_id, True

    def obter_listagem_vigente(
        self: MarketIndexRepository, tipo_fundo: str
    ) -> SnapshotListagem | None:
        """Retorna a última listagem completa vigente."""
        with self._manager.connection() as conn:
            linha = conn.execute(
                "SELECT id, tipo_fundo, total_records, completa, observado_em, "
                "hash_conteudo FROM listagem_fundos_snapshot "
                "WHERE tipo_fundo = ? AND completa = 1 "
                "ORDER BY observado_em DESC, id DESC LIMIT 1",
                (tipo_fundo.strip().upper(),),
            ).fetchone()
            if linha is None:
                return None
            itens = self._itens_listagem(conn, int(linha[0]))
        return SnapshotListagem(
            id=int(linha[0]),
            tipo_fundo=str(linha[1]),
            total_records=int(linha[2]),
            completa=bool(linha[3]),
            observado_em=str(linha[4]),
            hash_conteudo=str(linha[5]),
            itens=itens,
        )

    def obter_ultimo_snapshot_listagem(
        self: MarketIndexRepository, tipo_fundo: str
    ) -> SnapshotListagem | None:
        """Retorna o snapshot mais recente de listagem, completo ou não."""
        with self._manager.connection() as conn:
            linha = conn.execute(
                "SELECT id, tipo_fundo, total_records, completa, observado_em, "
                "hash_conteudo FROM listagem_fundos_snapshot "
                "WHERE tipo_fundo = ? "
                "ORDER BY observado_em DESC, id DESC LIMIT 1",
                (tipo_fundo.strip().upper(),),
            ).fetchone()
            if linha is None:
                return None
            itens = self._itens_listagem(conn, int(linha[0]))
        return SnapshotListagem(
            id=int(linha[0]),
            tipo_fundo=str(linha[1]),
            total_records=int(linha[2]),
            completa=bool(linha[3]),
            observado_em=str(linha[4]),
            hash_conteudo=str(linha[5]),
            itens=itens,
        )

    def _itens_listagem(
        self: MarketIndexRepository, connection: object, snapshot_id: int
    ) -> tuple[ListagemFundosItem, ...]:
        """Lê itens ordenados de um snapshot de listagem."""
        linhas = connection.execute(  # type: ignore[attr-defined]
            "SELECT acronym, id_primario, fund_name, trading_name, "
            "instrumento_id FROM listagem_fundos_item "
            "WHERE snapshot_id = ? ORDER BY ordem",
            (snapshot_id,),
        ).fetchall()
        return tuple(
            ListagemFundosItem(
                acronym=str(linha[0]),
                id_primario=str(linha[1]) if linha[1] is not None else None,
                fund_name=str(linha[2]) if linha[2] is not None else None,
                trading_name=str(linha[3]) if linha[3] is not None else None,
                instrumento_id=(
                    int(linha[4]) if linha[4] is not None else None
                ),
            )
            for linha in linhas
        )

    def salvar_fechamentos(
        self: MarketIndexRepository,
        indice: str,
        fechamentos: Sequence[IndexClose],
        *,
        ano_atual: int | None = None,
    ) -> dict[str, int]:
        """Grava fechamentos respeitando imutabilidade de anos anteriores."""
        with self._manager.write_transaction() as conn:
            return self.salvar_fechamentos_em(
                conn, indice, fechamentos, ano_atual=ano_atual
            )

    def salvar_fechamentos_em(
        self: MarketIndexRepository,
        connection: object,
        indice: str,
        fechamentos: Sequence[IndexClose],
        *,
        ano_atual: int | None = None,
    ) -> dict[str, int]:
        """Variante transacional de gravação de fechamentos."""
        chave = indice.strip().upper()
        ano_referencia = ano_atual if ano_atual is not None else date.today().year
        contagem = {"inserted": 0, "updated": 0, "ignored": 0}
        for fechamento in fechamentos:
            resultado = self._salvar_fechamento(
                connection,
                chave,
                fechamento,
                ano_referencia=ano_referencia,
            )
            contagem[resultado] += 1
        return contagem

    def _salvar_fechamento(
        self: MarketIndexRepository,
        connection: object,
        indice: str,
        fechamento: IndexClose,
        *,
        ano_referencia: int,
    ) -> str:
        """Insere/atualiza um fechamento ou preserva ano anterior."""
        codificado = int(
            self._codec.encode("indice_fechamento", "fechamento", fechamento.close)
        )
        dia = fechamento.date.isoformat()
        existente = connection.execute(  # type: ignore[attr-defined]
            "SELECT fechamento FROM indice_fechamento "
            "WHERE indice = ? AND data = ?",
            (indice, dia),
        ).fetchone()
        if existente is None:
            connection.execute(  # type: ignore[attr-defined]
                "INSERT INTO indice_fechamento "
                "(indice, data, fechamento, atualizado_em) VALUES (?, ?, ?, ?)",
                (indice, dia, codificado, _agora()),
            )
            return "inserted"
        if int(existente[0]) == codificado:
            return "ignored"
        if fechamento.date.year < ano_referencia:
            return "ignored"
        connection.execute(  # type: ignore[attr-defined]
            "UPDATE indice_fechamento SET fechamento = ?, atualizado_em = ? "
            "WHERE indice = ? AND data = ?",
            (codificado, _agora(), indice, dia),
        )
        return "updated"

    def obter_fechamentos(
        self: MarketIndexRepository, indice: str, inicio: date, fim: date
    ) -> list[IndexClose]:
        """Retorna a série de fechamentos no intervalo inclusivo."""
        with self._manager.connection() as conn:
            linhas = conn.execute(
                "SELECT data, fechamento FROM indice_fechamento "
                "WHERE indice = ? AND data BETWEEN ? AND ? ORDER BY data",
                (
                    indice.strip().upper(),
                    inicio.isoformat(),
                    fim.isoformat(),
                ),
            ).fetchall()
        return [index_close_de_linha(linha, self._codec) for linha in linhas]

    def anos_fechamentos(self: MarketIndexRepository, indice: str) -> list[int]:
        """Retorna os anos com fechamentos persistidos."""
        with self._manager.connection() as conn:
            linhas = conn.execute(
                "SELECT DISTINCT substr(data, 1, 4) FROM indice_fechamento "
                "WHERE indice = ? ORDER BY 1",
                (indice.strip().upper(),),
            ).fetchall()
        return [int(str(linha[0])) for linha in linhas]


def _normalizar_listagem(
    fundos: Sequence[Mapping[str, object]],
) -> list[ListagemFundosItem]:
    """Normaliza itens brutos de listagem de fundos."""
    itens: list[ListagemFundosItem] = []
    for fundo in fundos:
        acronym = str(fundo.get("acronym") or "").strip().upper()
        if not acronym:
            continue
        id_primario = fundo.get("id")
        itens.append(
            ListagemFundosItem(
                acronym=acronym,
                id_primario=(
                    str(id_primario) if id_primario is not None else None
                ),
                fund_name=(
                    str(fundo.get("fundName") or fundo.get("name") or "")
                    or None
                ),
                trading_name=(
                    str(fundo.get("tradingName") or "") or None
                ),
            )
        )
    return itens


def _hash_listagem(
    itens: Sequence[ListagemFundosItem],
    completa: bool,
    total_records: int,
) -> str:
    """Calcula hash canônico do conteúdo e metadados de completude."""
    payload = {
        "completa": bool(completa),
        "total_records": int(total_records),
        "itens": sorted(
            (
                {
                    "acronym": item.acronym,
                    "id_primario": item.id_primario,
                    "fund_name": item.fund_name,
                    "trading_name": item.trading_name,
                }
                for item in itens
            ),
            key=lambda entrada: (
                entrada["acronym"],
                str(entrada["id_primario"]),
            ),
        ),
    }
    return _hash_json(payload)
