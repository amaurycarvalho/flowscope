# Design

## Context

Ver `proposal.md` e as specs em `specs/`. O estado atual que condiciona o desenho:

- A fundação em `infrastructure/persistence/` já entrega `DataPaths`, `DatabaseManager`, migrações versionadas (`0001`–`0013`), backup/restauração, framework de importação (`import_runs`/`import_items`), `CutoverService` por domínio em `cutover_state` e gate de fonte ativa.
- As etapas 2–6 têm importadores, validadores de equivalência e serviços `Migrar*`/`*MigrationService` para `mercado`, `fundamentos`, `direitos_obrigacoes`, `motores_analiticos`, `documentos_noticias`, `mapa_mental` e `avaliacoes_qualitativas`. Hoje o cutover só é disparado por `flowscope persistencia migrar-*`; o arranque não migra nem altera `cutover_state`.
- Ainda vivem em arquivo: `performance/latest.json`, `performance/<sha256>.json`, `calendar/holidays/<ANO>.json` e os metadados de frescor de caches condicionais (`portfolio_*`, `fundos_listados_*`, `fund_resolution_*`, `codecvm_*`, `index_history_*`, `b3_emprestimos_*`, `fund_identity_fresh_*`, `fundamentus_*`, `cvm_*`, validadores HTTP etc.).
- O `CutoverService.cutover()` já gera e verifica backup obrigatório antes da ativação; o `MigrationRunner` gera backup automático `pre-migration` antes de migrações de schema.
- Consumidores ainda instanciam stores legados direto em alguns caminhos (`cli_consultas.py`, `cli.py`, `build_calendar_services()` sem gate), e o `CacheManager` grava/lera metadados de frescor em JSON.

## Goals / Non-Goals

**Goals:**

- Automatizar importação → validação → backup → cutover one-way por domínio, com retomada, isolamento de falha e retirada final das rotinas legadas de runtime.
- Levar Performance, calendário e metadados de frescor ao SQLite, com índices fundamentados e sem armazenar blobs grandes.
- Tornar o housekeeping automático e seguro: TTL configurável, allowlist, rechecagem de hash, proteção de referências, backfill via framework e journal.
- Garantir que todos os consumidores de dados de gráfico usem a fonte ativa SQLite após o cutover.
- Manter backup automático verificado e restauração explícita de dados, sem retorno ao tratamento legado.

**Non-Goals:**

- Fazer ETL genérico de CSV/ZIP/HTML para tabelas arbitrárias.
- Armazenar HTML, ZIP, PDF ou payloads grandes de providers no SQLite.
- Remover originais (PDF/HTML/ZIP/CSV de proveniência), bases CVM brutas, caches REV de providers, `config.json`, logs ou backups.
- Implementar `llm-chat-rag`, embeddings ou banco vetorial.
- Alterar cálculos, telas ou regras de negócio dos domínios; apenas persistência, cutover e observers.

## Decisions

### 1. Orquestração de migração e cutover automáticos

Novo serviço de aplicação (porta) e gateway de infraestrutura para automação, reutilizando os serviços de migração existentes e o `ImportFramework`:

- Ordem determinística por dependência: `mercado` → `fundamentos` → `direitos_obrigacoes` → `motores_analiticos` → `documentos_noticias` → `mapa_mental` → `avaliacoes_qualitativas` → `performance` → `calendario` → `cache_metadados`.
- Para cada domínio: pular se `active_source='sqlite'`; importar (checkpoint/ledger), validar equivalência, gerar backup verificado via `CutoverService`, ativar SQLite; registrar relatório em log/CLI e, se falhar, manter `legacy` e retomar na próxima execução.
- Execução serializada: adquirir o `ActionLock` antes da fase de escrita/cutover e abrir transações curtas; parsing, leitura de arquivos e validação rodam sem manter transação aberta. O `CutoverService` continua responsável pelo backup verificado e pelo registro em `cutover_state`.
- Disparo: sessão de aplicação com escrita habilitada (GUI no arranque, comandos de ação/atualização e MCP com preparação) agenda a automação em background, sem bloquear a interface; comandos essencialmente somente-leitura (`nav`, `consultar`, `exportar`, leituras puras) observam a fonte ativa corrente sem alterar `cutover_state`, preservando o contrato de não escrita. Comandos `persistencia migrar-*` continuam executando manualmente a mesma sequência e imprimindo relatório.
- Cutover one-way: depois de ativar `active_source='sqlite'`, nenhuma operação volta o domínio a ler/gravar pelos stores legados; remover `--rollback` e `CutoverService.rollback` como retorno a `legacy`. O gate legado permanece apenas como bootstrap para instalações ainda não migradas.
- Bootstrap seguro: se a importação/validação falhar numa máquina ainda em `legacy`, o domínio permanece pendente e recuperável, com erro/estado explícito e retry na próxima execução; nunca servir SQLite vazio nem apagar os arquivos legados. O modo de bootstrap pode manter leitura legada isolada até o primeiro cutover bem-sucedido, sem ser caminho de retorno após o cutover.
- Backup: automático antes de cada cutover e antes de migração de schema; retenção padrão de 10 backups (`BackupService`), sem confirmação do usuário. A restauração de backup continua explícita, mas recupera dados no SQLite e não reativa o tratamento legado.

Alternativa descartada: manter apenas o comando explícito e criar um agendador externo. Não cumpre “sem intervenção do usuário” e não resolve retomada/consistência entre instâncias.

### 2. Schema SQLite e matriz decimal

Novas migrações depois de `0013_mapa_mental_qualitativas`:

**Performance** (snapshot corrente e cache por chave, normalizados para manter números em colunas numéricas):

- `performance_snapshot`: linha corrente única (ou identificação por versão) com `schema_version`, `source`, `ref_date`, `period_days`, `sampling_method`, `cached_at`, `tickers_json`/`ticker_types` (apenas strings) e metadados do payload.
- `performance_snapshot_benchmark`: `snapshot_id`, `benchmark`, `index_available`, `return_basis`.
- `performance_snapshot_ticker`: `snapshot_id`, `benchmark`, `ticker`, `ticker_return REAL`, `index_return REAL`, `excess_pp REAL`, `observations INTEGER`, `suspicious_event INTEGER`, chave `(snapshot_id, benchmark, ticker)`.
- `performance_cache`: chave natural/hash da `PerformanceCacheKey` (`schema_version`, `index`, `ref_date`, `period_days`, `sampling_method`, `tickers_ordenados`, `return_basis`), `hash_conteudo`, `cached_at`.
- `performance_cache_ticker`: itens por benchmark/ticker com os mesmos campos `REAL`/`INTEGER`; índice único pela identidade lógica e índices para consulta por benchmark/data.
- A matriz decimal registra retornos, retorno do índice e excesso como `REAL` com unidade, magnitude e justificativa de aproximação, sem `TEXT`/string; `observations` e flags são inteiros. A leitura não recalcula nem arredonda.

**Calendário**:

- `calendario_ano`: `year` PK, `schema_version`, `source`, `source_url`, `fetched_at`, `ttl_seconds`, `published` (0/1), `atualizado_em`. Marcador negativo = linha com `published=0` e zero feriados.
- `calendario_feriado`: `year` FK `ON DELETE CASCADE`, `date` ISO, `weekday`, `name`, `source`, PK `(year, date)`; índice por `date` para classificação/resolução.
- Housekeeping de anos mantém a janela `[ano_corrente - 3, ano_corrente + 1]` e protege o ano em uso, removendo linhas por `year` (e arquivos legados elegíveis pela política geral).

**Metadados de frescor dos caches** (`cache_estado`):

- `chave` PK versionada, `dominio`, `dataset`, `parser_version`, `schema_version`, `cached_at`, `fetched_at`, `revalidated_at`, `downloaded_at`, `ttl_seconds`, `retention_days`, `validators_json` (ETag/Last-Modified/Content-Length/data de cotação), `payload_relativo` opcional e `atualizado_em`.
- Payloads permanecem no filesystem (HTML/ZIP/JSON de conteúdo); só metadados vão ao banco. Para arquivos legados que misturam payload e metadado, a importação extrai somente os campos de frescor e preserva o payload no arquivo; novas escritas gravam payload de forma atômica e depois atualizam o metadado em transação curta. Metadado órfão ou payload ausente é tratado como cache miss.
- `CacheManager`/adaptadores passam a usar uma porta de metadados gateada pelo domínio `cache_metadados`; antes do cutover mantêm o JSON legado, depois gravam/leem somente SQLite. O `CutoverService` ganha esse domínio, com importação/equivalência/backup próprios e sem retorno ao legado.

**Controle**:

- `housekeeping_runs`/`housekeeping_items` para auditoria e idempotência.
- `cutover_state` permanece como estado de migração/fonte ativa; não são necessárias colunas de bloqueio de rollback, pois o cutover é one-way.
- Índices adicionais somente quando justificados por consulta real; documentar a consulta atendida e verificar com plano de consulta em teste.

### 3. Gate de bootstrap, consumidores e aceleração de gráficos

- `performance`, `calendario` e `cache_metadados` são domínios independentes em `cutover_state`, com repositório SQLite, codec/adaptador, importador, validador de equivalência, gateway e gate de bootstrap próprio.
- Consumidores passam a receber os stores da composição: GUI/controllers, atualização headless, árvore do Chat, exportação CLI (`exportar performance`), MCP e `build_calendar_services()`. Instanciações diretas de `JsonPerformanceSnapshotStore`, `HolidayCache` e metadados JSON são substituídas por portas que selecionam SQLite (ou bootstrap legado apenas enquanto a migração não conclui); testes de arquitetura/consumidores verificam ausência de leitura legada após o cutover.
- Após o cutover, a exibição de Performance, calendário e gráficos lê o SQLite; os índices das tabelas novas atendem às consultas recorrentes (snapshot corrente, benchmark/data, ano/data de feriado, chave de cache). O gate de bootstrap é removido no decommission.
- `CacheManager` continua responsável por arquivos/payloads e locks; metadados SQLite usam transação curta e o lock global quando a operação combina arquivo e banco.

### 4. Housekeeping automático com TTL

- Registro declarativo de stores candidatos (allowlist) com domínio, classificação, padrão de caminho e classe de retenção. Nada fora da allowlist é removido.
- Elegibilidade: `active_source='sqlite'`, importação concluída, equivalência aprovada, backup verificado existente, hash atual igual ao hash importado, TTL desde o cutover/backup vencido, nenhuma referência em tabelas de documentos/evidências/proveniência e arquivo não em uso.
- TTL configurável em `config.json` (por exemplo `persistence.raw_ttl_days`, padrão conservador de 30 dias, mínimo validado); dry-run e relatório; remoção item a item sob `ActionLock` com tolerância a `OSError` e retry posterior.
- Backfill antes da remoção: se o arquivo está em domínio suportado e ainda não foi importado/validado, o housekeeping chama o importador/validador existente pelo `ImportFramework`; falha, divergência ou ausência de schema bloqueiam a remoção e são reportadas. Não há ETL genérico.
- Grupos preservados: originais, bases CVM brutas e caches normalizados de providers não promovidos a domínio, caches REV revalidáveis, configuração, logs, locks e backups. Grupos removíveis: arquivos dos domínios migrados (JSON/JSONL/CSV legados e payloads substituídos) após o TTL.
- Execução automática em background (após cutover e em sessões/entradas com escrita, uma vez por janela) e comando explícito `flowscope persistencia housekeeping [--dry-run]`; nunca no caminho de leitura pura da CLI/MCP.

### 5. Backups, retenção e restauração

- Backup de cutover automático e verificado; backup `pre-migration` automático do runner; retenção de 10 por padrão.
- Restauração explícita para recuperação de dados/integridade; não existe retorno a `legacy` nem restauração do tratamento antigo de leitura/gravação.
- O backup cobre o banco SQLite, não os arquivos brutos; por isso os arquivos brutos permanecem até o TTL e a remoção só ocorre após backup verificado. Após a remoção, recuperação de dados depende do backup do banco.
- O backup gerado no cutover (posterior à importação/validação) é o ponto seguro de recuperação; restaurar backup anterior ao cutover depois do TTL pode depender de arquivos legados já removidos e deve ser bloqueado/alertado.

### 6. Retirada final das rotinas legadas (decommission)

- Após o cutover ativo, o TTL e a regressão aprovados, remover dos domínios migrados as rotinas legadas de runtime: gates de seleção `legacy`/`sqlite`, stores JSON/JSONL, fallbacks de leitura/escrita, caminhos legados de aquisição (`_legado`, `Json*Store`, `RepositorioTitulosJson`/`RepositorioInferenciasJson`, `JsonFundIdentityStore` como fonte), metadados JSON do `CacheManager`/caches condicionais, stores/locks/housekeeping de arquivo de Performance e calendário, e instâncias diretas em CLI/MCP/GUI.
- Manter isoladamente os importadores, parsers, codecs e validadores de equivalência usados para migrar instalações antigas; eles são a única camada autorizada a ler arquivos legados antes do cutover. A remoção dos importadores fica para quando não houver mais instalações legadas suportadas.
- Limpar diretórios/locks legados vazios e referências obsoletas somente depois de garantir que não há versão antiga em uso; o housekeeping de arquivos continua respeitando allowlist/TTL/referências.
- Adicionar testes arquiteturais/consumidores de que o runtime não lê nem escreve arquivos legados dos domínios migrados, mantendo testes de importação/equivalência.
- Antes de remover o bootstrap legado, garantir que falha de migração em máquina antiga resulte em estado pendente/erro recuperável, nunca em SQLite vazio servido como dados válidos.

### 7. Acompanhamento visual da migração automática na GUI

O orquestrador emite eventos estruturados de progresso (`EventoProgressoMigracao`) com domínio, etapa, mensagem legível, avanço/total e nível, cobrindo importação, validação, cutover, conclusão, bloqueio e housekeeping. A GUI consome os eventos pelo callback de progresso do job (`JobContext.progress`) e atualiza um diálogo modal apenas na thread do Tk:

- O diálogo é aberto automaticamente somente quando `dominios_pendentes()` retorna domínios em `legacy` que ainda possuem legado elegível (`possui_legado()` do gateway); domínios sem arquivos legados não contam como pendentes e não reabrem o diálogo nas chamadas seguintes, preservando a compatibilidade com gateways de teste sem o método.
- O layout contém barra de progresso determinada por etapas (3 por domínio pendente), log passo a passo com prefixos/cores por nível, resumo do housekeeping e botões `Fechar`/`Continuar em segundo plano`.
- Em sucesso o diálogo conclui e fecha automaticamente após um pequeno atraso; em falha ou bloqueio permanece aberto com o resumo e botão `Fechar`, sem interromper o legado nem os demais domínios.
- `Continuar em segundo plano` oculta o diálogo sem cancelar o job. O fechamento da janela durante a migração segue o mesmo caminho.
- Os testes de integração cobrem a abertura condicional, o encadeamento de eventos, o resumo do housekeeping e o término do job sem depender de display gráfico; um smoke test Tk valida a construção do diálogo.

Alternativa descartada: usar apenas a barra de status; ela não comporta histórico passo a passo nem distingue com clareza falhas parciais e conclusão em uma migração longa.

## Risks / Trade-offs

- [Automação no arranque alongar a inicialização] → executar em background com lock, checkpoints, retomada e isolamento por domínio; leitura pura não bloqueia e não altera estado.
- [Duas instâncias migrando/gravando ao mesmo tempo] → exclusividade de escrita no cutover, `ActionLock` e transações curtas; a segunda instância observa o estado e aguarda ou falha com erro estruturado.
- [Falha de migração automática em máquina ainda legada] → manter domínio pendente com erro recuperável e retry, nunca servir SQLite vazio; gate de bootstrap isolado até o primeiro cutover bem-sucedido.
- [Remoção prematura de rotina legada usada por bootstrap/importação] → separar importadores/validadores do runtime, checklist de retirada por domínio e testes de migração antes do decommission.
- [Escritor legado recriar arquivos após housekeeping] → remover/desligar escritores legados antes de habilitar a remoção por TTL e testar ausência de escrita nos caminhos legados.
- [Remoção prematura de dado não migrado] → allowlist, validação de equivalência, backup verificado, rechecagem de hash, proteção de referências, TTL, journal e dry-run; em dúvida, não remover.
- [Remoção de arquivo ainda referenciado] → consulta prévia às tabelas de referência e bloqueio por qualquer vínculo; originais e CVM bruto ficam fora da allowlist.
- [Inconsistência entre payload em arquivo e metadado no SQLite] → ordem de escrita atômica, transação curta, tratamento de metadado órfão/payload ausente como cache miss e retry na próxima leitura.
- [REAL perder precisão] → decisão explícita de aproximação documentada na matriz, sem recálculo/arredondamento silencioso e testes de ida e volta dos valores calculados.
- [Restaurar backup antigo após o TTL] → proteger o backup de cutover/baseline, alertar/bloquear restauração de backup anterior à importação quando os arquivos legados já não existem.
- [Housekeeping fazer ETL pesado e bloquear] → backfill apenas por importadores do framework, sob lock, fora da UI; falha bloqueia remoção e é reportada.
- [Índices sem benefício] → só criar índices com consulta real documentada e verificação de plano de consulta.
- [Diálogo modal bloquear a UI por minutos] → progresso por etapas, opção de continuar em segundo plano, fechamento automático no sucesso e permanência com resumo apenas em falha/bloqueio.

## Migration Plan

1. Atualizar inventário, matriz decimal e documentação operacional; criar as migrações incrementais (performance, calendário, metadados de frescor e controle de housekeeping).
2. Implementar repositórios/codecs/gates e importadores/equivalência dos novos domínios (`performance`, `calendario`, `cache_metadados`), reutilizando o framework e os padrões das etapas 2–6.
3. Implementar o orquestrador de migração/cutover automático one-way, o estado de bootstrap pendente e a integração nos pontos de composição, mantendo comandos manuais e removendo o retorno automático ao legado.
4. Adaptar consumidores de GUI/CLI/MCP/exportação e `CacheManager`/calendário/performance ao gate; revisar índices com consultas reais.
5. Implementar housekeeping automático com TTL, allowlist, journal, dry-run e proteção de referências; executar backfill pelo framework antes de remover.
6. Retirar as rotinas legadas de runtime após validação/TTL/regressão, mantendo importadores/validadores isolados e testes arquiteturais de ausência de acesso legado no runtime.
7. Atualizar `docs/misc/persistence.md`, `docs/misc/datasources.md`, `CONTRIBUTING.md` e specs; validar com testes impactados, `make lint` e `make complexity`; suíte completa/quality gate apenas como task manual do usuário, salvo autorização explícita.
8. Operação: não há `--rollback` para `legacy`; restauração de backup é recuperação de dados no SQLite e o housekeeping oferece dry-run antes de qualquer remoção.
