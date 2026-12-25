# Tasks

## 1. Inventário, matriz decimal e schema SQLite

- [x] 1.1 Atualizar o inventário classificado em `docs/misc/persistence.md` (stores DSP/CFG/ORIG/REV/TRANS, domínio de cutover e política de housekeeping) e registrar a matriz decimal de Performance com estratégia `REAL` justificada, unidade e magnitude; verificar por revisão do documento que todo store conhecido e todo campo numérico novo tem classificação e destino.
- [x] 1.2 Criar migrações versionadas após `0013_mapa_mental_qualitativas` para `performance_snapshot`/`performance_cache` (com itens normalizados), `calendario_ano`/`calendario_feriado`, `cache_estado` e `housekeeping_runs`/`housekeeping_items`; verificar com testes de banco vazio, upgrade incremental, reexecução idempotente, checksum divergente, rollback de transação/migração em falha e constraints/FKs.
- [x] 1.3 Revisar as consultas reais de exibição/cache/housekeeping e adicionar somente os índices justificados (chave lógica de Performance, snapshot por benchmark/ticker, feriado por ano/data, `cache_estado` por domínio/dataset e chaves de housekeeping); verificar com testes de plano de consulta/uso esperado dos índices e documentar no design/`persistence.md` a consulta atendida por cada índice.

## 2. Domínio Performance no SQLite

- [x] 2.1 Implementar codecs, repositório SQLite e gate de `performance` para snapshot atual e cache pré-calculado, com colunas `REAL` para retornos/excessos e `INTEGER` para observações/flags, tolerando ausência, registro inválido e schema divergente como ausência sem recálculo; verificar com testes de ida e volta numérica, ausência versus zero, corrupção, schema divergente, rejeição de `TEXT` para valores numéricos e reutilização pela chave lógica.
- [x] 2.2 Implementar importadores legados e validação de equivalência do domínio `performance` pelo framework existente (snapshot e cache, chaves/contexto/benchmarks/tickers/valores/flags), com lotes, checkpoint, retomada, idempotência e fonte intacta; verificar reexecução, retomada após falha, divergência bloqueando o cutover e equivalência entre JSON legado e SQLite.
- [x] 2.3 Implementar o gateway de importação/validação/backup/cutover one-way de `performance` e integrar o domínio ao orquestrador automático; verificar com testes de cutover automático após sucesso, falha mantendo `legacy` antes da ativação, reexecução sem duplicação e ausência de retorno ao tratamento legado após o cutover.
- [x] 2.4 Adaptar todos os consumidores de Performance (GUI/controller, atualização headless, árvore/Chat, exportação `exportar performance`, CLI e MCP) para usar o store gateado e nunca instanciar `JsonPerformanceSnapshotStore`/`JsonPerformanceCache` diretamente; verificar com testes de leitura/exportação antes e depois do cutover, ausência de leitura do arquivo legado em `sqlite` e snapshot/cache lidos somente do banco.

## 3. Domínio Calendário no SQLite

- [x] 3.1 Implementar repositório SQLite e gate do calendário com ano, proveniência, TTL, flag `published`, feriados individuais e marcador negativo; preservar resolução de dia útil, fallback defasado, atualização forçada, retenção `[ano_corrente-3, ano_corrente+1]`, proteção do ano corrente e leitura somente-cache sem escrita; verificar com testes de TTL por recência, ano passado imutável, negativo, housekeeping de anos, corrupção ignorada e concorrência/atomicidade.
- [x] 3.2 Implementar importadores legados e equivalência do domínio `calendario` (ano, feriados, origem, URL, instantes, TTL e `published`), com idempotência, checkpoint, retomada e fonte intacta; verificar round-trip fiel, marcador negativo versus ausência, reexecução idempotente e divergência bloqueando o cutover.
- [x] 3.3 Implementar gateway de migração/cutover one-way do `calendario` e integrar ao orquestrador automático; verificar cutover automático, falha mantendo `legacy` antes da ativação, backup verificado, reexecução e ausência de retorno ao tratamento legado após o cutover.
- [x] 3.4 Adaptar `CalendarServices`/`build_calendar_services()`, CLI (`consultar/exportar/atualizar feriados`), MCP, GUI, navegação e `CachedBusinessDayLookup` para receber o repositório/gate da composição, preservando o modo somente cache e sem escrever/renomear/remover registros em leitura; verificar com testes de CLI/MCP/GUI antes e depois do cutover e ausência de leitura/escrita do arquivo legado em `sqlite`.

## 4. Metadados de frescor dos caches no SQLite

- [x] 4.1 Implementar porta, repositório SQLite e adaptador gateado de `cache_estado` integrado ao `CacheManager` e aos caches que guardam frescor/validadores, mantendo payloads no filesystem; verificar por testes de leitura/gravação de frescor, chave versionada, validadores, TTL, retenção, metadado órfão e payload ausente tratados como cache miss e atomicidade transacional.
- [x] 4.2 Implementar importação dos metadados legados (incluindo arquivos que misturam payload e metadado, migrando apenas o frescor) e o domínio `cache_metadados` com equivalência e cutover one-way; verificar preservação de chaves/versões/instantes/validadores/políticas, payload permanecendo em arquivo, idempotência, divergência bloqueando o cutover, escrita única após `sqlite` e ausência de retorno ao metadado JSON legado.
- [x] 4.3 Adaptar os consumidores de metadados (`portfolio_*`, `fundos_listados_*`, `fund_resolution_*`, `codecvm_*`, `fund_identity_fresh_*`, `index_history_*`, `b3_emprestimos_*`, `fundamentus_*`, `cvm_*` e demais caches condicionais) para ler/gravar frescor na fonte ativa; verificar com testes de TTL/fallback e ausência de escrita de metadado JSON após o cutover.

## 5. Migração e cutover automáticos

- [x] 5.1 Implementar o orquestrador de migração/cutover automáticos com registro dos domínios, ordem de dependência (`mercado` primeiro), detecção de `active_source`, importar → validar → backup → cutover, isolamento de falha, retomada por checkpoint e relatório de execução; verificar com testes de ordem, domínio já em `sqlite` ignorado, falha parcial, retry na execução seguinte e duas instâncias concorrentes sob lock.
- [x] 5.2 Garantir o cutover one-way por domínio: nenhuma operação de runtime altera `active_source` de `sqlite` para `legacy` nem reativa leitura/gravação legada; manter os comandos `persistencia migrar-*` como operação manual idempotente; verificar que o comando manual reporta o estado sem duplicar dados após cutover automático e que não existe caminho de retorno a `legacy`.
- [x] 5.3 Integrar a automação aos pontos de composição/entrada com escrita (GUI, comandos de ação/atualização e MCP com preparação), mantendo comandos somente-leitura sem alteração de `cutover_state`, executando em background/sem bloquear a UI e registrando falhas; verificar com testes de entrada/saída, lock global, leitura não migradora e reexecução idempotente.
- [x] 5.4 Garantir backup automático verificado antes de cada cutover e backup `pre-migration` do runner, com retenção configurável, mantendo restauração explícita apenas como recuperação de dados no SQLite; verificar por testes de backup antes da ativação, falha de backup bloqueando cutover, retenção aplicada, restauração sob exclusividade e manutenção de `active_source='sqlite'` após restauração.
- [x] 5.5 Implementar estado/erro recuperável de migração pendente para máquinas ainda em `legacy`, com retry na próxima execução e sem servir SQLite vazio nem apagar arquivos legados em falha de importação/validação; verificar com testes de falha antes e depois da importação e de bootstrap legado isolado.

## 6. Housekeeping automático com TTL e backfill

- [x] 6.1 Implementar registry/allowlist de stores removíveis e elegibilidade segura (domínio `sqlite`, importação/equivalência aprovadas, backup verificado, hash atual igual ao importado, TTL vencido, ausência de referências no banco e lock livre), com TTL configurável em `config.json` e mínimo validado; verificar por testes de TTL antes/depois, domínio em `legacy`, hash divergente, arquivo referenciado, ausência de backup e paths fora da raiz lógica.
- [x] 6.2 Implementar journal/idempotência/dry-run e remoção tolerante a falha parcial por item sob `ActionLock`, preservando originais, CVM bruta, caches REV de providers, configuração, logs, locks e backups; verificar com testes de dry-run sem alteração, reexecução idempotente, falha de permissão/uso mantendo o item para retry e preservação explícita dos grupos protegidos.
- [x] 6.3 Implementar backfill de histórico antes da remoção chamando somente os importadores/validadores de domínio pelo `ImportFramework` (sem ETL genérico) e bloqueando a remoção em falha/divergência/schema ausente; verificar por testes de arquivo pendente importado antes da limpeza, falha de importação bloqueando remoção e fonte fora de domínio suportado não migrada.
- [x] 6.4 Integrar o housekeeping automático em background (após cutover/janela configurada) e o comando explícito `flowscope persistencia housekeeping [--dry-run]`; verificar com testes de relatório JSON, execução automática sob lock, leitura pura sem disparo e ausência de remoção antes do TTL.

## 7. Consolidação de consumidores, documentação e integração

- [x] 7.1 Remover/substituir instâncias diretas de stores legados em consumidores remanescentes (`cli_consultas.py`, `cli.py`, `composicao.py`, integrações de calendário/performance) para garantir fonte única após o cutover; verificar com testes de exportação/navegação/MCP/GUI lendo somente SQLite em `active_source='sqlite'` e com checagem de ausência de chamadas legadas nesses caminhos.
- [x] 7.2 Atualizar `docs/misc/persistence.md`, `docs/misc/datasources.md` e `CONTRIBUTING.md` com schema, matriz decimal (`REAL` de Performance), migração/cutover automático, backup, TTL/housekeeping, metadados de frescor e comandos manuais; verificar por revisão das referências e exemplos documentados.
- [x] 7.3 Executar a verificação automática da change (`make lint`, `make complexity` e os testes relacionados/impactados de persistência, Performance, calendário, cache, CLI/MCP/GUI) e corrigir falhas; verificar que os novos testes cobrem os cenários das specs e que nenhum teste usa o banco/cache real do usuário.
- [x] 7.4 [MANUAL DO USUÁRIO] Executar a suíte completa (`make test`) e o quality gate completo (`make quality-gate`) antes do release, caso deseje verificação ampla; registrar o resultado fora do agente.

## 8. Retirada final das rotinas legadas (decommission)

- [x] 8.1 Isolar importadores/parsers/validadores de equivalência como única camada autorizada a ler arquivos legados e adicionar testes arquiteturais de que o runtime dos domínios migrados não acessa os caminhos legados; verificar por inspeção de imports/chamadas e por testes que a migração em banco temporário continua funcionando após a retirada.
- [x] 8.2 Remover as rotinas legadas de runtime dos domínios migrados somente após cutover, TTL e regressão aprovados: gates de seleção `legacy`/`sqlite`, stores JSON/JSONL (`Json*Store`, `RepositorioTitulosJson`, `RepositorioInferenciasJson`, `JsonFundIdentityStore` como fonte), fallbacks `_legado` de aquisição, metadados JSON do `CacheManager`/caches condicionais e stores/locks/housekeeping de arquivo de Performance/calendário; verificar com testes de consumidores lendo somente SQLite e ausência de escrita/leitura nos caminhos legados.
- [x] 8.3 Remover `--rollback` e a operação de retorno a `legacy` dos comandos/serviços de migração (mantendo restauração de backup como recuperação de dados no SQLite) e atualizar CLI/documentação/specs; verificar que o comando não oferece retorno ao tratamento legado e que restauração mantém a fonte SQLite.
- [x] 8.4 Limpar artefatos de suporte das rotinas removidas (arquivos de lock, housekeeping de arquivo antigo, diretórios legados vazios e referências obsoletas), atualizar inventário/`docs/misc/persistence.md`/`docs/misc/datasources.md` e validar dry-run do housekeeping; verificar que nenhum arquivo legado é recriado pelo runtime após o decommission e que originals/CVM/REV/backups permanecem preservados.

## 9. Acompanhamento visual da migração automática na GUI

- [x] 9.1 Publicar eventos estruturados de progresso/log no orquestrador automático (domínio, etapa, avanço/total, nível) para importação, validação, cutover, conclusão, bloqueio e lista de domínios pendentes, preservando a compatibilidade dos comandos/CLI; verificar com testes de ordem dos eventos, sucesso, falha, bloqueio por lock e domínios pendentes.
- [x] 9.2 Implementar diálogo modal automático na GUI com barra de progresso determinada, log inteligível passo a passo e opção de continuar em segundo plano, mantendo resumo em falha/bloqueio e fechando automaticamente no sucesso; verificar por smoke test Tk e testes de integração sem display.
- [x] 9.3 Integrar o diálogo ao job de migração automática da GUI, conectando eventos do orquestrador e o resumo do housekeeping na thread do Tk sem bloquear a interface e sem abrir o diálogo quando não há domínios pendentes; verificar abertura condicional, atualização dos widgets e término do job.
- [x] 9.4 Atualizar documentação/specs desta change e executar `make lint`, `make complexity` e os testes relacionados; verificar que a suíte permanece verde e que nenhum teste usa banco/cache reais.
- [x] 9.5 Filtrar domínios sem legado elegível via `possui_legado()` para que o diálogo não reapareça após a migração completa e para evitar importações vazias nas chamadas seguintes; verificar com testes de gateway sem legado, presença legada por domínio e execução sem eventos de importação.

## Workflow follow-up

- Arquivar a change após revisão/aprovação; a remoção efetiva dos arquivos legados no tempo de execução depende do housekeeping com TTL validado na máquina do usuário e a retirada das rotinas de runtime depende de regressão/aprovação do decommission.

## 10. Correções identificadas no teste manual pós-migração

- [x] 10.1 Rede de Correlação: remover tickers esparsos que impedem a interseção global mínima sem descartar o alinhamento por interseção dos tickers restantes; cobrir com testes de ticker esparso e de subconjunto insuficiente.
- [x] 10.2 Chat AI: substituir a persistência de metadados do catálogo por arquivo em cada leitura por sincronização em lote que grava somente documentos ausentes ou alterados; cobrir com teste de idempotência da sincronização.
- [x] 10.3 Reduzir custo de leitura do catálogo/chat com chave de documento por prefixo de caminho e cache em memória da fonte ativa do cutover, atualizado nos fluxos de cutover/restauração; verificar tempos de montagem da árvore e executar testes de chat, rede, documentos, cutover, arquitetura, `make lint` e `make complexity`.
