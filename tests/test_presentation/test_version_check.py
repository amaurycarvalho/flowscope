"""Testes da verificação de nova versão e das ações da aba "Sobre"."""

import webbrowser
from unittest.mock import MagicMock, patch

from flowscope.presentation.gui.app_about_actions import AboutActionsMixin
from flowscope.presentation.gui.background.manager import BackgroundManager
from flowscope.presentation.gui.widgets.about_panel import REPOSITORIO_URL

_MODULO = "flowscope.presentation.gui.app_about_actions"


class _Host(AboutActionsMixin):
    def __init__(self, panel=None, release_checker=None):
        self._update_checked = False
        self._about_panel = panel if panel is not None else MagicMock()
        self._release_checker = release_checker or (lambda: None)
        self._background = BackgroundManager()
        self.status = []

    def _set_status(self, msg, icon=""):
        self.status.append(msg)


class _Contador:
    """Checker de release que conta as consultas para os testes de memoização."""

    def __init__(self, resultado=None):
        self._resultado = resultado
        self.chamadas = 0

    def __call__(self):
        self.chamadas += 1
        return self._resultado


def _drenar(host):
    """Aguarda os jobs da verificação e finaliza o desfecho."""
    for handle in host._background.jobs_ativos:
        handle.thread.join(2)
    host._background.drenar()


def _executar_verificacao(resultado=None):
    host = _Host(release_checker=lambda: resultado)
    host._verificar_nova_versao()
    _drenar(host)
    return host


class TestVerificacaoUmaVezPorSessao:
    def test_primeira_verificacao_memoiza(self):
        checker = _Contador()
        host = _Host(release_checker=checker)
        host._verificar_nova_versao()
        host._verificar_nova_versao()
        _drenar(host)
        assert checker.chamadas == 1
        assert host._update_checked is True


class TestNotificacaoDeNovaVersao:
    def test_versao_mais_nova_notifica(self):
        host = _executar_verificacao(("9.9.9", "http://release"))
        host._about_panel.show_update.assert_called_once()
        args = host._about_panel.show_update.call_args.args
        assert args[0] == "9.9.9"
        assert callable(args[1])

    def test_versao_igual_nao_notifica(self):
        host = _executar_verificacao(("1.2.0", "http://release"))
        host._about_panel.show_update.assert_not_called()

    def test_versao_anterior_nao_notifica(self):
        host = _executar_verificacao(("1.1.0", "http://release"))
        host._about_panel.show_update.assert_not_called()

    def test_resultado_none_nao_notifica(self):
        host = _executar_verificacao(None)
        host._about_panel.show_update.assert_not_called()

    def test_falha_inesperada_nao_propaga(self):
        def _falha():
            raise RuntimeError("boom")

        host = _Host(release_checker=_falha)
        host._verificar_nova_versao()
        _drenar(host)
        host._about_panel.show_update.assert_not_called()

    def test_botao_da_release_abre_url(self):
        host = _Host(release_checker=lambda: ("9.9.9", "http://release"))
        with patch(f"{_MODULO}.webbrowser.open") as abrir:
            host._verificar_nova_versao()
            _drenar(host)
            callback = host._about_panel.show_update.call_args.args[1]
            callback()
        abrir.assert_called_once_with("http://release")

    def test_sem_painel_nao_falha(self):
        host = _Host()
        host._about_panel = None
        host._notificar_nova_versao("9.9.9", "http://release")


class TestAcoesSobre:
    def test_abrir_repositorio_usa_webbrowser(self):
        host = _Host()
        with patch(f"{_MODULO}.webbrowser.open") as abrir:
            host._abrir_repositorio()
        abrir.assert_called_once_with(REPOSITORIO_URL)

    def test_erro_do_webbrowser_informa_status(self):
        host = _Host()
        with patch(f"{_MODULO}.webbrowser.open", side_effect=webbrowser.Error):
            host._abrir_url("http://x")
        assert host.status == ["Não foi possível abrir o navegador."]

    def test_abrir_log_existente(self, tmp_path):
        host = _Host()
        diretorio = tmp_path / "logs"
        diretorio.mkdir()
        with patch(f"{_MODULO}.log_dir", return_value=diretorio):
            with patch(f"{_MODULO}.abrir_no_aplicativo") as abrir:
                host._abrir_log_flowscope()
        abrir.assert_called_once_with(diretorio)

    def test_abrir_log_ausente_informa_status(self, tmp_path):
        host = _Host()
        inexistente = tmp_path / "logs-ausente"
        with patch(f"{_MODULO}.log_dir", return_value=inexistente):
            with patch(f"{_MODULO}.abrir_no_aplicativo") as abrir:
                host._abrir_log_flowscope()
        abrir.assert_not_called()
        assert host.status == [
            "O log da aplicação ainda não está disponível."
        ]

    def test_erro_ao_abrir_log_informa_status(self, tmp_path):
        host = _Host()
        diretorio = tmp_path / "logs"
        diretorio.mkdir()
        with patch(f"{_MODULO}.log_dir", return_value=diretorio):
            with patch(f"{_MODULO}.abrir_no_aplicativo", side_effect=OSError("sem app")):
                host._abrir_log_flowscope()
        assert host.status == ["Não foi possível abrir o log da aplicação."]


class TestAcoesBackupEIntegridade:
    def test_abrir_pasta_backups_existente(self, tmp_path):
        host = _Host()
        pasta = tmp_path / "backups"
        pasta.mkdir()
        host._backups_dir_provider = lambda: pasta
        with patch(f"{_MODULO}.abrir_no_aplicativo") as abrir:
            host._abrir_pasta_backups()
        abrir.assert_called_once_with(pasta)

    def test_abrir_pasta_backups_ausente_informa_status(self, tmp_path):
        host = _Host()
        host._backups_dir_provider = lambda: tmp_path / "ausente"
        with patch(f"{_MODULO}.abrir_no_aplicativo") as abrir:
            host._abrir_pasta_backups()
        abrir.assert_not_called()
        assert host.status == [
            "A pasta de backups ainda não está disponível."
        ]

    def test_erro_ao_abrir_pasta_backups_informa_status(self, tmp_path):
        host = _Host()
        pasta = tmp_path / "backups"
        pasta.mkdir()
        host._backups_dir_provider = lambda: pasta
        with patch(
            f"{_MODULO}.abrir_no_aplicativo", side_effect=OSError("sem app")
        ):
            host._abrir_pasta_backups()
        assert host.status == [
            "Não foi possível abrir a pasta de backups."
        ]

    def test_verificacao_de_integridade_roda_em_background(self):
        import threading

        host = _Host()
        liberar = threading.Event()
        iniciou = threading.Event()

        def verificar():
            iniciou.set()
            liberar.wait(2)
            return {"sucesso": True, "ok": True}

        host._integrity_check_provider = verificar
        host._verificar_integridade()
        assert host.status == ["Verificando integridade do banco..."]
        assert iniciou.wait(timeout=2)
        assert host._background.jobs_ativos
        liberar.set()
        _drenar(host)
        assert host.status[-1] == "Integridade verificada: banco íntegro."

    def test_verificacao_de_integridade_falha_atualiza_status(self):
        host = _Host()
        host._integrity_check_provider = lambda: {
            "sucesso": False,
            "ok": False,
            "messages": ["corrompido"],
        }
        host._verificar_integridade()
        _drenar(host)
        assert host.status[-1] == "Falha na verificação de integridade."

    def test_verificacao_de_integridade_sem_provider_falha(self):
        host = _Host()
        host._integrity_check_provider = None
        host._verificar_integridade()
        _drenar(host)
        assert host.status[-1] == "Falha na verificação de integridade."
