"""Layout e parsing completo do registro de fundos e classes da CVM."""

import csv
import io
import unicodedata
from collections.abc import Mapping
from decimal import Decimal, InvalidOperation

from flowscope.domain.cvm import RegistroClasseCvm, normalizar_cnpj
from flowscope.infrastructure.cvm.datasets import parse_data

_ALIASES_CNPJ_CLASSE = (
    "CNPJ_Classe",
    "CNPJ_Fundo_Classe",
    "CNPJ_FUNDO_CLASSE",
    "CNPJ",
)
_ALIASES_CNPJ_FUNDO = ("CNPJ_Fundo", "CNPJ_FUNDO")
_ALIASES_ID_REGISTRO = ("ID_Registro_Fundo", "ID_Registro")
_ALIASES_NOME_CLASSE = (
    "Nome_Classe",
    "Nome_Fundo_Classe",
    "Denominacao_Social",
    "Denom_Social",
    "Denominacao_Social_Classe",
    "Denom_Social_Classe",
)
_ALIASES_NOME_FUNDO = (
    "Nome_Fundo",
    "Denominacao_Social",
    "Denom_Social",
    "Nome_Empresarial",
)
_ALIASES_TIPO = ("Tipo_Classe", "Tipo_Fundo_Classe", "Tipo_Fundo", "Tipo")
_ALIASES_SITUACAO_CLASSE = (
    "Situacao_Classe",
    "Situacao_Fundo_Classe",
    "Situacao",
    "Situacao_Cadastral",
)
_ALIASES_SITUACAO_FUNDO = (
    "Situacao_Fundo",
    "Situacao_Cadastral_Fundo",
    "Situacao",
)
_ALIASES_PATRIMONIO = (
    "Patrimonio_Liquido",
    "Valor_Patrimonio_Liquido",
    "VL_PATRIM_LIQ",
    "PL",
)
_ALIASES_DATA_PATRIMONIO = (
    "Data_Patrimonio_Liquido",
    "Data_Patrimonio",
    "Data_Referencia_Patrimonio",
    "Data_Referencia",
    "Data_Competencia",
)
_ALIASES_ADMINISTRADOR = (
    "Nome_Administrador",
    "Administrador",
    "Administradora",
)
_ALIASES_CNPJ_ADMINISTRADOR = ("CNPJ_Administrador",)
_ALIASES_GESTOR = ("Nome_Gestor", "Gestor", "Gestora")
_ALIASES_CNPJ_GESTOR = ("CNPJ_Gestor", "CPF_CNPJ_Gestor")


def _normalizar_nome(valor: str) -> str:
    """Normaliza o nome de uma coluna para comparação sem acentos/caixa."""
    sem_acento = "".join(
        caractere
        for caractere in unicodedata.normalize("NFD", valor)
        if unicodedata.category(caractere) != "Mn"
    )
    return sem_acento.strip().lower()


def _linha_ci(linha: Mapping[str, object]) -> dict[str, object]:
    """Indexa uma linha do CSV por nomes de coluna normalizados."""
    return {_normalizar_nome(str(chave)): valor for chave, valor in linha.items()}


def _texto(linha: Mapping[str, object], aliases: tuple[str, ...]) -> str | None:
    """Retorna o primeiro valor textual não vazio entre os aliases."""
    for alias in aliases:
        valor = linha.get(_normalizar_nome(alias))
        if valor is None:
            continue
        texto = str(valor).strip()
        if texto:
            return texto
    return None


def _decimal(valor: object) -> Decimal | None:
    """Interpreta um decimal da CVM com ponto ou vírgula."""
    if valor is None:
        return None
    texto = str(valor).strip().replace(" ", "")
    if not texto:
        return None
    try:
        if "," in texto:
            return Decimal(texto.replace(".", "").replace(",", "."))
        return Decimal(texto)
    except (InvalidOperation, ValueError):
        return None


def _ler_linhas(conteudo: bytes) -> list[dict[str, object]]:
    """Lê um CSV da CVM (latin1, delimitador ``;``) como linhas normalizadas."""
    texto = conteudo.decode("latin1", errors="replace")
    leitor = csv.DictReader(io.StringIO(texto), delimiter=";")
    if leitor.fieldnames is None:
        return []
    return [
        _linha_ci(linha)
        for linha in leitor
        if any(str(valor or "").strip() for valor in linha.values())
    ]


def _selecionar_csv(
    csvs: Mapping[str, bytes], marcador: str
) -> bytes | None:
    """Retorna o conteúdo do CSV cujo nome contém o marcador."""
    for nome, conteudo in csvs.items():
        if marcador in nome.lower():
            return conteudo
    return None


def _indexar_fundos(conteudo: bytes | None) -> dict[str, dict[str, object]]:
    """Indexa ``registro_fundo.csv`` por ID de registro e CNPJ do fundo."""
    if conteudo is None:
        return {}
    fundos: dict[str, dict[str, object]] = {}
    for linha in _ler_linhas(conteudo):
        identificador = _texto(linha, _ALIASES_ID_REGISTRO)
        if identificador:
            fundos.setdefault(f"id:{identificador}", linha)
        cnpj = normalizar_cnpj(_texto(linha, _ALIASES_CNPJ_FUNDO))
        if cnpj:
            fundos.setdefault(f"cnpj:{cnpj}", linha)
    return fundos


def _dado_classe_fundo(
    classe: Mapping[str, object],
    fundo: Mapping[str, object],
    aliases_classe: tuple[str, ...],
    aliases_fundo: tuple[str, ...] | None = None,
) -> str | None:
    """Prefere o valor da classe e cai para o fundo quando ausente."""
    valor = _texto(classe, aliases_classe)
    if valor is not None:
        return valor
    if aliases_fundo is None:
        return None
    return _texto(fundo, aliases_fundo)


def _montar_classe(
    classe: Mapping[str, object],
    fundo: Mapping[str, object],
    cnpj_classe: str,
) -> RegistroClasseCvm:
    """Monta o registro de classe a partir das linhas de classe e fundo."""
    cnpj_fundo = _texto(classe, _ALIASES_CNPJ_FUNDO) or _texto(
        fundo, _ALIASES_CNPJ_FUNDO
    )
    return RegistroClasseCvm(
        cnpj_classe=cnpj_classe,
        cnpj_fundo=normalizar_cnpj(cnpj_fundo) or None,
        nome_classe=_texto(classe, _ALIASES_NOME_CLASSE) or None,
        nome_fundo=_texto(fundo, _ALIASES_NOME_FUNDO) or None,
        tipo_classe=_dado_classe_fundo(
            classe, fundo, _ALIASES_TIPO, _ALIASES_TIPO
        ),
        situacao_classe=_texto(classe, _ALIASES_SITUACAO_CLASSE) or None,
        situacao_fundo=_texto(fundo, _ALIASES_SITUACAO_FUNDO) or None,
        administrador=_dado_classe_fundo(
            classe, fundo, _ALIASES_ADMINISTRADOR, _ALIASES_ADMINISTRADOR
        ),
        cnpj_administrador=normalizar_cnpj(
            _dado_classe_fundo(
                classe,
                fundo,
                _ALIASES_CNPJ_ADMINISTRADOR,
                _ALIASES_CNPJ_ADMINISTRADOR,
            )
        )
        or None,
        gestor=_dado_classe_fundo(
            classe, fundo, _ALIASES_GESTOR, _ALIASES_GESTOR
        ),
        cnpj_gestor=normalizar_cnpj(
            _dado_classe_fundo(
                classe, fundo, _ALIASES_CNPJ_GESTOR, _ALIASES_CNPJ_GESTOR
            )
        )
        or None,
        patrimonio_liquido=_decimal(
            _dado_classe_fundo(
                classe, fundo, _ALIASES_PATRIMONIO, _ALIASES_PATRIMONIO
            )
        ),
        data_patrimonio=parse_data(
            _dado_classe_fundo(
                classe,
                fundo,
                _ALIASES_DATA_PATRIMONIO,
                _ALIASES_DATA_PATRIMONIO,
            )
        ),
    )


def _fundo_da_classe(
    classe: Mapping[str, object],
    fundos: Mapping[str, dict[str, object]],
) -> dict[str, object]:
    """Localiza o registro do fundo da classe por ID ou, sem ele, por CNPJ."""
    identificador = _texto(classe, _ALIASES_ID_REGISTRO)
    if identificador:
        fundo = fundos.get(f"id:{identificador}")
        if fundo is not None:
            return fundo
    cnpj_fundo = normalizar_cnpj(_texto(classe, _ALIASES_CNPJ_FUNDO))
    if cnpj_fundo:
        fundo = fundos.get(f"cnpj:{cnpj_fundo}")
        if fundo is not None:
            return fundo
    return {}


def parse_registro_fundo(
    csvs: Mapping[str, bytes],
) -> dict[str, RegistroClasseCvm]:
    """Indexa as classes do registro CVM por CNPJ de classe normalizado."""
    fundos = _indexar_fundos(_selecionar_csv(csvs, "registro_fundo"))
    conteudo_classes = _selecionar_csv(csvs, "registro_classe")
    if conteudo_classes is None:
        return {}
    indice: dict[str, RegistroClasseCvm] = {}
    for classe in _ler_linhas(conteudo_classes):
        cnpj_classe = normalizar_cnpj(_texto(classe, _ALIASES_CNPJ_CLASSE))
        if not cnpj_classe:
            continue
        fundo = _fundo_da_classe(classe, fundos)
        registro = _montar_classe(classe, fundo, cnpj_classe)
        existente = indice.get(cnpj_classe)
        if existente is None or (registro.ativo and not existente.ativo):
            indice[cnpj_classe] = registro
    return indice


def parse_registro_classe(conteudo: bytes) -> dict[str, RegistroClasseCvm]:
    """Interpreta apenas o CSV de classes, sem o arquivo de fundos."""
    return parse_registro_fundo({"registro_classe.csv": conteudo})
