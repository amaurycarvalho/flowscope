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

_OPERACOES_TERMINAIS = frozenset(
    {
        "diagnostico",
        "integridade",
        "backup",
        "restaurar",
        "manutencao",
        "retencao",
    }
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
    _adicionar_subcomandos_operacionais(operacoes)


def _adicionar_subcomandos_operacionais(
    operacoes: argparse._SubParsersAction,
) -> None:
    """Registra subcomandos de diagnóstico, backup, manutenção e retenção."""
    diagnostico = operacoes.add_parser(
        "diagnostico",
        help="Exibir diagnóstico operacional read-only da persistência",
    )
    _adicionar_pretty(diagnostico)
    integridade = operacoes.add_parser(
        "integridade",
        help="Verificar integridade do banco principal ou de arquivo candidato",
    )
    integridade.add_argument(
        "--arquivo",
        type=str,
        metavar="BACKUP",
        help="Arquivo SQLite candidato validado em conexão isolada",
    )
    _adicionar_pretty(integridade)
    backup = operacoes.add_parser(
        "backup",
        help="Gerar backup manual verificado com retenção configurável",
    )
    backup.add_argument(
        "--rotulo",
        type=str,
        metavar="LABEL",
        help="Rótulo opcional para o nome do backup",
    )
    _adicionar_pretty(backup)
    restaurar = operacoes.add_parser(
        "restaurar",
        help="Restaurar backup validado sob confirmação explícita",
    )
    restaurar.add_argument("arquivo", type=str, help="Arquivo de backup")
    restaurar.add_argument(
        "--confirmar",
        action="store_true",
        help="Confirmar explicitamente a restauração destrutiva",
    )
    _adicionar_pretty(restaurar)
    manutencao = operacoes.add_parser(
        "manutencao",
        help="Executar manutenção controlada (otimizar/checkpoint/vacuum)",
    )
    manutencao_acoes = manutencao.add_subparsers(dest="manutencao_acao")
    for acao in ("otimizar", "checkpoint", "vacuum"):
        _adicionar_acao_manutencao(manutencao_acoes, acao)
    retencao = operacoes.add_parser(
        "retencao",
        help="Aplicar retenção por allowlist de dados transitórios",
    )
    retencao.add_argument(
        "--dry-run",
        action="store_true",
        help="Simular sem remover registros",
    )
    _adicionar_pretty(retencao)


def _adicionar_pretty(parser: argparse.ArgumentParser) -> None:
    """Adiciona a opção ``--pretty`` ao parser informado."""
    parser.add_argument(
        "--pretty",
        action="store_true",
        help="Formatar o relatório JSON para leitura humana",
    )


def _adicionar_acao_manutencao(
    acoes: argparse._SubParsersAction, nome: str
) -> None:
    """Adiciona uma ação de manutenção com confirmação para VACUUM."""
    parser = acoes.add_parser(nome, help=f"Executar manutenção {nome}")
    if nome == "vacuum":
        parser.add_argument(
            "--confirmar",
            action="store_true",
            help="Confirmar explicitamente o VACUUM destrutivo",
        )
    _adicionar_pretty(parser)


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
    if operacao in _OPERACOES_TERMINAIS:
        _executar_operacao_terminal(operacao, args, pretty)
        return
    if operacao not in _OPERACOES:
        _imprimir(
            {
                "sucesso": False,
                "erro": "operacao_ausente",
                "mensagem": (
                    "Informe uma migração, 'housekeeping', 'diagnostico', "
                    "'integridade', 'backup', 'restaurar', 'manutencao' "
                    "ou 'retencao'."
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


def _obter_operacoes() -> object:
    """Monta o núcleo e devolve a fachada operacional de persistência."""
    from flowscope.presentation.composicao import montar_nucleo

    nucleo = montar_nucleo()
    operacoes = getattr(nucleo, "persistence_operations", None)
    if operacoes is None:
        raise RuntimeError(
            "serviços operacionais de persistência indisponíveis"
        )
    return operacoes


def _executar_operacao_terminal(
    operacao: str, args: argparse.Namespace, pretty: bool
) -> None:
    """Executa um subcomando operacional e aplica o contrato de saída."""
    if operacao == "diagnostico":
        _executar_relatorio(
            "diagnostico",
            pretty,
            lambda ops: ops.diagnostico(),  # type: ignore[attr-defined]
        )
        return
    if operacao == "integridade":
        _executar_relatorio(
            "integridade",
            pretty,
            lambda ops: ops.integridade(  # type: ignore[attr-defined]
                getattr(args, "arquivo", None)
            ),
        )
        return
    if operacao == "backup":
        _executar_relatorio(
            "backup",
            pretty,
            lambda ops: ops.backup(  # type: ignore[attr-defined]
                getattr(args, "rotulo", None)
            ),
        )
        return
    if operacao == "restaurar":
        _executar_relatorio(
            "restaurar",
            pretty,
            lambda ops: ops.restaurar(  # type: ignore[attr-defined]
                getattr(args, "arquivo", ""),
                confirmado=bool(getattr(args, "confirmar", False)),
            ),
        )
        return
    if operacao == "manutencao":
        _executar_manutencao(args, pretty)
        return
    if operacao == "retencao":
        _executar_relatorio(
            "retencao",
            pretty,
            lambda ops: ops.retencao(  # type: ignore[attr-defined]
                dry_run=bool(getattr(args, "dry_run", False))
            ),
        )


def _executar_manutencao(args: argparse.Namespace, pretty: bool) -> None:
    """Despacha a ação de manutenção controlada."""
    acao = getattr(args, "manutencao_acao", None)
    if acao == "otimizar":
        _executar_relatorio(
            "manutencao",
            pretty,
            lambda ops: ops.manutencao_otimizar(),  # type: ignore[attr-defined]
        )
        return
    if acao == "checkpoint":
        _executar_relatorio(
            "manutencao",
            pretty,
            lambda ops: ops.manutencao_checkpoint(),  # type: ignore[attr-defined]
        )
        return
    if acao == "vacuum":
        _executar_relatorio(
            "manutencao",
            pretty,
            lambda ops: ops.manutencao_vacuum(  # type: ignore[attr-defined]
                confirmado=bool(getattr(args, "confirmar", False))
            ),
        )
        return
    _imprimir(
        {
            "sucesso": False,
            "erro": "acao_ausente",
            "mensagem": "Informe 'otimizar', 'checkpoint' ou 'vacuum'.",
        },
        pretty,
    )
    print(
        "Erro (manutencao): informe 'otimizar', 'checkpoint' ou 'vacuum'.",
        file=sys.stderr,
    )
    sys.exit(1)


def _executar_relatorio(
    nome: str,
    pretty: bool,
    acao: object,
) -> None:
    """Executa uma ação, imprime JSON e retorna erro em falha."""
    try:
        operacoes = _obter_operacoes()
        relatorio = acao(operacoes)  # type: ignore[operator]
    except Exception as exc:
        _imprimir(
            {
                "sucesso": False,
                "erro": str(exc),
                "mensagem": f"Falha ao executar {nome}.",
            },
            pretty,
        )
        print(f"Erro ({nome}): {exc}", file=sys.stderr)
        sys.exit(1)
    _imprimir(relatorio, pretty)
    if not isinstance(relatorio, dict) or not relatorio.get("sucesso", False):
        detalhe = _detalhe_falha(relatorio)
        print(f"Erro ({nome}): {detalhe}", file=sys.stderr)
        sys.exit(1)


def _detalhe_falha(relatorio: object) -> str:
    """Extrai uma mensagem de erro legível do relatório."""
    if not isinstance(relatorio, dict):
        return "falha na operação"
    for chave in ("erro", "motivo", "mensagem"):
        valor = relatorio.get(chave)
        if valor:
            return str(valor)
    mensagens = relatorio.get("messages")
    if isinstance(mensagens, list) and mensagens:
        return "; ".join(str(item) for item in mensagens)
    return "falha na operação"


__all__ = [
    "adicionar_subcomando_persistencia",
    "executar_persistencia",
]
