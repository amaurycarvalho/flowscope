# Design

## Context

Ver `proposal.md` — Why, e `specs/persistencia-*/spec.md` para os contratos. O estado atual que condiciona o desenho:

- Não existe `sqlite3` em `src/` hoje. A persistência usa JSON/JSONL sob `~/.cache/flowscope` (ou equivalente por plataforma), com `schema_version` por store, escrita atômica por arquivo e locks em processo; CLI/GUI/MCP compartilham um `ActionLock` (`infrastructure/action_lock.py`) para fases de escrita.
- `config.json` permanece em `~/.flowscope/config.json`. Logs em `~/.flowscope/logs`. O `CacheManager` resolve o diretório de cache por plataforma.
- O domínio usa `Decimal` em todo lugar; codecs legados já serializam `Decimal` como string ou marcador JSON. O `sqlite3` do Python 3.12.3/SQLite 3.45.1 deste ambiente expõe `setconfig/getconfig/setlimit/getlimit`; os padrões observados são permissivos: `DEFENSIVE=False`, `TRUSTED_SCHEMA=True`, `ENABLE_LOAD_EXTENSION=True`, `ENABLE_FTS3_TOKENIZER=True`, `foreign_keys=OFF`.
- O projeto declara hoje `requires-python = ">=3.10"`, mas CI testa 3.12/3.13 e o build de release usa 3.12.
- As changes `analise-tecnica-ativos`, `avaliacao-fundamentalista-relativa` e `llm-chat-rag` são propostas ativas com decisões de persistência registradas como provisórias/reavaliáveis. `llm-chat-rag` está fora desta iniciativa.
- O projeto usa Clean Architecture (`layer-boundaries`), sem ORM e com dependências mínimas.

## Goals / Non-Goals

**Goals:**

- Fundação local SQLite única, transacional, versionada, recuperável, diagnosticável e endurecida contra a superfície de ataque.
- Portas e convenções de repositório/unidade de trabalho que permitam às próximas changes migrar domínios sem duplicar infraestrutura.
- Representação decimal exata decidida por campo, sem perda silenciosa e sem `float` financeiro.
- Framework de importação legada não destrutivo, idempotente e retomável, com validação e cutover por domínio.
- Baseline Python 3.12 e documentação operacional em `docs/misc/persistence.md` referenciada pelo guia de contribuição e pelo inventário de fontes.

**Non-Goals:**

- Tabelas, imports ou consumidores de domínios específicos (etapas 2–7).
- FTS5/busca textual (etapa 5) e qualquer item de `llm-chat-rag` (vetores, embeddings, RAG).
- Mapa mental/Chat AI (etapa 6), consolidação final de stores (etapa 7) e superfícies de manutenção (etapa 8).
- Mover arquivos legados ou alterar sua estrutura de diretórios.
- Endurecimento de permissões de arquivos/diretórios e smoke automatizado do binário PyInstaller.
- Atualizar/substituir/recompilar SQLite, trocar versão do Python além do baseline `>=3.12`, introduzir ORM ou dependências externas, alterar regras de negócio ou configuração de perfis.
- Implementar administração do banco via UI/CLI nesta etapa.

## Decisions

### 1. Camadas, pacotes e contrato de acesso

Criar `infrastructure/persistence/` (não um pacote topo-nível) com:

- `paths.py`: `DataPaths`, resolução central de data/cache/config/logs/backups e raiz lógica dos arquivos legados, injetável em testes.
- `database.py`/`connection.py`: gerenciador/fábrica única de conexões, transações e unidade de trabalho.
- `security.py`: aplicação da configuração de segurança e dos limites por conexão.
- `migrations/`: migrações ordenadas e runner de schema.
- `backup.py` e `integrity.py`: backup/restauração e verificações.
- `decimals.py`: conversão central `Decimal` ↔ INTEGER/TEXT.
- `import_control.py`/`import_framework.py`: controle e contrato de importação legada, sem importadores de domínio.

Portas ficam em `application/` (ex.: `application/persistence_ports.py` ou subpacote próprio para diagnóstico/backup/UoW). Cada domínio futuro define suas portas orientadas ao domínio; a fundação não cria repositório CRUD genérico. A composição ocorre nos pontos de entrada (GUI/CLI/MCP); `domain` não importa SQLite nem caminhos. Um teste arquitetural impede `sqlite3` fora de `infrastructure/persistence/` e impede `enable_load_extension(True)`.

Alternativa descartada: `flowscope/persistence/` topo-nível, que ficaria fora dos quatro níveis e dos guardrails existentes. Alternativa descartada: ORM, que adicionaria dependência e mapeamento desnecessário para o volume local.

### 2. Localização dos dados e convivência com o legado

| Categoria | Localização | Observação |
|---|---|---|
| `config.json` | `~/.flowscope/config.json` | Inalterado |
| Logs | `~/.flowscope/logs` | Inalterado |
| Banco SQLite | `<data_dir>/flowscope.db` | Diretório persistente próprio |
| Backups | `<data_dir>/backups/` | Fora do diretório de cache |
| Arquivos legados e documentos | Diretório de cache atual | Permanecem no lugar; caminhos relativos à raiz lógica |
| Cache bruto revalidável | Diretório de cache atual | Não migrado como blob para o banco |

`DataPaths` resolve `data_dir` por padrão de plataforma: Linux `$XDG_DATA_HOME/flowscope` ou `~/.local/share/flowscope`; Windows `%LOCALAPPDATA%\flowscope\data`; macOS `~/Library/Application Support/flowscope`. O caminho é injetável; testes usam diretório temporário e nunca o banco real. O banco não fica no repositório, instalação, cache ou diretório temporário do sistema.

Arquivos legados permanecem onde estão (inclusive PDFs/HTML/CSVs/ZIPs). Registros guardam caminho relativo à raiz lógica do acervo legado; a resolução fica em `DataPaths`. Riscos de limpeza do cache são aceitos nesta etapa e tratados como referências ausentes/reparáveis nos domínios, não como corrupção do banco.

### 3. Conexão, transações e concorrência

- Cada unidade de trabalho abre sua própria conexão pelo componente central e a fecha ao final; `check_same_thread` permanece no padrão. Nada de conexão global compartilhada; jobs de background criam sua unidade de trabalho na thread de trabalho.
- Toda conexão recebe, antes do uso: `PRAGMA journal_mode=WAL` (persistente no banco), `PRAGMA foreign_keys=ON`, `busy_timeout` configurável internamente (valor inicial razoável, ex.: 5000 ms), `PRAGMA synchronous=NORMAL`, `isolation_level=None` e os ajustes de segurança da seção 5. PRAGMAs por conexão são reaplicados em cada abertura.
- Escritas usam transação explícita com `BEGIN IMMEDIATE`; operações longas não mantêm transação aberta durante rede, parsing, download ou espera de lock. `commit`/`rollback` são explícitos; falha de `SQLITE_BUSY`/`SQLITE_LOCKED` tem retry limitado com backoff apenas em transação não parcialmente executada. Não se usa `journal_mode=OFF` nem `synchronous=OFF`.
- `Connection.backup()` só ocorre com a origem sem transação de escrita aberta (teste exploratório mostrou bloqueio com transação implícita aberta). O factory/configuração também prepara conexões de backup, restauração e verificação.
- O `ActionLock` continua responsável por `config.json`, arquivos legados e fases de escrita no filesystem. SQLite WAL cuida da concorrência do banco (vários leitores + um escritor). Se uma operação tocar ambos, a ordem é: adquirir `ActionLock`, depois abrir transação curta de escrita no banco; nunca aguardar `ActionLock` ou rede dentro de transação. Restauração, migração de cutover e manutenção usam lock exclusivo próprio; leituras SQLite (CLI/MCP) não tomam `ActionLock`.

Alternativa descartada: conexão thread-local cacheada; simplifica desempenho, mas cria risco de ciclo de vida com threads efêmeras do `BackgroundManager`. Pode ser reavaliada com medição.

### 4. Schema, migrações e importação legada

Separar dois sistemas:

1. **Migrações de schema** (executadas no startup): lista ordenada e determinística de migrações com ID único, versão, checksum e SQL/DDL transacional. A tabela `schema_migrations` registra `id`, `version`, `checksum`, `applied_at` (UTC) e `app_version`. Migrações aplicadas nunca são editadas; falha reverte a transação e interrompe a inicialização com diagnóstico; nunca se opera com schema parcialmente atualizado. Testes cobrem banco vazio, cada versão anterior, reexecução e falha.
2. **Importação/cutover de dados legados** (explícito, fora do startup): o framework `import_runs` registra fonte, tipo, período, contagens (lidos/inseridos/atualizados/ignorados/inconsistentes), timestamps, status e checkpoint de retomada. Importadores de domínio serão adicionados nas etapas 2–7, lendo os arquivos legados em modo somente leitura, usando codecs existentes, chaves naturais/hashes e lotes transacionais.

A fundação cria apenas as tabelas de infraestrutura (`schema_migrations` e controle de importação). O inventário legado completo fica em `docs/misc/persistence.md` (ou documento referenciado por ele), com classificação e etapa responsável; a Etapa 1 entrega o inventário/estrutura, sem migrar dados de domínio.

Schema version, parser version, algorithm version e profile version são independentes; as futuras changes de motores/persistência registram suas próprias versões e fingerprints. Migrações de schema nunca são confundidas com importação de dados nem com mudança de regra de negócio.

### 5. Superfície de ataque do SQLite

Toda conexão nasce do componente central; não há `sqlite3.connect` fora de `infrastructure/persistence/`. Configuração aplicada com `Connection.setconfig` (garantido por Python 3.12) e PRAGMAs, com detecção de suporte da biblioteca SQLite efetiva:

- `enable_load_extension(False)` e `SQLITE_DBCONFIG_ENABLE_LOAD_EXTENSION=False` (no ambiente verificado o padrão é `True`).
- `SQLITE_DBCONFIG_DEFENSIVE=True`, `SQLITE_DBCONFIG_TRUSTED_SCHEMA=False`, `PRAGMA trusted_schema=OFF`, `PRAGMA foreign_keys=ON`.
- `SQLITE_DBCONFIG_ENABLE_FTS3_TOKENIZER=False`, `SQLITE_DBCONFIG_DQS_DDL=False`, `SQLITE_DBCONFIG_DQS_DML=False`.
- Limites iniciais (por conexão, configuráveis apenas internamente e reportados no diagnóstico): `SQL_LENGTH=1 MiB`, `LENGTH=10 MiB`, `COLUMN=200`, `EXPR_DEPTH=100`, `COMPOUND_SELECT=50`, `ATTACHED=0`, `TRIGGER_DEPTH=50`; avaliar/definir `VARIABLE_NUMBER` compatível com lotes e `WORKER_THREADS=0`. Antes de fixar `LENGTH` e `SQL_LENGTH`, medir os maiores textos/documentos/notícias legados e o tamanho de scripts de migração; se um valor legítimo exceder o limite, ajustar o limite documentado, nunca truncar dados.
- Opções não suportadas pela biblioteca efetiva são registradas no diagnóstico; não bloqueiam a execução por versão. Extensões estaticamente compiladas (FTS3/FTS4/FTS5/R-Tree/SOUNDEX/DBSTAT etc. no build verificado) não são removidas sem recompilação; não são usadas sem necessidade documentada (FTS5 fica para a Etapa 5). `sqlite3.Connection` é sempre usado com parâmetros (`?`); nomes dinâmicos de tabela/coluna/ordenação usam allowlist; nenhuma superfície executa SQL arbitrário. O endurecimento de consulta FTS5 específica fica na change de documentos/notícias, mantendo `MATCH ?` e sanitização de sintaxe.
- Entradas externas (B3, CVM, BCB, Tesouro, Fundamentus, arquivos locais) são validadas antes da persistência quanto a estrutura, tipos, obrigatórios, datas, decimais e tamanhos máximos; arquivos brutos ficam fora do banco. Candidato a restauração/arquivo SQLite externo é validado em conexão isolada (integridade/schema) antes de trocar o banco principal.
- Diagnóstico expõe versão efetiva de SQLite/Python, disponibilidade/valores aplicados de DBCONFIG, limites, estado de extensões e capacidades compiladas relevantes. Sem bloquear por versão e sem administração do banco nesta etapa. Sem proteção de permissões de arquivos/diretórios e sem smoke PyInstaller, por decisão de escopo; o diagnóstico em runtime é a mitigação.

### 6. Decimal: política por campo e conversor central

- Inventário/matriz por campo em `docs/misc/persistence.md`: tabela, campo, fonte, unidade, precisão, magnitude mínima/máxima, operações necessárias, negativos, necessidade de representação original e estratégia. Nenhuma escala única global; escala e unidade são distintas.
- INTEGER escalado: padrão para campos de origem com precisão/magnitude conhecidas e uso em filtro/ordenação/agregação SQL. Conversão multiplica por 10^escala; rejeita perda de precisão e overflow de 64 bits; nunca arredonda silenciosamente. Comparações SQL só entre mesma escala/unidade.
- TEXT canônico: padrão para derivados/analíticos e valores de precisão variável ou cuja representação literal da fonte importe; ida e volta via `Decimal`. Define forma canônica (sinal, zero, notação, sem `NaN`/`Infinity`); representação literal original é separada quando necessária.
- Híbrido INTEGER + TEXT apenas quando justificado no inventário; consistência mantida pelo conversor central e verificada por testes. REAL somente com justificativa explícita para dado aproximado; BLOB não recomendado; nunca declarar `DECIMAL` esperando exatidão.
- O módulo `decimals.py` centraliza todas as conversões; repositórios/importadores não implementam conversão própria; serviços e domínio continuam em `Decimal`; nunca há intermediário `float`. Cálculos financeiros ficam em Python; SQL inteiro só para filtros/ordenação/agrupamento compatíveis e com escala documentada. Arredondamento só com política explícita e testada.
- O inventário real dos dados legados deve preceder a definição de escalas de cada domínio futuro; a fundação entrega conversor, regras e testes, sem escolher escalas de campos de domínio.

### 7. Backup, restauração e integridade

- Backup usa `Connection.backup()` para arquivo temporário em `<data_dir>/backups/`, verifica `PRAGMA integrity_check` e versão de schema, promove atomicamente e aplica retenção por quantidade/idade. Backup automático antes de migração de schema e cutover; manual disponível por porta de aplicação (superfície CLI/GUI fica para Etapa 8).
- Restauração exige lock exclusivo, valida o candidato em conexão isolada, trata `-wal`/`-shm`, substitui o banco atomicamente e nunca danifica o banco atual em caso de falha; testes cobrem restauração real, não só geração.
- Integridade inclui verificação do banco/constraints relacionais; `PRAGMA optimize` e manutenção podem ser oferecidos internamente; `VACUUM` não é automático; política de checkpoint/tamanho do WAL é definida na fundação. Falhas de persistência são logadas sem expor informações sensíveis.
- Backup não copia diretamente o `.db` em uso; cópia isolada só é válida após garantir ausência de transações/uso concorrente, o que a API de backup evita.

### 8. Repositórios, aplicação e diagnóstico

- Repositórios expõem operações orientadas ao domínio; mapeamento de linha/modelo e codecs ficam na persistência/aplicação conforme o padrão existente; não há CRUD genérico. Transações compostas são controladas pela aplicação via unidade de trabalho; exceções de persistência são traduzidas sem vazar detalhes do driver indiscriminadamente.
- Consultas usam colunas explícitas, paginação/intervalos quando necessário, lotes em importação e índices apenas quando justificados; sem N+1. O volume de uma aplicação desktop financeira não justifica particionamento artificial.
- A fundação expõe diagnóstico estruturado (porta de aplicação) e logging das operações relevantes; superfícies CLI/GUI de manutenção ficam para Etapa 8. O nome `diagnosis-panel` existente permanece do domínio financeiro; o diagnóstico de persistência é distinto.

### 9. Documentação e change futura

- `docs/misc/persistence.md` documenta arquitetura de persistência, localização do banco, estrutura dos módulos, convenções de repositórios, versionamento, processo de migração, estratégia de backup/recuperação, retenção, diagnóstico, inventário legado, matriz decimal/escalas, política de segurança/limites e procedimentos de teste/desenvolvimento. É referenciado em `CONTRIBUTING.md` (seção de documentos e requisito Python 3.12) e em `docs/misc/datasources.md` (fronteira entre fontes/cache e dados persistidos).
- Registrar decisões arquiteturais em `docs/adrs/ADR-005.md` (ou numerado disponível), incluindo `requires-python >=3.12`, aceitação do risco de permissões de arquivos e ausência de smoke PyInstaller nesta iniciativa.
- As fases 2–8 são changes futuras com propostas iniciais já registradas nesta branch (`persistencia-mercado-ativos`, `persistencia-fundamentos`, `persistencia-motores-analiticos`, `persistencia-documentos-noticias`, `persistencia-mapa-mental-chat`, `persistencia-consolidacao-legado`, `persistencia-operacao-diagnostico`). Elas serão detalhadas conforme as predecessoras avançarem. As changes ativas `analise-tecnica-ativos` e `avaliacao-fundamentalista-relativa` devem ser reavaliadas antes de implementar; `llm-chat-rag` permanece fora desta iniciativa.

## Risks / Trade-offs

- **Escritor único do SQLite e locks** → WAL reduz contenção, mas não cria múltiplos escritores; transações curtas, `BEGIN IMMEDIATE`, retry limitado e coexistência documentada com `ActionLock`.
- **Arquivos legados no cache** → limpeza do cache pode deixar referências ausentes; o banco não guarda conteúdo binário e os domínios tratam ausência como reparável; inventário e validação de referências nas etapas seguintes.
- **Decimais derivados e escalas** → INTEGER só após inventário/magnitude; derivados em TEXT; overflow/rejeição explícitos em vez de arredondamento; híbrido com consistência testada.
- **Módulos SQLite compilados** → FTS3/FTS4/R-Tree/etc. permanecem disponíveis sem recompilação; mitigação é não expor SQL arbitrário, desativar tokenizer FTS3 e não usar módulos sem necessidade; documentar no diagnóstico.
- **Opções DBCONFIG ausentes em SQLite diferente** → detecção em runtime, fallback de PRAGMA quando aplicável, registro no diagnóstico; sem bloqueio por versão.
- **Backup com transação aberta** → exigir origem sem transação de escrita e cobrir em testes; restauração sob lock exclusivo.
- **Sem proteção de arquivos/diretórios e sem smoke PyInstaller** → riscos aceitos explicitamente; diagnóstico em runtime cobre diferenças de build; permissões podem ser tratadas em change futura, se necessárias.
- **Escopo transversal** → a fundação mexe em packaging, infraestrutura, testes e documentação, mas não altera dados/funcionalidades existentes; suíte completa/quality gate segue a regra do projeto (task manual do usuário sem autorização explícita).

## Migration Plan

1. Aprovar a change; atualizar `requires-python` para `>=3.12` e documentação de contribuição.
2. Implementar a fundação, criar o banco vazio com `schema_migrations` e controle de importação em diretório de dados temporário nos testes; nenhuma migração de domínio.
3. Executar testes relacionados e verificações automáticas; não há alteração de dados existentes nem de comportamento funcional.
4. Rollback: remover a infraestrutura/porte e o banco vazio criado; arquivos legados permanecem intactos.
5. Prosseguir com as changes 2–8 na ordem, reavaliando as changes ativas pendentes quando suas etapas chegarem.

## Open Questions

Nenhuma questão bloqueante. Escalas decimais concretas de campos de domínio e valores efetivos de `LENGTH`/`VARIABLE_NUMBER` serão fechados no inventário de cada etapa futura, conforme o contrato de `persistencia-decimal`.
