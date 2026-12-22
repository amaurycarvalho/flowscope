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
legada, validação de equivalência e cutover explícito. Antes do cutover
(`active_source='legacy'`) os consumidores preservam o comportamento legado;
após o cutover (`active_source='sqlite'`) leem somente os novos repositórios.
Documentos, notícias, `informe-mensal`, fundamentos e `llm-chat-rag` ficam
fora desta etapa.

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
| `decimals.py` | Conversão central decimal (`INTEGER` escalado, `TEXT` canônico, literal e híbrido) e inventário/matriz por campo |
| `import_control.py` | Relatório e persistência de execuções (`import_runs`) |
| `import_framework.py` | Framework de importação por lotes, idempotente e retomável, e contrato de cutover |
| `cutover.py` | Validação de equivalência, cutover explícito e rollback por domínio |
| `diagnostics.py` | Snapshot de runtime (versões, DBCONFIG, limites, extensões, capacidades) e log de arranque |
| `bootstrap.py` | `initialize_persistence`: inicializa banco, migrações, backup, integridade e diagnóstico |
| `market_decimals.py` | Matriz/inventário decimal do domínio de mercado e codec central |
| `market_codecs.py` | Mapeadores linha-modelo (`TradeDay`, `IndexClose`, `FundIdentityRecord`, `DividendoConsolidado`) |
| `market_repositories.py` | Repositórios SQLite de instrumentos/aliases, cotações/proveniência, carteiras/listagens, fechamentos, short interest e proventos |
| `market_importers.py` | Importadores legados do mercado pelo framework (lotes, idempotência, retomada) |
| `market_equivalence.py` | Verificações de equivalência por dataset (contagem, datas, tickers, identidade, carteira, séries, short interest e proventos) |
| `market_migration.py` | Gateway explícito de importação, validação, cutover e rollback do domínio de mercado |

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
  `PRAGMA foreign_keys=ON`, `PRAGMA synchronous=NORMAL` e
  `isolation_level=None`.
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
| `LENGTH` | 10 MiB |
| `COLUMN` | 200 |
| `EXPR_DEPTH` | 100 |
| `COMPOUND_SELECT` | 50 |
| `ATTACHED` | 0 (bloqueia `ATTACH`) |
| `TRIGGER_DEPTH` | 50 |
| `VARIABLE_NUMBER` | 32.766 |
| `WORKER_THREADS` | 0 |

Os limites comportam migrações, transações, backup e os maiores textos legados
conhecidos; `LENGTH`/`SQL_LENGTH` deverão ser revistos se o inventário de uma
etapa futura identificar documento legítimo maior, nunca truncando dados.

### Capacidades compiladas observadas e limitações

O build verificado (Python 3.12.3 / SQLite 3.45.1) expõe módulos compilados
FTS3, FTS4, FTS5, R-Tree, DBSTAT, SOUNDEX (`SOUNDEX`) e funções matemáticas
(`ENABLE_MATH_FUNCTIONS`), com `ENABLE_LOAD_EXTENSION` compilado mas desligado
por conexão; STAT4 não está presente no build observado. Extensões estaticamente
compiladas **não são removidas sem recompilação**; a mitigação é não expor SQL
arbitrário, manter tokenizer FTS3/DQS desligados e não usar módulos sem
necessidade funcional documentada. O diagnóstico reporta presença/ausência
dessas capacidades. FTS5 permanece reservado à Etapa 5 (documentos/notícias),
onde será usado com `MATCH ?` e sanitização de sintaxe.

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

A fundação define duas migrações de infraestrutura e a Etapa 2 adiciona quatro
migrações de mercado:

1. `0001_import_control` — `import_runs` e `import_items`;
2. `0002_cutover_state` — `cutover_state`;
3. `0003_market_instruments` — `instrumento` e `instrumento_alias` (índice
   único parcial de aliases ativos por `(tipo, valor)`);
4. `0004_market_quotes` — `arquivo_mercado_b3` e `cotacao_diaria`;
5. `0005_market_snapshots` — `indice_carteira_snapshot`/`indice_carteira_item`,
   `listagem_fundos_snapshot`/`listagem_fundos_item`, `indice_fechamento` e
   `short_interest`;
6. `0006_market_proventos` — `provento` e `provento_evidencia`.

## 6. Backup, restauração e integridade

### Backup e recuperação

- Usa `Connection.backup()` para arquivo temporário em `<data_dir>/backups/`
  (nunca cópia direta do `.db` em uso).
- Verifica `PRAGMA integrity_check`, `PRAGMA foreign_key_check` e versão de
  schema do arquivo gerado; só então calcula SHA-256 e promove atomicamente
  (`os.replace`) para `flowscope-<timestamp>[-<label>].db`.
- Retenção configurável por quantidade (padrão 10) e/ou idade (dias); a poda é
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
  de sucesso ou falha. O framework não importa dados de domínio nesta etapa.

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
| `<cache>/informe-mensal/...` | ORIG | Etapa 5 — `persistencia-documentos-noticias` (metadados/catálogo); valores extraídos na Etapa 3 |
| `<cache>/bdr/...` (PDFs de avisos) | ORIG | Etapa 2 — referência relativa em evidência de provento; catálogo/metadados na Etapa 5; PDFs permanecem no lugar |
| `<cache>/fundamentos/<TICKER>.json` | DSP | Etapa 3 — `persistencia-fundamentos` |
| `<cache>/direitos-obrigacoes/<TICKER>.json` | DSP | Etapa 3 — `persistencia-fundamentos` |
| `<cache>/direitos-obrigacoes/inferencias/<TICKER>.json` | DSP | Etapa 4 — `persistencia-motores-analiticos` |
| `<cache>/cvm/<DATASET>/<ANO>/` (ZIP/CSV/metadados brutos) | REV/ORIG | Metadados/derivados nas Etapas 3/5; brutos permanecem no cache (revisão final na Etapa 7) |
| `<cache>/documentos-relevantes/...` (PDFs) | ORIG | Etapa 5 — `persistencia-documentos-noticias` (metadados); PDFs no lugar |
| `<cache>/noticias/...` (HTML, `index.json`, `NOTICIAS-*.json`, shards, `hashes.json`, `url-downloads.json`) | ORIG/DSP | Etapa 5 — `persistencia-documentos-noticias` (metadados/textos vão ao banco; HTML no lugar) |
| `<cache>/document-summaries/...` | DSP | Etapa 5 — `persistencia-documentos-noticias` |
| `<cache>/document-texts/...` | DSP | Etapa 5 — `persistencia-documentos-noticias` |
| `<cache>/document-hashes/...` | DSP/REV | Etapa 5 — `persistencia-documentos-noticias` |
| `<cache>/url-downloads/...` | DSP/REV | Etapa 5 — `persistencia-documentos-noticias` |
| `<cache>/guidance/<TICKER>.json` | DSP | Etapa 4 — `persistencia-motores-analiticos` |
| `<cache>/fundamental-ratings/<TICKER>.jsonl` | DSP | Etapa 4 — `persistencia-motores-analiticos` |
| `<cache>/fundamental-ratings-simple/<TICKER>.jsonl` | DSP | Etapa 4 — `persistencia-motores-analiticos` |
| `<cache>/mind-maps/<TICKER>.json` | DSP | Etapa 6 — `persistencia-mapa-mental-chat` |
| `<cache>/fundamental-qualitative/<TICKER>.json` | DSP | Etapa 6 — `persistencia-mapa-mental-chat` |
| `<cache>/performance/...` (`latest.json`, caches) | DSP/REV | Etapa 7 — `persistencia-consolidacao-legado` |
| `<cache>/calendar/holidays/<ANO>.json` | DSP/REV | Etapa 7 — `persistencia-consolidacao-legado` |
| `<cache>/calendar/locks/calendar.lock` | TRANS | Excluído: lock de arquivo transitório |
| `<cache>/flowscope.acao.lock` | TRANS | Excluído: lock global de ação (`ActionLock`) |
| `<cache>/<metadados de cache condicional/versões>` (`portfolio_*.json`, `fundos_listados_*.json`, `b3_emprestimos_*`, `index_history_*`, `fund_resolution_*`, `fund_classes_*`, `codecvm_*`) | DSP/REV | Dados estruturados classificados acima (Etapa 2); após o cutover permanecem no cache apenas metadados puros de revalidação/frescor |
| `<cache>/<arquivos temporários e caches derivados revalidáveis>` | TRANS/REV | Excluído do banco: revalidável/transitório |

Um novo mecanismo de persistência encontrado sem classificação neste inventário
bloqueia o cutover do domínio correspondente até ser classificado e associado a
uma etapa ou exclusão justificada.

## 10. Diagnóstico

`PersistenceDiagnostics.snapshot()` retorna
`PersistenceDiagnosticsSnapshot` com:

- versão efetiva do SQLite e do Python;
- disponibilidade e valores efetivos de cada `DBCONFIG` (incluindo
  indisponíveis);
- limites efetivos aplicados;
- estado do carregamento de extensões;
- capacidades compiladas relevantes (FTS3, FTS4, FTS5, R-Tree, SOUNDEX,
  DBSTAT, math functions, STAT4);
- caminho do banco.

O diagnóstico é registrado no arranque (`log_startup`) sem bloquear a execução
por versão ou por opção ausente e sem expor dados sensíveis. Superfícies
operacionais de CLI/GUI de manutenção ficam para a Etapa 8
(`persistencia-operacao-diagnostico`); o painel `diagnosis-panel` existente é
do domínio financeiro e não se confunde com este diagnóstico.

## 11. Desenvolvimento e testes

- Testes usam sempre `tmp_path`/`DataPaths.for_injected_cache`; nenhum teste
  abre o banco real do usuário.
- Testes arquiteturais (`tests/architecture/test_persistence_boundaries.py`)
  falham se `sqlite3` for importado/uma conexão for aberta fora de
  `infrastructure/persistence/` ou se `enable_load_extension(True)` aparecer no
  código.
- Cobertura de testes da fundação: resolução de caminhos e isolamento;
  contrato/fakes das portas (`domain`/`application` sem SQLite, transação
  controlada pela aplicação); PRAGMAs efetivos e fechamento de conexão; rollback/
  commit; concorrência em threads/processos, `SQLITE_BUSY`/timeout/retry;
  convivência com `ActionLock`; segurança/limites/`load_extension`/FK; SQL
  parametrizado/allowlist; validadores e arquivo SQLite externo isolado;
  backup/restauração/retenção/integridade; migrações (vazio, idempotência,
  upgrade, falha com rollback, checksum divergente, backup automático);
  decimais (ida e volta, negativos, zero, notação científica, escala, overflow,
  `NaN`/infinito, híbrido, inventário); importação fake (idempotência, retomada,
  inconsistências, fidelidade); cutover (validação bloqueia, backup obrigatório,
  rollback, legado intacto, referência relativa); diagnóstico e inicialização
  em GUI/CLI/MCP com diretório temporário; migrações/restrições de mercado,
  matriz decimal e round-trip de codecs, resolução de aliases, upsert idempotente,
  snapshot mais recente, listagem completa prevalecendo, intervalo de datas,
  importadores legados idempotentes/retomáveis com fonte intacta, validação de
  equivalência por dataset, cutover/rollback, consumidores equivalentes antes e
  depois do gate e CLI `persistencia migrar-mercado`.
- Verificação por alteração: `make lint`, `make complexity` e os testes
  relacionados/impactados. A suíte completa (`make test`) e o quality gate
  completo (`make quality-gate`) permanecem em task manual do usuário quando
  não houver autorização explícita, conforme `CONTRIBUTING.md`.
