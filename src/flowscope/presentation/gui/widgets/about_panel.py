"""Painel rolável da aba "Sobre" com informações institucionais e atalhos."""

import tkinter as tk
from collections.abc import Callable
from tkinter import ttk

from flowscope import __release_date__, __version__
from flowscope.presentation.gui.app_constants import PAD, PAD_LARGE, PAD_SMALL
from flowscope.presentation.gui.widgets.mousewheel import vincular_roda
from flowscope.presentation.gui.widgets.tooltip import ToolTip

#: Texto de apresentação derivado da seção de descrição do README.md.
APRESENTACAO = (
    "O FlowScopeBR é uma plataforma open source de análise de ativos da B3 que "
    "reúne fluxo de ordens, fundamentos de ações e FIIs, dividendos, short "
    "interest, documentos corporativos, notícias e informações regulatórias, "
    "feriados, mapas mentais por ticker e recursos opcionais de IA para resumir "
    "conteúdo e conversar sobre os dados. O botão \"Atualizar tudo\" permite "
    "selecionar e executar em lote documentos, notícias, resumos e mapas "
    "mentais. Oferece interface gráfica, linha de comando (CLI) e servidor MCP, "
    "com suporte a Linux, Windows e macOS."
)

#: Licença de software livre declarada no projeto.
LICENCA = "Software livre e de código aberto (GNU GPLv3)"

#: Endereço do repositório oficial do projeto.
REPOSITORIO_URL = "https://github.com/amaurycarvalho/flowscope"


class AboutPanel:
    """Conteúdo rolável da aba "Sobre" com informações e atalhos."""

    def __init__(
        self: "AboutPanel",
        parent: tk.Widget,
        *,
        icon: object | None = None,
        on_open_repository: Callable[[], None] | None = None,
        on_open_log: Callable[[], None] | None = None,
        on_open_backups: Callable[[], None] | None = None,
        on_check_integrity: Callable[[], None] | None = None,
        diagnostic_provider: Callable[[], object] | None = None,
    ) -> None:
        """Constrói o painel rolável e os seus controles."""
        self._icon = icon
        self._on_open_repository = on_open_repository
        self._on_open_log = on_open_log
        self._on_open_backups = on_open_backups
        self._on_check_integrity = on_check_integrity
        self._diagnostic_provider = diagnostic_provider
        self._presentation_label: tk.Label | None = None
        self._update_area: tk.Frame | None = None
        self._diagnostics_area: tk.Frame | None = None

        self.frame = tk.Frame(parent)
        self._canvas = tk.Canvas(self.frame, highlightthickness=0)
        self._content = tk.Frame(self._canvas)
        self._window = self._canvas.create_window(
            (0, 0), window=self._content, anchor="nw"
        )
        scrollbar = ttk.Scrollbar(
            self.frame, orient=tk.VERTICAL, command=self._canvas.yview
        )
        self._canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self._canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self._content.bind("<Configure>", self._on_content_configure)
        self._canvas.bind("<Configure>", self._on_canvas_configure)
        vincular_roda(self._canvas, self._canvas)
        vincular_roda(self._content, self._canvas)

        self._build_content()

    def _on_content_configure(self: "AboutPanel", _event: object) -> None:
        """Ajusta a região rolável ao tamanho do conteúdo."""
        self._canvas.configure(scrollregion=self._canvas.bbox("all"))

    def _on_canvas_configure(self: "AboutPanel", event: tk.Event) -> None:
        """Ajusta a largura do conteúdo e o rebobinamento do texto."""
        self._canvas.itemconfigure(self._window, width=event.width)
        if self._presentation_label is not None:
            self._presentation_label.configure(
                wraplength=max(event.width - PAD * 3, 120)
            )

    def _build_content(self: "AboutPanel") -> None:
        """Monta, na ordem, as informações institucionais e os atalhos."""
        container = tk.Frame(self._content)
        container.pack(fill=tk.BOTH, expand=True, padx=PAD_LARGE, pady=PAD_LARGE)

        if self._icon is not None:
            tk.Label(container, image=self._icon).pack(
                anchor=tk.CENTER, pady=(0, PAD)
            )

        tk.Label(
            container,
            text=f"FlowScopeBR v{__version__}",
            font=("TkDefaultFont", 14, "bold"),
        ).pack(anchor=tk.CENTER, pady=(0, PAD))

        tk.Label(container, text=__release_date__).pack(
            anchor=tk.CENTER, pady=(0, PAD_SMALL)
        )

        tk.Label(container, text=LICENCA).pack(anchor=tk.CENTER, pady=(0, PAD))

        self._presentation_label = tk.Label(
            container,
            text=APRESENTACAO,
            justify=tk.LEFT,
            anchor=tk.W,
            wraplength=480,
        )
        self._presentation_label.pack(fill=tk.X, pady=(0, PAD_LARGE))

        self._diagnostics_area = tk.Frame(container)
        self._diagnostics_area.pack(fill=tk.X, pady=(0, PAD_LARGE))
        self.refresh_diagnostics()

        botoes = tk.Frame(container)
        botoes.pack(anchor=tk.CENTER)
        repo_btn = tk.Button(
            botoes,
            text="Repositório no GitHub",
            command=self._on_open_repository,
            cursor="hand2",
        )
        repo_btn.pack(side=tk.LEFT, padx=(0, PAD))
        log_btn = tk.Button(
            botoes,
            text="Abrir pasta de logs",
            command=self._on_open_log,
            cursor="hand2",
        )
        log_btn.pack(side=tk.LEFT, padx=(0, PAD))
        backups_btn = tk.Button(
            botoes,
            text="Abrir pasta de backups",
            command=self._on_open_backups,
            cursor="hand2",
        )
        backups_btn.pack(side=tk.LEFT, padx=(0, PAD))
        integrity_btn = tk.Button(
            botoes,
            text="Verificar integridade",
            command=self._on_check_integrity,
            cursor="hand2",
        )
        integrity_btn.pack(side=tk.LEFT)
        ToolTip(repo_btn, "Abrir o repositório do projeto no GitHub")
        ToolTip(log_btn, "Abrir a pasta de logs da aplicação")
        ToolTip(backups_btn, "Abrir a pasta de backups da persistência")
        ToolTip(integrity_btn, "Verificar a integridade do banco em background")

        self._update_area = tk.Frame(container)
        self._update_area.pack(fill=tk.X, pady=(PAD_LARGE, 0))

    def refresh_diagnostics(self: "AboutPanel") -> None:
        """Recarrega e exibe a seção read-only de diagnóstico."""
        if self._diagnostics_area is None:
            return
        for filho in self._diagnostics_area.winfo_children():
            filho.destroy()
        relatorio = self._obter_diagnostico()
        tk.Label(
            self._diagnostics_area,
            text="Diagnóstico da persistência",
            font=("TkDefaultFont", 10, "bold"),
        ).pack(anchor=tk.W, pady=(0, PAD_SMALL))
        for linha in linhas_diagnostico(relatorio):
            tk.Label(
                self._diagnostics_area,
                text=linha,
                justify=tk.LEFT,
                anchor=tk.W,
            ).pack(anchor=tk.W)

    def _obter_diagnostico(self: "AboutPanel") -> dict | None:
        """Obtém o relatório do provedor tolerando indisponibilidade."""
        if self._diagnostic_provider is None:
            return None
        try:
            dados = self._diagnostic_provider()
        except Exception:
            return None
        return dados if isinstance(dados, dict) else None

    def show_update(
        self: "AboutPanel",
        versao: str,
        on_open_release: Callable[[], None] | None,
    ) -> None:
        """Exibe, ao final do conteúdo, o aviso e o atalho para a release."""
        if self._update_area is None:
            return
        for filho in self._update_area.winfo_children():
            filho.destroy()
        tk.Label(
            self._update_area,
            text=f"Nova versão v{versao} disponível",
            fg="#8a6d00",
            font=("TkDefaultFont", 10, "bold"),
        ).pack(anchor=tk.CENTER)
        release_btn = tk.Button(
            self._update_area,
            text="Abrir página da release",
            command=on_open_release,
            cursor="hand2",
        )
        release_btn.pack(anchor=tk.CENTER, pady=(PAD_SMALL, 0))
        ToolTip(release_btn, "Abrir a página da nova versão no navegador")


def linhas_diagnostico(relatorio: dict | None) -> list[str]:
    """Formata o relatório operacional em linhas legíveis read-only."""
    if not isinstance(relatorio, dict):
        return ["Diagnóstico da persistência indisponível."]
    runtime = relatorio.get("runtime") or {}
    arquivos = relatorio.get("arquivos") or {}
    backup = relatorio.get("backup") or {}
    linhas = [
        (
            f"SQLite {runtime.get('sqlite_version', '?')} | "
            f"schema v{runtime.get('schema_version', '?')} | "
            f"aplicação {runtime.get('app_version', '?')}"
        ),
        f"Banco: {runtime.get('database_path') or arquivos.get('banco', '?')}",
        (
            "Tamanhos: banco "
            f"{_formatar_bytes(arquivos.get('banco_bytes'))}, WAL "
            f"{_formatar_bytes(arquivos.get('wal_bytes'))}, SHM "
            f"{_formatar_bytes(arquivos.get('shm_bytes'))}, backups "
            f"{_formatar_bytes(arquivos.get('backups_bytes'))}"
        ),
        _linha_backups(backup),
        _linha_integridade(relatorio.get("integridade")),
        _linha_dominios(relatorio.get("dominios")),
    ]
    return linhas


def _linha_backups(backup: object) -> str:
    """Formata o resumo de backups."""
    if not isinstance(backup, dict):
        return "Backups: nenhum backup"
    quantidade = int(backup.get("quantidade", 0) or 0)
    if quantidade <= 0:
        return "Backups: 0 | nenhum backup"
    ultimo = backup.get("ultimo") or {}
    nome = (
        ultimo.get("nome")
        or ultimo.get("path")
        or "desconhecido"
    )
    quando = ultimo.get("modificado_em") or ""
    sufixo = f" ({quando})" if quando else ""
    return f"Backups: {quantidade} | último: {nome}{sufixo}"


def _linha_integridade(resultado: object) -> str:
    """Formata o último resultado conhecido de integridade."""
    if not isinstance(resultado, dict):
        return "Integridade: nenhuma verificação registrada"
    detalhes = resultado.get("details") or {}
    ok = bool(detalhes.get("ok")) and resultado.get("status") == "completed"
    quando = (
        resultado.get("finished_at")
        or resultado.get("started_at")
        or ""
    )
    estado = "íntegro" if ok else "falha"
    sufixo = f" em {quando}" if quando else ""
    return f"Integridade: {estado}{sufixo}"


def _linha_dominios(dominios: object) -> str:
    """Formata os domínios ativos em cutover_state."""
    if not isinstance(dominios, list) or not dominios:
        return "Domínios ativos: nenhum"
    itens = [
        f"{item.get('domain')} ({item.get('active_source')})"
        for item in dominios
        if isinstance(item, dict) and item.get("domain")
    ]
    if not itens:
        return "Domínios ativos: nenhum"
    return "Domínios ativos: " + ", ".join(itens)


def _formatar_bytes(valor: object) -> str:
    """Formata bytes em unidade legível, tolerando valor ausente."""
    try:
        numero = int(valor or 0)
    except (TypeError, ValueError):
        numero = 0
    if numero < 1024:
        return f"{numero} B"
    if numero < 1024 * 1024:
        return f"{numero / 1024:.1f} KiB"
    return f"{numero / (1024 * 1024):.1f} MiB"
