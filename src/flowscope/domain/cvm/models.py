"""Modelos normalizados da aquisição CVM (RFC-009 §7/§23)."""

import re
import unicodedata
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

_DIGITOS_RE = re.compile(r"\D")


def normalizar_cnpj(valor: str | None) -> str:
    """Remove a pontuação de um CNPJ, mantendo apenas os dígitos."""
    return _DIGITOS_RE.sub("", valor or "")


def _texto_normalizado(valor: str | None) -> str:
    """Normaliza um texto para comparação sem acentos e em maiúsculas."""
    sem_acento = "".join(
        caractere
        for caractere in unicodedata.normalize("NFD", valor or "")
        if unicodedata.category(caractere) != "Mn"
    )
    return re.sub(r"\s+", " ", sem_acento).strip().upper()


_TERMOS_INATIVOS = (
    "CANCEL",
    "INATIV",
    "LIQUIDA",
    "ENCERRAD",
    "SUSPENS",
    "BAIXA",
)
_TERMOS_ATIVOS = (
    "ATIV",
    "FUNCIONAMENTO NORMAL",
    "REGISTRAD",
    "EM OPERACAO",
    "NORMAL",
)


def _situacao_ativa(valor: str | None) -> bool:
    """Indica se uma situação cadastral de classe/fundo permite uso."""
    normalizado = _texto_normalizado(valor)
    if not normalizado:
        return True
    if any(termo in normalizado for termo in _TERMOS_INATIVOS):
        return False
    return any(termo in normalizado for termo in _TERMOS_ATIVOS)


@dataclass(frozen=True)
class RegistroClasseCvm:
    """Classe de fundo do registro CVM, com dados da classe e do fundo."""

    cnpj_classe: str
    cnpj_fundo: str | None = None
    nome_classe: str | None = None
    nome_fundo: str | None = None
    tipo_classe: str | None = None
    situacao_classe: str | None = None
    situacao_fundo: str | None = None
    administrador: str | None = None
    cnpj_administrador: str | None = None
    gestor: str | None = None
    cnpj_gestor: str | None = None
    patrimonio_liquido: Decimal | None = None
    data_patrimonio: date | None = None

    @property
    def nome(self: "RegistroClasseCvm") -> str | None:
        """Nome preferencial da classe, com fallback para o fundo."""
        return self.nome_classe or self.nome_fundo

    @property
    def cnpj(self: "RegistroClasseCvm") -> str:
        """CNPJ normalizado da classe."""
        return self.cnpj_classe

    @property
    def ativo(self: "RegistroClasseCvm") -> bool:
        """Indica se a classe e o fundo estão em situação ativa."""
        return _situacao_ativa(self.situacao_classe) and _situacao_ativa(
            self.situacao_fundo
        )


#: Alias de compatibilidade para o modelo de classe de fundo da CVM.
ClasseFundoCvm = RegistroClasseCvm
RegistroFundoCvm = RegistroClasseCvm


@dataclass(frozen=True)
class CompanhiaEstrangeiraCvm:
    """Companhia estrangeira registrada na CVM, indexada por CNPJ."""

    cnpj: str
    nome: str | None = None
    pais_origem: str | None = None
    setor: str | None = None
    situacao_cadastral: str | None = None
    auditor: str | None = None

    @property
    def razao_social(self: "CompanhiaEstrangeiraCvm") -> str | None:
        """Alias para o nome/razão social da companhia."""
        return self.nome


@dataclass(frozen=True)
class FundIdentity:
    """Identidade regulatória de um fundo, resolvida a partir do ticker."""

    ticker: str
    cnpj_fundo_classe: str
    codigo_cvm: str | None = None
    id_fnet: str | None = None
    name: str = ""


@dataclass(frozen=True)
class MonthlyReport:
    """Registro selecionado do Informe Mensal Estruturado da CVM."""

    ticker: str
    cnpj_fundo_classe: str
    reference_date: date
    raw_rows: dict
    source_file: str
    source_hash: str
    is_latest: bool = True
    source_version: str | None = None
    received_at: str | None = None


@dataclass(frozen=True)
class AnnualReport:
    """Registro selecionado do Informe Anual Estruturado da CVM."""

    ticker: str
    cnpj_fundo_classe: str
    reference_date: date
    nome_gestor: str | None = None
    cnpj_gestor: str | None = None
    nome_administrador: str | None = None
    cnpj_administrador: str | None = None
    nome_custodiante: str | None = None
    cnpj_custodiante: str | None = None
    nome_auditor: str | None = None
    cnpj_auditor: str | None = None
    source_file: str = ""
    source_hash: str = ""
