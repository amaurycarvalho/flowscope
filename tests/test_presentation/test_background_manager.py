"""Testes headless do gerenciador de jobs em background.

Cobrem o contrato base, as políticas de agendamento, o cancelamento por job, o
pump e o watchdog sem depender de ``DISPLAY`` nem de ``tk.Tk``.
"""

import logging
import threading
from pathlib import Path

import flowscope
from flowscope.presentation.gui.background import (
    BackgroundManager,
    EstadoJob,
    JobContext,
    JobHandle,
    Outcome,
    Politica,
)
from flowscope.presentation.gui.background.events import Erro, Termino
from tests.architecture import guardrail

_PACOTE_BACKGROUND = (
    Path(flowscope.__file__).resolve().parent
    / "presentation"
    / "gui"
    / "background"
)


class _AgendadorFake:
    """Agendador que registra callbacks para execução controlada pelo teste."""

    def __init__(self) -> None:
        self.pendentes = []

    def __call__(self, ms: int, callback) -> object:
        self.pendentes.append(callback)
        return callback

    def executar_proximo(self) -> None:
        """Executa o próximo callback agendado."""
        callback = self.pendentes.pop(0)
        callback()

    def esgotar(self) -> None:
        """Executa todos os callbacks agendados até a fila esvaziar."""
        while self.pendentes:
            self.executar_proximo()


class _Relogio:
    """Relógio controlável para os testes do watchdog."""

    def __init__(self, inicio: float = 0.0) -> None:
        self.agora = inicio

    def __call__(self) -> float:
        return self.agora

    def avancar(self, segundos: float) -> None:
        """Avança o relógio em ``segundos``."""
        self.agora += segundos


class TestContratoBase:
    def test_contexto_nao_expoe_widgets(self):
        handle = JobHandle(id=1, grupo="g", politica=Politica.PARALLEL)
        eventos = []
        contexto = JobContext(handle, eventos.append)

        assert contexto.handle is handle
        assert contexto.token is handle.token
        assert contexto.cancelled is False
        assert not any(
            type(getattr(contexto, nome, None)).__module__.startswith("tkinter")
            for nome in dir(contexto)
        )

    def test_contexto_publica_eventos_tipados(self):
        handle = JobHandle(id=1, grupo="g", politica=Politica.PARALLEL)
        eventos = []
        contexto = JobContext(handle, eventos.append)

        contexto.progress("baixando", 1, 3)
        contexto.resultado([1, 2])
        contexto.erro(RuntimeError("boom"))

        assert [type(e).__name__ for e in eventos] == [
            "Progresso",
            "Resultado",
            "Erro",
        ]

    def test_handle_novo_tem_descricao_vazia(self):
        handle = JobHandle(id=1, grupo="g", politica=Politica.PARALLEL)

        assert handle.descricao == ""

    def test_descrever_registra_atividade_sem_contar_progresso(self):
        handle = JobHandle(id=1, grupo="g", politica=Politica.PARALLEL)
        handle.ultima_atividade = 10.0
        eventos = []
        contexto = JobContext(handle, eventos.append)

        contexto.descrever("PETR4/negociação")

        assert handle.descricao == "PETR4/negociação"
        assert handle.ultima_atividade == 10.0
        assert eventos == []

    def test_pacote_background_nao_importa_infrastructure(self):
        for caminho in sorted(_PACOTE_BACKGROUND.glob("*.py")):
            camadas = guardrail.imported_layers(caminho.read_text(encoding="utf-8"))
            assert "infrastructure" not in camadas, caminho

    def test_guardrail_de_fronteiras_permanece_verde(self):
        violacoes = {
            v
            for v in guardrail.find_violations(Path(flowscope.__file__).parent)
            if v[0].startswith("presentation/gui/background/")
        }
        assert violacoes == set()


class TestPoliticaParallel:
    def test_dois_jobs_independentes_coexistem(self):
        manager = BackgroundManager()
        liberar = threading.Event()
        prontos = threading.Barrier(2, timeout=2)

        def trabalho(ctx):
            prontos.wait()
            liberar.wait(2)

        h1 = manager.submit(trabalho, grupo="g", politica=Politica.PARALLEL)
        h2 = manager.submit(trabalho, grupo="g", politica=Politica.PARALLEL)

        assert len(manager.jobs_ativos) == 2
        assert h1.estado is EstadoJob.EXECUTANDO
        assert h2.estado is EstadoJob.EXECUTANDO
        assert not h1.token.is_set
        assert not h2.token.is_set

        liberar.set()
        h1.thread.join(2)
        h2.thread.join(2)
        manager.drenar()
        assert manager.jobs_ativos == ()


class TestPoliticaLatestWins:
    def test_substitui_job_anterior_e_novo_token_limpo(self):
        manager = BackgroundManager()
        liberar = threading.Event()
        terminados = []
        manager.ao_terminar(terminados.append)

        def trabalho(ctx):
            liberar.wait(2)

        h1 = manager.submit(trabalho, grupo="g", politica=Politica.LATEST_WINS)
        h2 = manager.submit(trabalho, grupo="g", politica=Politica.LATEST_WINS)

        assert h1.estado is EstadoJob.CANCELADO
        assert h1.token.is_set is True
        assert h2.estado is EstadoJob.EXECUTANDO
        assert h2.token.is_set is False
        assert manager.jobs_ativos == (h2,)
        assert terminados == [h1]

        liberar.set()
        h1.thread.join(2)
        h2.thread.join(2)
        manager.drenar()

    def test_chave_identica_descarta_sem_cancelar_ativo(self):
        manager = BackgroundManager()
        liberar = threading.Event()

        def trabalho(ctx):
            liberar.wait(2)

        h1 = manager.submit(
            trabalho, grupo="g", politica=Politica.LATEST_WINS, chave="k"
        )
        h2 = manager.submit(
            trabalho, grupo="g", politica=Politica.LATEST_WINS, chave="k"
        )

        assert h2.estado is EstadoJob.DESCARTADO
        assert h1.estado is EstadoJob.EXECUTANDO
        assert h1.token.is_set is False
        assert manager.jobs_ativos == (h1,)

        liberar.set()
        h1.thread.join(2)
        manager.drenar()


class TestPoliticaSerialize:
    def test_nao_paraleliza_e_respeita_fifo(self):
        manager = BackgroundManager()
        liberar = threading.Event()
        ordem = []

        def trabalho(nome):
            def executar(ctx):
                ordem.append(("inicio", nome))
                liberar.wait(2)
                ordem.append(("fim", nome))

            return executar

        h1 = manager.submit(
            trabalho("a"), grupo="g", politica=Politica.SERIALIZE
        )
        h2 = manager.submit(
            trabalho("b"), grupo="g", politica=Politica.SERIALIZE
        )

        assert h1.estado is EstadoJob.EXECUTANDO
        assert h2.estado is EstadoJob.PENDENTE
        assert manager.jobs_ativos == (h1,)

        liberar.set()
        h1.thread.join(2)
        manager.drenar()

        assert h2.estado is EstadoJob.EXECUTANDO
        h2.thread.join(2)
        manager.drenar()

        assert ordem == [
            ("inicio", "a"),
            ("fim", "a"),
            ("inicio", "b"),
            ("fim", "b"),
        ]

    def test_chave_duplicada_e_descartada(self):
        manager = BackgroundManager()
        liberar = threading.Event()

        def trabalho(ctx):
            liberar.wait(2)

        h1 = manager.submit(
            trabalho, grupo="g", politica=Politica.SERIALIZE, chave="k"
        )
        h2 = manager.submit(
            trabalho, grupo="g", politica=Politica.SERIALIZE, chave="k"
        )
        h3 = manager.submit(
            trabalho, grupo="g", politica=Politica.SERIALIZE, chave="outra"
        )
        h4 = manager.submit(
            trabalho, grupo="g", politica=Politica.SERIALIZE, chave="outra"
        )

        assert h1.estado is EstadoJob.EXECUTANDO
        assert h2.estado is EstadoJob.DESCARTADO
        assert h3.estado is EstadoJob.PENDENTE
        assert h4.estado is EstadoJob.DESCARTADO

        liberar.set()
        h1.thread.join(2)
        manager.drenar()
        h3.thread.join(2)
        manager.drenar()


class TestConfirmacao:
    def test_handshake_despachado_na_thread_do_agendamento(self):
        agendador = _AgendadorFake()
        manager = BackgroundManager(agendador)
        principal = threading.current_thread()
        vistos = []
        recebido = []

        def trabalho(ctx):
            recebido.append(ctx.confirmar(4, ["a", "b"], timeout=2))

        def ao_evento(evento):
            vistos.append(
                (threading.current_thread(), evento.quantidade, evento.nomes)
            )
            evento.caixa["ok"] = True
            evento.evento.set()

        handle = manager.submit(trabalho, grupo="g", ao_evento=ao_evento)
        agendador.esgotar()
        handle.thread.join(2)
        manager.drenar()

        assert recebido == [True]
        assert vistos == [(principal, 4, ["a", "b"])]

    def test_cancelamento_libera_worker_bloqueado_na_confirmacao(self):
        manager = BackgroundManager()
        iniciado = threading.Event()
        recebido = []

        def trabalho(ctx):
            iniciado.set()
            recebido.append(ctx.confirmar(4, ["a"], timeout=5))

        handle = manager.submit(trabalho, grupo="g", ao_evento=lambda evento: None)
        assert iniciado.wait(2)

        manager.cancel(handle.id)
        handle.thread.join(2)

        assert recebido == [False]


class TestCancelamento:
    def _manager_com_jobs(self):
        manager = BackgroundManager()
        liberar = threading.Event()

        def trabalho(ctx):
            liberar.wait(2)

        h1 = manager.submit(trabalho, grupo="a", politica=Politica.PARALLEL)
        h2 = manager.submit(trabalho, grupo="b", politica=Politica.PARALLEL)
        return manager, liberar, h1, h2

    def test_cancelamento_isolado_por_job(self):
        manager, liberar, h1, h2 = self._manager_com_jobs()

        manager.cancel(h1.id)

        assert h1.estado is EstadoJob.CANCELADO
        assert h1.token.is_set is True
        assert h2.estado is EstadoJob.EXECUTANDO
        assert h2.token.is_set is False
        assert manager.jobs_ativos == (h2,)

        liberar.set()
        h1.thread.join(2)
        h2.thread.join(2)
        manager.drenar()

    def test_cancel_group_nao_afeta_outros_grupos(self):
        manager, liberar, h1, h2 = self._manager_com_jobs()

        manager.cancel_group("a")

        assert h1.estado is EstadoJob.CANCELADO
        assert h2.estado is EstadoJob.EXECUTANDO

        liberar.set()
        h1.thread.join(2)
        h2.thread.join(2)
        manager.drenar()

    def test_cancel_all_encerra_todos(self):
        manager, liberar, h1, h2 = self._manager_com_jobs()

        manager.cancel_all()

        assert h1.estado is EstadoJob.CANCELADO
        assert h2.estado is EstadoJob.CANCELADO
        assert manager.jobs_ativos == ()

        liberar.set()
        h1.thread.join(2)
        h2.thread.join(2)

    def test_cancel_all_descarta_fila_serializada(self):
        manager = BackgroundManager()
        liberar = threading.Event()

        def trabalho(ctx):
            liberar.wait(2)

        h1 = manager.submit(trabalho, grupo="g", politica=Politica.SERIALIZE)
        h2 = manager.submit(trabalho, grupo="g", politica=Politica.SERIALIZE)

        manager.cancel_all()

        assert h1.estado is EstadoJob.CANCELADO
        assert h2.estado is EstadoJob.DESCARTADO

        liberar.set()
        h1.thread.join(2)


class TestPump:
    def test_callback_e_chamado_na_thread_do_agendamento(self):
        agendador = _AgendadorFake()
        manager = BackgroundManager(agendador)
        principal = threading.current_thread()
        vistos = []

        def trabalho(ctx):
            ctx.progress("baixando", 1, 1)

        handle = manager.submit(
            trabalho,
            grupo="g",
            ao_progresso=lambda evento: vistos.append(threading.current_thread()),
        )
        handle.thread.join(2)

        agendador.executar_proximo()

        assert vistos == [principal]

    def test_pump_para_sem_agendamento_orfao_apos_ultimo_job(self):
        agendador = _AgendadorFake()
        manager = BackgroundManager(agendador)

        handle = manager.submit(lambda ctx: None, grupo="g")
        assert agendador.pendentes

        handle.thread.join(2)
        agendador.esgotar()

        assert agendador.pendentes == []
        assert manager._pump.agendado is False

    def test_pump_religa_ao_submeter_novo_job(self):
        agendador = _AgendadorFake()
        manager = BackgroundManager(agendador)

        handle = manager.submit(lambda ctx: None, grupo="g")
        handle.thread.join(2)
        agendador.esgotar()

        handle2 = manager.submit(lambda ctx: None, grupo="g")
        assert agendador.pendentes
        handle2.thread.join(2)
        agendador.esgotar()
        assert agendador.pendentes == []


class TestCicloDeVida:
    def test_falha_termina_e_balanceia(self):
        manager = BackgroundManager()
        iniciados = []
        terminados = []
        manager.ao_iniciar(iniciados.append)
        manager.ao_terminar(terminados.append)

        def trabalho(ctx):
            raise RuntimeError("boom")

        handle = manager.submit(trabalho, grupo="g", cancelavel=True)
        handle.thread.join(2)
        manager.drenar()

        assert iniciados == [handle]
        assert terminados == [handle]
        assert handle.estado is EstadoJob.CONCLUIDO
        assert manager.jobs_ativos == ()

    def test_cancelamento_termina_e_balanceia(self):
        manager = BackgroundManager()
        terminados = []
        manager.ao_terminar(terminados.append)
        liberar = threading.Event()

        handle = manager.submit(
            lambda ctx: liberar.wait(2), grupo="g", cancelavel=True
        )
        manager.cancel(handle.id)

        assert terminados == [handle]
        assert handle.estado is EstadoJob.CANCELADO

        liberar.set()
        handle.thread.join(2)


class TestWatchdog:
    def test_job_morto_sem_termino_e_encerrado(self, caplog):
        manager = BackgroundManager()
        handle = JobHandle(id=99, grupo="g", politica=Politica.PARALLEL)
        handle.descricao = "PETR4/relatório"
        thread = threading.Thread(target=lambda: None)
        thread.start()
        thread.join()
        handle.thread = thread
        handle.estado = EstadoJob.EXECUTANDO
        handle.ultima_atividade = manager._relogio()
        manager._jobs[handle.id] = handle
        terminados = []
        manager.ao_terminar(terminados.append)

        with caplog.at_level(logging.WARNING, logger="flowscope"):
            manager.drenar()

        assert handle.estado is EstadoJob.CONCLUIDO
        assert handle.outcome is Outcome.ABORTADO
        assert terminados == [handle]
        assert "PETR4/relatório" in caplog.text

    def test_job_sem_progresso_e_encerrado_por_inatividade(self):
        relogio = _Relogio()
        manager = BackgroundManager(limite_inatividade_s=120.0, relogio=relogio)
        liberar = threading.Event()

        handle = manager.submit(
            lambda ctx: liberar.wait(2), grupo="g"
        )
        relogio.avancar(120.1)

        manager.drenar()

        assert handle.estado is EstadoJob.CONCLUIDO
        assert handle.outcome is Outcome.ABORTADO
        assert handle.token.is_set is True
        assert manager.jobs_ativos == ()

        liberar.set()
        handle.thread.join(2)

    def test_cancelamento_entrega_termino(self):
        manager = BackgroundManager()
        liberar = threading.Event()
        recebidos: list = []

        handle = manager.submit(
            lambda ctx: liberar.wait(2),
            grupo="g",
            cancelavel=True,
            ao_termino=recebidos.append,
        )
        manager.cancel(handle.id)
        liberar.set()
        handle.thread.join(2)

        assert [evento.outcome for evento in recebidos] == [Outcome.CANCELADO]

    def test_inatividade_entrega_termino_e_loga(self, caplog):
        relogio = _Relogio()
        manager = BackgroundManager(limite_inatividade_s=120.0, relogio=relogio)
        liberar = threading.Event()
        descrito = threading.Event()
        recebidos: list = []

        def trabalho(ctx):
            ctx.descrever("PETR4/negociação")
            descrito.set()
            liberar.wait(2)

        handle = manager.submit(
            trabalho,
            grupo="resumos",
            cancelavel=True,
            ao_termino=recebidos.append,
        )
        assert descrito.wait(2)
        relogio.avancar(120.1)

        with caplog.at_level(logging.WARNING, logger="flowscope"):
            manager.drenar()

        liberar.set()
        handle.thread.join(2)

        assert [evento.outcome for evento in recebidos] == [Outcome.ABORTADO]
        assert "inatividade" in caplog.text
        assert "PETR4/negociação" in caplog.text


class TestDesfecho:
    def test_termino_default_retrocompativel(self):
        termino = Termino()

        assert termino.outcome is Outcome.SUCESSO
        assert termino.cancelado is False
        assert termino.falha_reportada is False

    def test_cancelado_derivado_do_outcome(self):
        assert Termino(outcome=Outcome.CANCELADO).cancelado is True
        assert Termino(outcome=Outcome.FALHA).cancelado is False

    def test_erro_default_nao_fatal(self):
        assert Erro(RuntimeError("x")).fatal is False

    def test_contexto_erro_nao_altera_desfecho_e_falhar_altera(self):
        handle = JobHandle(id=1, grupo="g", politica=Politica.PARALLEL)
        eventos = []
        contexto = JobContext(handle, eventos.append)

        contexto.erro(RuntimeError("item"))
        assert handle.outcome is None
        assert eventos[-1].fatal is False

        contexto.falhar(RuntimeError("fatal"))
        assert handle.outcome is Outcome.FALHA
        assert eventos[-1].fatal is True

    def test_retorno_normal_resulta_sucesso(self):
        manager = BackgroundManager()
        handle = manager.submit(lambda ctx: None, grupo="g")
        handle.thread.join(2)
        manager.drenar()

        assert handle.outcome is Outcome.SUCESSO
        assert handle.estado is EstadoJob.CONCLUIDO

    def test_excecao_nao_tratada_resulta_falha(self):
        def trabalho(ctx):
            raise RuntimeError("boom")

        manager = BackgroundManager()
        handle = manager.submit(trabalho, grupo="g")
        handle.thread.join(2)
        manager.drenar()

        assert handle.outcome is Outcome.FALHA
        assert handle.estado is EstadoJob.CONCLUIDO

    def test_operacao_cancelada_resulta_cancelado(self):
        iniciado = threading.Event()
        liberar = threading.Event()

        def trabalho(ctx):
            iniciado.set()
            liberar.wait(2)
            ctx.raise_if_cancelled()

        manager = BackgroundManager()
        handle = manager.submit(trabalho, grupo="g", cancelavel=True)
        assert iniciado.wait(2)
        handle.token.request()
        liberar.set()
        handle.thread.join(2)
        manager.drenar()

        assert handle.outcome is Outcome.CANCELADO
        assert handle.estado is EstadoJob.CANCELADO

    def test_trabalho_ausente_resulta_falha(self):
        manager = BackgroundManager()
        handle = manager.submit(None, grupo="g")
        handle.thread.join(2)
        manager.drenar()

        assert handle.outcome is Outcome.FALHA

    def test_termino_entregue_carrega_outcome(self):
        manager = BackgroundManager()
        recebidos = []
        handle = manager.submit(
            lambda ctx: None, grupo="g", ao_termino=recebidos.append
        )
        handle.thread.join(2)
        manager.drenar()

        assert recebidos[0].outcome is Outcome.SUCESSO

    def test_falha_de_item_nao_classifica_job_como_falha(self):
        def trabalho(ctx):
            ctx.erro(RuntimeError("item"))
            ctx.resultado(valor=[1])

        manager = BackgroundManager()
        handle = manager.submit(trabalho, grupo="g", ao_erro=lambda e: None)
        handle.thread.join(2)
        manager.drenar()

        assert handle.outcome is Outcome.SUCESSO


class TestFalhaReportada:
    def test_callback_de_erro_bem_sucedido_reporta(self):
        recebido = []

        def trabalho(ctx):
            ctx.falhar(RuntimeError("x"))

        manager = BackgroundManager()
        handle = manager.submit(
            trabalho, grupo="g", ao_erro=recebido.append
        )
        handle.thread.join(2)
        manager.drenar()

        assert recebido
        assert handle.falha_reportada is True
        assert handle.outcome is Outcome.FALHA

    def test_callback_de_erro_ausente_nao_reporta(self):
        def trabalho(ctx):
            ctx.falhar(RuntimeError("x"))

        manager = BackgroundManager()
        handle = manager.submit(trabalho, grupo="g")
        handle.thread.join(2)
        manager.drenar()

        assert handle.falha_reportada is False

    def test_callback_de_erro_que_falha_nao_reporta(self):
        def ao_erro(evento):
            raise RuntimeError("callback")

        def trabalho(ctx):
            ctx.falhar(RuntimeError("x"))

        manager = BackgroundManager()
        handle = manager.submit(trabalho, grupo="g", ao_erro=ao_erro)
        handle.thread.join(2)
        manager.drenar()

        assert handle.falha_reportada is False

    def test_termino_carrega_falha_reportada(self):
        recebidos = []

        def trabalho(ctx):
            ctx.falhar(RuntimeError("x"))

        manager = BackgroundManager()
        handle = manager.submit(
            trabalho,
            grupo="g",
            ao_erro=lambda evento: None,
            ao_termino=recebidos.append,
        )
        handle.thread.join(2)
        manager.drenar()

        assert recebidos[0].falha_reportada is True


class TestExcepthookWorker:
    def test_base_exception_escapa_e_e_logada(self, caplog):
        class _Fatal(BaseException):
            pass

        def trabalho(ctx):
            raise _Fatal("boom")

        manager = BackgroundManager()
        with caplog.at_level(logging.ERROR, logger="flowscope"):
            handle = manager.submit(trabalho, grupo="g")
            handle.thread.join(2)
            manager.drenar()

        assert handle.outcome is Outcome.FALHA
        assert handle.falha_reportada is False
        assert "Exceção não tratada" in caplog.text


class TestLimiteInatividadePorJob:
    def test_job_com_limite_proprio_sofre_timeout_apenas_em_600s(self):
        relogio = _Relogio()
        manager = BackgroundManager(limite_inatividade_s=120.0, relogio=relogio)
        liberar = threading.Event()

        handle = manager.submit(
            lambda ctx: liberar.wait(2),
            grupo="lote",
            limite_inatividade_s=600.0,
        )
        assert handle.limite_inatividade_s == 600.0
        relogio.avancar(121.0)
        manager.drenar()
        assert handle.estado is EstadoJob.EXECUTANDO
        relogio.avancar(480.0)
        manager.drenar()
        assert handle.outcome is Outcome.ABORTADO
        assert handle.token.is_set is True
        liberar.set()
        handle.thread.join(2)

    def test_job_sem_limite_proprio_usa_global(self):
        relogio = _Relogio()
        manager = BackgroundManager(limite_inatividade_s=120.0, relogio=relogio)
        liberar = threading.Event()

        handle = manager.submit(lambda ctx: liberar.wait(2), grupo="geral")
        assert handle.limite_inatividade_s is None
        relogio.avancar(121.0)
        manager.drenar()
        assert handle.outcome is Outcome.ABORTADO
        liberar.set()
        handle.thread.join(2)

    def test_limite_proprio_nao_altera_outro_job(self):
        relogio = _Relogio()
        manager = BackgroundManager(limite_inatividade_s=120.0, relogio=relogio)
        liberar = threading.Event()

        lote = manager.submit(
            lambda ctx: liberar.wait(2),
            grupo="lote",
            limite_inatividade_s=600.0,
        )
        outro = manager.submit(lambda ctx: liberar.wait(2), grupo="geral")
        relogio.avancar(121.0)
        manager.drenar()

        assert outro.outcome is Outcome.ABORTADO
        assert lote.estado is EstadoJob.EXECUTANDO
        relogio.avancar(480.0)
        manager.drenar()
        assert lote.outcome is Outcome.ABORTADO
        liberar.set()
        lote.thread.join(2)
        outro.thread.join(2)

    def test_progresso_renova_atividade_do_job_com_limite_proprio(self):
        relogio = _Relogio()
        manager = BackgroundManager(limite_inatividade_s=120.0, relogio=relogio)
        liberar = threading.Event()
        liberar2 = threading.Event()
        iniciado = threading.Event()
        publicado = threading.Event()

        def trabalho(ctx):
            ctx.progress("inicio")
            iniciado.set()
            liberar.wait(2)
            ctx.progress("meio")
            publicado.set()
            liberar2.wait(2)

        handle = manager.submit(
            trabalho, grupo="lote", limite_inatividade_s=600.0
        )
        assert iniciado.wait(2)
        relogio.avancar(500.0)
        manager.drenar()
        assert handle.estado is EstadoJob.EXECUTANDO
        liberar.set()
        assert publicado.wait(2)
        manager.drenar()
        relogio.avancar(300.0)
        manager.drenar()
        assert handle.estado is EstadoJob.EXECUTANDO
        relogio.avancar(310.0)
        manager.drenar()
        assert handle.outcome is Outcome.ABORTADO
        liberar2.set()
        handle.thread.join(2)
