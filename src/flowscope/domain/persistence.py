"""Constantes de domínio das etapas de persistência local."""

from __future__ import annotations

#: Domínio de cutover das observações fundamentalistas.
DOMINIO_FUNDAMENTOS = "fundamentos"

#: Domínio de cutover dos snapshots de direitos e obrigações.
DOMINIO_DIREITOS_OBRIGACOES = "direitos_obrigacoes"

#: Fontes de alias de identidade criadas pelos importadores de fundamentos.
FONTE_ALIAS_FUNDAMENTOS = "FUNDAMENTOS"

#: Fontes de alias de identidade criadas pelos importadores de direitos.
FONTE_ALIAS_DIREITOS_OBRIGACOES = "DIREITOS_OBRIGACOES"

#: Domínio de cutover dos resultados dos motores analíticos.
DOMINIO_MOTORES_ANALITICOS = "motores_analiticos"

#: Fonte de alias de identidade criada pelos importadores de resultados.
FONTE_ALIAS_MOTORES_ANALITICOS = "MOTORES_ANALITICOS"

#: Domínio de cutover de documentos, notícias, textos, resumos e avaliações.
DOMINIO_DOCUMENTOS_NOTICIAS = "documentos_noticias"

#: Fonte de alias de identidade criada pelos importadores de documentos/notícias.
FONTE_ALIAS_DOCUMENTOS_NOTICIAS = "DOCUMENTOS_NOTICIAS"

#: Domínio de cutover do mapa mental corrente por ticker.
DOMINIO_MAPA_MENTAL = "mapa_mental"

#: Fonte de alias de identidade criada pelo domínio do mapa mental.
FONTE_ALIAS_MAPA_MENTAL = "MAPA_MENTAL"

#: Domínio de cutover das avaliações qualitativas estruturadas.
DOMINIO_AVALIACOES_QUALITATIVAS = "avaliacoes_qualitativas"

#: Fonte de alias de identidade criada pelo domínio das qualitativas.
FONTE_ALIAS_AVALIACAO_QUALITATIVA = "AVALIACAO_QUALITATIVA"

#: Domínio de cutover do snapshot e cache de Performance.
DOMINIO_PERFORMANCE = "performance"

#: Domínio de cutover do calendário de feriados.
DOMINIO_CALENDARIO = "calendario"

#: Domínio de cutover dos metadados de frescor dos caches.
DOMINIO_CACHE_METADADOS = "cache_metadados"


__all__ = [
    "DOMINIO_AVALIACOES_QUALITATIVAS",
    "DOMINIO_CACHE_METADADOS",
    "DOMINIO_CALENDARIO",
    "DOMINIO_DIREITOS_OBRIGACOES",
    "DOMINIO_DOCUMENTOS_NOTICIAS",
    "DOMINIO_FUNDAMENTOS",
    "DOMINIO_MAPA_MENTAL",
    "DOMINIO_MOTORES_ANALITICOS",
    "DOMINIO_PERFORMANCE",
    "FONTE_ALIAS_AVALIACAO_QUALITATIVA",
    "FONTE_ALIAS_DIREITOS_OBRIGACOES",
    "FONTE_ALIAS_DOCUMENTOS_NOTICIAS",
    "FONTE_ALIAS_FUNDAMENTOS",
    "FONTE_ALIAS_MAPA_MENTAL",
    "FONTE_ALIAS_MOTORES_ANALITICOS",
]
