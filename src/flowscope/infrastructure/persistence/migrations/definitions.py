"""Migrações de schema da fundação de persistência local.

A versão do schema é independente de versões de parser, algoritmo e perfil.
Estas migrações criam apenas tabelas de infraestrutura; nenhuma tabela de
domínio é adicionada nesta etapa.
"""

from __future__ import annotations

from flowscope.infrastructure.persistence.migrations.runner import Migration

MIGRATION_IMPORT_CONTROL = Migration(
    id="0001_import_control",
    version=1,
    description="Cria tabelas de controle import_runs e import_items",
    sql="""
CREATE TABLE import_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    domain TEXT NOT NULL,
    dataset TEXT NOT NULL,
    source TEXT NOT NULL,
    data_type TEXT NOT NULL,
    period_start TEXT,
    period_end TEXT,
    status TEXT NOT NULL,
    records_read INTEGER NOT NULL DEFAULT 0,
    records_inserted INTEGER NOT NULL DEFAULT 0,
    records_updated INTEGER NOT NULL DEFAULT 0,
    records_ignored INTEGER NOT NULL DEFAULT 0,
    records_inconsistent INTEGER NOT NULL DEFAULT 0,
    checkpoint TEXT,
    inconsistencies_json TEXT NOT NULL DEFAULT '[]',
    error_message TEXT,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    app_version TEXT NOT NULL
);
CREATE TABLE import_items (
    domain TEXT NOT NULL,
    dataset TEXT NOT NULL,
    natural_key TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    run_id INTEGER,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (domain, dataset, natural_key),
    FOREIGN KEY (run_id) REFERENCES import_runs(id) ON DELETE SET NULL
);
""",
)

MIGRATION_CUTOVER_STATE = Migration(
    id="0002_cutover_state",
    version=2,
    description="Cria estado explícito de cutover por domínio",
    sql="""
CREATE TABLE cutover_state (
    domain TEXT PRIMARY KEY,
    legacy_source TEXT NOT NULL,
    active_source TEXT NOT NULL DEFAULT 'legacy',
    equivalence_validated INTEGER NOT NULL DEFAULT 0,
    backup_path TEXT,
    updated_at TEXT NOT NULL
);
""",
)


MIGRATION_MARKET_INSTRUMENTS = Migration(
    id="0003_market_instruments",
    version=3,
    description="Cria registro de instrumentos e aliases com vigência",
    sql="""
CREATE TABLE instrumento (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    categoria TEXT,
    mercado TEXT,
    criado_em TEXT NOT NULL,
    atualizado_em TEXT NOT NULL
);
CREATE TABLE instrumento_alias (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    instrumento_id INTEGER NOT NULL REFERENCES instrumento(id) ON DELETE CASCADE,
    tipo TEXT NOT NULL,
    valor TEXT NOT NULL,
    fonte TEXT NOT NULL,
    observado_em TEXT NOT NULL,
    vigente_desde TEXT,
    vigente_ate TEXT,
    criado_em TEXT NOT NULL
);
CREATE UNIQUE INDEX ux_instrumento_alias_ativo
    ON instrumento_alias(tipo, valor) WHERE vigente_ate IS NULL;
CREATE INDEX ix_instrumento_alias_instrumento
    ON instrumento_alias(instrumento_id, tipo);
CREATE INDEX ix_instrumento_alias_valor
    ON instrumento_alias(tipo, valor);
""",
)

MIGRATION_MARKET_QUOTES = Migration(
    id="0004_market_quotes",
    version=4,
    description="Cria proveniência de arquivos B3 e cotações diárias normalizadas",
    sql="""
CREATE TABLE arquivo_mercado_b3 (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    data_pregao TEXT NOT NULL,
    caminho_relativo TEXT NOT NULL,
    hash_sha256 TEXT NOT NULL,
    import_run_id INTEGER REFERENCES import_runs(id) ON DELETE SET NULL,
    processado_em TEXT NOT NULL,
    divergencia INTEGER NOT NULL DEFAULT 0,
    UNIQUE(data_pregao, hash_sha256)
);
CREATE INDEX ix_arquivo_mercado_b3_data
    ON arquivo_mercado_b3(data_pregao);
CREATE TABLE cotacao_diaria (
    instrumento_id INTEGER NOT NULL REFERENCES instrumento(id),
    data_pregao TEXT NOT NULL,
    segmento TEXT NOT NULL,
    preco_minimo INTEGER NOT NULL,
    preco_maximo INTEGER NOT NULL,
    preco_medio INTEGER NOT NULL,
    preco_ultimo INTEGER NOT NULL,
    qtd_negocios INTEGER NOT NULL,
    volume_financeiro INTEGER NOT NULL,
    qtd_instrumentos INTEGER NOT NULL,
    arquivo_id INTEGER REFERENCES arquivo_mercado_b3(id) ON DELETE SET NULL,
    atualizado_em TEXT NOT NULL,
    PRIMARY KEY (instrumento_id, data_pregao, segmento)
);
CREATE INDEX ix_cotacao_diaria_data
    ON cotacao_diaria(data_pregao);
""",
)

MIGRATION_MARKET_SNAPSHOTS = Migration(
    id="0005_market_snapshots",
    version=5,
    description="Cria snapshots de carteira/listagem, fechamentos e short interest",
    sql="""
CREATE TABLE indice_carteira_snapshot (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    indice TEXT NOT NULL,
    observado_em TEXT NOT NULL,
    data_referencia TEXT,
    hash_conteudo TEXT NOT NULL,
    criado_em TEXT NOT NULL
);
CREATE INDEX ix_indice_carteira_snapshot_indice
    ON indice_carteira_snapshot(indice, observado_em, id);
CREATE TABLE indice_carteira_item (
    snapshot_id INTEGER NOT NULL
        REFERENCES indice_carteira_snapshot(id) ON DELETE CASCADE,
    instrumento_id INTEGER NOT NULL REFERENCES instrumento(id),
    ticker TEXT NOT NULL,
    ordem INTEGER NOT NULL,
    qtd_teorica INTEGER,
    participacao TEXT,
    PRIMARY KEY (snapshot_id, ticker)
);
CREATE TABLE listagem_fundos_snapshot (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tipo_fundo TEXT NOT NULL,
    total_records INTEGER NOT NULL,
    completa INTEGER NOT NULL,
    observado_em TEXT NOT NULL,
    hash_conteudo TEXT NOT NULL,
    criado_em TEXT NOT NULL
);
CREATE INDEX ix_listagem_fundos_snapshot_tipo
    ON listagem_fundos_snapshot(tipo_fundo, completa, observado_em, id);
CREATE TABLE listagem_fundos_item (
    snapshot_id INTEGER NOT NULL
        REFERENCES listagem_fundos_snapshot(id) ON DELETE CASCADE,
    instrumento_id INTEGER NOT NULL REFERENCES instrumento(id),
    ordem INTEGER NOT NULL,
    acronym TEXT NOT NULL,
    id_primario TEXT,
    fund_name TEXT,
    trading_name TEXT,
    PRIMARY KEY (snapshot_id, ordem)
);
CREATE TABLE indice_fechamento (
    indice TEXT NOT NULL,
    data TEXT NOT NULL,
    fechamento INTEGER NOT NULL,
    atualizado_em TEXT NOT NULL,
    PRIMARY KEY (indice, data)
);
CREATE TABLE short_interest (
    instrumento_id INTEGER NOT NULL REFERENCES instrumento(id),
    data_referencia TEXT NOT NULL,
    acoes_alugadas INTEGER NOT NULL,
    isin TEXT,
    empresa TEXT,
    tipo TEXT,
    mercado TEXT,
    fonte TEXT NOT NULL,
    atualizado_em TEXT NOT NULL,
    PRIMARY KEY (instrumento_id, data_referencia)
);
CREATE INDEX ix_short_interest_data
    ON short_interest(data_referencia);
""",
)

MIGRATION_MARKET_PROVENTOS = Migration(
    id="0006_market_proventos",
    version=6,
    description="Cria proventos estruturados e evidências documentais",
    sql="""
CREATE TABLE provento (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    instrumento_id INTEGER NOT NULL REFERENCES instrumento(id),
    chave_natural TEXT NOT NULL UNIQUE,
    hash_conteudo TEXT NOT NULL,
    tipo TEXT NOT NULL,
    data_base TEXT,
    data_pagamento TEXT,
    data_informacao TEXT,
    valor_por_unidade TEXT NOT NULL,
    valor_por_unidade_literal TEXT NOT NULL,
    periodo_referencia TEXT NOT NULL DEFAULT '',
    isento_ir INTEGER NOT NULL DEFAULT 0,
    ano_referencia INTEGER,
    nota_isencao TEXT,
    codigo_isin TEXT,
    codigo_negociacao TEXT,
    entidade_nome TEXT,
    entidade_cnpj TEXT,
    entidade_nome_administrador TEXT,
    entidade_cnpj_administrador TEXT,
    entidade_responsavel TEXT,
    entidade_telefone TEXT,
    fonte_principal TEXT NOT NULL,
    prioridade INTEGER NOT NULL,
    criado_em TEXT NOT NULL,
    atualizado_em TEXT NOT NULL
);
CREATE INDEX ix_provento_instrumento
    ON provento(instrumento_id, tipo, data_base);
CREATE TABLE provento_evidencia (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    provento_id INTEGER NOT NULL REFERENCES provento(id) ON DELETE CASCADE,
    fonte TEXT NOT NULL,
    prioridade INTEGER NOT NULL,
    documento_relativo TEXT,
    documento_id TEXT,
    url TEXT,
    extraido_em TEXT NOT NULL
);
CREATE INDEX ix_provento_evidencia_provento
    ON provento_evidencia(provento_id);
""",
)


MIGRATION_FUNDAMENTAL_OBSERVATIONS = Migration(
    id="0007_fundamental_observations",
    version=7,
    description="Cria observações fundamentalistas com projeção tipada e payload",
    sql="""
CREATE TABLE fundamento_observacao (
    instrumento_id INTEGER NOT NULL REFERENCES instrumento(id),
    data TEXT NOT NULL,
    data_referencia TEXT,
    schema_version INTEGER NOT NULL,
    completa INTEGER NOT NULL,
    parser_version TEXT,
    fetched_at TEXT,
    tipo_ativo TEXT,
    sub_tipo TEXT,
    fonte_classificacao TEXT,
    cotacao INTEGER,
    vp_cota TEXT,
    p_vp TEXT,
    p_l TEXT,
    dividendos_12m_por_cota TEXT,
    dividend_yield TEXT,
    ultimo_dividendo_valor TEXT,
    ffo_yield TEXT,
    p_ffo TEXT,
    ffo_12m TEXT,
    ffo_3m TEXT,
    lpa INTEGER,
    roe TEXT,
    roic TEXT,
    receita INTEGER,
    lucro_liquido INTEGER,
    ebit INTEGER,
    patrimonio INTEGER,
    cotas INTEGER,
    cotistas INTEGER,
    cap_rate TEXT,
    vacancia_media TEXT,
    qtd_imoveis INTEGER,
    shorts_pct TEXT,
    payload_json TEXT NOT NULL,
    PRIMARY KEY (instrumento_id, data)
);
CREATE INDEX ix_fundamento_observacao_data
    ON fundamento_observacao(data);
CREATE INDEX ix_fundamento_observacao_instrumento
    ON fundamento_observacao(instrumento_id);
""",
)

MIGRATION_RIGHTS_SNAPSHOTS = Migration(
    id="0008_direitos_obrigacoes_snapshots",
    version=8,
    description="Cria snapshots correntes de direitos e obrigações por instrumento",
    sql="""
CREATE TABLE direitos_obrigacoes_snapshot (
    instrumento_id INTEGER PRIMARY KEY REFERENCES instrumento(id),
    parser_version TEXT,
    data_referencia TEXT,
    adquirido_em TEXT,
    assinatura TEXT,
    cnpj TEXT,
    tipo_ativo TEXT,
    payload_json TEXT NOT NULL,
    atualizado_em TEXT NOT NULL
);
CREATE INDEX ix_direitos_obrigacoes_snapshot_assinatura
    ON direitos_obrigacoes_snapshot(assinatura);
""",
)


MIGRATION_ANALYTICS_SNAPSHOTS = Migration(
    id="0009_analytics_snapshots",
    version=9,
    description="Cria snapshots analíticos imutáveis endereçados por hash",
    sql="""
CREATE TABLE snapshot_analitico (
    hash TEXT PRIMARY KEY,
    tipo TEXT NOT NULL,
    schema_version TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    criado_em TEXT NOT NULL
);
CREATE INDEX ix_snapshot_analitico_tipo
    ON snapshot_analitico(tipo);
CREATE TRIGGER trg_snapshot_analitico_sem_update
BEFORE UPDATE ON snapshot_analitico
BEGIN
    SELECT RAISE(ABORT, 'snapshot_analitico é imutável');
END;
CREATE TRIGGER trg_snapshot_analitico_sem_delete
BEFORE DELETE ON snapshot_analitico
BEGIN
    SELECT RAISE(ABORT, 'snapshot_analitico é imutável');
END;
""",
)

MIGRATION_ANALYTICS_RESULTS = Migration(
    id="0010_analytics_results",
    version=10,
    description="Cria histórico append-only de resultados dos motores analíticos",
    sql="""
CREATE TABLE analise_resultado (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    instrumento_id INTEGER NOT NULL REFERENCES instrumento(id),
    ticker_observado TEXT NOT NULL,
    tipo_analise TEXT NOT NULL CHECK (
        tipo_analise IN ('graham_buffett', 'gb_simple', 'tecnica', 'relativa')
    ),
    perfil TEXT NOT NULL,
    versao_algoritmo TEXT NOT NULL,
    data_referencia TEXT,
    fingerprint_entradas TEXT,
    status TEXT NOT NULL,
    schema_version TEXT NOT NULL,
    origem TEXT NOT NULL CHECK (origem IN ('calculo', 'importado')),
    preco_referencia INTEGER,
    payload_json TEXT NOT NULL,
    executado_em TEXT,
    created_at TEXT NOT NULL,
    snapshot_hash TEXT REFERENCES snapshot_analitico(hash)
);
CREATE INDEX ix_analise_resultado_identidade
    ON analise_resultado(
        instrumento_id, tipo_analise, perfil, versao_algoritmo, data_referencia
    );
CREATE INDEX ix_analise_resultado_ticker
    ON analise_resultado(ticker_observado, tipo_analise, perfil);
CREATE INDEX ix_analise_resultado_fingerprint
    ON analise_resultado(fingerprint_entradas);
CREATE INDEX ix_analise_resultado_snapshot
    ON analise_resultado(snapshot_hash);
CREATE TRIGGER trg_analise_resultado_sem_update
BEFORE UPDATE ON analise_resultado
BEGIN
    SELECT RAISE(ABORT, 'analise_resultado é append-only');
END;
CREATE TRIGGER trg_analise_resultado_sem_delete
BEFORE DELETE ON analise_resultado
BEGIN
    SELECT RAISE(ABORT, 'analise_resultado é append-only');
END;
""",
)


MIGRATION_DOCUMENTS_NEWS = Migration(
    id="0011_documentos_noticias",
    version=11,
    description="Cria tabelas canônicas de documentos, notícias, textos, resumos, hashes, URLs, guidance e inferências",
    sql="""
CREATE TABLE documento (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    escopo TEXT NOT NULL,
    chave_estavel TEXT NOT NULL,
    tipo TEXT NOT NULL CHECK (tipo IN ('documento', 'noticia')),
    ticker TEXT,
    secao TEXT,
    fonte TEXT,
    categoria TEXT,
    ano INTEGER,
    mes INTEGER,
    tipo_arquivo TEXT,
    url TEXT,
    titulo TEXT,
    data_publicacao TEXT,
    instrumento_id INTEGER REFERENCES instrumento(id),
    criado_em TEXT NOT NULL,
    atualizado_em TEXT NOT NULL,
    UNIQUE (escopo, chave_estavel)
);
CREATE INDEX ix_documento_ticker ON documento(ticker, ano, mes, categoria);
CREATE INDEX ix_documento_escopo ON documento(escopo);
CREATE INDEX ix_documento_secao ON documento(secao);
CREATE INDEX ix_documento_instrumento ON documento(instrumento_id);
CREATE TABLE documento_conteudo (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    documento_id INTEGER NOT NULL REFERENCES documento(id) ON DELETE CASCADE,
    hash_sha256 TEXT NOT NULL,
    tamanho INTEGER,
    origem TEXT,
    registrado_em TEXT NOT NULL,
    UNIQUE (documento_id, hash_sha256)
);
CREATE INDEX ix_documento_conteudo_hash
    ON documento_conteudo(hash_sha256);
CREATE TABLE documento_texto (
    documento_id INTEGER PRIMARY KEY REFERENCES documento(id) ON DELETE CASCADE,
    texto TEXT,
    hash_origem TEXT,
    atualizado_em TEXT NOT NULL
);
CREATE TABLE documento_resumo (
    documento_id INTEGER PRIMARY KEY REFERENCES documento(id) ON DELETE CASCADE,
    short_summary TEXT NOT NULL DEFAULT '',
    long_summary TEXT NOT NULL DEFAULT '',
    atualizado_em TEXT NOT NULL
);
CREATE TABLE documento_hash_registro (
    escopo TEXT NOT NULL,
    hash_sha256 TEXT NOT NULL,
    caminho_relativo TEXT NOT NULL,
    documento_id INTEGER REFERENCES documento(id) ON DELETE SET NULL,
    criado_em TEXT NOT NULL,
    PRIMARY KEY (escopo, hash_sha256)
);
CREATE INDEX ix_documento_hash_registro_caminho
    ON documento_hash_registro(escopo, caminho_relativo);
CREATE TABLE documento_url_registro (
    escopo TEXT NOT NULL,
    url TEXT NOT NULL,
    caminho_relativo TEXT NOT NULL,
    documento_id INTEGER REFERENCES documento(id) ON DELETE SET NULL,
    criado_em TEXT NOT NULL,
    PRIMARY KEY (escopo, url)
);
CREATE INDEX ix_documento_url_registro_caminho
    ON documento_url_registro(escopo, caminho_relativo);
CREATE TABLE noticias_indice_marcador (
    chave TEXT PRIMARY KEY,
    valor TEXT NOT NULL,
    atualizado_em TEXT NOT NULL
);
CREATE TABLE guidance_avaliacao (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ticker TEXT NOT NULL,
    chave_rg TEXT NOT NULL,
    documento_id INTEGER REFERENCES documento(id) ON DELETE SET NULL,
    metodo TEXT NOT NULL,
    data_relatorio TEXT NOT NULL,
    caminho_pdf TEXT,
    valor_min TEXT,
    valor_max TEXT,
    periodo TEXT,
    guidance_presente INTEGER NOT NULL DEFAULT 0,
    avaliado_em TEXT,
    prompt_version TEXT,
    modelo TEXT,
    origem TEXT NOT NULL DEFAULT 'legado',
    criado_em TEXT NOT NULL,
    atualizado_em TEXT NOT NULL,
    UNIQUE (ticker, chave_rg)
);
CREATE INDEX ix_guidance_avaliacao_documento
    ON guidance_avaliacao(documento_id);
CREATE TABLE direitos_obrigacoes_inferencia (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ticker TEXT NOT NULL,
    documento_id INTEGER REFERENCES documento(id) ON DELETE SET NULL,
    documento_origem TEXT NOT NULL DEFAULT '',
    chave_documento TEXT NOT NULL,
    hash_resumo TEXT NOT NULL,
    parser_version TEXT NOT NULL,
    adquirido_em TEXT NOT NULL DEFAULT '',
    tipo TEXT NOT NULL,
    papel TEXT NOT NULL,
    descricao TEXT NOT NULL,
    trecho TEXT NOT NULL,
    confianca REAL NOT NULL DEFAULT 0,
    data_referencia TEXT,
    fonte TEXT NOT NULL DEFAULT 'LLM',
    identificacao TEXT NOT NULL DEFAULT '',
    criado_em TEXT NOT NULL,
    atualizado_em TEXT NOT NULL,
    UNIQUE (ticker, chave_documento, hash_resumo, parser_version, tipo, papel, descricao, trecho)
);
CREATE INDEX ix_inferencia_ticker ON direitos_obrigacoes_inferencia(ticker);
CREATE INDEX ix_inferencia_documento
    ON direitos_obrigacoes_inferencia(documento_id);
CREATE TABLE direitos_obrigacoes_inferencia_cabecalho (
    ticker TEXT PRIMARY KEY,
    parser_version TEXT NOT NULL,
    adquirido_em TEXT NOT NULL DEFAULT '',
    atualizado_em TEXT NOT NULL
);
CREATE TABLE documento_vinculo (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    documento_id INTEGER NOT NULL REFERENCES documento(id) ON DELETE CASCADE,
    tipo TEXT NOT NULL,
    referencia TEXT NOT NULL,
    origem TEXT NOT NULL,
    criado_em TEXT NOT NULL,
    UNIQUE (documento_id, tipo, referencia, origem)
);
CREATE INDEX ix_documento_vinculo_referencia
    ON documento_vinculo(tipo, referencia);
""",
)

MIGRATION_DOCUMENTS_NEWS_FTS = Migration(
    id="0012_documentos_noticias_fts",
    version=12,
    description="Cria projeção pesquisável e índice FTS5 de documentos e notícias",
    sql="""
CREATE TABLE documento_busca (
    documento_id INTEGER PRIMARY KEY REFERENCES documento(id) ON DELETE CASCADE,
    escopo TEXT NOT NULL,
    ticker TEXT,
    secao TEXT,
    caminho_estavel TEXT NOT NULL,
    titulo TEXT NOT NULL DEFAULT '',
    resumo TEXT NOT NULL DEFAULT '',
    texto TEXT NOT NULL DEFAULT '',
    atualizado_em TEXT NOT NULL
);
CREATE INDEX ix_documento_busca_escopo ON documento_busca(escopo);
CREATE INDEX ix_documento_busca_ticker ON documento_busca(ticker);
CREATE INDEX ix_documento_busca_secao ON documento_busca(secao);
CREATE VIRTUAL TABLE documento_busca_fts USING fts5(
    titulo,
    resumo,
    texto,
    content='documento_busca',
    content_rowid='documento_id',
    tokenize='unicode61 remove_diacritics 2'
);
""",
)


MIGRATION_MAPA_MENTAL_QUALITATIVAS = Migration(
    id="0013_mapa_mental_qualitativas",
    version=13,
    description="Cria persistência do mapa mental e das avaliações qualitativas",
    sql="""
CREATE TABLE mapa_mental (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    instrumento_id INTEGER REFERENCES instrumento(id),
    ticker TEXT NOT NULL UNIQUE,
    schema_version INTEGER NOT NULL,
    prompt_version TEXT NOT NULL DEFAULT '',
    modelo TEXT NOT NULL DEFAULT '',
    criado_em TEXT NOT NULL DEFAULT '',
    atualizado_em TEXT NOT NULL DEFAULT '',
    hash_conteudo TEXT NOT NULL,
    payload_json TEXT NOT NULL
);
CREATE INDEX ix_mapa_mental_instrumento ON mapa_mental(instrumento_id);
CREATE TABLE mapa_mental_fonte (
    mapa_id INTEGER NOT NULL
        REFERENCES mapa_mental(id) ON DELETE CASCADE,
    chave TEXT NOT NULL,
    tipo TEXT NOT NULL DEFAULT '',
    titulo TEXT NOT NULL DEFAULT '',
    caminho TEXT NOT NULL DEFAULT '',
    data TEXT NOT NULL DEFAULT '',
    hash TEXT NOT NULL DEFAULT '',
    processado_em TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (mapa_id, chave)
);
CREATE TABLE mapa_mental_elemento (
    mapa_id INTEGER NOT NULL
        REFERENCES mapa_mental(id) ON DELETE CASCADE,
    elemento_id TEXT NOT NULL,
    grupo TEXT NOT NULL,
    subgrupo TEXT NOT NULL DEFAULT '',
    titulo TEXT NOT NULL DEFAULT '',
    texto TEXT NOT NULL DEFAULT '',
    classificacao TEXT NOT NULL,
    confianca REAL NOT NULL,
    materialidade TEXT NOT NULL,
    horizonte TEXT NOT NULL,
    atualizado_em TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (mapa_id, elemento_id)
);
CREATE INDEX ix_mapa_mental_elemento_grupo
    ON mapa_mental_elemento(mapa_id, grupo);
CREATE TABLE mapa_mental_relacao (
    mapa_id INTEGER NOT NULL
        REFERENCES mapa_mental(id) ON DELETE CASCADE,
    relacao_id TEXT NOT NULL,
    origem_id TEXT NOT NULL,
    destino_id TEXT NOT NULL,
    tipo TEXT NOT NULL,
    sentido TEXT NOT NULL DEFAULT '',
    descricao TEXT NOT NULL DEFAULT '',
    certeza TEXT NOT NULL,
    PRIMARY KEY (mapa_id, relacao_id)
);
CREATE TABLE mapa_mental_evidencia (
    mapa_id INTEGER NOT NULL
        REFERENCES mapa_mental(id) ON DELETE CASCADE,
    contexto_tipo TEXT NOT NULL
        CHECK (contexto_tipo IN ('elemento', 'relacao')),
    contexto_id TEXT NOT NULL,
    ordem INTEGER NOT NULL,
    id_fonte TEXT NOT NULL,
    tipo_fonte TEXT NOT NULL DEFAULT '',
    titulo TEXT NOT NULL DEFAULT '',
    caminho_ou_url TEXT NOT NULL DEFAULT '',
    data TEXT NOT NULL DEFAULT '',
    trecho TEXT NOT NULL DEFAULT '',
    documento_id INTEGER REFERENCES documento(id) ON DELETE SET NULL,
    PRIMARY KEY (mapa_id, contexto_tipo, contexto_id, ordem)
);
CREATE INDEX ix_mapa_mental_evidencia_documento
    ON mapa_mental_evidencia(documento_id);
CREATE TABLE mapa_mental_questao (
    mapa_id INTEGER NOT NULL
        REFERENCES mapa_mental(id) ON DELETE CASCADE,
    ordem INTEGER NOT NULL,
    texto TEXT NOT NULL,
    PRIMARY KEY (mapa_id, ordem)
);
CREATE TABLE mapa_mental_evolucao (
    mapa_id INTEGER NOT NULL
        REFERENCES mapa_mental(id) ON DELETE CASCADE,
    ordem INTEGER NOT NULL,
    data TEXT NOT NULL DEFAULT '',
    elemento_id TEXT NOT NULL,
    interpretacao_anterior TEXT NOT NULL DEFAULT '',
    nova_evidencia TEXT NOT NULL DEFAULT '',
    motivo TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (mapa_id, ordem)
);
CREATE TABLE avaliacao_qualitativa (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    instrumento_id INTEGER REFERENCES instrumento(id),
    ticker TEXT NOT NULL,
    criterio TEXT NOT NULL,
    data_referencia TEXT,
    modelo TEXT NOT NULL DEFAULT '',
    prompt_version TEXT NOT NULL DEFAULT '',
    confianca TEXT,
    valor_rubrica TEXT,
    contraditoria INTEGER NOT NULL DEFAULT 0
        CHECK (contraditoria IN (0, 1)),
    valido_ate TEXT,
    recomendacao TEXT,
    hash_conteudo TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    UNIQUE (ticker, criterio)
);
CREATE INDEX ix_avaliacao_qualitativa_instrumento
    ON avaliacao_qualitativa(instrumento_id);
CREATE TABLE avaliacao_qualitativa_evidencia (
    avaliacao_id INTEGER NOT NULL
        REFERENCES avaliacao_qualitativa(id) ON DELETE CASCADE,
    ordem INTEGER NOT NULL,
    id_fonte TEXT NOT NULL,
    fonte TEXT NOT NULL DEFAULT '',
    trecho TEXT NOT NULL DEFAULT '',
    data TEXT,
    PRIMARY KEY (avaliacao_id, ordem)
);
""",
)


MIGRATION_PERFORMANCE_SNAPSHOTS = Migration(
    id="0014_performance_snapshots",
    version=14,
    description="Cria snapshot e cache pré-calculado de Performance com itens normalizados",
    sql="""
CREATE TABLE performance_snapshot (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    schema_version INTEGER NOT NULL,
    source TEXT NOT NULL,
    ref_date TEXT NOT NULL,
    period_days INTEGER NOT NULL,
    sampling_method TEXT NOT NULL,
    cached_at TEXT NOT NULL,
    default_benchmark TEXT,
    benchmarks_json TEXT NOT NULL DEFAULT '[]',
    ticker_types_json TEXT NOT NULL DEFAULT '{}',
    atualizado_em TEXT NOT NULL
);
CREATE TABLE performance_snapshot_benchmark (
    snapshot_id INTEGER NOT NULL
        REFERENCES performance_snapshot(id) ON DELETE CASCADE,
    benchmark TEXT NOT NULL,
    index_available INTEGER NOT NULL DEFAULT 1
        CHECK (index_available IN (0, 1)),
    return_basis TEXT NOT NULL DEFAULT 'price',
    ordem INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (snapshot_id, benchmark)
);
CREATE TABLE performance_snapshot_ticker (
    snapshot_id INTEGER NOT NULL,
    benchmark TEXT NOT NULL,
    ticker TEXT NOT NULL,
    ticker_return REAL NOT NULL,
    index_return REAL NOT NULL,
    excess_pp REAL NOT NULL,
    observations INTEGER NOT NULL,
    suspicious_event INTEGER NOT NULL DEFAULT 0
        CHECK (suspicious_event IN (0, 1)),
    ordem INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (snapshot_id, benchmark, ticker),
    FOREIGN KEY (snapshot_id, benchmark)
        REFERENCES performance_snapshot_benchmark(snapshot_id, benchmark)
        ON DELETE CASCADE
);
CREATE INDEX ix_performance_snapshot_ticker_benchmark
    ON performance_snapshot_ticker(benchmark, ticker);
CREATE TABLE performance_cache (
    chave TEXT PRIMARY KEY,
    schema_version INTEGER NOT NULL,
    indice TEXT NOT NULL,
    ref_date TEXT NOT NULL,
    period_days INTEGER NOT NULL,
    sampling_method TEXT NOT NULL,
    tickers_key TEXT NOT NULL,
    return_basis TEXT NOT NULL,
    hash_conteudo TEXT NOT NULL,
    cached_at TEXT NOT NULL,
    atualizado_em TEXT NOT NULL
);
CREATE UNIQUE INDEX ux_performance_cache_chave_logica
    ON performance_cache(
        schema_version, indice, ref_date, period_days,
        sampling_method, tickers_key, return_basis
    );
CREATE TABLE performance_cache_ticker (
    chave TEXT NOT NULL
        REFERENCES performance_cache(chave) ON DELETE CASCADE,
    benchmark TEXT NOT NULL,
    ticker TEXT NOT NULL,
    ticker_return REAL NOT NULL,
    index_return REAL NOT NULL,
    excess_pp REAL NOT NULL,
    observations INTEGER NOT NULL,
    suspicious_event INTEGER NOT NULL DEFAULT 0
        CHECK (suspicious_event IN (0, 1)),
    ordem INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (chave, benchmark, ticker)
);
CREATE INDEX ix_performance_cache_ticker_benchmark
    ON performance_cache_ticker(benchmark, ticker);
""",
)


MIGRATION_CALENDAR = Migration(
    id="0015_calendar",
    version=15,
    description="Cria persistência do calendário de feriados por ano e feriado individual",
    sql="""
CREATE TABLE calendario_ano (
    year INTEGER PRIMARY KEY,
    schema_version INTEGER NOT NULL,
    source TEXT NOT NULL,
    source_url TEXT NOT NULL DEFAULT '',
    fetched_at TEXT NOT NULL DEFAULT '',
    ttl_seconds INTEGER,
    published INTEGER NOT NULL DEFAULT 1 CHECK (published IN (0, 1)),
    atualizado_em TEXT NOT NULL
);
CREATE TABLE calendario_feriado (
    year INTEGER NOT NULL
        REFERENCES calendario_ano(year) ON DELETE CASCADE,
    date TEXT NOT NULL,
    weekday INTEGER NOT NULL,
    name TEXT NOT NULL,
    source TEXT NOT NULL,
    PRIMARY KEY (year, date)
);
CREATE INDEX ix_calendario_feriado_data
    ON calendario_feriado(date);
""",
)


MIGRATION_CACHE_ESTADO = Migration(
    id="0016_cache_estado",
    version=16,
    description="Cria metadados de frescor e revalidação dos caches condicionais",
    sql="""
CREATE TABLE cache_estado (
    chave TEXT PRIMARY KEY,
    dominio TEXT NOT NULL,
    dataset TEXT NOT NULL,
    parser_version TEXT NOT NULL DEFAULT '',
    schema_version INTEGER,
    cached_at TEXT NOT NULL,
    fetched_at TEXT,
    revalidated_at TEXT,
    downloaded_at TEXT,
    ttl_seconds INTEGER,
    retention_days INTEGER,
    validators_json TEXT NOT NULL DEFAULT '{}',
    payload_relativo TEXT,
    atualizado_em TEXT NOT NULL
);
CREATE INDEX ix_cache_estado_dominio_dataset
    ON cache_estado(dominio, dataset);
""",
)


MIGRATION_HOUSEKEEPING = Migration(
    id="0017_housekeeping",
    version=17,
    description="Cria journal de execuções e itens do housekeeping",
    sql="""
CREATE TABLE housekeeping_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    status TEXT NOT NULL,
    dry_run INTEGER NOT NULL DEFAULT 0 CHECK (dry_run IN (0, 1)),
    ttl_days INTEGER NOT NULL,
    total_candidatos INTEGER NOT NULL DEFAULT 0,
    removidos INTEGER NOT NULL DEFAULT 0,
    preservados INTEGER NOT NULL DEFAULT 0,
    falhas INTEGER NOT NULL DEFAULT 0,
    detalhes_json TEXT NOT NULL DEFAULT '[]'
);
CREATE INDEX ix_housekeeping_runs_status
    ON housekeeping_runs(status, started_at);
CREATE TABLE housekeeping_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER NOT NULL
        REFERENCES housekeeping_runs(id) ON DELETE CASCADE,
    dominio TEXT NOT NULL,
    caminho_relativo TEXT NOT NULL,
    acao TEXT NOT NULL CHECK (
        acao IN ('removido', 'preservado', 'falha', 'backfill')
    ),
    motivo TEXT NOT NULL DEFAULT '',
    hash_arquivo TEXT,
    criado_em TEXT NOT NULL
);
CREATE INDEX ix_housekeeping_items_run
    ON housekeeping_items(run_id);
CREATE UNIQUE INDEX ux_housekeeping_items_caminho_removido
    ON housekeeping_items(caminho_relativo)
    WHERE acao IN ('removido', 'backfill');
""",
)


MIGRATION_MAINTENANCE_RUNS = Migration(
    id="0018_maintenance_runs",
    version=18,
    description="Cria journal persistente das operações de manutenção",
    sql="""
CREATE TABLE maintenance_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    status TEXT NOT NULL,
    details_json TEXT NOT NULL DEFAULT '{}'
);
CREATE INDEX ix_maintenance_runs_kind_status
    ON maintenance_runs(kind, status, started_at);
""",
)


def default_migrations() -> tuple[Migration, ...]:
    """Retorna a lista ordenada e determinística de migrações do schema."""
    return (
        MIGRATION_IMPORT_CONTROL,
        MIGRATION_CUTOVER_STATE,
        MIGRATION_MARKET_INSTRUMENTS,
        MIGRATION_MARKET_QUOTES,
        MIGRATION_MARKET_SNAPSHOTS,
        MIGRATION_MARKET_PROVENTOS,
        MIGRATION_FUNDAMENTAL_OBSERVATIONS,
        MIGRATION_RIGHTS_SNAPSHOTS,
        MIGRATION_ANALYTICS_SNAPSHOTS,
        MIGRATION_ANALYTICS_RESULTS,
        MIGRATION_DOCUMENTS_NEWS,
        MIGRATION_DOCUMENTS_NEWS_FTS,
        MIGRATION_MAPA_MENTAL_QUALITATIVAS,
        MIGRATION_PERFORMANCE_SNAPSHOTS,
        MIGRATION_CALENDAR,
        MIGRATION_CACHE_ESTADO,
        MIGRATION_HOUSEKEEPING,
        MIGRATION_MAINTENANCE_RUNS,
    )


__all__ = [
    "MIGRATION_ANALYTICS_RESULTS",
    "MIGRATION_ANALYTICS_SNAPSHOTS",
    "MIGRATION_CACHE_ESTADO",
    "MIGRATION_CALENDAR",
    "MIGRATION_CUTOVER_STATE",
    "MIGRATION_DOCUMENTS_NEWS",
    "MIGRATION_DOCUMENTS_NEWS_FTS",
    "MIGRATION_FUNDAMENTAL_OBSERVATIONS",
    "MIGRATION_HOUSEKEEPING",
    "MIGRATION_IMPORT_CONTROL",
    "MIGRATION_MAINTENANCE_RUNS",
    "MIGRATION_MAPA_MENTAL_QUALITATIVAS",
    "MIGRATION_MARKET_INSTRUMENTS",
    "MIGRATION_MARKET_PROVENTOS",
    "MIGRATION_MARKET_QUOTES",
    "MIGRATION_MARKET_SNAPSHOTS",
    "MIGRATION_PERFORMANCE_SNAPSHOTS",
    "MIGRATION_RIGHTS_SNAPSHOTS",
    "default_migrations",
]
