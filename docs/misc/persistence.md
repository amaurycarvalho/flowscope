# Persistência Local em SQLite

Este documento descreve a fundação de persistência estruturada do FlowScope:
arquitetura, caminhos, conexão e transações, segurança, limites, migrações,
backup/restauração, decimais, importação legada, diagnóstico e inventário dos
arquivos legados. A implementação vive em
`src/flowscope/infrastructure/persistence/` e as portas transversais em
`src/flowscope/application/persistence_ports.py`.

Nesta etapa (fundação) **nenhuma rotina de domínio usa o SQLite**. Apenas as
tabelas de infraestrutura são criadas: `schema_migrations`, `import_runs`,
`import_items` e `cutover_state`.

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

A inicialização acontece em `presentation/composicao.py` (`montar_nucleo`),
ponto de composição compartilhado por GUI, CLI e MCP. Quando um `CacheManager`
injetado é informado (testes), `DataPaths.for_injected_cache` mantém banco e
backups dentro do diretório temporário, sem tocar o banco real do usuário.

### Convenções de repositórios e portas

- As portas transversais ficam em `application/persistence_ports.py`:
  `UnitOfWorkPort`, `BackupPort`, `IntegrityPort` e
  `PersistenceDiagnosticsPort`.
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

A fundação define duas migrações de infraestrutura:

1. `0001_import_control` — `import_runs` e `import_items`;
2. `0002_cutover_state` — `cutover_state`.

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

### Escalas de domínio

Esta etapa **não escolhe escalas de campos de domínio**. As etapas 2–7 devem
preencher o inventário/matriz (formato acima) antes de definir o schema de cada
domínio, com base na magnitude real dos dados legados; `DecimalInventory` é o
registro verificável dessa decisão.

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

### Validação de equivalência e cutover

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
| `<cache>/AAAA-MM-DD.csv` (cotações B3) | DSP (normalizar; CSV bruto fica como original) | Etapa 2 — `persistencia-mercado-ativos` |
| `<cache>/portfolio_<ÍNDICE>.json` | DSP | Etapa 2 — `persistencia-mercado-ativos` |
| `<cache>/fundos_listados_<TIPO>.json` | DSP | Etapa 2 — `persistencia-mercado-ativos` |
| `<cache>/fund_identity/<TICKER>.json` | DSP | Etapa 2 — `persistencia-mercado-ativos` |
| `<cache>/b3_emprestimos_btb-v1_*.json` (short interest) | DSP | Etapa 2 — `persistencia-mercado-ativos` |
| `<cache>/informe-mensal/...` | DSP | Etapa 2 — `persistencia-mercado-ativos` (ou Etapa 3 se virar dado fundamentalista) |
| `<cache>/bdr/...` (PDFs de avisos) | ORIG | Metadados na Etapa 2; PDFs permanecem no lugar |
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
| `<cache>/<metadados de cache condicional/versões>` (`portfolio_*.json`, `fundos_listados_*.json`, `b3_emprestimos_*`) | DSP/REV | Classificados acima conforme o dado; metadados puros de revalidação permanecem no cache |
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
  em GUI/CLI/MCP com diretório temporário.
- Verificação por alteração: `make lint`, `make complexity` e os testes
  relacionados/impactados. A suíte completa (`make test`) e o quality gate
  completo (`make quality-gate`) permanecem em task manual do usuário quando
  não houver autorização explícita, conforme `CONTRIBUTING.md`.
