"""Subcomando CLI de migração explícita da persistência local."""

from __future__ import annotations

import argparse
import json
import sys

from flowscope.application.migrar_avaliacoes_qualitativas import (
    MigrarAvaliacoesQualitativasUseCase,
)
from flowscope.application.migrar_cache_metadados import (
    MigrarCacheMetadadosUseCase,
)
from flowscope.application.migrar_calendario import MigrarCalendarioUseCase
from flowscope.application.migrar_direitos_obrigacoes import (
    MigrarDireitosObrigacoesUseCase,
)
from flowscope.application.migrar_documentos_noticias import (
    MigrarDocumentosNoticiasUseCase,
)
from flowscope.application.migrar_fundamentos import MigrarFundamentosUseCase
from flowscope.application.migrar_mapa_mental import (
    MigrarMapaMentalUseCase,
)
from flowscope.application.migrar_mercado import MigrarMercadoUseCase
from flowscope.application.migrar_motores_analiticos import (
    MigrarMotoresAnaliticosUseCase,
)
from flowscope.application.migrar_performance import (
    MigrarPerformanceUseCase,
)

_OPERACOES = {
    "migrar-mercado": "migracao_mercado",
    "migrar-fundamentos": "migracao_fundamentos",
    "migrar-direitos-obrigacoes": "migracao_direitos_obrigacoes",
    "migrar-motores-analiticos": "migracao_motores_analiticos",
    "migrar-documentos-noticias": "migracao_documentos_noticias",
    "migrar-mapa-mental": "migracao_mapa_mental",
    "migrar-avaliacoes-qualitativas": (
        "migracao_avaliacoes_qualitativas"
    ),
    "migrar-performance": "migracao_performance",
    "migrar-calendario": "migracao_calendario",
    "migrar-cache-metadados": "migracao_cache_metadados",
}


def adicionar_subcomando_persistencia(
    subcomandos: argparse._SubParsersAction,
) -> None:
    """Registra ``flowscope persistencia`` e seus subcomandos."""
    persistencia = subcomandos.add_parser(
        "persistencia", help="Operações explícitas de persistência local"
    )
    operacoes = persistencia.add_subparsers(dest="operacao")
    _adicionar_migracao(
        operacoes,
        "migrar-mercado",
        "Importar o legado de mercado, validar equivalência, gerar "
        "backup e ativar SQLite",
    )
    _adicionar_migracao(
        operacoes,
        "migrar-fundamentos",
        "Importar o legado de fundamentos, validar equivalência, gerar "
        "backup e ativar SQLite",
    )
    _adicionar_migracao(
        operacoes,
        "migrar-direitos-obrigacoes",
        "Importar o legado de direitos/obrigações, validar equivalência, "
        "gerar backup e ativar SQLite",
    )
    _adicionar_migracao(
        operacoes,
        "migrar-motores-analiticos",
        "Importar os históricos dos motores analíticos, validar equivalência, "
        "gerar backup e ativar SQLite",
    )
    _adicionar_migracao(
        operacoes,
        "migrar-documentos-noticias",
        "Importar documentos e notícias, validar equivalência, construir FTS, "
        "gerar backup e ativar SQLite",
    )
    _adicionar_migracao(
        operacoes,
        "migrar-mapa-mental",
        "Importar os mapas mentais legados, validar equivalência, gerar "
        "backup e ativar SQLite",
    )
    _adicionar_migracao(
        operacoes,
        "migrar-avaliacoes-qualitativas",
        "Importar as avaliações qualitativas legadas, validar equivalência, "
        "gerar backup e ativar SQLite",
    )
    _adicionar_migracao(
        operacoes,
        "migrar-performance",
        "Importar Performance, validar equivalência, gerar backup e ativar SQLite",
    )
    _adicionar_migracao(
        operacoes,
        "migrar-calendario",
        "Importar o calendário, validar equivalência, gerar backup e ativar SQLite",
    )
    _adicionar_migracao(
        operacoes,
        "migrar-cache-metadados",
        "Importar metadados de frescor, validar equivalência, gerar backup e ativar SQLite",
    )
    housekeeping = operacoes.add_parser(
        "housekeeping",
        help="Executar housekeeping dos arquivos legados migrados",
    )
    housekeeping.add_argument(
        "--dry-run",
        action="store_true",
        help="Simular sem remover arquivos",
    )
    housekeeping.add_argument(
        "--pretty",
        action="store_true",
        help="Formatar o relatório JSON para leitura humana",
    )
    housekeeping.add_argument(
        "--esperar",
        type=float,
        default=5.0,
        metavar="S",
        help="Segundos a esperar pelo lock global antes de falhar",
    )


def _adicionar_migracao(
    operacoes: argparse._SubParsersAction,
    nome: str,
    ajuda: str,
) -> None:
    """Adiciona um subcomando de migração com ``--pretty``."""
    parser = operacoes.add_parser(nome, help=ajuda)
    parser.add_argument(
        "--pretty",
        action="store_true",
        help="Formatar o relatório JSON para leitura humana",
    )


def _montar_servico(operacao: str = "migrar-mercado") -> object:
    """Monta o gateway de migração usando a composição compartilhada."""
    from flowscope.presentation.composicao import montar_nucleo

    nucleo = montar_nucleo()
    if operacao == "migrar-fundamentos":
        return nucleo.fundamental_migration
    if operacao == "migrar-direitos-obrigacoes":
        return nucleo.direitos_obrigacoes_migration
    if operacao == "migrar-motores-analiticos":
        return nucleo.motores_analiticos_migration
    if operacao == "migrar-documentos-noticias":
        return nucleo.documentos_noticias_migration
    if operacao == "migrar-mapa-mental":
        return nucleo.mapa_mental_migration
    if operacao == "migrar-avaliacoes-qualitativas":
        return nucleo.avaliacoes_qualitativas_migration
    if operacao == "migrar-performance":
        return nucleo.performance_migration
    if operacao == "migrar-calendario":
        return nucleo.calendar_migration
    if operacao == "migrar-cache-metadados":
        return nucleo.cache_metadata_migration
    return nucleo.market_migration


def _resolver_servico(operacao: str) -> object:
    """Instancia o serviço aceitando fakes sem parâmetros nos testes."""
    if operacao == "migrar-mercado":
        return _montar_servico()
    try:
        return _montar_servico(operacao)
    except TypeError:
        return _montar_servico()


def _executar_caso(
    operacao: str, servico: object, *, rollback: bool = False
) -> object:
    """Executa o caso de uso correspondente à operação informada."""
    if operacao == "migrar-fundamentos":
        return MigrarFundamentosUseCase(servico).executar(rollback=rollback)
    if operacao == "migrar-direitos-obrigacoes":
        return MigrarDireitosObrigacoesUseCase(servico).executar(
            rollback=rollback
        )
    if operacao == "migrar-motores-analiticos":
        return MigrarMotoresAnaliticosUseCase(servico).executar(
            rollback=rollback
        )
    if operacao == "migrar-documentos-noticias":
        return MigrarDocumentosNoticiasUseCase(servico).executar(
            rollback=rollback
        )
    if operacao == "migrar-mapa-mental":
        return MigrarMapaMentalUseCase(servico).executar(rollback=rollback)
    if operacao == "migrar-avaliacoes-qualitativas":
        return MigrarAvaliacoesQualitativasUseCase(servico).executar(
            rollback=rollback
        )
    if operacao == "migrar-performance":
        return MigrarPerformanceUseCase(servico).executar(rollback=rollback)
    if operacao == "migrar-calendario":
        return MigrarCalendarioUseCase(servico).executar(rollback=rollback)
    if operacao == "migrar-cache-metadados":
        return MigrarCacheMetadadosUseCase(servico).executar(
            rollback=rollback
        )
    return MigrarMercadoUseCase(servico).executar(rollback=rollback)


def _imprimir(dados: object, pretty: bool) -> None:
    """Imprime o relatório como JSON estruturado em stdout."""
    from flowscope.presentation.cli import _json_default

    print(
        json.dumps(
            dados,
            indent=2 if pretty else None,
            ensure_ascii=False,
            default=_json_default,
        )
    )


def _executar_housekeeping(args: argparse.Namespace, pretty: bool) -> None:
    """Executa o comando explícito de housekeeping e imprime o relatório."""
    from flowscope.presentation.composicao import montar_nucleo

    try:
        nucleo = montar_nucleo()
        servico = getattr(nucleo, "housekeeping_service", None)
        if servico is None:
            raise RuntimeError("serviço de housekeeping indisponível")
        relatorio = servico.executar(
            dry_run=bool(getattr(args, "dry_run", False)),
            espera_lock=float(getattr(args, "esperar", 5.0) or 0.0),
            automatico=False,
        )
    except Exception as exc:  # erro de infraestrutura vira relatório JSON
        _imprimir(
            {
                "sucesso": False,
                "erro": str(exc),
                "mensagem": "Falha ao executar o housekeeping.",
            },
            pretty,
        )
        print(f"Erro (housekeeping): {exc}", file=sys.stderr)
        sys.exit(1)
    _imprimir(relatorio, pretty)
    if not relatorio.get("sucesso", False):
        print(
            "Erro (housekeeping): "
            f"{relatorio.get('motivo') or 'falha em itens'}",
            file=sys.stderr,
        )
        sys.exit(1)


def executar_persistencia(args: argparse.Namespace) -> None:
    """Executa o subcomando de persistência e retorna código de saída."""
    pretty = bool(getattr(args, "pretty", False))
    operacao = getattr(args, "operacao", None)
    if operacao == "housekeeping":
        _executar_housekeeping(args, pretty)
        return
    if operacao not in _OPERACOES:
        _imprimir(
            {
                "sucesso": False,
                "erro": "operacao_ausente",
                "mensagem": (
                    "Informe 'migrar-mercado', 'migrar-fundamentos', "
                    "'migrar-direitos-obrigacoes', "
                    "'migrar-motores-analiticos', "
                    "'migrar-documentos-noticias', 'migrar-mapa-mental', "
                    "'migrar-avaliacoes-qualitativas', 'migrar-performance', "
                    "'migrar-calendario', 'migrar-cache-metadados' ou "
                    "'housekeeping'."
                ),
            },
            pretty,
        )
        sys.exit(1)
    prefixo = _OPERACOES[operacao]
    try:
        servico = _resolver_servico(operacao)
        relatorio = _executar_caso(operacao, servico)
    except Exception as exc:  # erro de infraestrutura vira relatório JSON
        _imprimir(
            {
                "sucesso": False,
                "estado": "desconhecido",
                "ativo": False,
                "erro": str(exc),
                "mensagem": f"Falha ao executar a migração ({operacao}).",
            },
            pretty,
        )
        print(f"Erro ({prefixo}): {exc}", file=sys.stderr)
        sys.exit(1)
    dados = relatorio.as_dict()  # type: ignore[attr-defined]
    _imprimir(dados, pretty)
    if not relatorio.sucesso:  # type: ignore[attr-defined]
        print(
            f"Erro ({prefixo}): "
            f"{relatorio.erro or relatorio.mensagem}",  # type: ignore[attr-defined]
            file=sys.stderr,
        )
        sys.exit(1)


__all__ = [
    "adicionar_subcomando_persistencia",
    "executar_persistencia",
]
