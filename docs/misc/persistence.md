# Persistência Local em SQLite

Este documento descreve a fundação de persistência estruturada do FlowScope:
arquitetura, caminhos, conexão e transações, segurança, limites, migrações,
backup/restauração, decimais, importação legada, diagnóstico e inventário dos
arquivos legados. A implementação vive em
`src/flowscope/infrastructure/persistence/` e as portas transversais em
`src/flowscope/application/persistence_ports.py`.

A fundação criou as tabelas de infraestrutura (`schema_migrations`,
`import_runs`, `import_items` e `cutover_state`). A Etapa 2 adiciona o domínio
de mercado: registro de instrumentos/aliases, cotações normalizadas,
proveniência dos arquivos da B3, snapshots de carteiras e listagens,
fechamentos de índice, short interest e proventos/evidências, com importação
legada, validação de equivalência e cutover explícito. A Etapa 3 adiciona o
domínio fundamentalista (`fundamento_observacao`) e o snapshot corrente de
direitos/obrigações (`direitos_obrigacoes_snapshot`), cada um com gate,
importador, validação de equivalência e cutover próprios. A Etapa 4 adiciona o
domínio `motores_analiticos`: resultados versionados e append-only dos motores
determinísticos (Graham/Buffett completo e `GB_SIMPLE_V1`), snapshots analíticos
imutáveis endereçados por hash, leitura/read-through por fingerprint,
importação dos históricos JSONL legados, validação de equivalência e cutover
explícitos. Antes do cutover (`active_source='legacy'`) os consumidores
preservam o comportamento legado; após o cutover (`active_source='sqlite'`) leem
somente os novos repositórios. Documentos, notícias, `informe-mensal`,
catálogo/HTML, brutos/metadados CVM, `guidance`, inferências de
direitos/obrigações, qualitative, mind-maps e `llm-chat-rag` ficam fora da
Etapa 4 (`guidance` e inferências passam à Etapa 5, condicionados à identidade
canônica de documento). A Etapa 6 adiciona o mapa mental corrente por ticker
(`mapa_mental` e projeções) e as avaliações qualitativas estruturadas
(`avaliacao_qualitativa` e evidências), com dois domínios de cutover
independentes (`mapa_mental` e `avaliacoes_qualitativas`), gate de fonte ativa,
tokens de estado para o Chat AI e importação/equivalência explícitas; o
`llm-chat-rag` permanece fora. A Etapa 7 (`persistencia-consolidacao-legado`)
consolida os stores estruturados restantes: snapshot/cache de Performance,
calendário de feriados e metadados de frescor dos caches condicionais passam ao
SQLite, a migração/cutover torna-se automática e one-way, e o housekeeping com
TTL remove arquivos brutos já migrados e validados. A Etapa 8
(`persistencia-operacao-diagnostico`) adiciona diagnóstico operacional
read-only, consulta de referências ausentes, estatísticas `dbstat` opcionais,
manutenção controlada com journal `0018_maintenance_runs`, integridade
periódica em background, `VACUUM` explícito, retenção declarativa por
allowlist, superfície CLI completa e diagnóstico read-only na aba "Sobre".

### Classificação fechada da Etapa 3

- **DSP migrado:** `<cache>/fundamentos/<TICKER>.json` e
  `<cache>/direitos-obrigacoes/<TICKER>.json` (ver inventário na seção 9).
- **Fora da Etapa 3:** `<cache>/informe-mensal/...` (HTML/ORIG), catálogo e HTML
  documental, `<cache>/cvm/<DATASET>/<ANO>/` (brutos/metadados),
  `<cache>/direitos-obrigacoes/inferencias/<TICKER>.json`, ratings
  fundamentalistas, guidance, qualitative e mind-maps (os dois últimos passam à
  Etapa 6).

## 1. Arquitetura e estrutura dos módulos

A fundação respeita a Clean Architecture do projeto (ADR-001): `domain` e
`application` não importam `sqlite3`; toda conexão SQLite nasce em
`infrastructure/persistence/`.

| Módulo | Responsabilidade |
| --- | --- |
| `paths.py` | `DataPaths`: data dir persistente, cache atual, config, logs, backups e raiz lógica do legado; defaults por plataforma e injeção em testes |
| `database.py` | `DatabaseManager` (fábrica única de conexões e PRAGMAs) e `UnitOfWork` (transação controlada pela aplicação) |
| `security.py` | Configuração defensiva central (`DBCONFIG`, PRAGMAs e limites) e registro de opções indisponíveis |
| `sql.py` | Execução parametrizada e allowlist explícita de identificadores dinâmicos |
| `validation.py` | Validadores reutilizáveis de entradas externas e validação isolada de arquivo SQLite de terceiro/backup |
| `migrations/` | `Migration`, `MigrationRunner` e migrações de infraestrutura ordenadas/determinísticas |
| `backup.py` | Backup com `Connection.backup()`, retenção e restauração atômica sob exclusividade |
| `integrity.py` | Verificação `PRAGMA integrity_check` e `PRAGMA foreign_key_check` |
| `diagnostico_operacional.py` | Relatório operacional read-only, taxonomia de referências ausentes e estatísticas `dbstat` opcionais |
| `maintenance_journal.py` | Journal persistente `maintenance_runs` com último resultado por tipo de manutenção |
| `maintenance_service.py` | `PRAGMA optimize`, checkpoint/WAL, `VACUUM` explícito com backup/espaço/exclusividade e logging |
| `integrity_service.py` | Verificação de integridade explícita e periódica em conexão/thread própria |
| `retention_service.py` | Allowlist declarativa de retenção e remoção em lotes transacionais com simulação |
| `restore_advisor.py` | Comparação candidato × atual e bloqueio de restauração anterior à importação com legado removido |
| `operations.py` | Fachada de operações nomeadas reutilizada por CLI e GUI, sem SQL livre |
| `decimals.py` | Conversão central decimal (`INTEGER` escalado, `TEXT` canônico, literal e híbrido) e inventário/matriz por campo |
| `import_control.py` | Relatório e persistência de execuções (`import_runs`) |
| `import_framework.py` | Framework de importação por lotes, idempotente e retomável, e contrato de cutover |
| `cutover.py` | Validação de equivalência, cutover explícito e rollback por domínio |
| `diagnostics.py` | Snapshot de runtime (versões, schema/aplicação, DBCONFIG, limites, capacidades, página/WAL) e log de arranque |
| `bootstrap.py` | `initialize_persistence`: inicializa banco, migrações, backup, integridade e diagnóstico |
| `market_decimals.py` | Matriz/inventário decimal do domínio de mercado e codec central |
| `market_codecs.py` | Mapeadores linha-modelo (`TradeDay`, `IndexClose`, `FundIdentityRecord`, `DividendoConsolidado`) |
| `market_repositories.py` | Repositórios SQLite de instrumentos/aliases, cotações/proveniência, carteiras/listagens, fechamentos, short interest e proventos |
| `market_importers.py` | Importadores legados do mercado pelo framework (lotes, idempotência, retomada) |
| `market_equivalence.py` | Verificações de equivalência por dataset (contagem, datas, tickers, identidade, carteira, séries, short interest e proventos) |
| `market_migration.py` | Gateway explícito de importação, validação, cutover e rollback do domínio de mercado |
| `fundamental_decimals.py` | Matriz/inventário decimal dos 24 indicadores fundamentalistas e codec central |
| `fundamental_codecs.py` | Codec/escritor único de `fundamento_observacao` (análise, payload versionado e projeção) |
| `fundamental_identity.py` | Resolução de identidade I1 (alias ativo, histórico ou instrumento mínimo) |
| `fundamental_repository.py` | Repositório SQLite da porta `FundamentalHistoryStore` (janela de 365 dias, imutabilidade, arquivo preservado) |
| `renda_fixa_decimals.py` | Matriz/inventário decimal dos campos da carteira de direitos/obrigações |
| `renda_fixa_codecs.py`, `renda_fixa_titulos_codec.py` | Codec do snapshot corrente de direitos/obrigações (carteira, títulos e documentos) com decimais centrais |
| `renda_fixa_repository.py` | Repositório SQLite da porta `TitulosRepository` (`ler`/`gravar`) |
| `fundamental_gate.py`, `renda_fixa_gate.py` | Adaptadores gateados que selecionam legado ou SQLite por domínio |
| `fundamental_importers.py`, `renda_fixa_importers.py` | Importadores legados pelo framework (lotes, hash/chave, checkpoint, I1) |
| `fundamental_equivalence.py`, `renda_fixa_equivalence.py` | Validação de equivalência entre legado e banco por domínio |
| `fundamental_migration.py`, `renda_fixa_migration.py` | Gateways explícitos de importação, validação, cutover e rollback |
| `analytics_decimals.py` | Matriz/inventário decimal dos motores analíticos e codec central |
| `analytics_codecs.py` | Adaptadores/codecs de `analise_resultado` e `snapshot_analitico` |
| `analytics_repository.py` | Repositório SQLite append-only de resultados e snapshots |
| `analytics_importers.py` | Importadores JSONL legados pelo framework (lotes, checkpoint, I1) |
| `analytics_equivalence.py` | Validação de equivalência do domínio `motores_analiticos` |
| `analytics_gate.py` | Adaptadores SQLite e gate de fonte ativa dos ratings completos/simplificados |
| `analytics_migration.py` | Gateway explícito de importação, validação, cutover e rollback analíticos |
| `import_report.py` | Relatório do framework com contagens de identidade I1 |
| `documents_decimals.py` | Matriz decimal de guidance e confiança das inferências e codec central |
| `documents_codecs.py` | Codecs de guidance (v1/v2) e inferências por documento |
| `documents_repository.py` | Repositório SQLite de documentos/notícias, textos, resumos, hashes, URLs, índice, guidance, inferências, vínculos e busca FTS |
| `documents_gate.py` | Adaptadores SQLite e stores gateados pela fonte ativa do domínio `documentos_noticias` |
| `documents_busca.py` | Adaptador FTS5 da porta lexical, escopos de caminho e resolução de hits na árvore |
| `documents_importers.py` | Importadores legados pelo framework (lotes, checkpoint, idempotência e fonte intacta) |
| `documents_equivalence.py` | Equivalência do domínio, incluindo candidatos de notícias por ticker |
| `documents_migration.py` | Gateway explícito de importação, validação, rebuild FTS, cutover e rollback |
| `mapa_mental_decimals.py` | Matriz/inventário decimal da Etapa 6 (confiança REAL justificada e decimais qualitativos canônicos) |
| `mapa_mental_codecs.py` | Codec canônico versionado do mapa mental (payload/projeções/hash) e das avaliações qualitativas (datas, evidências e decimais exatos) |
| `mapa_mental_repository.py` | Repositório SQLite do mapa mental corrente, projeções transacionais, reconstrução, evidências e tokens de estado |
| `qualitativas_repository.py` | Repositório SQLite das avaliações qualitativas e projeção de evidências |
| `mapa_mental_gate.py` | Adaptadores SQLite e stores gateados (`GatedMindMapStore`, `GatedQualitativeEvaluationStore`) |
| `mapa_mental_importers.py` | Importadores legados `mapas_mentais` e `avaliacoes_qualitativas` pelo framework (I1, checkpoint, idempotência) |
| `mapa_mental_equivalence.py` | Validação de equivalência dos dois domínios (payload, projeções, datas e decimais exatos) |
| `mapa_mental_migration.py` | Gateways explícitos de importação, validação, cutover e rollback dos dois domínios |

A inicialização acontece em `presentation/composicao.py` (`montar_nucleo`),
ponto de composição compartilhado por GUI, CLI e MCP. Quando um `CacheManager`
injetado é informado (testes), `DataPaths.for_injected_cache` mantém banco e
backups dentro do diretório temporário, sem tocar o banco real do usuário.

### Convenções de repositórios e portas

- As portas transversais ficam em `application/persistence_ports.py`:
  `UnitOfWorkPort`, `BackupPort`, `IntegrityPort` e
  `PersistenceDiagnosticsPort`.
- As portas de domínio de mercado ficam em `application/market_ports.py`:
  `MarketIdentityPort`, `MarketQuotesPort`, `MarketIndexPort`,
  `MarketShortInterestPort`, `MarketProventosPort` e `MarketSourceGate`. O caso
  de uso explícito de migração está em `application/migrar_mercado.py`.
- Fundamentos usam a porta `FundamentalHistoryStore` (`application/fundamental_ports.py`,
  com `obter`, `historico`, `datas`, `obter_em_ou_antes` e `registrar`); direitos
  e obrigações usam `TitulosRepository` (`application/renda_fixa/portas.py`, com
  `ler`/`gravar`). Os casos de uso explícitos estão em
  `application/migrar_fundamentos.py` e `application/migrar_direitos_obrigacoes.py`
  sobre o contrato comum de `application/migrar_dominio.py`.
- Motores analíticos usam `AnaliseResultadoStorePort` (anexar, obter corrente e
  histórico, validar leitura por fingerprint e listar registros) e
  `SnapshotAnaliticoPort` em `application/analytics_ports.py`, com o serviço de
  read-through em `application/analytics_read_through.py` e o read-model de
  grade/evolução/mapa mental em `application/analytics_read_model.py`. O caso de
  uso explícito está em `application/migrar_motores_analiticos.py`.
- **Não existe repositório CRUD genérico.** Cada domínio futuro declara portas
  orientadas ao domínio (por exemplo `listar_sessoes`, `salvar_sessao`).
- A aplicação controla o escopo transacional pela unidade de trabalho; o
  repositório apenas executa operações na transação recebida. Operações
  compostas confirmam ou desfazem juntas.
- Mapeamento linha/modelo e codecs ficam na persistência/aplicação; exceções do
  driver são traduzidas para `PersistenceError` e subclasses.
- Valores externos usam parâmetros (`?`); valores decimais passam pelo
  componente central `decimals.py`.

## 2. Localização dos dados

| Categoria | Localização padrão | Observação |
| --- | --- | --- |
| Banco SQLite | Linux `$XDG_DATA_HOME/flowscope/flowscope.db` ou `~/.local/share/flowscope/flowscope.db`; Windows `%LOCALAPPDATA%\flowscope\data\flowscope.db`; macOS `~/Library/Application Support/flowscope/flowscope.db` | Diretório persistente próprio, fora de código, instalação, cache e temporários |
| Backups | `<data_dir>/backups/` | Fora do diretório de cache |
| `config.json` | `~/.flowscope/config.json` | Permanece inalterado |
| Logs | `~/.flowscope/logs` | Permanecem inalterados |
| Legado e originais | Diretório de cache atual (Linux `~/.cache/flowscope`; Windows `%LOCALAPPDATA%\flowscope\cache`; macOS `~/Library/Caches/flowscope`) | Não movidos; referenciados por caminho relativo à raiz lógica |

`DataPaths.legacy_relative_path` converte um caminho do acervo em referência
relativa (POSIX) e rejeita caminhos fora da raiz; `resolve_legacy_path` faz o
caminho inverso sem permitir escape (`..`/absoluto). A resolução de caminhos é
injetável em testes (`DataPaths.resolve` ou `DataPaths.for_injected_cache`).

## 3. Conexão, transações e concorrência

- Cada unidade de trabalho abre sua própria conexão pelo gerenciador central e
  a fecha ao final. `check_same_thread` permanece ativo: conexões não são
  compartilhadas entre threads; jobs de background abrem sua própria unidade na
  thread de trabalho.
- Toda conexão operacional recebe, antes do uso: configuração de segurança,
  `PRAGMA busy_timeout` (padrão 5000 ms), `PRAGMA journal_mode=WAL`,
  `PRAGMA foreign_keys=ON`, `PRAGMA synchronous=NORMAL`,
  `PRAGMA wal_autocheckpoint` (padrão 1000 páginas),
  `PRAGMA journal_size_limit` (padrão 64 MiB) e `isolation_level=None`.
  Os valores de WAL vêm do bloco `persistence` de `config.json` (seção 10).
- Escritas usam `BEGIN IMMEDIATE` explícito. O retry com backoff é limitado
  (3 tentativas, backoff base de 50 ms) e acontece apenas ao **iniciar** a
  transação, nunca após execução parcial. Commit e rollback são explícitos;
  falha de operação faz rollback sem escrita parcial.
- Erros de bloqueio (`SQLITE_BUSY`/`SQLITE_LOCKED`) viram
  `PersistenceTransactionError`; erros de integridade/driver viram
  `PersistenceError`.
- `Connection.backup()` só é executado com a origem sem transação de escrita
  aberta (por isso as conexões operacionais usam `isolation_level=None`).

### Convivência com `ActionLock`

- O SQLite usa seus próprios locks (WAL: vários leitores + um escritor). O
  `ActionLock` continua responsável por `config.json`, arquivos legados e fases
  de escrita no filesystem.
- Leitores SQLite (CLI/MCP) **não** tomam `ActionLock`.
- Em operação que toca banco e arquivos, a ordem é: adquirir `ActionLock`,
  depois abrir transação curta de escrita no banco. Nunca aguardar `ActionLock`,
  rede, download ou parsing dentro de transação.
- Restauração e cutover usam lock exclusivo próprio (`<db>.restore.lock` via
  `ActionLock` + tentativa de `BEGIN EXCLUSIVE` no banco) e não substituem o
  banco enquanto houver escrita concorrente.
- Testes de concorrência usam banco temporário: leitores simultâneos em threads
  distintas, escritor único, timeout/`SQLITE_BUSY` e retry limitado, sem
  compartilhamento de conexão entre threads.

## 4. Segurança, limites e prevenção de SQL injection

Toda conexão é criada por `DatabaseManager` e passa por `security.py`, inclusive
conexões auxiliares de backup, validação, restauração, diagnóstico e testes.

### Configuração central

| Configuração | Valor desejado | Efeito |
| --- | --- | --- |
| API Python | `enable_load_extension(False)` | Bloqueia `load_extension` |
| `SQLITE_DBCONFIG_ENABLE_LOAD_EXTENSION` | `False` | Rejeita carregamento de extensões |
| `SQLITE_DBCONFIG_DEFENSIVE` | `True` | Modo defensivo |
| `SQLITE_DBCONFIG_TRUSTED_SCHEMA` | `False` | Desconfia de schema não confiável |
| `PRAGMA trusted_schema` | `OFF` | Reforça `TRUSTED_SCHEMA` |
| `PRAGMA foreign_keys` | `ON` | Integridade relacional |
| `SQLITE_DBCONFIG_ENABLE_FTS3_TOKENIZER` | `False` | Desliga tokenizer FTS3 |
| `SQLITE_DBCONFIG_DQS_DDL` / `DQS_DML` | `False` | Desliga aspas duplas como string |

Cada opção é aplicada com detecção de suporte no módulo SQLite efetivo. Opções
ausentes ou não aplicáveis são registradas em `unavailable` e no diagnóstico,
**sem bloquear a execução por versão**. Tentativas de carregar extensão após a
configuração falham com `not authorized`; nenhuma superfície expõe API de
carregamento de extensões.

### Limites de execução

Limites aplicados por conexão via `Connection.setlimit` (configuráveis apenas
internamente e expostos no diagnóstico):

| Limite | Valor adotado |
| --- | --- |
| `SQL_LENGTH` | 1 MiB |
| `LENGTH` | 64 MiB |
| `COLUMN` | 200 |
| `EXPR_DEPTH` | 100 |
| `COMPOUND_SELECT` | 50 |
| `ATTACHED` | 0 (bloqueia `ATTACH`) |
| `TRIGGER_DEPTH` | 50 |
| `VARIABLE_NUMBER` | 32.766 |
| `WORKER_THREADS` | 0 |

Os limites comportam migrações, transações, backup e os maiores textos legados
conhecidos; `LENGTH`/`SQL_LENGTH` deverão ser revistos se o inventário de uma
etapa futura identificar documento legítimo maior, nunca truncando dados. A
medição da Etapa 5 encontrou um maior texto de 29.507.272 bytes
(`NOTICIAS-2026-02`, 29.334.880 caracteres) e volume total de 159.719.701 bytes
em `document-texts` (245.4 MB somando shards de notícias e documentos), por isso
`LENGTH` foi elevado para 64 MiB, sem truncamento; `SQL_LENGTH` permanece
em 1 MiB por se referir ao texto do comando SQL, não ao parâmetro vinculado.

### Capacidades compiladas observadas e limitações

O build verificado (Python 3.12.3 / SQLite 3.45.1) expõe módulos compilados
FTS3, FTS4, FTS5, R-Tree, DBSTAT, SOUNDEX (`SOUNDEX`) e funções matemáticas
(`ENABLE_MATH_FUNCTIONS`), com `ENABLE_LOAD_EXTENSION` compilado mas desligado
por conexão; STAT4 não está presente no build observado. Extensões estaticamente
compiladas **não são removidas sem recompilação**; a mitigação é não expor SQL
arbitrário, manter tokenizer FTS3/DQS desligados e não usar módulos sem
necessidade funcional documentada. O diagnóstico reporta presença/ausência
dessas capacidades. FTS5 é usado na Etapa 5 (documentos/notícias) com `MATCH ?`
parametrizado e sanitização de sintaxe.

### SQL parametrizado e allowlist

- Consultas usam `sql.py` (`execute`, `fetch_all`, `fetch_one`, `executemany`)
  com parâmetros para todos os valores externos/variáveis.
- Texto contendo sintaxe SQL permanece dado comum; nunca é interpretado como
  comando.
- Nomes dinâmicos de tabela/coluna/ordenação só são aceitos por
  `IdentifierAllowlist` explícita; identificador fora da allowlist é rejeitado
  com `PersistenceValidationError`.
- GUI, CLI, MCP e configuração não oferecem execução de SQL livre.

### Validação de entradas externas

`validation.py` oferece validação reutilizável de estrutura (`Mapping`), campos
obrigatórios, tipos, datas ISO/`date`, decimais (via conversor central sem
`float`) e tamanhos máximos (texto/bytes/registro). Arquivos SQLite de
terceiros/backups são validados em conexão isolada somente leitura
(`DatabaseManager.open_isolated`, `PRAGMA query_only=ON`) com
`integrity_check`, tabelas obrigatórias e versão de schema máxima. A conexão
principal nunca abre arquivo externo.

## 5. Migrações de schema

- Migrações têm `id` único, `version` inteira positiva e ordem determinística
  (`version`, `id`); IDs/versões duplicados são rejeitados.
- A tabela `schema_migrations` registra `id` (PK), `version` (UNIQUE),
  `checksum` (SHA-256 do SQL), `applied_at` (UTC ISO-8601) e `app_version`.
- O runner:
  1. cria `schema_migrations` se necessário;
  2. verifica migrações já aplicadas: ID desconhecido ou checksum divergente
     falha com `PersistenceMigrationError` (migração aplicada não é editada nem
     reexecutada silenciosamente);
  3. se houver pendências e houver serviço de backup, gera backup automático
     (`pre-migration`) antes de aplicar;
  4. aplica cada migração pendente em transação própria (`BEGIN IMMEDIATE`) e
     registra o sucesso na mesma transação;
  5. em falha, faz rollback da migração e interrompe a inicialização com
     diagnóstico, sem schema parcialmente atualizado.
- Cenários cobertos por testes: banco vazio; reexecução idempotente; upgrade a
  partir de versão anterior; migração inválida com rollback e parada; checksum
  divergente.
- **Versionamento independente**: versão de schema é distinta de parser, motor
  analítico e perfil. Uma mudança de algoritmo/perfil que não altere a estrutura
  não exige migração de schema; migração de schema não altera regra de negócio.
- **Relação com importação**: migração de schema cria/ajusta estrutura; importar
  e trocar dados legados é operação explícita e separada (seção 7), nunca
  confundida com migração de schema.

A fundação define duas migrações de infraestrutura, a Etapa 2 adiciona quatro
migrações de mercado, a Etapa 3 adiciona duas migrações de domínio, a Etapa 4
adiciona duas migrações analíticas com triggers de imutabilidade/append-only e a
A Etapa 5 adiciona duas migrações para documentos/notícias e FTS5, e a
Etapa 6 adiciona uma migração para mapa mental e avaliações qualitativas:

1. `0001_import_control` — `import_runs` e `import_items`;
2. `0002_cutover_state` — `cutover_state`;
3. `0003_market_instruments` — `instrumento` e `instrumento_alias` (índice
   único parcial de aliases ativos por `(tipo, valor)`);
4. `0004_market_quotes` — `arquivo_mercado_b3` e `cotacao_diaria`;
5. `0005_market_snapshots` — `indice_carteira_snapshot`/`indice_carteira_item`,
   `listagem_fundos_snapshot`/`listagem_fundos_item`, `indice_fechamento` e
   `short_interest`;
6. `0006_market_proventos` — `provento` e `provento_evidencia`;
7. `0007_fundamental_observations` — `fundamento_observacao` (chave natural
   `(instrumento_id, data)`, FK para `instrumento`, metadados e 24 indicadores
   tipados anuláveis, `payload_json` e índices por instrumento/data);
8. `0008_direitos_obrigacoes_snapshots` — `direitos_obrigacoes_snapshot`
   (`instrumento_id` único/PK, FK para `instrumento`, cabeçalho tipado
   `parser_version`/`data_referencia`/`adquirido_em`/`assinatura`/`cnpj`/
   `tipo_ativo`, `payload_json` e índice por assinatura);
9. `0009_analytics_snapshots` — `snapshot_analitico` (`hash` PK, `tipo`,
   `schema_version`, `payload_json`, `criado_em`, índice por tipo e triggers que
   impedem `UPDATE`/`DELETE`);
10. `0010_analytics_results` — `analise_resultado` (identidade `instrumento_id`,
    `ticker_observado`, `tipo_analise`, `perfil`, `versao_algoritmo`, `data_referencia`,
    `fingerprint_entradas`, `status`, `schema_version`, `origem`,
    `preco_referencia` escalado, `payload_json`, `executado_em`, `created_at`,
    `snapshot_hash` com FK opcional, índices de consulta e triggers append-only
    que impedem `UPDATE`/`DELETE`).
11. `0011_documentos_noticias` — `documento`, `documento_conteudo`,
    `documento_texto`, `documento_resumo`, `documento_hash_registro`,
    `documento_url_registro`, `noticias_indice_marcador`,
    `guidance_avaliacao`, `direitos_obrigacoes_inferencia`,
    `direitos_obrigacoes_inferencia_cabecalho`, `documento_vinculo` e índices de
    consulta, com FKs e unicidades por identidade/escopo;
12. `0012_documentos_noticias_fts` — projeção `documento_busca` e tabela virtual
    FTS5 `documento_busca_fts` (`content='documento_busca'`,
    `content_rowid='documento_id'`, tokenizer `unicode61 remove_diacritics 2`);
13. `0013_mapa_mental_qualitativas` — `mapa_mental` (estado corrente único por
    ticker, FK opcional de instrumento, hash e payload canônico),
    `mapa_mental_fonte`, `mapa_mental_elemento` (`confianca` REAL),
    `mapa_mental_relacao`, `mapa_mental_evidencia` (contexto elemento/relação,
    ordem e FK opcional para `documento`), `mapa_mental_questao`,
    `mapa_mental_evolucao`, `avaliacao_qualitativa` (única por ticker/critério,
    decimais em TEXT canônico) e `avaliacao_qualitativa_evidencia`, com FKs,
    índices e constraints; nenhuma tabela FTS5 nova é criada.
14. `0014_performance_snapshots` — `performance_snapshot`,
    `performance_snapshot_benchmark`, `performance_snapshot_ticker`,
    `performance_cache` e `performance_cache_ticker` (retornos/excessos em
    `REAL` justificado; observações e flags `INTEGER`);
15. `0015_calendar` — `calendario_ano` e `calendario_feriado` (FK com
    `ON DELETE CASCADE`, `published` e marcador negativo);
16. `0016_cache_estado` — `cache_estado` (metadados de frescor e revalidação);
17. `0017_housekeeping` — `housekeeping_runs` e `housekeeping_items` (journal
    auditável e idempotente);
18. `0018_maintenance_runs` — `maintenance_runs` (`id`, `kind`, `started_at`,
    `finished_at`, `status`, `details_json`) e índice por
    `(kind, status, started_at)` para o journal persistente de manutenção
    (optimize, checkpoint, integridade, vacuum e retenção).

### Índices justificados por consulta real (Etapa 7)

Cada índice novo atende uma consulta recorrente documentada; nenhum índice é
criado sem consulta de origem.

| Índice | Consulta atendida |
| --- | --- |
| `ux_performance_cache_chave_logica` | Busca/upsert do cache pré-calculado pela chave lógica versionada (`schema_version`, `indice`, `ref_date`, `period_days`, `sampling_method`, `tickers_key`, `return_basis`) |
| `ix_performance_snapshot_ticker_benchmark` | Leitura do snapshot corrente por benchmark/ticker (`WHERE benchmark = ? ORDER BY ticker`) |
| `ix_performance_cache_ticker_benchmark` | Leitura do cache de Performance por benchmark/ticker |
| `ix_calendario_feriado_data` | Resolução de dia útil/classificação por data (`WHERE date = ?`) e janela por ano |
| `ix_cache_estado_dominio_dataset` | Listagem/elegibilidade do housekeeping e leitura de frescor por domínio/dataset |
| `ix_housekeeping_runs_status` | Relatório da última execução por status/janela (`WHERE status = ? ORDER BY started_at DESC`) |
| `ix_housekeeping_items_run` | Itens de uma execução do journal |
| `ux_housekeeping_items_caminho_removido` | Idempotência da remoção/backfill por caminho relativo (evita registrar a mesma remoção duas vezes) |

## 6. Backup, restauração e integridade

### Backup e recuperação

- Usa `Connection.backup()` para arquivo temporário em `<data_dir>/backups/`
  (nunca cópia direta do `.db` em uso).
- Verifica `PRAGMA integrity_check`, `PRAGMA foreign_key_check` e versão de
  schema do arquivo gerado; só então calcula SHA-256 e promove atomicamente
  (`os.replace`) para `flowscope-<timestamp>[-<label>].db`.
- Retenção configurável por quantidade (padrão 10) e/ou idade (dias), lida do
  bloco `persistence` de `config.json` na inicialização (seção 10); a poda é
  aplicada após a promoção. Backups temporários não entram na retenção.
- É gerado automaticamente antes de migrações pendentes e antes de cutover.
- Um backup inválido (integridade/versão) é rejeitado e não é promovido.
- A recuperação usa o backup verificado (restauração abaixo) e permite retornar ao
  estado anterior sem depender de arquivos temporários.

### Restauração

- Valida o candidato em conexão isolada somente leitura (integridade, chaves
  estrangeiras e compatibilidade de versão de schema) antes de tocar no banco.
- Copia o candidato para temporário no diretório do banco, espera
  exclusividade de escrita (lock próprio + tentativa de `BEGIN EXCLUSIVE` com
  limite configurável), remove sidecars antigos `-wal`/`-shm` e substitui o
  banco atomicamente.
- Backup corrompido/incompatível é recusado sem danificar o banco atual.
- Escrita concorrente impede a substituição até obter exclusividade; sem
  exclusividade dentro do limite, a restauração falha com
  `PersistenceRestoreError`.
- A restauração guiada compara candidato × atual e bloqueia a operação quando o
  backup é anterior à última importação e o housekeeping já removeu arquivos
  legados (`housekeeping_items.acao='removido'`).

### Integridade

`IntegrityChecker.check()` (banco principal) e `check_file(path)` (arquivo
isolado) executam `PRAGMA integrity_check` e `PRAGMA foreign_key_check`,
retornando `IntegrityReport` com `ok`, mensagens e violações relacionais. Falhas
são logadas sem expor dados sensíveis e a aplicação não trata banco corrompido
como íntegro.

## 7. Representação decimal

Toda conversão decimal é centralizada em `decimals.py`; repositórios e
importadores não implementam conversão própria. O domínio e os cálculos
continuam usando `Decimal`; `float` é sempre rejeitado.

### Política por campo (matriz/inventário)

Antes de persistir um campo decimal, o inventário/matriz deve declarar:

| Coluna da matriz | Conteúdo |
| --- | --- |
| `table` / `field` | Tabela e campo (`tabela.campo`) |
| `source` | Fonte de origem do valor |
| `unit` | Unidade de medida (distinta de escala, ex.: BRL, percentual) |
| `strategy` | `integer_scaled`, `text_canonical` ou `hybrid` |
| `scale` | Casas decimais para estratégias escaladas/híbridas |
| `precision` | Precisão da fonte |
| `min_magnitude` / `max_magnitude` | Magnitude observada mínima/máxima |
| `operations` | Operações necessárias (filtro, ordenação, agregação etc.) |
| `negative_allowed` | Se aceita valores negativos |
| `preserve_literal` | Se exige preservar grafia original |
| `rounding_policy` | Política explícita de arredondamento (padrão `none`) |

`DecimalInventory.register` valida cada entrada: tabela, campo, fonte, unidade,
estratégia e política são obrigatórios; estratégias escaladas/híbridas exigem
escala inteira não negativa; híbrido exige `preserve_literal=True`; campo sem
estratégia ou registro ausente reprova. `DecimalCodec` usa o inventário para
codificar/decodificar por campo.

Estratégias:

- **INTEGER escalado** (`integer_scaled`): padrão para campos de origem com
  escala/magnitude conhecidas e uso em filtro/ordenação/agregação SQL. A
  conversão multiplica por `10**escala`; casas além da escala, overflow de
  64 bits (`INT64_MIN..INT64_MAX`), `NaN`/infinitos e `float` falham
  explicitamente. Comparações SQL só entre mesma escala/unidade.
- **TEXT canônico** (`text_canonical`): padrão para derivados/analíticos e
  precisão variável ou grafia relevante. Forma canônica: sinal apenas quando
  não zero, sem zeros fracionários supérfluos, sem notação científica
  (`1.2300` → `1.23`; `1E+3` → `1000`; `-0.00` → `0`); ida e volta via
  `Decimal`; texto inválido/`NaN`/infinito rejeitado.
- **Híbrido** (`hybrid`): INTEGER operacional + TEXT canônico + literal
  original, somente com justificativa; consistência verificada pelo componente
  central (`hybrid_is_consistent`); divergência é reportada, sem correção
  silenciosa.
- **REAL** só com justificativa explícita para dado aproximado; nunca
  `DECIMAL` esperando exatidão.

Arredondamento só ocorre via `round_decimal(..., rounding=..., policy=...)` com
política explícita e testada; nenhuma conversão de persistência arredonda por
conta própria.

### Matriz decimal de mercado (Etapa 2)

A Etapa 2 mediu os dados reais/fixtures antes de fixar as escalas: 140 CSVs
`CASH` (~147k linhas), 56.993 registros de short interest e 3 arquivos de
histórico de índice. Preços e fechamentos de índice têm no máximo 2 casas
(0,01 a 208.639,00); `NtlFinVol` tem até 2 casas e máximo ~37,9 bilhões;
quantidades e short interest são inteiros; participação opcional de carteira
tem até 3 casas; `valor_por_unidade` de provento aparece com até 5 casas nos
fixtures (`0.08355`). Cada campo tem estratégia, unidade/escala e política de
arredondamento; `default_market_inventory()` registra exatamente esta matriz:

| `table.field` | Fonte | Unidade | Estratégia | Escala | Precisão | Min/Max observados | Operações | Negativo | Literal | Arredondamento |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `cotacao_diaria.preco_minimo` | B3 | BRL | `integer_scaled` | 2 | 2 | 0.01 / 208639.00 | filtro, ordenação, agregação | não | não | `none` |
| `cotacao_diaria.preco_maximo` | B3 | BRL | `integer_scaled` | 2 | 2 | 0.01 / 208639.00 | filtro, ordenação, agregação | não | não | `none` |
| `cotacao_diaria.preco_medio` | B3 | BRL | `integer_scaled` | 2 | 2 | 0.01 / 208639.00 | filtro, ordenação, agregação | não | não | `none` |
| `cotacao_diaria.preco_ultimo` | B3 | BRL | `integer_scaled` | 2 | 2 | 0.01 / 208639.00 | filtro, ordenação, agregação | não | não | `none` |
| `cotacao_diaria.volume_financeiro` | B3 | BRL | `integer_scaled` | 2 | 2 | 0 / 37900000000.00 | filtro, ordenação, agregação | não | não | `none` |
| `cotacao_diaria.qtd_negocios` | B3 | quantidade | `integer_scaled` | 0 | 0 | 0 / 2147483647 | filtro, ordenação, agregação | não | não | `none` |
| `cotacao_diaria.qtd_instrumentos` | B3 | quantidade | `integer_scaled` | 0 | 0 | 0 / 2147483647 | filtro, ordenação, agregação | não | não | `none` |
| `indice_fechamento.fechamento` | B3 | pontos | `integer_scaled` | 2 | 2 | 0.01 / 208639.00 | filtro, ordenação, agregação | não | não | `none` |
| `indice_carteira_item.qtd_teorica` | B3 | quantidade | `integer_scaled` | 0 | 0 | 0 / 25884437336 | filtro, ordenação, agregação | não | não | `none` |
| `indice_carteira_item.participacao` | B3 | percentual | `text_canonical` | — | variável (até 3 casas) | 0 / 100 | filtro, ordenação | não | sim | `none` |
| `short_interest.acoes_alugadas` | B3 | quantidade | `integer_scaled` | 0 | 0 | 0 / 194503553 | filtro, ordenação, agregação | não | não | `none` |
| `provento.valor_por_unidade` | B3/Fundamentus/BDR | BRL/unidade | `text_canonical` | — | variável (até 5 casas) | 0 / 1000 | filtro, ordenação, agregação | não | sim | `none` |

`DecimalInventory.verify` pode ser chamado com a lista de campos obrigatórios e
os repositórios usam `DecimalCodec` para codificar/decodificar; nenhum
repositório converte decimal por conta própria. Valores `float` são proibidos,
precisão acima da escala escalada falha explicitamente e o texto canônico de
provento preserva todas as casas (o literal original fica em
`valor_por_unidade_literal`).

### Matriz decimal de fundamentos e direitos/obrigações (Etapa 3)

A Etapa 3 mediu o acervo real disponível (225 arquivos de fundamentos com
7.345 observações — versões de schema 1, 2 e 3 — e 44 arquivos de
direitos/obrigações com 948 títulos, 1 agregado e 97 fontes) antes de fixar as
estratégias. Derivados/razões têm precisão variável (até 34 casas observadas em
`shorts_pct`) e ficam em `text_canonical`; `vp_cota`,
`dividendos_12m_por_cota`, `ultimo_dividendo_valor` e `ffo_12m`/`ffo_3m` também
usam texto canônico porque a medição não justifica escala fixa (os dois últimos
não apareceram na medição). Campos de origem com escala observada estável usam
`integer_scaled`; ausência permanece `NULL` e zero permanece zero. Todos os
campos têm política de arredondamento `none` e `float` é rejeitado.

| `table.field` | Fonte | Unidade | Estratégia | Escala | Precisão | Min/Max observados | Operações | Negativo | Literal | Arredondamento |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `fundamento_observacao.cotacao` | FUNDAMENTOS | BRL | `integer_scaled` | 2 | 2 | 0.30 / 468.39 | filtro, ordenação, agregação | não | não | `none` |
| `fundamento_observacao.vp_cota` | FUNDAMENTOS | BRL | `text_canonical` | — | variável (até 26 casas) | -1.18 / 329.56 | filtro, ordenação | sim | não | `none` |
| `fundamento_observacao.p_vp` | FUNDAMENTOS | razão | `text_canonical` | — | variável (até 28 casas) | -0.25 / 11.53 | filtro, ordenação | sim | não | `none` |
| `fundamento_observacao.p_l` | FUNDAMENTOS | razão | `text_canonical` | — | variável (até 27 casas) | -1378.54 / 3477.11 | filtro, ordenação | sim | não | `none` |
| `fundamento_observacao.dividendos_12m_por_cota` | FUNDAMENTOS | BRL/cota | `text_canonical` | — | variável (até 9 casas) | 0.326 / 33.765634477 | filtro, ordenação, agregação | não | não | `none` |
| `fundamento_observacao.dividend_yield` | FUNDAMENTOS | fração | `text_canonical` | — | variável (até 29 casas) | 0 / 0.413 | filtro, ordenação | não | não | `none` |
| `fundamento_observacao.ultimo_dividendo_valor` | FUNDAMENTOS | BRL/cota | `text_canonical` | — | variável (até 9 casas) | 0 / 7.0952 | filtro, ordenação | não | não | `none` |
| `fundamento_observacao.ffo_yield` | FUNDAMENTOS | fração | `text_canonical` | — | variável (até 4 casas) | -1.1492 / 0.3776 | filtro, ordenação | sim | não | `none` |
| `fundamento_observacao.p_ffo` | FUNDAMENTOS | razão | `text_canonical` | — | variável (até 27 casas) | 2.648305084745762711864406780 / 27.02702702702702702702702703 | filtro, ordenação | sim | não | `none` |
| `fundamento_observacao.ffo_12m` | FUNDAMENTOS | BRL | `text_canonical` | — | não observado na medição | não observado | filtro, ordenação | sim | não | `none` |
| `fundamento_observacao.ffo_3m` | FUNDAMENTOS | BRL | `text_canonical` | — | não observado na medição | não observado | filtro, ordenação | sim | não | `none` |
| `fundamento_observacao.lpa` | FUNDAMENTOS | BRL/ação | `integer_scaled` | 2 | 2 | -2.72 / 10.89 | filtro, ordenação, agregação | sim | não | `none` |
| `fundamento_observacao.roe` | FUNDAMENTOS | fração | `text_canonical` | — | variável (até 3 casas) | -1.79 / 2.085 | filtro, ordenação | sim | não | `none` |
| `fundamento_observacao.roic` | FUNDAMENTOS | fração | `text_canonical` | — | variável (até 3 casas) | -0.131 / 0.793 | filtro, ordenação | sim | não | `none` |
| `fundamento_observacao.receita` | FUNDAMENTOS | BRL | `integer_scaled` | 0 | 0 (inteiro observado) | 0 / 589940000000 | filtro, ordenação, agregação | não | não | `none` |
| `fundamento_observacao.lucro_liquido` | FUNDAMENTOS | BRL | `integer_scaled` | 0 | 0 (inteiro observado) | 55551000 / 140421000000 | filtro, ordenação, agregação | sim | não | `none` |
| `fundamento_observacao.ebit` | FUNDAMENTOS | BRL | `integer_scaled` | 0 | 0 (inteiro observado) | -41918000 / 262571000000 | filtro, ordenação, agregação | sim | não | `none` |
| `fundamento_observacao.patrimonio` | FUNDAMENTOS | BRL | `integer_scaled` | 2 | 2 | -12236900000 / 504698000000 | filtro, ordenação, agregação | sim | não | `none` |
| `fundamento_observacao.cotas` | FUNDAMENTOS | quantidade | `integer_scaled` | 7 | até 7 casas observadas | 200000 / 15484700000 | filtro, ordenação, agregação | não | não | `none` |
| `fundamento_observacao.cotistas` | FUNDAMENTOS | quantidade | `integer_scaled` | 0 | 0 | 86 / 1570595 | filtro, ordenação, agregação | não | não | `none` |
| `fundamento_observacao.cap_rate` | FUNDAMENTOS | fração | `text_canonical` | — | variável (até 3 casas) | 0 / 1.045 | filtro, ordenação | não | não | `none` |
| `fundamento_observacao.vacancia_media` | FUNDAMENTOS | fração | `text_canonical` | — | variável (até 3 casas) | 0 / 1.0 | filtro, ordenação | não | não | `none` |
| `fundamento_observacao.qtd_imoveis` | FUNDAMENTOS | quantidade | `integer_scaled` | 0 | 0 | 0 / 108 | filtro, ordenação, agregação | não | não | `none` |
| `fundamento_observacao.shorts_pct` | FUNDAMENTOS | fração | `text_canonical` | — | variável (até 34 casas) | 0.0000005710739182089659975736211363 / 0.3426681703649577552100018242 | filtro, ordenação | não | não | `none` |
| `direitos_obrigacoes_snapshot.titulo_quantidade` | CVM/B3/FRE/FII/SECURIT | quantidade | `text_canonical` | — | variável (0 casas observadas) | 0 / 1000000000 | filtro, ordenação | não | não | `none` |
| `direitos_obrigacoes_snapshot.titulo_valor` | CVM/B3/FRE/FII/SECURIT | BRL | `text_canonical` | — | variável (0 casas observadas) | -1 / 466688152969096 | filtro, ordenação | sim | não | `none` |
| `direitos_obrigacoes_snapshot.titulo_saldo_devedor` | CVM/B3/FRE/FII/SECURIT | BRL | `text_canonical` | — | variável (0 casas observadas) | 0 / 1372737364410 | filtro, ordenação | não | não | `none` |
| `direitos_obrigacoes_snapshot.titulo_valor_posicao` | CVM/B3/FRE/FII/SECURIT | BRL | `text_canonical` | — | não observado na medição | não observado | filtro, ordenação | não | não | `none` |
| `direitos_obrigacoes_snapshot.titulo_ltv` | CVM/B3/FRE/FII/SECURIT | percentual | `text_canonical` | — | não observado na medição | não observado | filtro, ordenação | não | não | `none` |
| `direitos_obrigacoes_snapshot.agregado_valor` | CVM/B3/FRE/FII/SECURIT | BRL | `text_canonical` | — | variável (0 casas observadas) | 920865738 / 920865738 | filtro, ordenação | não | não | `none` |

`default_fundamental_inventory()` e `default_rights_inventory()` registram
exatamente essas matrizes; os codecs de fundamentos e de direitos usam o codec
central para payload e projeção. Os decimais da carteira de direitos ficam no
payload em texto canônico, sem `float`, preservando ausência (`None`) e zero.

### Matriz decimal dos motores analíticos (Etapa 4)

A Etapa 4 classifica cada campo decimal dos resultados legados (Graham/Buffett
completo e `GB_SIMPLE_V1`) e das propostas técnica e relativa pelo uso a
jusante. `preco_referencia`, usado na detecção de causa e comparação, é
promovido para `INTEGER` escalado com escala 2 (BRL) e limites medidos de
0,01 a 208.639,00 (escala de preço da B3). Campos de entrada usados em hash e
comparação, indicadores técnicos e pontuações/percentis relativos de precisão
variável sem escala segura ficam como texto decimal canônico exato no payload
versionado (com `rounding_policy=none` e rejeição de `float`), sem arredondamento
silencioso. Campos apenas de apresentação/metadado (`peso`, `escore`,
`pontuacao`, `cobertura`, `valor_normalizado`) permanecem no payload. A matriz
é registrada por `ANALYTICS_DECIMAL_FIELDS` (`analytics_decimals.py`) e
verificada contra este documento; nenhum campo analítico proposto pode ficar
sem classificação e estratégia.

| `table.field` | Fonte | Unidade | Estratégia | Escala | Precisão | Min/Max | Operações | Negativo | Literal | Arredondamento |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `analise_resultado.preco_referencia` | FUNDAMENTOS/MOTORES_ANALITICOS | BRL | `integer_scaled` | 2 | 2 casas | 0.01 / 208639.00 | comparação, detecção de causa | não | não | `none` |
| `analise_resultado_payload.entradas` | MOTORES_ANALITICOS | múltiplas | `text_canonical` | — | variável | ver payload | hash, comparação | sim | não | `none` |
| `analise_resultado_payload.peso` | GB/GRAHAM-BUFFETT/SIMPLIFICADO | peso admitido | `text_canonical` | — | variável | 0 / 100 | apresentação | não | não | `none` |
| `analise_resultado_payload.escore` | GB/GRAHAM-BUFFETT/SIMPLIFICADO | pontos | `text_canonical` | — | variável | 0 / 100 | apresentação | não | não | `none` |
| `analise_resultado_payload.pontuacao` | GB/GRAHAM-BUFFETT/SIMPLIFICADO | pontos | `text_canonical` | — | variável | 0 / 100 | apresentação | não | não | `none` |
| `analise_resultado_payload.cobertura` | GB/GRAHAM-BUFFETT/SIMPLIFICADO | fração | `text_canonical` | — | variável | 0 / 1 | apresentação | não | não | `none` |
| `analise_resultado_payload.valor_normalizado` | GB/GRAHAM-BUFFETT/SIMPLIFICADO | múltiplas | `text_canonical` | — | variável | ver payload | apresentação | sim | não | `none` |
| `analise_resultado_payload.indicadores_sma_20` | ANALISE_TECNICA | BRL | `text_canonical` | — | variável | 0.01 / 208639.00 | cálculo, comparação, apresentação | não | não | `none` |
| `analise_resultado_payload.indicadores_sma_50` | ANALISE_TECNICA | BRL | `text_canonical` | — | variável | 0.01 / 208639.00 | cálculo, comparação, apresentação | não | não | `none` |
| `analise_resultado_payload.indicadores_sma_200` | ANALISE_TECNICA | BRL | `text_canonical` | — | variável | 0.01 / 208639.00 | cálculo, comparação, apresentação | não | não | `none` |
| `analise_resultado_payload.indicadores_rsi_14` | ANALISE_TECNICA | pontos (0-100) | `text_canonical` | — | variável | 0 / 100 | cálculo, comparação, apresentação | não | não | `none` |
| `analise_resultado_payload.indicadores_macd` | ANALISE_TECNICA | BRL | `text_canonical` | — | variável | ver payload | cálculo, comparação, apresentação | sim | não | `none` |
| `analise_resultado_payload.indicadores_macd_sinal` | ANALISE_TECNICA | BRL | `text_canonical` | — | variável | ver payload | cálculo, comparação, apresentação | sim | não | `none` |
| `analise_resultado_payload.indicadores_macd_histograma` | ANALISE_TECNICA | BRL | `text_canonical` | — | variável | ver payload | cálculo, comparação, apresentação | sim | não | `none` |
| `analise_resultado_payload.indicadores_atr_14` | ANALISE_TECNICA | BRL | `text_canonical` | — | variável | 0 / ver payload | cálculo, comparação, apresentação | não | não | `none` |
| `analise_resultado_payload.indicadores_volume_medio_20` | ANALISE_TECNICA | quantidade | `text_canonical` | — | variável | 0 / ver payload | cálculo, comparação, apresentação | não | não | `none` |
| `analise_resultado_payload.qualidade_pontuacao` | AVALIACAO_RELATIVA | percentil (0-100) | `text_canonical` | — | variável | 0 / 100 | comparação, ordenação, apresentação | não | não | `none` |
| `analise_resultado_payload.qualidade_cobertura` | AVALIACAO_RELATIVA | fração | `text_canonical` | — | variável | 0 / 1 | comparação, ordenação, apresentação | não | não | `none` |
| `analise_resultado_payload.preco_pontuacao` | AVALIACAO_RELATIVA | percentil (0-100) | `text_canonical` | — | variável | 0 / 100 | comparação, ordenação, apresentação | não | não | `none` |
| `analise_resultado_payload.preco_cobertura` | AVALIACAO_RELATIVA | fração | `text_canonical` | — | variável | 0 / 1 | comparação, ordenação, apresentação | não | não | `none` |
| `analise_resultado_payload.percentil_indicador` | AVALIACAO_RELATIVA | percentil (0-100) | `text_canonical` | — | variável | 0 / 100 | comparação, ordenação, apresentação | não | não | `none` |
| `analise_resultado_payload.peso_indicador` | AVALIACAO_RELATIVA | peso relativo | `text_canonical` | — | variável | 0 / 100 | cálculo, apresentação | não | não | `none` |
| `analise_resultado_payload.valor_indicador` | AVALIACAO_RELATIVA | múltiplas | `text_canonical` | — | variável | ver payload | cálculo, comparação, apresentação | sim | não | `none` |
| `snapshot_analitico.indicadores_brutos` | AVALIACAO_RELATIVA | múltiplas | `text_canonical` | — | variável | ver payload do snapshot | cálculo, comparação | sim | não | `none` |

### Matriz decimal do mapa mental e das avaliações qualitativas (Etapa 6)

A medição do legado real de mapa mental encontrou 7 arquivos em
`mind-maps/*.json` (1.777.191 bytes no total; maior payload `GGRC11.json` com
309.072 bytes), com 193 fontes processadas, 3 triagens de notícias, 1.192
unidades de investigação, 128 elementos, 55 relações, 282 evidências em
elementos/relações, 31 questões em aberto e 6 registros de evolução. Todas as
128 confianças de elementos observadas são `float` entre `0.4` e `1.0`. O
diretório legado `fundamental-qualitative` estava ausente no acervo medido (0
arquivos e 0 avaliações); os campos qualitativos seguem o contrato estruturado
do domínio. O maior payload (309.072 bytes) comporta-se sem truncamento: o
limite `LENGTH` de conexão é 64 MiB e o payload é vinculado como parâmetro
(`SQL_LENGTH` limita apenas o texto do comando).

`mapa_mental_elemento.confianca` é um escore aproximado produzido pela LLM e usa
`REAL` com justificativa explícita (não é valor financeiro); a confiança e o
`valor_rubrica` das avaliações qualitativas são decimais exatos e usam
`text_canonical` pelo componente central, sem `float` e sem arredondamento. O
payload do mapa mantém a confiança no mesmo formato aproximado, enquanto o
payload qualitativo preserva os decimais em texto canônico exato.

| `table.field` | Fonte | Unidade | Estratégia | Escala | Precisão | Min/Max observados | Operações | Negativo | Literal | Arredondamento |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `mapa_mental_elemento.confianca` | LLM/mapa mental | fração (0..1) | `real` (aproximado justificado) | — | aproximada (escore subjetivo da LLM) | 0.4 / 1.0 | apresentação | não | não | `none` |
| `avaliacao_qualitativa.confianca` | LLM/avaliação qualitativa | fração (0..1) | `text_canonical` | — | variável (Decimal exato do payload) | não observado na medição | comparação, apresentação | não | não | `none` |
| `avaliacao_qualitativa.valor_rubrica` | LLM/avaliação qualitativa | pontos (0-100) | `text_canonical` | — | variável (Decimal exato do payload) | não observado na medição | comparação, ordenação, apresentação | não | não | `none` |

`default_mapa_mental_inventory()` registra exatamente essa matriz e
`verificar_campos_obrigatorios` reprova qualquer campo decimal proposto sem
classificação/estratégia.

### Matriz decimal de Performance (Etapa 7)

A medição do legado de Performance (`performance/latest.json` e
`performance/<sha256>.json`) não encontrou campos financeiros exatos: retornos,
retorno do índice e excesso são valores aproximados calculados em ponto
flutuante pelo próprio domínio de performance. A matriz registra esses campos
como `REAL` com justificativa explícita de aproximação, unidade e magnitude;
eles nunca são convertidos para `TEXT`, e `observations`/`suspicious_event`
permanecem `INTEGER`. A leitura não recalcula nem arredonda os valores. A
matriz é registrada por `PERFORMANCE_DECIMAL_FIELDS`
(`performance_decimals.py`) e verificada por `verificar_campos_obrigatorios`.

| `table.field` | Fonte | Unidade | Estratégia | Escala | Precisão | Min/Max | Operações | Negativo | Literal | Arredondamento |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `performance_snapshot_ticker.ticker_return` | performance/B3 | percentual | `real` (aproximado justificado) | — | aproximada (float do domínio) | -100 / 1000 | exibição, ordenação, comparação | sim | não | `none` |
| `performance_snapshot_ticker.index_return` | performance/índice | percentual | `real` (aproximado justificado) | — | aproximada (float do domínio) | -100 / 1000 | exibição, comparação | sim | não | `none` |
| `performance_snapshot_ticker.excess_pp` | performance/excesso | pontos percentuais | `real` (aproximado justificado) | — | aproximada (diferença de retornos) | -1000 / 1000 | exibição, ordenação, comparação | sim | não | `none` |
| `performance_cache_ticker.ticker_return` | performance/B3 | percentual | `real` (aproximado justificado) | — | aproximada (float do domínio) | -100 / 1000 | exibição, ordenação, comparação | sim | não | `none` |
| `performance_cache_ticker.index_return` | performance/índice | percentual | `real` (aproximado justificado) | — | aproximada (float do domínio) | -100 / 1000 | exibição, comparação | sim | não | `none` |
| `performance_cache_ticker.excess_pp` | performance/excesso | pontos percentuais | `real` (aproximado justificado) | — | aproximada (diferença de retornos) | -1000 / 1000 | exibição, ordenação, comparação | sim | não | `none` |

## 8. Importação legada e cutover

### Framework de importação

- Tabela `import_runs`: origem/domínio/dataset, tipo de dado, período, status
  (`running`, `completed`, `failed`), contagens de lidos/inseridos/atualizados/
  ignorados/inconsistentes, checkpoint, inconsistências (JSON), erro, timestamps
  e versão da aplicação.
- Tabela `import_items`: ledger de chaves naturais/hashes por
  domínio/dataset, garantindo idempotência entre execuções.
- Cada lote é processado em **uma transação** (`BEGIN IMMEDIATE`) junto com a
  atualização de contadores/checkpoint da execução. Falha no lote reverte dados,
  ledger e progresso; a execução é marcada `failed` com o último checkpoint
  consistente e a mensagem de erro.
- Registros inválidos (erros de origem ou chave natural ausente) são contados
  como inconsistentes e registrados no relatório; a política padrão é continuar
  e reportar, preservando os dados originais. Chave já confirmada com o mesmo
  hash é ignorada (reprocessamento idempotente); hash divergente é aplicado pelo
  escritor de domínio (que registra `updated` ou decide preservar histórico).
- Retomada: com `resume=True`, a execução busca o checkpoint da última execução
  `failed`/`running` da mesma origem/domínio/dataset e prossegue dele sem
  repetir lotes confirmados. Também é possível informar `resume_checkpoint`.
- A fonte é somente leitura; arquivos legados permanecem inalterados ao final
  de sucesso ou falha. O framework é genérico e não conhece os domínios; cada
  importador fornece fonte/escritor específicos.

### Importadores do domínio de mercado

O domínio `mercado` importa os stores legados pelo framework existente,
sempre em modo somente leitura e com caminhos relativos à raiz lógica:

| Dataset | Store legado | Conteúdo importado |
| --- | --- | --- |
| `fund_identity` | `fund_identity/<TICKER>.json` | identidade do fundo (ticker, idFNET, id primário, nome, CNPJ, tipo); aliases ausentes ficam nulos |
| `fund_resolution` | `fund_resolution_*.json` | identidade positiva usada na resolução de ticker |
| `fund_classes` | `fund_classes_*.json` | classes/idFNET e aliases de identidade sem inventar ticker |
| `codecvm` | `codecvm_*.json` | aliases `code_cvm`, CNPJ, ISIN, `tipo_bdr` e nome de empresa listada; negativos são ignorados |
| `portfolio` | `portfolio_<ÍNDICE>.json` | snapshot de carteira com `observado_em` de `cached_at` e `data_referencia` nula |
| `fundos_listados` | `fundos_listados_*.json` | snapshot de listagem com total, completude e membros |
| `index_history` | `index_history_<ÍNDICE>_<ANO>.json` | fechamentos por `(índice, data)` |
| `short_interest` | `b3_emprestimos_*.json` | saldos inteiros por ticker/data; enriquecimento nulo no legado |
| `cotacoes_csv` | `AAAA-MM-DD.csv` | proveniência (caminho relativo + SHA-256 + data) e cotações `CASH` normalizadas; o CSV bruto permanece intacto |

Cada arquivo usa chave natural/hash no `import_items`; CSVs usam o SHA-256 do
conteúdo e registram divergência (`divergencia=1`) quando a mesma data recebe
outro hash, sem apagar o arquivo anterior. O checkpoint guarda o último arquivo
confirmado do lote, permitindo retomada após falha. Lotes são transacionais e
uma falha reverte dados, ledger e progresso.

### Chaves naturais, aliases e proventos

- `instrumento` tem chave substituta inteira; aliases ativos são únicos por
  `(tipo, valor)` por índice único parcial (`vigente_ate IS NULL`). Mudança de
  ticker encerra o alias anterior com `vigente_ate` e grava o novo, mantendo o
  histórico consultável. Categoria e mercado são atributos do instrumento,
  distintos dos aliases; `idFNET` é obrigatório para reconstruir identidade de
  fundo.
- `cotacao_diaria` usa chave natural `(instrumento_id, data_pregao, segmento)`;
  `arquivo_mercado_b3` é único por `(data_pregao, hash_sha256)`.
- `indice_carteira_snapshot` compara o hash canônico da composição com o último
  snapshot do índice e só grava novo quando muda; `data_referencia` fica nula
  quando o legado não a fornece.
- `listagem_fundos_snapshot` registra `total_records`, `completa` e hash;
  somente a última listagem completa é vigente, e uma parcial não substitui a
  completa.
- `indice_fechamento` usa chave natural `(indice, data)`; o ano corrente pode
  ser completado/atualizado e anos anteriores não são sobrescritos com valores
  diferentes.
- `short_interest` usa chave natural `(instrumento_id, data_referencia)` e
  campos opcionais de ISIN/empresa/tipo/mercado; a nova aquisição enriquece os
  aliases do instrumento.
- `provento` usa chave natural normalizada
  `instrumento_id|tipo|data-base (ou primeira data disponível)|valor canônico`
  para deduplicar o mesmo evento entre fontes, e um `hash_conteudo` SHA-256 dos
  campos normalizados. Evidências ficam em `provento_evidencia` (fonte,
  prioridade, documento relativo, id e URL), sem duplicar por fonte/documento.
  A prioridade configurada é registrada por evidência/provento
  (`B3=1`, `CVM=2`, `FUNDAMENTUS=3`, `BDR=4`; vence o menor valor). O valor
  canônico em `TEXT` preserva todas as casas e o literal original fica em
  `valor_por_unidade_literal`; eventos societários sem fonte não são criados.

### Validação de equivalência e cutover

A validação do domínio de mercado compara cada dataset legado com o banco:
identidade campo a campo, aliases de resolução/classes/codeCVM, contagem, datas,
tickers e valores das cotações, composição/instante observado das carteiras,
itens/total das listagens completas, fechamentos por índice/ano, mapas de
short interest (com campos enriquecidos nulos no legado) e proventos
representativos/consistência de chave e evidência. Divergências reprovam a
validação e bloqueiam o cutover.

A operação explícita `flowscope persistencia migrar-mercado` executa
importar → validar → backup obrigatório → cutover, imprime um relatório JSON
estruturado e retorna erro sem ativar SQLite se importação ou validação falhar.
O arranque não importa dados nem altera `cutover_state`. Reexecuções após o
cutover reportam o estado atual sem duplicar dados nem repetir a ativação; o
rollback explícito restaura o backup e volta `active_source='legacy'`.

### Portas, consumidores e convivência pós-cutover

Os consumidores (`DataRepository`, `IndexHistoryRepository`,
`LoadIndexPortfolioUseCase`, `B3FundRepository`/identidade, short interest,
Fundamentos/dividendos/Performance e extração B3/BDR) consultam o gate
`cutover_state` do domínio `mercado`: enquanto `legacy`, mantêm exatamente o
comportamento anterior; quando `sqlite`, leem apenas os repositórios
persistidos. A aquisição pós-cutover grava dados estruturados no SQLite e
mantém no cache apenas originais (CSV/HTML/PDF) e metadados de revalidação ou
frescor (sem payload JSON de carteira, listagem, resolução, identidade,
histórico de índice ou short interest). Os stores JSON legados ficam no lugar e
não são consultados como fonte de verdade após o cutover; a consolidação/remoção
fica para a Etapa 7. `informe-mensal`, catálogo documental, PDFs BDR e demais
documentos permanecem originais referenciados por caminho relativo; valores
fundamentalistas pertencem à Etapa 3 e `llm-chat-rag` permanece fora.

`CutoverService` aplica o contrato por domínio:

1. `validate_domain(domain, checks)`: consolida comparações (quantidade de
   registros, ativos, intervalos de datas, valores de referência, campos
   ausentes, duplicidades, consultas representativas). Validação vazia é
   rejeitada; relatório reprovado registra `equivalence_validated=0`.
2. `cutover(domain)`: exige validação aprovada (senão bloqueia); gera backup
   obrigatório verificado; grava `active_source='sqlite'` e o caminho do backup
   em `cutover_state` (troca explícita de fonte de verdade, sem duas fontes).
3. `rollback(domain)`: restaura o backup do cutover, volta
   `active_source='legacy'` e exige nova validação antes de novo cutover.
4. Referências a arquivos legados usam caminho relativo à raiz lógica
   (`legacy_reference`/`resolve_legacy_reference`); nenhum arquivo é movido ou
   renomeado. O mecanismo antigo só é removido após validação, backup e
   regressão aprovados, sem manter duas fontes de verdade.

### Importadores da Etapa 3 e identidade I1

A Etapa 3 usa o framework existente para dois domínios independentes, sempre
em modo somente leitura e com checkpoint no último arquivo confirmado:

| Domínio | Dataset | Store legado | Chave natural / hash |
| --- | --- | --- | --- |
| `fundamentos` | `fundamentos` | `<cache>/fundamentos/<TICKER>.json` | `TICKER\|data` por observação; hash SHA-256 do registro normalizado (sem recálculo da análise) |
| `direitos_obrigacoes` | `direitos_obrigacoes` | `<cache>/direitos-obrigacoes/<TICKER>.json` | ticker por snapshot corrente; hash SHA-256 do JSON legado normalizado |

- **Fundamentos:** cada arquivo produz um registro por observação `data ->
  registro`, validando `schema_version`, `completa`, `parser_version`,
  `fetched_at` e a análise decodificável. Registros inválidos (JSON inválido,
  chave/data ausente ou versão não decodificável) viram `records_inconsistent`
  sem interromper o restante. A importação preserva o conteúdo sem executar o
  pipeline de análise nem recalcular valores, inclusive versões antigas de
  schema, e não reescreve os arquivos legados.
- **Direitos/obrigações:** cada arquivo produz um snapshot corrente completo
  (fontes, obrigações, direitos, agregados e ausências), preservando
  `parser_version`, `data_referencia`, `adquirido_em`, assinatura e decimais
  exatos sem executar a aquisição CVM/B3. Reexecução com o mesmo hash é
  ignorada pelo ledger; hash divergente substitui o snapshot pelo escritor.
- **Identidade (I1):** para cada ticker, o importador resolve primeiro o alias
  de ticker ativo; sem ele, busca alias histórico e vincula ao instrumento
  existente sem reativá-lo; se não houver instrumento, cria um instrumento
  mínimo com apenas o alias de ticker observado (fonte `FUNDAMENTOS` ou
  `DIREITOS_OBRIGACOES`), sem inventar CNPJ, ISIN, nome ou outros aliases. O
  relatório de cada importação inclui `identidade` com as contagens
  `alias_ativo`, `alias_historico` e `instrumento_minimo_criado`.
- Os lotes são transacionais pelo framework; falha reverte dados, ledger e
  progresso, registra a execução `failed` com último checkpoint consistente e
  permite retomada. Os arquivos legados permanecem intactos ao final.

### Equivalência, cutover e operação da Etapa 3

- **Gates independentes:** `fundamentos` e `direitos_obrigacoes` têm validação,
  backup e estado próprio em `cutover_state`; o cutover de um domínio não altera
  o outro.
- **Equivalência de fundamentos:** compara contagem, instrumentos, datas por
  instrumento, versão de schema, completude, `parser_version`, `fetched_at`,
  análise decodificada do payload, coerência entre colunas tipadas e payload e
  distinção entre ausência e zero (projeção esperada x colunas). Divergência
  reprova e bloqueia o cutover.
- **Equivalência de direitos/obrigações:** compara instrumentos, contagem de
  snapshots, cabeçalho tipado (`parser_version`, `data_referencia`,
  `adquirido_em`, assinatura, `cnpj`, `tipo_ativo`), carteira decodificada campo
  a campo e contagens de obrigações, direitos, agregados, ausências e fontes.
- **Operação explícita:** `flowscope persistencia migrar-fundamentos` e
  `flowscope persistencia migrar-direitos-obrigacoes` executam importar →
  validar → backup obrigatório → cutover, imprimem relatório JSON estruturado e
  retornam erro sem ativar SQLite se importação ou validação falhar. Nada é
  importado ou alterado no arranque. Reexecuções após o cutover informam o
  estado atual sem duplicar dados; o rollback explícito restaura o backup e
  volta `active_source='legacy'`, exigindo nova validação.
- **Portas e convivência:** `GatedFundamentalHistoryStore` e
  `GatedTitulosRepository` na composição escolhem legado ou SQLite por
  `cutover_state`; antes do cutover o comportamento anterior é mantido, depois
  leituras e gravações usam somente SQLite (sem dual-write; os JSON legados
  permanecem no lugar para a Etapa 7). O painel de evolução e demais consultas
  continuam limitados à janela visível de 365 dias (R3b), enquanto o banco
  preserva observações expiradas sem expurgo automático. A árvore/Chat de
  direitos e obrigações continua cache-only, sem downloads na navegação.

### Motores analíticos: importação, equivalência, cutover e leitura

- **Modelo:** `analise_resultado` é append-only por execução, com identidade
  `(instrumento, tipo_analise, perfil, versao_algoritmo, data_referencia)`,
  `fingerprint_entradas`, `status`, `schema_version`, `origem` (`calculo`/
  `importado`), projeção `preco_referencia` escalada, `payload_json` versionado,
  execução, datas e `snapshot_hash` opcional com FK. `snapshot_analitico` é
  imutável e endereçado pelo hash SHA-256 canônico do envelope
  `(tipo, schema_version, payload)`; o mesmo snapshot é idempotente e conteúdo
  diferente gera novo hash. `payload` inválido é tratado como ausência na
  leitura. Versões antigas de payload continuam decodificáveis pelo codec do
  motor.
- **Leitura e invalidação:** o acerto de cache exige tipo, perfil, versão do
  algoritmo e `fingerprint_entradas` correntes iguais. Divergência de dado,
  algoritmo ou perfil não apaga o histórico e leva ao cálculo em background.
  Resultado importado sem fingerprint é servido como último conhecido para
  exibição/evolução, mas nunca satisfaz cache hit; um novo cálculo com
  fingerprint corrente passa a ser a leitura corrente, preservando o importado.
  A grade, a evolução e o mapa mental apenas leem resultados persistidos, sem
  validar fingerprint nem calcular na renderização.
- **Importação legada:** `fundamental-ratings/*.jsonl` (tipo `graham_buffett`,
  perfil `gb_complete_v1`) e `fundamental-ratings-simple/*.jsonl` (tipo
  `gb_simple`, perfil `gb_simple_v1`) são lidos somente para leitura pelo
  framework de importação, com lotes transacionais, chave natural
  `TICKER|linha`, hash de conteúdo, checkpoint, retomada e resolução de
  identidade I1 (`alias_ativo`/`alias_historico`/`instrumento_minimo_criado` com
  fonte `MOTORES_ANALITICOS`, sem inventar aliases). Versões de schema, perfil,
  versões de algoritmo/critérios/parâmetros, `execution_id`, `created_at`,
  fingerprint existente, data e payload são preservados sem recalcular;
  linhas corrompidas viram inconsistentes e o relatório informa
  `linhas_sem_fingerprint`. Os arquivos legados permanecem intactos no local.
- **Equivalência e cutover:** o domínio `motores_analiticos` em `cutover_state`
  tem validação, backup, cutover e rollback próprios. A validação compara
  contagens, instrumentos/tickers, históricos, perfis/versões, fingerprints
  existentes, payload decodificado e distinção entre ausência e zero; divergência
  reprova e bloqueia o cutover. `GatedFundamentalRatingStore` e
  `GatedFundamentalSimplificadoStore` selecionam legado ou SQLite pela fonte
  ativa, sem dual-write; depois do cutover não há leitura do JSONL como fonte de
  verdade. O rollback restaura o backup verificado e volta para `legacy`,
  exigindo nova validação. Nada é importado nem alterado no arranque.
- **Operação explícita:** `flowscope persistencia migrar-motores-analiticos`
  executa importar → validar → backup obrigatório → cutover, imprime relatório
  JSON estruturado e retorna erro sem ativar SQLite em falha. Reexecução após o
  cutover informa `reexecucao=true` sem duplicar resultados.

### Documentos e notícias: importação, equivalência, FTS5 e cutover (Etapa 5)

- **Domínio e identidade:** `documento` tem identidade lógica
  `(escopo, chave_estavel)`, onde o escopo é `documentos:<TICKER>` ou
  `noticias` e a chave é o caminho relativo confinado à raiz lógica.
  `documento_conteudo` versiona hashes SHA-256 observados no slot; substituir o
  arquivo no mesmo caminho registra nova versão sem invalidar `documento_texto`
  ou `documento_resumo`. Caminhos absolutos, com `..` ou fora da raiz são
  rejeitados sem acessar arquivos. Metadados de notícia (seção, título, data,
  categoria, URL) e do documento (ticker, fonte, categoria, ano, mês, tipo)
  ficam no slot lógico; `instrumento_id` é resolvido por identidade existente,
  sem inventar ativo.
- **Registros derivados:** `guidance_avaliacao` guarda método, data do
  relatório, caminho do PDF, resultado ou ausência, proveniência e
  `documento_id` reconciliado por hash/caminho quando existir;
  `direitos_obrigacoes_inferencia` guarda itens por documento de origem com
  `parser_version`, proveniência, trecho, confiança, data e identidade
  canônica, e um cabeçalho por ticker distingue ausência de carteira vazia.
  `documento_vinculo` liga documentos a eventos/ativos/evidências de proventos
  reconciliadas por caminho relativo. `documento_hash_registro` e
  `documento_url_registro` são independentes por escopo; duplicatas por hash
  preservam o primeiro canônico e a poda remove derivados e URLs do caminho.
- **Matriz decimal da Etapa 5:** a medição do legado real encontrou maior texto
  de 29.507.272 bytes (29.334.880 caracteres) e 159.719.701 bytes em 4.768
  registros de `document-texts`; `LENGTH` foi elevado a 64 MiB sem truncamento.
  Os valores de guidance (`valor_min`/`valor_max`) somam 416 leituras, entre
  `0.004` e `1.75`, com até 4 casas observadas, e usam texto decimal canônico
  exato (sem arredondamento e rejeitando `float`). A confiança das inferências
  (`0..1`) é escore aproximado da LLM e usa `REAL` com justificativa explícita;
  não é valor financeiro. Todos os campos decimais propostos estão
  classificados em `documents_decimals.py` e verificados por
  `verificar_campos_obrigatorios`.

| `table.field` | Fonte | Unidade | Estratégia | Escala | Precisão | Min/Max observados | Operações | Negativo | Literal | Arredondamento |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `guidance_avaliacao.valor_min` | guidance/RG | BRL/cota | `text_canonical` | — | variável (até 4 casas observadas) | 0.004 / 1.75 | comparação, apresentação | não | não | `none` |
| `guidance_avaliacao.valor_max` | guidance/RG | BRL/cota | `text_canonical` | — | variável (até 4 casas observadas) | 0.004 / 1.75 | comparação, apresentação | não | não | `none` |
| `direitos_obrigacoes_inferencia.confianca` | LLM/inferência | fração (0..1) | `real` (aproximado justificado) | — | aproximada | 0 / 1 | apresentação | não | não | `none` |

- **FTS5 lexical:** `documento_busca` é a projeção derivada dos campos
  pesquisáveis (`titulo`, `resumo`, `texto`) e `documento_busca_fts` é uma
  tabela virtual FTS5 de conteúdo externo (`content='documento_busca'`,
  `content_rowid='documento_id'`) com tokenizer
  `unicode61 remove_diacritics 2`. Escritas de metadados, resumo ou texto
  sincronizam projeção e FTS na mesma transação; remoções atualizam o índice;
  `reconstruir_fts()` apaga e reconstrói a projeção e o índice a partir do
  conteúdo persistido. A consulta trata a entrada como dado: os termos são
  extraídos e citados/escapados, operadores FTS (`OR`, `NEAR`, `*`, aspas) são
  termos comuns e `MATCH ?` é sempre parametrizado. O ranking usa `bm25` com
  pesos `titulo` > `resumo` > `texto` e desempate determinístico por caminho e
  campo; o trecho não marcado é limitado a 200 caracteres; a página é limitada
  a 20 resultados com cursor estável e sinalização de truncamento. Consulta
  vazia, sem termo válido ou acima de 500 caracteres resulta em
  `consulta_invalida`. A busca lexical é separada de `buscar` (substring/regex,
  teto 50) e `buscar_semantico` (vetorial opcional), exposta por
  `buscar_textual`, `nav_buscar_textual`, `nav buscar-textual` e pelo chat; sem
  fonte `sqlite` ativa ou em falha devolve `indice_indisponivel` com dica de
  `buscar`/`obter`. O mapa mental usa o índice apenas como pré-filtro de
  notícias por ticker, com validação exata de menção, ordem/tetos do catálogo e
  fallback legado; `IndiceLexical` de evidências continua em memória sobre as
  fontes coletadas.
- **Importação e equivalência:** o framework existente importa
  `document-summaries`, `document-texts` (shards e `NOTICIAS.json`),
  `noticias/index.json` (itens e marcadores), `document-hashes`,
  `url-downloads`, `guidance` (v1/v2) e
  `direitos-obrigacoes/inferencias`, em lotes transacionais com chave
  natural/hash, checkpoint, retomada e idempotência; arquivos legados ficam
  intactos e entradas corrompidas/órfãs são contabilizadas. A validação compara
  contagens/chaves/metadados, resumos, textos, hashes, URLs, guidance,
  inferências (ausência versus vazio) e candidatos de notícias por ticker via
  FTS × varredura legada; divergência bloqueia o cutover. A operação
  `flowscope persistencia migrar-documentos-noticias` executa importar →
  reconstruir/validar FTS → validar → backup obrigatório verificado → cutover,
  com relatório JSON, reexecução idempotente e rollback explícito para
  `legacy`; nada é migrado no arranque.
- **Gate e consumidores:** stores de texto/resumo/índice/hash/URL, catálogos,
  aquisição, housekeeping, ledger de guidance, inferências e painéis usam
  adaptadores gateados por `cutover_state` do domínio `documentos_noticias`:
  antes do cutover mantêm o comportamento legado e depois leem/gravam somente
  SQLite, sem dual-write. O filtro substring/regex das árvores permanece
  inalterado e apenas passa a ler textos/resumos do repositório persistido.

### Mapa mental e avaliações qualitativas: persistência, gate e cutover (Etapa 6)

- **Mapa mental corrente:** `mapa_mental` guarda um único estado corrente por
  ticker (sem snapshots completos por atualização), resolvido pela identidade I1
  (`MAPA_MENTAL`), com `schema_version`, `prompt_version`, `modelo`, datas,
  `hash_conteudo` SHA-256 e `payload_json` canônico versionado produzido por
  `MindMapCodec` sobre o codec de domínio existente. A leitura reconstrói o
  `MapaMental` sem recálculo e tolera ausência ou payload corrompido retornando
  ausência com aviso. `investigacao` e `triagem_noticias` permanecem no payload.
- **Projeções derivadas:** fontes, elementos, relações, evidências, questões e
  evolução são substituídas na mesma transação do upsert do payload; falha
  reverte payload e projeções juntos. `reconstruir_projecoes()` regenera as
  projeções a partir do payload. Evidências preservam a referência bruta
  (`id_fonte`, `tipo_fonte`, `titulo`, `caminho_ou_url`, `data`, `trecho`) e só
  vinculam `documento_id` quando o caminho/chave resolve para documento
  persistido existente (preferindo o escopo documental do ticker), sem inventar
  vínculo. A confiança do elemento é o escore aproximado `REAL` justificado na
  matriz; `float` continua rejeitado em qualquer valor financeiro/payload fora
  desse campo.
- **Avaliações qualitativas:** `avaliacao_qualitativa` usa chave única
  `(ticker, criterio)` e identidade I1 (`AVALIACAO_QUALITATIVA`), preservando
  conclusão, evidências, fontes, data de referência, premissas, confiança,
  limitações, modelo, `prompt_version`, `valor_rubrica`, recomendação,
  contradição e validade sem revalidar/recalcular na leitura.
  `avaliacao_qualitativa_evidencia` é projeção reconstruível. `confianca` e
  `valor_rubrica` usam `text_canonical` exato (sem `float` e sem arredondamento,
  distinguindo `NULL` de zero) e o payload preserva os mesmos valores.
- **Gate e consumidores:** `GatedMindMapStore` e
  `GatedQualitativeEvaluationStore` selecionam o store legado ou o adaptador
  SQLite pela fonte ativa dos domínios `mapa_mental` e
  `avaliacoes_qualitativas`. `montar_adaptadores_mapa_mental` recebe
  `repo`/`gate` e propaga o store gateado ao painel, à atualização incremental,
  à árvore `/mapa-mental` e ao CLI/MCP; o provedor qualitativo gateado é
  injetado no serviço de avaliação fundamentalista na composição. Não há
  dual-write: após o cutover a escrita ocorre somente no SQLite e os arquivos
  legados não são lidos como fonte de verdade, permanecendo intactos para a
  Etapa 7.
- **Assinatura de estado do Chat AI:** a porta `MindMapStore` expõe
  `tokens_estado()` determinísticos por ticker — no legado, caminho e `mtime`;
  no SQLite, `ticker` e `hash_conteudo`. A assinatura do Chat incorpora esses
  tokens além de caminhos/`mtime` e da watchlist, de modo que criar ou atualizar
  um mapa invalida a navegação e recomputa o manifesto nas duas fontes; estado
  sem mudança mantém o manifesto byte-a-byte idêntico. O índice FTS5 permanece
  restrito aos escopos `/documentos` e `/notícias`, sem novo índice ou escopo
  para `/mapa-mental`.
- **Importação e equivalência:** os datasets `mapas_mentais` (`mind-maps/*.json`,
  chave natural `TICKER`, um registro por arquivo com hash do payload) e
  `avaliacoes_qualitativas` (`fundamental-qualitative/*.json`, chave
  `TICKER|criterio`, hash de conteúdo) usam o framework existente em modo
  somente leitura, com lotes transacionais, checkpoint no último arquivo
  confirmado, retomada, idempotência e contagem de identidade I1. Arquivos ou
  entradas corrompidas/inválidas viram inconsistentes sem interromper os demais,
  e o legado permanece intacto. A equivalência do mapa compara tickers,
  metadados, hash, payload decodificado, fontes, triagem, investigação,
  elementos, relações, evidências, questões, evolução e projeções; a das
  qualitativas compara tickers/critérios, campos, evidências, datas e decimais
  exatos (distinguindo ausência de zero/vazio). Divergência reprova e bloqueia o
  cutover.
- **Operação explícita e rollback:** `flowscope persistencia migrar-mapa-mental`
  e `flowscope persistencia migrar-avaliacoes-qualitativas` executam importar →
  validar → backup obrigatório verificado → cutover, imprimem relatório JSON
  estruturado e não ativam SQLite em falha. Os domínios são independentes em
  `cutover_state`; reexecução após o cutover informa `reexecucao=true` sem
  duplicar dados e o rollback explícito restaura o backup e devolve o domínio a
  `legacy`. O arranque não importa nem altera `cutover_state`.

### Performance, calendário, metadados de frescor e housekeeping (Etapa 7)

- **Performance:** `performance_snapshot` (linha corrente única,
  `performance_snapshot_benchmark` e `performance_snapshot_ticker` com retornos,
  retorno do índice e excesso em `REAL` justificado e observações/flags
  `INTEGER`) e `performance_cache`/`performance_cache_ticker` indexados pela
  chave lógica versionada (`schema_version`, índice, data de referência,
  período, amostragem, tickers ordenados e base de retorno). O snapshot e o
  cache usam o gate do domínio `performance`; ausência, corrupção, schema
  divergente ou valor `TEXT` em coluna numérica são tratados como ausência sem
  recálculo. Importadores legados, equivalência (contexto, benchmarks, tickers,
  valores e flags) e cutover one-way reutilizam o framework existente.
- **Calendário:** `calendario_ano` (ano, versão de schema, origem, URL,
  instante, TTL, `published` e atualização) e `calendario_feriado` (data, dia da
  semana, nome e origem), com FK `ON DELETE CASCADE`. Preserva TTL por recência,
  anos passados imutáveis por expiração, marcador negativo (`published=0`),
  retenção `[ano_corrente-3, ano_corrente+1]`, proteção do ano corrente e
  leitura somente-cache sem escrita.
- **Metadados de frescor (`cache_estado`):** chave versionada, domínio,
  dataset, versões de parser/schema, instantes de cache/busca/revalidação/
  download, TTL, retenção, validadores HTTP/JSON e `payload_relativo` opcional.
  Payloads permanecem em arquivos atômicos em `<cache>/cache_estado_payloads/`;
  o banco não guarda HTML/ZIP/PDF. Metadado órfão ou payload ausente é cache
  miss. O `CacheManager` e os caches condicionais usam um gate
  (`cache_metadados`) via metadado injetado/registrado na composição, de modo
  que todos os consumidores leem/gravam frescor na fonte ativa sem JSON legado
  após o cutover.
- **Migração e cutover automáticos:** o orquestrador percorre a ordem
  `mercado → fundamentos → direitos_obrigacoes → motores_analiticos →
  documentos_noticias → mapa_mental → avaliacoes_qualitativas → performance →
  calendario → cache_metadados`, pulando domínios já em SQLite ou sem legado
  elegível. Para cada domínio executa importar → validar equivalência → backup
  verificado → ativar `active_source='sqlite'`, isolando falhas (o domínio
  permanece em `legacy` e é retomado na execução seguinte) sob o `ActionLock`.
  A automação é disparada em pontos de escrita (GUI em background, comandos de
  ação/atualização e preparação do MCP) e não em leituras puras. Na GUI, quando
  há domínios pendentes com legado elegível, a migração automática exibe um diálogo modal com barra
  de progresso determinada por etapas e log passo a passo de importação,
  validação, cutover e housekeeping, com opção de continuar em segundo plano;
  execuções sem pendências não abrem o diálogo. O cutover é one-way: nenhuma
  operação de runtime volta de SQLite para `legacy`.
- **Backup e restauração:** o cutover gera backup verificado antes da ativação
  (retenção padrão de 10, configurável) e o runner gera backup `pre-migration`.
  A restauração é explícita para recuperação de dados no SQLite (mantendo
  `active_source='sqlite'`), alertando/bloqueando quando o backup é anterior à
  importação e os arquivos legados já foram removidos pelo housekeeping.
- **Housekeeping com TTL:** allowlist declarativa
  (`housekeeping_registry.py`) de stores migrados removíveis. A remoção exige
  domínio em SQLite, equivalência aprovada, backup verificado existente, TTL
  vencido (`persistence.raw_ttl_days` em `config.json`, padrão 30, mínimo 1),
  hash atual igual ao importado, ausência de referências no banco e lock livre.
  Antes de remover arquivo de domínio suportado ainda não importado, o
  housekeeping aciona o importador/validador do domínio pelo framework
  (backfill); falha, divergência ou ausência de domínio bloqueiam a remoção.
  Originais (PDF/HTML/ZIP/CSV de proveniência fora da allowlist), bases CVM
  brutas, caches REV de providers, `config.json`, logs, locks e backups são
  preservados. `housekeeping_runs`/`housekeeping_items` registram journal
  idempotente (índice único por caminho para remoção/backfill), dry-run e
  tolerância a falha parcial por item. Execução automática ocorre em background
  após o cutover/janela configurada (padrão 24h,
  `persistence.housekeeping_interval_hours`), e o comando explícito
  `flowscope persistencia housekeeping [--dry-run]` imprime o relatório JSON.
- **Comandos manuais:** permanecem idempotentes
  `flowscope persistencia migrar-mercado|fundamentos|direitos-obrigacoes|motores-analiticos|documentos-noticias|mapa-mental|avaliacoes-qualitativas`,
  além de `persistencia housekeeping [--dry-run]`. Os novos domínios expõem
  serviços `PerformanceMigrationService`, `CalendarMigrationService` e
  `CacheMetadataMigrationService` na composição, integráveis ao orquestrador e
  a `flowscope persistencia migrar-*`.
- **Decommission e bootstrap:** importadores/parsers/validadores de equivalência
  são a única camada autorizada a ler arquivos legados; o runtime gateado só lê
  SQLite quando `active_source='sqlite'` e não recria arquivos legados após o
  cutover. A remoção efetiva dos arquivos legados depende do housekeeping com
  TTL validado na máquina do usuário; os importadores permanecem para migrar
  instalações antigas.

## 9. Inventário legado classificado por etapa

Classificações: **DSP** = dado estruturado persistente (migrar via framework);
**CFG** = configuração (permanece no filesystem); **ORIG** = arquivo original
(permanece no filesystem, referenciado por caminho relativo); **REV** = cache
revalidável (não migrar como blob); **TRANS** = transitório/lock (excluído do
banco com justificativa).

| Store/caminho conhecido | Classificação | Etapa responsável |
| --- | --- | --- |
| `~/.flowscope/config.json` | CFG | Não migrar; permanece em `~/.flowscope/config.json` |
| `~/.flowscope/logs/` | CFG/log | Não migrar; logs permanecem no filesystem |
| `<cache>/AAAA-MM-DD.csv` (cotações B3) | ORIG (CSV bruto) + DSP (cotações normalizadas) | Etapa 2 — `persistencia-mercado-ativos` |
| `<cache>/portfolio_<ÍNDICE>.json` | DSP | Etapa 2 — `persistencia-mercado-ativos` |
| `<cache>/fundos_listados_<TIPO>.json` | DSP | Etapa 2 — `persistencia-mercado-ativos` |
| `<cache>/fund_identity/<TICKER>.json` | DSP | Etapa 2 — `persistencia-mercado-ativos` |
| `<cache>/fund_classes_*.json`, `fund_resolution_*.json`, `codecvm_*.json` | DSP | Etapa 2 — `persistencia-mercado-ativos` |
| `<cache>/index_history_<ÍNDICE>_<ANO>.json` | DSP | Etapa 2 — `persistencia-mercado-ativos` |
| `<cache>/fundamentus_*proventos*.json` (HTML bruto de proventos) | REV/origem | Etapa 2 — `persistencia-mercado-ativos` (provento estruturado vai ao banco; HTML permanece como origem) |
| `<cache>/b3_emprestimos_btb-v1_*.json` (short interest) | DSP | Etapa 2 — `persistencia-mercado-ativos` |
| `<cache>/informe-mensal/...` | ORIG | Fora da Etapa 3; Etapa 5 — `persistencia-documentos-noticias` (metadados/catálogo); HTML permanece no lugar |
| `<cache>/bdr/...` (PDFs de avisos) | ORIG | Etapa 2 — referência relativa em evidência de provento; catálogo/metadados na Etapa 5; PDFs permanecem no lugar |
| `<cache>/fundamentos/<TICKER>.json` | DSP | Etapa 3 — `persistencia-fundamentos` (migrado; legado preservado até a Etapa 7) |
| `<cache>/direitos-obrigacoes/<TICKER>.json` | DSP | Etapa 3 — `persistencia-fundamentos` (DSP migrado para `direitos_obrigacoes_snapshot`) |
| `<cache>/direitos-obrigacoes/inferencias/<TICKER>.json` | DSP | Fora da Etapa 4; Etapa 5 — `persistencia-documentos-noticias` (identidade canônica de documento) |
| `<cache>/cvm/<DATASET>/<ANO>/` (ZIP/CSV/metadados brutos) | REV/ORIG | Fora da Etapa 3; brutos/metadados permanecem no cache (metadados/derivados nas Etapas 5/7) |
| `<cache>/documentos-relevantes/...` (PDFs) | ORIG | Etapa 5 — `persistencia-documentos-noticias` (metadados); PDFs no lugar |
| `<cache>/noticias/...` (HTML, `index.json`, `NOTICIAS-*.json`, shards, `hashes.json`, `url-downloads.json`) | ORIG/DSP | Etapa 5 — `persistencia-documentos-noticias` (metadados/textos vão ao banco; HTML no lugar) |
| `<cache>/document-summaries/...` | DSP | Etapa 5 — `persistencia-documentos-noticias` |
| `<cache>/document-texts/...` | DSP | Etapa 5 — `persistencia-documentos-noticias` |
| `<cache>/document-hashes/...` | DSP/REV | Etapa 5 — `persistencia-documentos-noticias` |
| `<cache>/url-downloads/...` | DSP/REV | Etapa 5 — `persistencia-documentos-noticias` |
| `<cache>/guidance/<TICKER>.json` | DSP | Fora da Etapa 4; Etapa 5 — `persistencia-documentos-noticias` (identidade canônica de documento) |
| `<cache>/fundamental-ratings/<TICKER>.jsonl` | DSP | Etapa 4 — `persistencia-motores-analiticos` (migrado; legado preservado até a Etapa 7) |
| `<cache>/fundamental-ratings-simple/<TICKER>.jsonl` | DSP | Etapa 4 — `persistencia-motores-analiticos` (migrado; legado preservado até a Etapa 7) |
| `<cache>/mind-maps/<TICKER>.json` | DSP | Etapa 6 — `persistencia-mapa-mental-chat` (migrado para `mapa_mental`; legado preservado até a Etapa 7) |
| `<cache>/fundamental-qualitative/<TICKER>.json` | DSP | Etapa 6 — `persistencia-mapa-mental-chat` (migrado para `avaliacao_qualitativa`; legado preservado até a Etapa 7) |
| `<cache>/performance/latest.json` | DSP/migrado | Etapa 7 — domínio `performance` (`performance_snapshot`); housekeeping: removível após TTL |
| `<cache>/performance/<sha256>.json` | DSP/migrado | Etapa 7 — domínio `performance` (`performance_cache`); housekeeping: removível após TTL |
| `<cache>/calendar/holidays/<ANO>.json` | DSP/migrado | Etapa 7 — domínio `calendario` (`calendario_ano`/`calendario_feriado`); housekeeping: removível após TTL |
| `<cache>/calendar/locks/calendar.lock` | TRANS | Excluído: lock de arquivo transitório; preservado |
| `<cache>/flowscope.acao.lock` | TRANS | Excluído: lock global de ação (`ActionLock`); preservado |
| `<cache>/<metadados de cache condicional/versões>` (`portfolio_*.json`, `fundos_listados_*.json`, `b3_emprestimos_*`, `index_history_*`, `fund_resolution_*`, `fund_classes_*`, `codecvm_*`) | DSP/REV | Dados estruturados classificados acima (Etapa 2); após o cutover da Etapa 7 os metadados de frescor vão para `cache_estado` (domínio `cache_metadados`) e os payloads permanecem em arquivo; housekeeping: payloads substituídos removíveis após TTL |
| `<cache>/<arquivos temporários e caches derivados revalidáveis>` | TRANS/REV | Excluído do banco: revalidável/transitório; preservado pelo housekeeping |

### Política consolidada da Etapa 7

| Domínio de cutover | Stores migrados | Política de housekeeping |
| --- | --- | --- |
| `performance` | `performance/latest.json`, `performance/<sha256>.json` | Removível após cutover, validação, backup verificado, hash igual e TTL |
| `calendario` | `calendar/holidays/<ANO>.json` | Removível após cutover, validação, backup verificado, hash igual e TTL (retenção própria de anos `[ano-3, ano+1]`) |
| `cache_metadados` | metadados de frescor dos caches condicionais/JSON | Apenas o frescor migra para `cache_estado`; payloads permanecem em arquivo e só são removíveis após cutover/validação/backup/TTL |
| Protegidos (fora da allowlist) | originais PDF/HTML/ZIP/CSV de proveniência, bases CVM brutas, caches REV de providers, `config.json`, logs, locks e backups | Nunca removidos |

Um novo mecanismo de persistência encontrado sem classificação neste inventário
bloqueia o cutover do domínio correspondente até ser classificado e associado a
uma etapa ou exclusão justificada.

## 10. Diagnóstico e operação

### Snapshot de runtime

`PersistenceDiagnostics.snapshot()` retorna
`PersistenceDiagnosticsSnapshot` com:

- versão efetiva do SQLite, versão do schema e versão da aplicação;
- disponibilidade e valores efetivos de cada `DBCONFIG` (incluindo
  indisponíveis);
- limites efetivos aplicados;
- estado do carregamento de extensões;
- capacidades compiladas relevantes (FTS3, FTS4, FTS5, R-Tree, SOUNDEX,
  DBSTAT, math functions, STAT4);
- caminho do banco, `page_size`, `journal_mode`, `wal_autocheckpoint` e
  `journal_size_limit` efetivos.

O snapshot é barato e registrado no arranque (`log_startup`) sem bloquear a
execução por versão ou opção ausente e sem expor dados sensíveis. O painel
`diagnosis-panel` existente é do domínio financeiro e não se confunde com este
diagnóstico.

### Relatório operacional read-only

`DiagnosticoOperacional.relatorio()` compõe, sem executar `integrity_check` e
sem escrever no banco:

- snapshot de runtime;
- caminho e tamanhos de `db`, `-wal`, `-shm` e da pasta de backups;
- estado dos backups (quantidade, tamanho total e último backup promovido),
  indicando zero backups sem falhar em banco novo;
- domínios de `cutover_state` (fonte ativa, equivalência, backup e atualização);
- último resultado conhecido de integridade e das demais manutenções
  (`maintenance_runs`);
- referências ausentes e artefatos órfãos;
- estatísticas por tabela via `dbstat` quando a capacidade está compilada,
  indicando `disponivel=false`/`motivo=capacidade_ausente` ou
  `consulta_indisponivel` sem fallback de contagem custosa; contagens baratas
  das tabelas operacionais podem acompanhar o relatório.

### Taxonomia de referências ausentes

A consulta reutiliza `REFERENCIAS` de `housekeeping_references.py` e resolve
caminhos relativos por `DataPaths.resolve_legacy_path`, reportando por classe
com total e amostra limitada:

- `referencias_ausentes`: caminho relativo válido que não existe sob a raiz
  lógica;
- `urls_ignoradas`: valores `http://`/`https://` não checados como arquivo;
- `caminhos_invalidos`: valores absolutos ou com escape da raiz lógica
  reportados sem interromper o relatório;
- `backups_cutover_ausentes`: `cutover_state.backup_path` inexistente (alerta
  que o rollback depende de outro backup);
- `payloads_ausentes`: `cache_estado.payload_relativo` inexistente.

`PRAGMA foreign_key_check` continua sendo responsabilidade da integridade e a
classificação de arquivo legado não referenciado continua no housekeeping.

### Manutenção controlada, WAL e integridade

- **Política de WAL:** toda conexão operacional do `DatabaseManager` recebe
  `wal_autocheckpoint` e `journal_size_limit` configurados (padrões 1000
  páginas e 64 MiB).
- **Manutenção automática:** `PRAGMA optimize` e checkpoint/WAL (PASSIVE) rodam
  em pontos de escrita/background da GUI, respeitando
  `persistence.optimize_interval_hours` registrado no journal; leituras puras
  não disparam manutenção. Execuções e resultados ficam em `maintenance_runs`
  (`0018_maintenance_runs`): `kind`, `started_at`, `finished_at`, `status` e
  `details_json`.
- **Integridade explícita e periódica:** `IntegrityChecker` valida o banco
  principal ou arquivo candidato em conexão isolada somente leitura; a
  verificação periódica roda em conexão própria/thread de fundo conforme
  `persistence.integrity_interval_hours` (padrão 168 h), registra o resultado,
  loga falhas e o expõe no diagnóstico. Execuções dentro do intervalo são
  puladas.
- **`VACUUM` explícito:** exige confirmação (`--confirmar`), checa espaço livre
  (tamanho do banco + margem), gera backup verificado `pre-vacuum`, roda fora de
  transação e reporta tamanho/freelist/bytes recuperados antes e depois. A
  exclusividade coordena o lock `<db>.restore.lock`, o lock global de ação e
  verificação de acesso exclusivo ao banco; restauração ou escrita concorrente
  bloqueiam a operação com segurança. O checkpoint truncado explícito segue a
  mesma exclusividade.
- **Logging:** falhas de backup, restauração, integridade, retenção e
  manutenção ficam em `WARNING`/`ERROR`; rotinas concluídas e manutenção
  automática em `INFO`; no-op/intervalo vigente em `DEBUG`, pelo logger
  `flowscope`, sem dados sensíveis e sem poluir o JSON da CLI em `stdout`.

### Retenção por allowlist

`RetentionService` só remove alvos declarados em `ALVOS_RETENCAO`:

| Alvo | Elegibilidade | Preservação garantida |
| --- | --- | --- |
| `import_runs_concluidas` | execuções `completed` mais antigas que `operational_retention_days` | última execução por `(domain, dataset, source)`, execuções `running` e todo `import_items` |
| `performance_cache_obsoleto` | entradas de `performance_cache` mais antigas que o corte | `performance_snapshot` e demais dados de domínio; itens cascateiam |
| `cache_estado_vencido_ou_orfao` | metadado vencido pelo corte ou com payload ausente/inválido | metadados e payloads válidos referenciados |
| `housekeeping_dry_run_antigo` | execuções `dry_run=1` antigas do housekeeping | journal real (`dry_run=0`) e itens correspondentes |

Dados históricos de domínio (incluindo `fundamento_observacao`, analytics
append-only, FTS documental e demais tabelas de negócio) não são alvo de
retenção. A remoção ocorre em lotes transacionais; `--dry-run` lista contagens
por alvo sem remover registros.

### Configuração `persistence` em `config.json`

O bloco `persistence` aplica padrões seguros, rejeita `bool` e respeita os
mínimos abaixo; chaves ausentes ou inválidas caem no padrão:

| Chave | Padrão | Mínimo | Uso |
| --- | --- | --- | --- |
| `raw_ttl_days` | 30 | 1 | TTL de remoção de arquivos legados pelo housekeeping |
| `housekeeping_interval_hours` | 24 | 1 | Intervalo mínimo entre housekeepings automáticos |
| `backup_retention_count` | 10 | 1 | Quantidade de backups retidos |
| `backup_retention_days` | ausente (sem corte por idade) | 1 | Retenção opcional de backups por idade |
| `operational_retention_days` | 30 | 1 | Corte de retenção de transitórios/derivados |
| `integrity_interval_hours` | 168 | 1 | Intervalo da verificação periódica de integridade |
| `optimize_interval_hours` | 24 | 1 | Intervalo da manutenção automática (`optimize`/checkpoint) |
| `wal_autocheckpoint` | 1000 | 1 | Páginas de WAL antes do checkpoint automático |
| `journal_size_limit` | 67108864 (64 MiB) | 4096 | Limite do arquivo WAL após checkpoint, em bytes |

### Superfícies CLI e GUI

- **CLI (`cli_persistencia.py`):** `flowscope persistencia diagnostico`,
  `integridade [--arquivo <BACKUP>]`, `backup [--rotulo <LABEL>]`,
  `restaurar <ARQUIVO> --confirmar`,
  `manutencao otimizar|checkpoint|vacuum [--confirmar]`, `retencao [--dry-run]`,
  além dos comandos de migração e housekeeping existentes. Todos imprimem JSON
  estruturado em `stdout`, aceitam `--pretty`, enviam erros para `stderr` e
  retornam código não zero em falha. Operações destrutivas exigem confirmação
  explícita. Nenhum subcomando aceita SQL livre ou carregamento de extensões.
- **Restauração guiada:** valida integridade/schema, mostra candidato × atual e
  alerta/bloqueia quando o backup é anterior à importação e o legado já foi
  removido.
- **GUI (aba "Sobre"):** exibe seção read-only com versões, caminho, tamanhos,
  backups (ou ausência), último resultado de integridade (ou ausência) e
  domínios ativos; botão para abrir a pasta de backups com aviso de
  indisponibilidade na barra de status; verificação de integridade em segundo
  plano via framework de background atualizando a barra de status. A GUI não
  expõe restauração, `VACUUM`, retenção nem SQL livre.

## 11. Desenvolvimento e testes

- Testes usam sempre `tmp_path`/`DataPaths.for_injected_cache`; nenhum teste
  abre o banco real do usuário.
- Testes arquiteturais (`tests/architecture/test_persistence_boundaries.py`)
  falham se `sqlite3` for importado/uma conexão for aberta fora de
  `infrastructure/persistence/` ou se `enable_load_extension(True)` aparecer no
  código. O orçamento de testes de UI (`tests/architecture/test_ui_test_budget.py`)
  continua sendo teto que só encolhe.
- Cobertura de testes da fundação: resolução de caminhos e isolamento;
  contrato/fakes das portas (`domain`/`application` sem SQLite, transação
  controlada pela aplicação); PRAGMAs efetivos e fechamento de conexão; rollback/
  commit; concorrência em threads/processos, `SQLITE_BUSY`/timeout/retry;
  convivência com `ActionLock`; segurança/limites/`load_extension`/FK; SQL
  parametrizado/allowlist; validadores e arquivo SQLite externo isolado;
  backup/restauração/retenção/integridade; migrações (vazio, idempotência,
  upgrade, falha com rollback, checksum divergente, backup automático,
  upgrade de `0017` para `0018`); decimais (ida e volta, negativos, zero,
  notação científica, escala, overflow, `NaN`/infinito, híbrido, inventário);
  importação fake (idempotência, retomada, inconsistências, fidelidade);
  cutover (validação bloqueia, backup obrigatório, rollback, legado intacto,
  referência relativa); diagnóstico de runtime e operacional (read-only, sem
  `integrity_check`, sem escrita, referências ausentes por classe, `dbstat`
  disponível/indisponível), configuração validada, manutenção (optimize,
  checkpoint, intervalo, leitura pura, `VACUUM` com confirmação, espaço,
  backup e concorrência, journal e logging), integridade periódica/background,
  retenção por allowlist (simulação, lotes, preservação de última importação,
  `running`, `import_items`, histórico de domínio e journal real) e superfícies
  CLI/GUI (comandos, JSON/`--pretty`, confirmações, bloqueio de restauração,
  ausência de SQL/extensões, aba "Sobre" read-only, ações seguras e teto de UI);
  cobertura consolidada das etapas 1–7 permanece conforme descrita nas specs e
  testes de mercado, fundamentos, direitos, analytics, documentos, mapa
  mental/qualitativas, Performance, calendário, metadados de frescor e
  housekeeping.
- **Critérios TRIMS para testes:** novos e revisados testes devem ser
  Direcionados (comportamento/regressão rastreável), Confiáveis (determinísticos
  e isolados, sem rede, relógio real ou banco do usuário), Informativos (nome,
  estrutura e assertivas claras), Manuteníveis (baixo acoplamento, fakes
  mínimos, sem duplicação) e Rápidos (unitários/headless por padrão, dentro do
  teto de UI). Teste fora do critério deve ser ajustado, condensado ou removido.
- **Housekeeping de testes pós-SQLite:** o inventário classificou os grupos de
  persistência legada com TRIMS. Permanecem testes de importadores,
  equivalência, gate pré-cutover, rollback, backup/restauração, stores legados
  ainda instanciáveis por gate/importador, guardrails de decommission e testes
  unitários dos stores JSON ainda alcançáveis. Foram reapontados os testes de
  contexto de snapshot da GUI de Performance para um fake de porta (sem afirmar
  o layout `latest.json`) e removido o teste de painel que duplicava a
  invariante de leitura sem escrita sobre o arquivo legado (já coberta no
  repositório de infraestrutura do store). Os testes de painéis de
  documentos/notícias que usam stores JSON como dublê de protocolo foram
  mantidos porque os stores continuam alcançáveis antes do cutover e as
  assertivas cobrem comportamento de apresentação; nenhuma cobertura de
  comportamento alcançável foi reduzida.
- Verificação por alteração: `make lint`, `make complexity` e os testes
  relacionados/impactados. A suíte completa (`make test`) e o quality gate
  completo (`make quality-gate`) permanecem em task manual do usuário quando
  não houver autorização explícita, conforme `CONTRIBUTING.md`.
