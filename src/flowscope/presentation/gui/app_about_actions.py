"""Ações da aba "Sobre": atalhos externos e verificação de nova versão."""

import logging
import webbrowser
from pathlib import Path

from flowscope import __version__
from flowscope.application.releases import ReleaseChecker, verificar_nova_versao
from flowscope.log_paths import log_dir
from flowscope.presentation.gui.background.context import JobContext
from flowscope.presentation.gui.background.job import Politica
from flowscope.presentation.gui.document_actions import abrir_no_aplicativo
from flowscope.presentation.gui.widgets.about_panel import REPOSITORIO_URL

logger = logging.getLogger("flowscope")

#: Grupo de exclusão da verificação de nova versão.
GRUPO_VERSAO = "versao"

#: Grupo de exclusão da verificação de integridade.
GRUPO_INTEGRIDADE = "integralidade"


class AboutActionsMixin:
    """Lida com os atalhos e a verificação de versão da aba "Sobre"."""

    #: Consulta a última release; injetada pelo composition root.
    _release_checker: ReleaseChecker | None = None

    def _abrir_url(self: "AboutActionsMixin", url: str) -> None:
        """Abre ``url`` no navegador padrão, informando falhas na barra de status."""
        try:
            webbrowser.open(url)
        except webbrowser.Error:
            self._set_status("Não foi possível abrir o navegador.", "⚠")

    def _abrir_repositorio(self: "AboutActionsMixin") -> None:
        """Abre o repositório do projeto no navegador padrão."""
        self._abrir_url(REPOSITORIO_URL)

    def _abrir_log_flowscope(self: "AboutActionsMixin") -> None:
        """Abre a pasta de logs no aplicativo padrão ou informa a ausência."""
        caminho = log_dir()
        if not caminho.exists():
            self._set_status("O log da aplicação ainda não está disponível.", "⚠")
            return
        try:
            abrir_no_aplicativo(caminho)
        except OSError:
            self._set_status("Não foi possível abrir o log da aplicação.", "⚠")

    def _abrir_pasta_backups(self: "AboutActionsMixin") -> None:
        """Abre a pasta de backups no aplicativo padrão ou informa falha."""
        caminho = self._resolver_pasta_backups()
        if caminho is None or not caminho.exists():
            self._set_status(
                "A pasta de backups ainda não está disponível.", "⚠"
            )
            return
        try:
            abrir_no_aplicativo(caminho)
        except OSError:
            self._set_status(
                "Não foi possível abrir a pasta de backups.", "⚠"
            )

    def _resolver_pasta_backups(self: "AboutActionsMixin") -> Path | None:
        """Resolve a pasta de backups a partir do provedor injetado."""
        provider = getattr(self, "_backups_dir_provider", None)
        if provider is None:
            return None
        try:
            valor = provider() if callable(provider) else provider
        except Exception:
            return None
        return Path(valor) if valor is not None else None

    def _verificar_integridade(self: "AboutActionsMixin") -> None:
        """Dispara verificação de integridade em background."""
        background = getattr(self, "_background", None)
        if background is None:
            return
        self._set_status("Verificando integridade do banco...")
        background.submit(
            self._executar_verificacao_integridade_job,
            grupo=GRUPO_INTEGRIDADE,
            politica=Politica.PARALLEL,
            ao_resultado=lambda evento: self._notificar_integridade(
                evento.valor
            ),
            ao_erro=lambda _evento: self._set_status(
                "Falha na verificação de integridade.", "⚠"
            ),
        )

    def _executar_verificacao_integridade_job(
        self: "AboutActionsMixin", ctx: JobContext
    ) -> None:
        """Executa a verificação no worker sem tocar na interface."""
        provider = getattr(self, "_integrity_check_provider", None)
        if not callable(provider):
            ctx.resultado(
                valor={"sucesso": False, "ok": False, "motivo": "indisponivel"}
            )
            return
        try:
            resultado = provider()
        except Exception as exc:
            logger.warning(
                "Falha inesperada na verificação de integridade",
                exc_info=True,
            )
            ctx.resultado(
                valor={"sucesso": False, "ok": False, "erro": str(exc)}
            )
            return
        ctx.resultado(valor=resultado)

    def _notificar_integridade(
        self: "AboutActionsMixin", resultado: object
    ) -> None:
        """Atualiza a barra de status com o resultado da verificação."""
        if _integridade_ok(resultado):
            self._set_status(
                "Integridade verificada: banco íntegro.", "✓"
            )
        else:
            self._set_status(
                "Falha na verificação de integridade.", "⚠"
            )

    def _verificar_nova_versao(self: "AboutActionsMixin") -> None:
        """Dispara, uma vez por sessão, a verificação de nova versão em background."""
        if getattr(self, "_update_checked", False):
            return
        self._update_checked = True
        background = getattr(self, "_background", None)
        if background is None:
            return
        background.submit(
            self._consultar_versao_publicada,
            grupo=GRUPO_VERSAO,
            politica=Politica.PARALLEL,
            ao_resultado=lambda evento: self._notificar_nova_versao(
                *evento.valor
            ),
        )

    def _consultar_versao_publicada(self: "AboutActionsMixin", ctx: JobContext) -> None:
        """Consulta a última release e publica o aviso como evento."""
        checker = self._release_checker
        if checker is None:
            return
        try:
            resultado = verificar_nova_versao(__version__, checker)
        except Exception:
            logger.warning("Falha inesperada na verificação de versão", exc_info=True)
            return
        if resultado is None:
            return
        ctx.resultado(valor=resultado)

    def _notificar_nova_versao(
        self: "AboutActionsMixin", versao: str, url: str
    ) -> None:
        """Exibe o aviso de nova versão no painel "Sobre"."""
        painel = getattr(self, "_about_panel", None)
        if painel is None:
            return
        painel.show_update(versao, lambda: self._abrir_url(url))


def _integridade_ok(resultado: object) -> bool:
    """Interpreta relatório dict ou objeto de integridade."""
    if isinstance(resultado, dict):
        if resultado.get("sucesso") is False:
            return False
        if "ok" in resultado:
            return bool(resultado.get("ok"))
        return bool(resultado.get("sucesso"))
    ok = getattr(resultado, "ok", None)
    if ok is None:
        return False
    violacoes = getattr(resultado, "foreign_key_violations", ()) or ()
    return bool(ok) and not violacoes
