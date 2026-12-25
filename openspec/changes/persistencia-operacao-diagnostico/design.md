# Design

## Context

Ver `proposal.md` para motivação. O estado atual já entrega a fundação SQLite
etapas 1–7 (`docs/misc/persistence.md`): `DatabaseManager`, `BackupService`,
`IntegrityChecker`, `PersistenceDiagnostics`, housekeeping com TTL, migrações
até `0017_housekeeping`, CLI `persistencia migrar-*`/`housekeeping` e a aba
"Sobre" institucional.

Restrições de projeto que moldam o desenho:

- `domain`/`application` não importam `sqlite3`; conexões nascem em
  `infrastructure/persistence/` e toda conexão operacional recebe a
  configuração central de `DatabaseManager`/`security.py`.
- Leitores SQLite de CLI/MCP não tomam `ActionLock`; operações que tocam arquivos
  e banco seguem a ordem `ActionLock` → transação curta.
- `initialize_persistence` é chamado por GUI, CLI e MCP no `montar_nucleo`;
  manutenção pesada não pode custar caro em leituras nem em invocações de CLI.
- O banco já contém dados históricos protegidos (mercado, fundamentos,
  direitos/obrigações, analytics append-only, documentos, mapas mentais,
  qualitativas) e tabelas de infraestrutura (`import_runs`/`import_items`,
  `cutover_state`, `housekeeping_runs`/`items`, `schema_migrations`).

## Goals / Non-Goals

**Goals:**

- Diagnóstico operacional read-only composto, reutilizando o snapshot de
  runtime existente sem acoplá-lo a varreduras caras.
- Manutenção segura e auditável (`optimize`, checkpoint/WAL, integridade
  periódica, `VACUUM` explícito), sem administração arbitrária do banco.
- Retenção declarativa por allowlist para dados transitórios/derivados.
- Superfícies CLI completas e GUI apenas read-only na aba "Sobre".

**Non-Goals:**

- Novos domínios de negócio ou mudança de regras de domínio.
- Interface GUI para restauração, `VACUUM` ou retenção.
- `llm-chat-rag`, execução de SQL livre, carregamento de extensões e
  movimentação de arquivos legados (housekeeping existente cuida disso).
- Expurgo automático de históricos de domínio (inclusive
  `fundamento_observacao`).

## Decisions

### 1. Separar diagnóstico de runtime e relatório operacional

- `PersistenceDiagnostics.snapshot()` continua barato e seguro no arranque,
  ganhando `schema_version`, `app_version` e parâmetros de página/`journal_mode`.
- Um serviço operacional read-only compõe `DiagnosticoOperacional` a partir de:
  snapshot de runtime, tamanhos de arquivo (`db`, `-wal`, `-shm`, backups),
  estado de backups e `cutover_state`, referências ausentes e último resultado
  de integridade conhecido.
- **Por quê:** evitar `integrity_check`/`dbstat` em todo arranque e manter o log
  de startup independente do relatório sob demanda.
- **Alternativas:** embutir tudo no snapshot (caro e arriscado no arranque) ou
  fazer cada comando consultar diretamente o banco (duplicação e vazamento de
  detalhes para a apresentação).

### 2. Estatísticas por tabela via `dbstat` opcional

- Usar `dbstat` somente quando a capacidade estiver presente; ausente, reportar
  `indisponivel` e não cair em `SELECT count(*)` de todas as tabelas
  (`documento_texto`/FTS são grandes).
- Contagens baratas das tabelas operacionais podem ser incluídas.

### 3. Taxonomia explícita de órfãos/ausências

- Reutilizar a lista de colunas de referência de `housekeeping_references`
  (centralizada para não divergir do housekeeping) e resolver caminhos por
  `DataPaths.resolve_legacy_path`.
- Classes reportadas: `referencia_ausente`, `backup_ausente`
  (`cutover_state.backup_path`) e `payload_ausente`
  (`cache_estado.payload_relativo`).
- Valores URL (`http(s)://`) são ignorados na checagem de arquivo; absolutos ou
  com escape da raiz são reportados como inválidos sem interromper o relatório.
- **Não** duplicar `PRAGMA foreign_key_check` (é integridade) nem a
  classificação "arquivo legado não referenciado" (é housekeeping).
- **Por quê:** cada achado tem um dono claro e acionável; "órfão" fica definido
  como referência a artefato ausente.

### 4. Journal de manutenção em migração `0018_maintenance_runs`

- Nova tabela `maintenance_runs` (`id`, `kind`, `started_at`, `finished_at`,
  `status`, `details_json`) no mesmo espírito de `housekeeping_runs`.
- **Por quê:** cadência entre reinícios e "último resultado" no diagnóstico
  exigem memória persistente; `config.json` é configuração e log é difícil de
  consultar com confiabilidade.
- **Alternativas:** reaproveitar o journal do housekeeping (semântica errada) ou
  só log (sem debounce confiável).
- O journal de manutenção não é podado nesta etapa (baixo volume).

### 5. Política de WAL central e manutenção automática em pontos de escrita

- `wal_autocheckpoint` e `journal_size_limit` configurados em toda conexão
  operacional no `DatabaseManager`, com valores configuráveis e padrões seguros.
- `PRAGMA optimize` e checkpoint/WAL automáticos rodam em pontos de escrita ou
  background da GUI, respeitando intervalo registrado no journal; leituras puras
  e invocações de CLI/MCP sem efeito não disparam manutenção.
- Integridade periódica roda em conexão própria/thread em background, com
  intervalo configurável, sem bloquear Tk; falha gera log e fica no diagnóstico.
- **Por quê:** seguir o mesmo modelo da migração automática da Etapa 7; evitar
  custo em CLI/MCP e blocking na GUI.

### 6. `VACUUM` e operações exclusivas

- `VACUUM` apenas explícito e confirmado; gera backup verificado antes, checa
  espaço livre (estimativa pelo tamanho do banco + margem) e não roda em
  transação.
- Exclusividade: `VACUUM` e checkpoint truncado exigem lock de manutenção e
  `BEGIN EXCLUSIVE`/coordenação com o `<db>.restore.lock` usado por restauração,
  além do `ActionLock` global quando tocam arquivos, para não disputar com
  restauração, migração e cutover.
- Relatório informa tamanho/freelist antes e depois.
- **Por quê:** `VACUUM` reescreve o banco e exige espaço/ exclusividade; backup
  prévio dá recuperação se algo falhar.
- **Alternativas:** `VACUUM INTO` e troca atômica (mais complexo, muda o modelo
  de restauração atual); `VACUUM` automático (arriscado e caro).

### 7. Retenção declarativa por allowlist

- Allowlist espelha `housekeeping_registry.py`: cada alvo declara tabela,
  condição e regra de preservação.
- Elegíveis: `import_runs` concluídas antigas (mantendo sempre a última por
  `(domain, dataset, source)` e nunca `running`), `performance_cache` obsoleto
  (cascata para `performance_cache_ticker`), `cache_estado` vencido/órfão e
  `housekeeping` apenas `dry_run` antigo.
- Protegidos por padrão: `import_items`, journal real do housekeeping e todo o
  histórico de domínio (incluindo `fundamento_observacao`, analytics
  append-only, FTS documental e demais tabelas de negócio).
- Suporta `--dry-run` com contagem por alvo; remoção em lotes transacionais.
- **Por quê:** evita expurgo genérico por idade e preserva dados protegidos.
- **Alternativas:** retenção por "tudo mais antigo que N" (rejeitado por
  risco histórico) ou embutir na migração de schema (fora de escopo).

### 8. Configuração no bloco `persistence`

- Generalizar o leitor no padrão de `housekeeping_config` (defaults, mínimos,
  rejeição de `bool`) para: retenção de backup (quantidade/dias), retenção
  operacional, intervalo de integridade, intervalo de optimize, limiar de WAL e
  `journal_size_limit`.
- Valores ausentes/inválidos caem no padrão seguro; a retenção de backup deixa
  de ser apenas parâmetro de `initialize_persistence` e passa a ser lida também
  de `config.json`.

### 9. Superfícies CLI e GUI

- CLI em `cli_persistencia.py`: `diagnostico`, `integridade [--arquivo]`,
  `backup [--rotulo]`, `restaurar <arquivo> --confirmar`,
  `manutencao otimizar|checkpoint|vacuum`, `retencao [--dry-run]`; JSON em
  `stdout`, `--pretty`, erro em `stderr`, exit 1 em falha.
- Restauração guiada valida antes, mostra candidato × atual e alerta/bloqueia
  quando o backup é anterior à importação e o legado já foi removido pelo
  housekeeping (regra da Etapa 7).
- GUI: seção read-only na aba "Sobre" + botão para abrir pasta de backups +
  verificação de integridade em background via framework existente, com
  resultado na barra de status. Sem operações destrutivas na GUI.
- **Por quê:** baixo risco, reaproveita `AboutPanel`/`AboutActionsMixin` e o
  framework de background; mantém administração destrutiva no terminal.

### 10. Observabilidade

- Eventos de persistência pelo logger `flowscope` (formato/rotação atuais):
  falhas em `WARNING`/`ERROR`, rotina em `INFO`, no-op/intervalo vigente em
  `DEBUG`; sem dados sensíveis; JSON de CLI não é poluído em `stdout`.

### 11. Housekeeping de testes pós-SQLite e critérios TRIMS

A consolidação SQLite (etapas 1–7) transformou os stores JSON legados em
caminho de importação/equivalência e de gate pré-cutover, não mais na fonte de
verdade do runtime pós-cutover. A avaliação da suíte (319 arquivos de teste)
mostra dois grupos distintos:

- **Não obsoletos por si:** testes unitários dos stores JSON ainda usados por
  gates antes do cutover, importadores, equivalência e rollback, além dos
  guardrails arquiteturais de decommission (`test_persistence_decommission.py`).
  Removê-los reduziria cobertura de código ainda alcançável.
- **Candidatos a housekeeping:** testes de apresentação/aplicação que injetam
  store JSON legado como dublê do runtime ou afirmam seu layout de arquivo
  (`latest.json`, documentos, mapas mentais, calendário, rating), quando o
  fluxo já é servido pelo adaptador gateado/SQLite; e testes que duplicam
  invariantes já cobertas em contrato/repositório sem valor adicional.

Decisão:

- Fazer um inventário classificando cada grupo como **manter** (importadores,
  equivalência, gate pré-cutover, rollback, backup/restauração e store legado
  ainda alcançável), **reapontar** para repositório/gate ou fake de porta,
  **condensar** ou **remover**.
- Adotar TRIMS (Targeted, Reliable, Informative, Maintainable, Speedy) como
  critério de permanência e para novos testes; testes que não atendam são
  ajustados, condensados ou removidos. O teto de testes de UI continua sendo o
  guardrail de rapidez/headless.
- Nunca remover testes que cubram comportamento ainda alcançável; a remoção é
  local às mudanças de persistência e verificada com `make lint`,
  `make complexity` e os testes impactados. A suíte completa/quality gate
  permanece manual do usuário, conforme `engineering-standards`.
- Documentar TRIMS e a política de housekeeping na seção de qualidade/testes de
  `CONTRIBUTING.md` (e nota em `docs/misc/persistence.md`).
- **Alternativa descartada:** apagar em bloco todos os testes que citam JSON
  legado ou stores antigos; perderia cobertura de migração, equivalência e
  rollback, justamente os caminhos que ainda leem arquivos legados.

## Risks / Trade-offs

- **Custo de `integrity_check` em banco grande** → roda em thread/conexão
  própria, intervalo configurável (padrão semanal), nunca no diagnóstico nem no
  arranque bloqueante.
- **`VACUUM` sem espaço livre suficiente** → checagem prévia por estimativa e
  recusa antes de iniciar; backup verificado antes.
- **Concorrência entre manutenção e restauração** (`<db>.restore.lock` vs
  `ActionLock` global) → alinhar protocolo de lock na implementação e testar
  disputa; falha com segurança quando não obtiver exclusividade.
- **`dbstat` ausente no build** → estatística por tabela marcada indisponível,
  sem fallback caro.
- **Drift da lista de colunas de referência** → centralizar/reutilizar a lista
  já existente do housekeeping.
- **Retenção remover estado necessário a retomada/backfill** → preserve sempre
  última execução por chave, `running` e `import_items`; `--dry-run` e relatório
  por alvo; testes dedicados.
- **Backup de cutover podado pela retenção de backup** → diagnóstico sinaliza
  `backup_ausente`, alertando que rollback depende de outro backup.
- **Migração `0018`** → runner já gera backup `pre-migration` e aplica em
  transação com rollback; upgrade e checksum cobertos por testes.
- **Housekeeping de testes remover cobertura ainda válida** → inventário com
  TRIMS e preservação explícita de importadores/equivalência/gates/rollback;
  remoção verificada por testes impactados e guardrails arquiteturais.
- **Suíte crescer ou ficar lenta com novos testes de persistência** → novos
  testes devem seguir TRIMS, priorizar headless/unitário e respeitar o teto de
  UI.

## Migration Plan

1. Migração `0018_maintenance_runs` aditiva (só cria tabela/índices); o runner
   gera backup `pre-migration` automaticamente quando há pendência.
2. Serviços de diagnóstico, manutenção e retenção entram na composição
   (`montar_nucleo`) e são injetados em CLI/GUI.
3. Configuração nova é opcional; ausência mantém os padrões atuais.
4. Rollback: reverter a versão do código; a tabela `maintenance_runs` é inócua
   para versões anteriores e o backup pré-migração está disponível pela
   restauração existente.
5. `docs/misc/persistence.md`, `CONTRIBUTING.md` e `docs/misc/datasources.md`
   são atualizados com diagnóstico, manutenção, retenção e config.

## Open Questions

Nenhuma pendência que altere specs ou tarefas; valores padrão de configuração e
nomes finais de comandos podem ser ajustados na implementação sem mudar o
contrato.
