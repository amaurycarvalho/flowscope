"""Subcomando CLI de migração explícita da persistência local."""

from __future__ import annotations

import argparse
import json
import sys

from flowscope.application.migrar_mercado import MigrarMercadoUseCase


def adicionar_subcomando_persistencia(
    subcomandos: argparse._SubParsersAction,
) -> None:
    """Registra ``flowscope persistencia`` e seus subcomandos."""
    persistencia = subcomandos.add_parser(
        "persistencia", help="Operações explícitas de persistência local"
    )
    operacoes = persistencia.add_subparsers(dest="operacao")
    migrar = operacoes.add_parser(
        "migrar-mercado",
        help=(
            "Importar o legado de mercado, validar equivalência, gerar "
            "backup e ativar SQLite"
        ),
    )
    migrar.add_argument(
        "--pretty",
        action="store_true",
        help="Formatar o relatório JSON para leitura humana",
    )


def _montar_servico() -> object:
    """Monta o gateway de migração usando a composição compartilhada."""
    from flowscope.presentation.composicao import montar_nucleo

    nucleo = montar_nucleo()
    return nucleo.market_migration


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


def executar_persistencia(args: argparse.Namespace) -> None:
    """Executa o subcomando de persistência e retorna código de saída."""
    pretty = bool(getattr(args, "pretty", False))
    if getattr(args, "operacao", None) != "migrar-mercado":
        _imprimir(
            {
                "sucesso": False,
                "erro": "operacao_ausente",
                "mensagem": "Informe 'migrar-mercado'.",
            },
            pretty,
        )
        sys.exit(1)
    try:
        servico = _montar_servico()
        relatorio = MigrarMercadoUseCase(servico).executar()
    except Exception as exc:  # erro de infraestrutura vira relatório JSON
        _imprimir(
            {
                "sucesso": False,
                "estado": "desconhecido",
                "ativo": False,
                "erro": str(exc),
                "mensagem": "Falha ao executar a migração de mercado.",
            },
            pretty,
        )
        print(f"Erro (migracao_mercado): {exc}", file=sys.stderr)
        sys.exit(1)
    dados = relatorio.as_dict()
    _imprimir(dados, pretty)
    if not relatorio.sucesso:
        print(
            f"Erro (migracao_mercado): {relatorio.erro or relatorio.mensagem}",
            file=sys.stderr,
        )
        sys.exit(1)


__all__ = [
    "adicionar_subcomando_persistencia",
    "executar_persistencia",
]
