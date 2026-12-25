from __future__ import annotations

from pathlib import Path

from flowscope.application.persistence_ports import (
    BackupPort,
    IntegrityPort,
    PersistenceDiagnosticsPort,
    UnitOfWorkPort,
)

_ROOT = Path(__file__).resolve().parents[3]


def _doc(relative: str) -> str:
    return (_ROOT / relative).read_text(encoding="utf-8")


class TestDocumentacaoPersistencia:
    def test_arquivos_e_referencias_existem(self):
        persistencia = _doc("docs/misc/persistence.md")
        contribuindo = _doc("CONTRIBUTING.md")
        datasources = _doc("docs/misc/datasources.md")
        adr = _doc("docs/adrs/ADR-005.md")
        assert "docs/misc/persistence.md" in contribuindo
        assert "persistence.md" in datasources
        assert "ADR-005" in adr or "Persistência" in adr

    def test_persistence_md_cobre_secoes_obrigatorias(self):
        texto = _doc("docs/misc/persistence.md").lower()
        for termo in [
            "arquitetura",
            "localização",
            "estrutura dos módulos",
            "repositórios",
            "versionamento",
            "migrações",
            "backup",
            "retenção",
            "recuperação",
            "diagnóstico",
            "inventário legado",
            "matriz",
            "segurança",
            "limites",
            "desenvolvimento e testes",
            "actionlock",
            "capacidades compiladas",
            "fts5",
        ]:
            assert termo in texto, f"seção obrigatória ausente: {termo}"

    def test_adr_cobre_decisoes_e_escopo(self):
        texto = _doc("docs/adrs/ADR-005.md").lower()
        for termo in [
            "3.12",
            "diretório",
            "camadas",
            "decimais",
            "segurança",
            "limites",
            "arquivos legados",
            "permissões",
            "pyinstaller",
        ]:
            assert termo in texto, f"decisão ausente no ADR: {termo}"

    def test_contributing_exige_python_312(self):
        texto = _doc("CONTRIBUTING.md")
        assert "Python 3.12+" in texto
        assert "Python 3.10+" not in texto

    def test_fronteira_fontes_cache_dados_persistidos(self):
        texto = _doc("docs/misc/datasources.md")
        assert "dados persistidos" in texto.lower()
        assert "persistence.md" in texto
