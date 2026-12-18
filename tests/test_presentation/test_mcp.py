"""Testes do servidor MCP stdio e do catálogo de tools ``nav_*``."""

import io
import json
from datetime import date

import pytest

from flowscope.application.chat.arvore import (
    ArvoreConhecimento,
    no_folha,
    no_interno,
    ramo_fundamentos,
)
from flowscope.application.calendar.ports import YearHolidays
from flowscope.application.calendar.service import CalendarService
from flowscope.application.navegacao.core import NavegacaoCore
from flowscope.domain.calendar import Holiday
from flowscope.infrastructure.calendar.cache import HolidayCache
from flowscope.presentation.navegacao import (
    CATALOGO,
    REVISAO_LEGADA_MAIS_RECENTE,
    REVISAO_PROTOCOLO,
    REVISOES_LEGADAS,
    ServidorMCP,
)


def _core() -> NavegacaoCore:
    raiz = no_interno("/", "raiz")
    raiz.filho(
        ramo_fundamentos(
            tickers=["PETR4", "VALE3"],
            campos={"PL": "preço/lucro"},
            valores={"PETR4": "[PETR4] PL=3.2", "VALE3": "[VALE3] PL=5.0"},
        )
    )
    raiz.filho(
        no_folha(
            "/doc/texto",
            "texto",
            carregar=lambda: "conteudo pesado",
            campo_pesado="texto",
        )
    )
    return NavegacaoCore(ArvoreConhecimento(raiz, assinatura="sig"))


def _executar(
    core: NavegacaoCore, *requisicoes: dict, calendar=None
) -> list[dict]:
    entrada = io.StringIO("\n".join(json.dumps(r) for r in requisicoes) + "\n")
    saida = io.StringIO()
    ServidorMCP(
        core, entrada=entrada, saida=saida, calendar=calendar
    ).servir()
    return [json.loads(linha) for linha in saida.getvalue().splitlines() if linha]


def _requisicao(
    metodo: str,
    params: dict | None = None,
    id_: object = 1,
    *,
    moderno: bool = True,
) -> dict:
    params = dict(params or {})
    if moderno and metodo != "initialize" and "_meta" not in params:
        params["_meta"] = {"protocolVersion": REVISAO_PROTOCOLO}
    return {"jsonrpc": "2.0", "id": id_, "method": metodo, "params": params}


class TestCanalStdio:
    def test_encerra_em_eof(self) -> None:
        respostas = _executar(_core(), _requisicao("ping"))
        assert respostas[0]["result"] == {}

    def test_stdout_so_json_rpc(self) -> None:
        respostas = _executar(
            _core(),
            _requisicao("server/discover"),
            _requisicao("tools/list"),
            _requisicao("ping"),
        )
        assert len(respostas) == 3
        for resposta in respostas:
            assert resposta["jsonrpc"] == "2.0"

    def test_parse_error_nao_encerra(self) -> None:
        entrada = io.StringIO("{nao-json}\n" + json.dumps(_requisicao("ping")) + "\n")
        saida = io.StringIO()
        ServidorMCP(_core(), entrada=entrada, saida=saida).servir()
        linhas = [json.loads(linha) for linha in saida.getvalue().splitlines()]
        assert linhas[0]["error"]["code"] == -32700
        assert linhas[1]["result"] == {}


class TestDiscover:
    def test_versao_suportada(self) -> None:
        respostas = _executar(_core(), _requisicao("server/discover"))
        resultado = respostas[0]["result"]
        assert resultado["protocolVersions"] == [REVISAO_PROTOCOLO]
        assert "tools" in resultado["capabilities"]
        assert resultado["serverInfo"]["name"] == "flowscope"

    def test_negociacao_por_meta(self) -> None:
        requisicao = _requisicao(
            "server/discover", {"_meta": {"protocolVersion": REVISAO_PROTOCOLO}}
        )
        respostas = _executar(_core(), requisicao)
        assert "result" in respostas[0]

    def test_versao_nao_suportada(self) -> None:
        requisicao = _requisicao(
            "server/discover", {"_meta": {"protocolVersion": "1900-01-01"}}
        )
        respostas = _executar(_core(), requisicao)
        erro = respostas[0]["error"]
        assert erro["code"] == -32022
        assert erro["message"] == "UnsupportedProtocolVersionError"
        assert erro["data"]["supported"] == [REVISAO_PROTOCOLO]
        assert erro["data"]["requested"] == "1900-01-01"

    @pytest.mark.parametrize(
        ("metodo", "params"),
        [
            ("server/discover", {}),
            ("ping", {}),
            ("tools/list", {}),
            (
                "tools/call",
                {"name": "nav_existe", "arguments": {"caminho": "/fundamentos"}},
            ),
        ],
    )
    def test_requisicao_moderna_sem_meta_recebe_invalid_params(
        self, metodo: str, params: dict
    ) -> None:
        respostas = _executar(
            _core(), _requisicao(metodo, params, moderno=False)
        )
        assert respostas[0]["error"]["code"] == -32602

    def test_initialize_apos_requisicao_moderna(self) -> None:
        respostas = _executar(
            _core(),
            _requisicao("ping", id_=1),
            _requisicao(
                "initialize",
                {"protocolVersion": "2025-11-25"},
                id_=2,
                moderno=False,
            ),
        )
        assert respostas[0]["result"] == {}
        erro = respostas[1]["error"]
        assert erro["code"] == -32601
        assert REVISAO_PROTOCOLO in erro["message"]


class TestToolsList:
    def test_oito_tools_em_ordem_alfabetica(self) -> None:
        respostas = _executar(_core(), _requisicao("tools/list"))
        nomes = [tool["name"] for tool in respostas[0]["result"]["tools"]]
        assert nomes == sorted(nomes)
        assert nomes == [tool.nome for tool in CATALOGO]
        assert len(nomes) == 11
        assert len([nome for nome in nomes if nome.startswith("nav_")]) == 8

    def test_annotations_e_title(self) -> None:
        respostas = _executar(_core(), _requisicao("tools/list"))
        for tool in respostas[0]["result"]["tools"]:
            assert tool["title"]
            assert tool["annotations"] == {
                "readOnlyHint": True,
                "destructiveHint": False,
                "idempotentHint": True,
                "openWorldHint": False,
            }
            assert "inputSchema" in tool


class TestToolsCall:
    def test_data_referencia_disponivel(self) -> None:
        from datetime import date

        raiz = no_interno("/", "raiz")
        raiz.filho(
            ramo_fundamentos(
                tickers=["PETR4"],
                valores={"PETR4": "[PETR4] PL=3.2"},
                data_referencia=date(2026, 10, 14),
            )
        )
        core = NavegacaoCore(ArvoreConhecimento(raiz))
        respostas = _executar(
            core,
            _requisicao(
                "tools/call",
                {"name": "nav_data_referencia", "arguments": {}},
            ),
        )
        resultado = respostas[0]["result"]
        assert resultado["structuredContent"] == {"data": "2026-10-14"}
        assert "isError" not in resultado

    def test_data_referencia_ausente_sem_erro(self) -> None:
        respostas = _executar(
            _core(),
            _requisicao(
                "tools/call",
                {"name": "nav_data_referencia", "arguments": {}},
            ),
        )
        resultado = respostas[0]["result"]
        assert resultado["structuredContent"] == {"data": None}
        assert "isError" not in resultado

    def test_listar(self) -> None:
        respostas = _executar(
            _core(),
            _requisicao(
                "tools/call",
                {"name": "nav_listar", "arguments": {"caminho": "/fundamentos"}},
            ),
        )
        conteudo = respostas[0]["result"]["structuredContent"]
        assert [item["nome"] for item in conteudo["itens"]] == [
            "campos",
            "data-referencia",
            "tickers",
            "valores",
        ]
        assert "isError" not in respostas[0]["result"]

    def test_existe(self) -> None:
        respostas = _executar(
            _core(),
            _requisicao(
                "tools/call",
                {"name": "nav_existe", "arguments": {"caminho": "/fundamentos"}},
            ),
        )
        assert respostas[0]["result"]["structuredContent"] == {"result": True}

    def test_buscar_com_cursor(self) -> None:
        primeira = _executar(
            _core(),
            _requisicao(
                "tools/call",
                {
                    "name": "nav_buscar",
                    "arguments": {"caminho": "/fundamentos", "regex": "PL", "max": 1},
                },
            ),
        )[0]["result"]["structuredContent"]
        assert "nextCursor" in primeira
        continuacao = _executar(
            _core(),
            _requisicao(
                "tools/call",
                {
                    "name": "nav_buscar",
                    "arguments": {
                        "caminho": "/fundamentos",
                        "regex": "PL",
                        "max": 1,
                        "cursor": primeira["nextCursor"],
                    },
                },
            ),
        )[0]["result"]["structuredContent"]
        assert len(continuacao["resultados"]) == 1
        assert continuacao["resultados"] != primeira["resultados"]

    def test_schema_invalido(self) -> None:
        respostas = _executar(
            _core(),
            _requisicao(
                "tools/call",
                {
                    "name": "nav_buscar",
                    "arguments": {"caminho": "/fundamentos", "regex": "PL", "max": 99},
                },
            ),
        )
        conteudo = respostas[0]["result"]["structuredContent"]
        assert conteudo["erro"]["motivo"] == "schema_invalido"
        assert "isError" not in respostas[0]["result"]

    def test_tool_desconhecida(self) -> None:
        respostas = _executar(
            _core(),
            _requisicao("tools/call", {"name": "nav_inexistente", "arguments": {}}),
        )
        assert "error" in respostas[0]
        assert "não encontrada" in respostas[0]["error"]["message"]

    def test_erro_recuperavel_sem_iserror(self) -> None:
        respostas = _executar(
            _core(),
            _requisicao(
                "tools/call",
                {"name": "nav_obter", "arguments": {"caminho": "/nao/existe"}},
            ),
        )
        resultado = respostas[0]["result"]
        assert "isError" not in resultado
        assert resultado["structuredContent"]["erro"]["motivo"] == "caminho_invalido"

    def test_falha_interna_com_iserror(self, monkeypatch) -> None:
        core = _core()

        def explodir(_caminho):
            raise RuntimeError("boom")

        monkeypatch.setattr(core.arvore, "listar", explodir)
        respostas = _executar(
            core,
            _requisicao(
                "tools/call",
                {"name": "nav_listar", "arguments": {"caminho": "/fundamentos"}},
            ),
        )
        resultado = respostas[0]["result"]
        assert resultado["isError"] is True
        assert resultado["structuredContent"]["erro"]["motivo"] == "erro_interno"


class TestNotificacoes:
    def test_cancelamento_sem_resposta(self) -> None:
        notificacao = {
            "jsonrpc": "2.0",
            "method": "notifications/cancelled",
            "params": {"requestId": 1},
        }
        respostas = _executar(
            _core(), notificacao, _requisicao("ping", id_=2)
        )
        assert len(respostas) == 1
        assert respostas[0]["id"] == 2


class TestBridgeLegado:
    def _handshake(self, versao: str = REVISAO_LEGADA_MAIS_RECENTE) -> dict:
        return _requisicao(
            "initialize",
            {
                "protocolVersion": versao,
                "capabilities": {"roots": {}},
                "clientInfo": {"name": "cliente", "version": "1.0"},
            },
            id_=1,
        )

    @pytest.mark.parametrize("versao", REVISOES_LEGADAS)
    def test_initialize_legado_versao_suportada(self, versao: str) -> None:
        respostas = _executar(_core(), self._handshake(versao))
        resultado = respostas[0]["result"]
        assert resultado["protocolVersion"] == versao
        assert resultado["serverInfo"]["name"] == "flowscope"
        assert "tools" in resultado["capabilities"]

    def test_initialize_legado_versao_nao_suportada(self) -> None:
        respostas = _executar(
            _core(),
            self._handshake("1900-01-01"),
            _requisicao("ping", id_=2, moderno=False),
        )
        resultado = respostas[0]["result"]
        assert resultado["protocolVersion"] == REVISAO_LEGADA_MAIS_RECENTE
        assert "error" not in respostas[0]
        assert respostas[1]["result"] == {}

    @pytest.mark.parametrize("params", [{}, {"protocolVersion": 123}])
    def test_initialize_legado_protocol_version_invalida(
        self, params: dict
    ) -> None:
        respostas = _executar(
            _core(), _requisicao("initialize", params, moderno=False)
        )
        assert respostas[0]["error"]["code"] == -32602

    def test_notifications_initialized_sem_resposta(self) -> None:
        notificacao = {"jsonrpc": "2.0", "method": "notifications/initialized"}
        respostas = _executar(
            _core(),
            self._handshake(),
            notificacao,
            _requisicao("ping", id_=2, moderno=False),
        )
        assert len(respostas) == 2
        assert respostas[1]["id"] == 2
        assert respostas[1]["result"] == {}

    def test_tools_list_legado(self) -> None:
        respostas = _executar(
            _core(),
            self._handshake(),
            _requisicao("tools/list", id_=2, moderno=False),
        )
        resultado = respostas[1]["result"]
        assert [tool["name"] for tool in resultado["tools"]] == [
            tool.nome for tool in CATALOGO
        ]
        assert "resultType" not in resultado
        assert "_meta" not in resultado

    def test_tools_call_legado(self) -> None:
        respostas = _executar(
            _core(),
            self._handshake(),
            _requisicao(
                "tools/call",
                {"name": "nav_existe", "arguments": {"caminho": "/fundamentos"}},
                id_=2,
                moderno=False,
            ),
        )
        resultado = respostas[1]["result"]
        assert resultado["structuredContent"] == {"result": True}
        assert resultado["content"][0]["type"] == "text"
        assert "isError" not in resultado
        assert "resultType" not in resultado
        assert "_meta" not in resultado

    def test_erro_recuperavel_legado_sem_iserror(self) -> None:
        respostas = _executar(
            _core(),
            self._handshake(),
            _requisicao(
                "tools/call",
                {"name": "nav_obter", "arguments": {"caminho": "/nao/existe"}},
                id_=2,
                moderno=False,
            ),
        )
        resultado = respostas[1]["result"]
        assert "isError" not in resultado
        assert resultado["structuredContent"]["erro"]["motivo"] == "caminho_invalido"

    def test_schema_invalido_legado_sem_iserror(self) -> None:
        respostas = _executar(
            _core(),
            self._handshake(),
            _requisicao(
                "tools/call",
                {
                    "name": "nav_buscar",
                    "arguments": {
                        "caminho": "/fundamentos",
                        "regex": "PL",
                        "max": 99,
                    },
                },
                id_=2,
                moderno=False,
            ),
        )
        resultado = respostas[1]["result"]
        assert "isError" not in resultado
        assert resultado["structuredContent"]["erro"]["motivo"] == "schema_invalido"

    def test_falha_interna_legada_com_iserror(self, monkeypatch) -> None:
        core = _core()

        def explodir(_caminho):
            raise RuntimeError("boom")

        monkeypatch.setattr(core.arvore, "listar", explodir)
        respostas = _executar(
            core,
            _requisicao("initialize", {"protocolVersion": "2025-11-25"}),
            _requisicao(
                "tools/call",
                {"name": "nav_listar", "arguments": {"caminho": "/fundamentos"}},
                id_=2,
                moderno=False,
            ),
            _requisicao("ping", id_=3, moderno=False),
        )
        resultado = respostas[1]["result"]
        assert resultado["isError"] is True
        assert resultado["structuredContent"]["erro"]["motivo"] == "erro_interno"
        assert respostas[2]["result"] == {}

    def test_metodo_legado_desconhecido(self) -> None:
        respostas = _executar(
            _core(),
            self._handshake(),
            _requisicao("resources/list", id_=2, moderno=False),
        )
        assert respostas[1]["error"]["code"] == -32601

    def test_cancelamento_legado_sem_resposta(self) -> None:
        notificacao = {
            "jsonrpc": "2.0",
            "method": "notifications/cancelled",
            "params": {"requestId": 1},
        }
        respostas = _executar(
            _core(),
            self._handshake(),
            notificacao,
            _requisicao("ping", id_=2, moderno=False),
        )
        assert len(respostas) == 2
        assert respostas[1]["id"] == 2


class _CalendarSource:
    def fetch_year(self, year):
        return YearHolidays(
            year=year,
            holidays=(Holiday(date(year, 1, 1), "Confraternizacao"),),
            fetched_at="2099-01-01T00:00:00+00:00",
        )


def _calendar_service(tmp_path, *, com_cache=True):
    cache = HolidayCache(tmp_path)
    service = CalendarService(_CalendarSource(), cache)
    if com_cache:
        service.ensure_year(2026)
    return service


class TestCalendarioTools:
    def test_listar(self, tmp_path):
        respostas = _executar(
            _core(),
            _requisicao(
                "tools/call",
                {"name": "calendario_listar", "arguments": {"ano": 2026}},
            ),
            calendar=_calendar_service(tmp_path),
        )
        conteudo = respostas[0]["result"]["structuredContent"]
        assert conteudo["feriados"][0]["origem"] == "ANBIMA"
        assert "isError" not in respostas[0]["result"]

    def test_classificar(self, tmp_path):
        respostas = _executar(
            _core(),
            _requisicao(
                "tools/call",
                {"name": "calendario_classificar", "arguments": {"data": "2026-01-01"}},
            ),
            calendar=_calendar_service(tmp_path),
        )
        conteudo = respostas[0]["result"]["structuredContent"]
        assert conteudo["dia_util"] is False
        assert conteudo["origem"] == "ANBIMA"

    def test_exportar_sem_gravar_arquivo(self, tmp_path):
        service = _calendar_service(tmp_path)
        antes = sorted(path.name for path in tmp_path.rglob("*") if path.is_file())
        respostas = _executar(
            _core(),
            _requisicao(
                "tools/call",
                {
                    "name": "calendario_exportar",
                    "arguments": {"ano": 2026, "formato": "csv"},
                },
            ),
            calendar=service,
        )
        depois = sorted(path.name for path in tmp_path.rglob("*") if path.is_file())
        assert antes == depois
        assert "2026-01-01;qui;Confraternizacao;ANBIMA" in (
            respostas[0]["result"]["structuredContent"]["conteudo"]
        )

    def test_sem_cache_nao_consulta_fonte(self, tmp_path):
        respostas = _executar(
            _core(),
            _requisicao(
                "tools/call",
                {"name": "calendario_listar", "arguments": {"ano": 2026}},
            ),
            calendar=_calendar_service(tmp_path, com_cache=False),
        )
        conteudo = respostas[0]["result"]["structuredContent"]
        assert conteudo["estado"] == "calendario_indisponivel"

    def test_schema_invalido(self):
        respostas = _executar(
            _core(),
            _requisicao(
                "tools/call",
                {"name": "calendario_listar", "arguments": {"ano": "2026"}},
            ),
        )
        conteudo = respostas[0]["result"]["structuredContent"]
        assert conteudo["erro"]["motivo"] == "schema_invalido"

    def test_formato_invalido(self):
        respostas = _executar(
            _core(),
            _requisicao(
                "tools/call",
                {
                    "name": "calendario_exportar",
                    "arguments": {"ano": 2026, "formato": "xml"},
                },
            ),
        )
        conteudo = respostas[0]["result"]["structuredContent"]
        assert conteudo["erro"]["motivo"] == "schema_invalido"


class TestPreparacaoPerformance:
    def test_preparacao_nao_escreve_em_stdout(self, monkeypatch, capsys):
        from flowscope.presentation import cli, cli_acoes

        monkeypatch.setattr(cli_acoes, "carregar_watchlist", lambda arquivo: None)
        monkeypatch.setattr(
            cli_acoes,
            "atualizar_fundamentos",
            lambda d: {"data": d.isoformat()},
        )
        monkeypatch.setattr(
            cli_acoes, "atualizar_performance", lambda d: None
        )
        cli._preparar_mcp("carteira.txt", date(2026, 10, 14))
        capturado = capsys.readouterr()
        assert capturado.out == ""

    def test_falha_recuperavel_usa_stderr(self, monkeypatch, capsys):
        from flowscope.presentation import cli, cli_acoes

        monkeypatch.setattr(cli_acoes, "carregar_watchlist", lambda arquivo: None)
        monkeypatch.setattr(
            cli_acoes,
            "atualizar_fundamentos",
            lambda d: {"data": d.isoformat()},
        )

        def falha(_d):
            raise RuntimeError("índice fora")

        monkeypatch.setattr(cli_acoes, "atualizar_performance", falha)
        cli._preparar_mcp("carteira.txt", date(2026, 10, 14))
        capturado = capsys.readouterr()
        assert capturado.out == ""
        assert "falha recuperável" in capturado.err
