"""Modelo headless e casamento da busca nas árvores de notícias e documentos.

O snapshot representa cada linha da árvore com pai, ordem, rótulo, textos
inline e, quando for folha de arquivo, a referência ao texto extraído em cache.
O casamento roda fora da thread do Tk e devolve os iids correspondentes; o
cálculo de visibilidade inclui ancestrais e a subárvore de agrupamentos cujo
rótulo corresponder.
"""

from dataclasses import dataclass
from typing import Protocol

from flowscope.application.documentos.busca import ConsultaBusca
from flowscope.application.documentos.document_guidance import (
    conteudo_arvore_guidance,
)
from flowscope.domain.documents import DocumentoArquivo

__all__ = [
    "CasamentoBusca",
    "NoBusca",
    "calcular_visiveis",
    "capturar_nos_busca",
    "executar_busca_arvore",
]


class _ContextoCancelavel(Protocol):
    """Contrato mínimo do contexto de job usado pelo worker de busca."""

    def raise_if_cancelled(self: "_ContextoCancelavel") -> None:
        """Lança cancelamento quando o job foi interrompido."""
        ...


@dataclass(frozen=True)
class NoBusca:
    """Representação headless de um nó da árvore para a busca."""

    iid: str
    pai: str
    ordem: int
    rotulo: str
    grupo: bool = False
    aberto: bool = False
    textos: tuple[str, ...] = ()
    escopo: str | None = None
    chave: str | None = None


@dataclass(frozen=True)
class CasamentoBusca:
    """Resultado do casamento: nós correspondentes e grupos por rótulo."""

    correspondentes: frozenset[str] = frozenset()
    grupos_por_rotulo: frozenset[str] = frozenset()


def capturar_nos_busca(
    view: object,
    *,
    chave_arquivo: object = None,
) -> tuple[NoBusca, ...]:
    """Captura a estrutura completa da árvore a partir do widget e seus mapas."""
    tree = view.tree  # type: ignore[attr-defined]
    itens = getattr(view, "itens", {}) or {}
    grupos = getattr(view, "grupos", {}) or {}
    guidances = getattr(view, "guidances", {}) or {}
    por_caminho = getattr(view, "por_caminho", {}) or {}
    derivar = chave_arquivo if callable(chave_arquivo) else None
    nos: list[NoBusca] = []

    def _visitar(pai: str) -> None:
        for ordem, iid in enumerate(tree.get_children(pai)):
            rotulo = str(tree.item(iid, "text"))
            aberto = bool(tree.item(iid, "open"))
            no = _montar_no(
                iid,
                pai,
                ordem,
                rotulo,
                aberto,
                itens,
                grupos,
                guidances,
                por_caminho,
                derivar,
            )
            nos.append(no)
            _visitar(iid)

    _visitar("")
    return tuple(nos)


def _montar_no(
    iid: str,
    pai: str,
    ordem: int,
    rotulo: str,
    aberto: bool,
    itens: dict,
    grupos: dict,
    guidances: dict,
    por_caminho: dict,
    derivar: object,
) -> NoBusca:
    """Monta o snapshot de um iid conforme o mapa de conteúdo que o contém."""
    arquivo = itens.get(iid)
    if arquivo is not None:
        return _no_arquivo(iid, pai, ordem, rotulo, aberto, arquivo, derivar)
    entrada = guidances.get(iid)
    if entrada is not None:
        return NoBusca(
            iid=iid,
            pai=pai,
            ordem=ordem,
            rotulo=rotulo,
            aberto=aberto,
            textos=_textos_guidance(entrada, por_caminho),
        )
    grupo = grupos.get(iid)
    textos = ()
    if grupo is not None and getattr(grupo, "texto", None):
        textos = (str(grupo.texto),)
    return NoBusca(
        iid=iid,
        pai=pai,
        ordem=ordem,
        rotulo=rotulo,
        grupo=True,
        aberto=aberto,
        textos=textos,
    )


def _no_arquivo(
    iid: str,
    pai: str,
    ordem: int,
    rotulo: str,
    aberto: bool,
    arquivo: DocumentoArquivo,
    derivar: object,
) -> NoBusca:
    """Monta o snapshot de uma folha de arquivo com resumos e chave de texto."""
    textos = tuple(
        texto
        for texto in (arquivo.short_summary, arquivo.long_summary)
        if isinstance(texto, str) and texto
    )
    return NoBusca(
        iid=iid,
        pai=pai,
        ordem=ordem,
        rotulo=rotulo,
        aberto=aberto,
        textos=textos,
        escopo=arquivo.ticker,
        chave=_chave_do_arquivo(arquivo, derivar),
    )


def _chave_do_arquivo(arquivo: DocumentoArquivo, derivar: object) -> str:
    """Deriva a chave do texto do arquivo, com fallback para o nome."""
    if callable(derivar):
        try:
            return str(derivar(arquivo))
        except (TypeError, ValueError):
            pass
    return arquivo.nome


def _textos_guidance(entrada: object, por_caminho: dict) -> tuple[str, ...]:
    """Retorna o conteúdo pesquisável de uma folha de guidance."""
    textos = [str(getattr(entrada, "texto", "") or "")]
    try:
        textos.append(
            conteudo_arvore_guidance(entrada, por_caminho)  # type: ignore[arg-type]
        )
    except (AttributeError, TypeError, ValueError):
        pass
    return tuple(texto for texto in dict.fromkeys(textos) if texto)


def calcular_visiveis(
    nos: tuple[NoBusca, ...] | list[NoBusca],
    casamento: CasamentoBusca,
) -> frozenset[str]:
    """Calcula os iids visíveis, incluindo ancestrais e subárvores de grupos."""
    if not casamento.correspondentes:
        return frozenset()
    por_iid = {no.iid: no for no in nos}
    filhos: dict[str, list[str]] = {}
    for no in nos:
        filhos.setdefault(no.pai, []).append(no.iid)
    visiveis = set(casamento.correspondentes)
    for iid in casamento.grupos_por_rotulo:
        _incluir_descendentes(iid, filhos, visiveis)
    for iid in list(visiveis):
        _incluir_ancestrais(iid, por_iid, visiveis)
    return frozenset(visiveis)


def _incluir_descendentes(
    iid: str, filhos: dict[str, list[str]], visiveis: set[str]
) -> None:
    """Inclui todos os descendentes do nó na árvore."""
    for filho in filhos.get(iid, ()):
        visiveis.add(filho)
        _incluir_descendentes(filho, filhos, visiveis)


def _incluir_ancestrais(
    iid: str, por_iid: dict[str, NoBusca], visiveis: set[str]
) -> None:
    """Inclui os ancestrais do nó como caminho até a raiz."""
    atual = por_iid.get(iid)
    while atual is not None and atual.pai:
        visiveis.add(atual.pai)
        atual = por_iid.get(atual.pai)


class _LeitorTextos:
    """Lê textos extraídos em cache em massa por escopo, com fallback pontual."""

    def __init__(self: "_LeitorTextos", store: object) -> None:
        self._store = store
        self._mapas: dict[str, dict[str, str]] = {}
        self._sem_lote: set[str] = set()

    def obter(self: "_LeitorTextos", escopo: str, chave: str) -> str | None:
        """Retorna o texto do escopo/chave, sem acionar extração."""
        mapa = self._mapa(escopo)
        if mapa is not None:
            valor = mapa.get(chave)
            return valor if isinstance(valor, str) else None
        obter = getattr(self._store, "obter", None)
        if not callable(obter):
            return None
        try:
            valor = obter(escopo, chave)
        except Exception:
            return None
        return valor if isinstance(valor, str) else None

    def _mapa(self: "_LeitorTextos", escopo: str) -> dict[str, str] | None:
        if escopo in self._mapas:
            return self._mapas[escopo]
        if escopo in self._sem_lote:
            return None
        textos = getattr(self._store, "textos", None)
        if not callable(textos):
            self._sem_lote.add(escopo)
            return None
        try:
            dados = textos(escopo)
        except Exception:
            self._sem_lote.add(escopo)
            return None
        if not isinstance(dados, dict):
            self._sem_lote.add(escopo)
            return None
        mapa = {
            str(chave): valor
            for chave, valor in dados.items()
            if isinstance(valor, str)
        }
        self._mapas[escopo] = mapa
        return mapa


def executar_busca_arvore(
    consulta: ConsultaBusca,
    nos: tuple[NoBusca, ...] | list[NoBusca],
    store: object,
    *,
    ctx: _ContextoCancelavel | None = None,
) -> CasamentoBusca:
    """Casa a consulta nos nós e no cache de textos, respeitando cancelamento."""
    leitor = _LeitorTextos(store)
    correspondentes: set[str] = set()
    grupos_rotulo: set[str] = set()
    for no in nos:
        if ctx is not None:
            ctx.raise_if_cancelled()
        casa, grupo_rotulo = _casa_no(consulta, no, leitor)
        if casa:
            correspondentes.add(no.iid)
        if grupo_rotulo:
            grupos_rotulo.add(no.iid)
    return CasamentoBusca(
        correspondentes=frozenset(correspondentes),
        grupos_por_rotulo=frozenset(grupos_rotulo),
    )


def _casa_no(
    consulta: ConsultaBusca, no: NoBusca, leitor: _LeitorTextos
) -> tuple[bool, bool]:
    """Casa um nó e informa se o casamento foi pelo rótulo de grupo."""
    rotulo_casa = consulta.corresponde(no.rotulo)
    if rotulo_casa or _casa_textos(consulta, no.textos):
        return True, rotulo_casa and no.grupo
    if no.escopo and no.chave:
        texto = leitor.obter(no.escopo, no.chave)
        if texto is not None and consulta.corresponde(texto):
            return True, False
    return False, False


def _casa_textos(
    consulta: ConsultaBusca, textos: tuple[str, ...]
) -> bool:
    """Indica se algum texto inline casa com a consulta."""
    return any(consulta.corresponde(texto) for texto in textos)
