"""Entidades imutáveis do mapa mental de conhecimento de um ticker."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class GrupoMapa(str, Enum):
    """Agrupamentos padronizados do mapa mental."""

    EMPRESA_E_CONTEXTO = "empresa-e-contexto"
    FATOS_RELEVANTES = "fatos-relevantes"
    FATOS_ACESSORIOS = "fatos-acessorios"
    OPORTUNIDADES = "oportunidades"
    RISCOS_E_AMEACAS = "riscos-e-ameacas"
    RELACOES_COM_ENTIDADES = "relacoes-com-entidades"
    QUESTOES_EM_ABERTO = "questoes-em-aberto"
    PERSPECTIVAS_FUTURAS = "perspectivas-futuras"
    ANALISE_SWOT = "analise-swot"

    @classmethod
    def valores(cls: type[GrupoMapa]) -> tuple[GrupoMapa, ...]:
        """Retorna os grupos na ordem canônica de exibição."""
        return tuple(cls)


class Classificacao(str, Enum):
    """Classificação epistemológica de um elemento ou resposta."""

    FATO_DOCUMENTADO = "fato_documentado"
    DECLARACAO = "declaracao"
    INTERPRETACAO = "interpretacao"
    INFERENCIA = "inferencia"
    HIPOTESE = "hipotese"
    EXPECTATIVA = "expectativa"
    NAO_CONFIRMADO = "nao_confirmado"


class Certeza(str, Enum):
    """Grau de certeza de uma resposta ou relação."""

    CONFIRMADA = "confirmada"
    PROVAVEL = "provavel"
    HIPOTETICA = "hipotetica"


class Materialidade(str, Enum):
    """Relevância financeira/estratégica de um elemento."""

    ALTA = "alta"
    MEDIA = "media"
    BAIXA = "baixa"


class Horizonte(str, Enum):
    """Horizonte temporal de um elemento."""

    IMEDIATO = "imediato"
    MEDIO_PRAZO = "medio_prazo"
    ESTRUTURAL = "estrutural"


class TipoRelacao(str, Enum):
    """Natureza da relação transversal entre elementos."""

    CAUSAL = "causal"
    INFLUENCIA = "influencia"
    DEPENDENCIA = "dependencia"
    CONTRADICAO = "contradicao"
    CORRELACAO = "correlacao"
    ASSOCIACAO = "associacao"


ROTULOS_GRUPO: dict[GrupoMapa, str] = {
    GrupoMapa.EMPRESA_E_CONTEXTO: "Empresa e contexto",
    GrupoMapa.FATOS_RELEVANTES: "Fatos relevantes",
    GrupoMapa.FATOS_ACESSORIOS: "Fatos acessórios",
    GrupoMapa.OPORTUNIDADES: "Oportunidades",
    GrupoMapa.RISCOS_E_AMEACAS: "Riscos e ameaças",
    GrupoMapa.RELACOES_COM_ENTIDADES: "Relações com entidades",
    GrupoMapa.QUESTOES_EM_ABERTO: "Questões em aberto",
    GrupoMapa.PERSPECTIVAS_FUTURAS: "Perspectivas futuras",
    GrupoMapa.ANALISE_SWOT: "Análise SWOT",
}


def rotulo_grupo(grupo: GrupoMapa) -> str:
    """Retorna o rótulo de exibição de um grupo."""
    return ROTULOS_GRUPO[grupo]


@dataclass(frozen=True)
class Evidencia:
    """Referência rastreável a uma fonte documental ou notícia."""

    id_fonte: str
    tipo_fonte: str = "documento"
    titulo: str = ""
    caminho_ou_url: str = ""
    data: str = ""
    trecho: str = ""


@dataclass(frozen=True)
class FonteMapa:
    """Fonte processada e persistida no mapa."""

    chave: str
    tipo: str
    titulo: str
    caminho: str
    data: str
    hash: str
    processado_em: str = ""


@dataclass(frozen=True)
class TriagemNoticia:
    """Decisão cacheada de relevância de uma notícia para um ticker."""

    hash_noticia: str
    relevante: bool
    motivo: str = ""
    triado_em: str = ""
    prompt_version: str = ""
    modelo: str = ""


@dataclass(frozen=True)
class UnidadeInvestigacao:
    """Pergunta e resposta fundamentada sobre uma fonte."""

    id_fonte: str
    hash_fonte: str
    pergunta: str
    resposta: str
    classificacao: Classificacao = Classificacao.INTERPRETACAO
    certeza: Certeza = Certeza.PROVAVEL
    evidencias: tuple[Evidencia, ...] = field(default_factory=tuple)
    lacunas: tuple[str, ...] = field(default_factory=tuple)
    novas_perguntas: tuple[str, ...] = field(default_factory=tuple)
    rodada: int = 1
    id: str = ""


@dataclass(frozen=True)
class ElementoMapa:
    """Elemento estruturado do mapa mental."""

    id: str
    grupo: GrupoMapa
    titulo: str
    texto: str
    classificacao: Classificacao = Classificacao.INTERPRETACAO
    confianca: float = 0.5
    materialidade: Materialidade = Materialidade.MEDIA
    horizonte: Horizonte = Horizonte.MEDIO_PRAZO
    subgrupo: str = ""
    evidencias: tuple[Evidencia, ...] = field(default_factory=tuple)
    premissas: tuple[str, ...] = field(default_factory=tuple)
    condicoes_invalidacao: tuple[str, ...] = field(default_factory=tuple)
    tags: tuple[str, ...] = field(default_factory=tuple)
    atualizado_em: str = ""


@dataclass(frozen=True)
class RelacaoMapa:
    """Relação transversal entre dois elementos do mapa."""

    id: str
    origem_id: str
    destino_id: str
    tipo: TipoRelacao = TipoRelacao.ASSOCIACAO
    sentido: str = ""
    descricao: str = ""
    certeza: Certeza = Certeza.HIPOTETICA
    evidencias: tuple[Evidencia, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class EvolucaoMapa:
    """Registro de mudança de entendimento entre versões do mapa."""

    data: str
    elemento_id: str
    interpretacao_anterior: str
    nova_evidencia: str
    motivo: str


@dataclass(frozen=True)
class MapaMental:
    """Mapa mental consolidado de um ticker."""

    ticker: str
    schema_version: int = 1
    prompt_version: str = "1"
    modelo: str = ""
    criado_em: str = ""
    atualizado_em: str = ""
    fontes: tuple[FonteMapa, ...] = field(default_factory=tuple)
    triagem_noticias: tuple[TriagemNoticia, ...] = field(default_factory=tuple)
    investigacao: tuple[UnidadeInvestigacao, ...] = field(default_factory=tuple)
    elementos: tuple[ElementoMapa, ...] = field(default_factory=tuple)
    relacoes: tuple[RelacaoMapa, ...] = field(default_factory=tuple)
    questoes_abertas: tuple[str, ...] = field(default_factory=tuple)
    evolucao: tuple[EvolucaoMapa, ...] = field(default_factory=tuple)

    @property
    def fontes_por_chave(self: MapaMental) -> dict[str, FonteMapa]:
        """Retorna um índice das fontes processadas por chave."""
        return {fonte.chave: fonte for fonte in self.fontes}

    @property
    def triagem_por_hash(self: MapaMental) -> dict[str, TriagemNoticia]:
        """Retorna um índice das triagens de notícias por hash de conteúdo."""
        return {item.hash_noticia: item for item in self.triagem_noticias}

    def elementos_do_grupo(
        self: MapaMental, grupo: GrupoMapa
    ) -> tuple[ElementoMapa, ...]:
        """Retorna os elementos de um grupo na ordem canônica."""
        return tuple(
            item for item in self.elementos if item.grupo is grupo
        )
