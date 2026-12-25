# Tasks

## 1. Migração e configuração da persistência

- [x] 1.1 Adicionar a migração `0018_maintenance_runs` com a tabela de journal de manutenção e registrá-la em `default_migrations()`, verificando com testes de migração (vazio, upgrade a partir de 0017, idempotência, checksum divergente e rollback)
- [x] 1.2 Generalizar o leitor de configuração do bloco `persistence` de `config.json` (defaults e mínimos seguros, rejeitando `bool`) cobrindo retenção de backup, retenção operacional, intervalos de integridade e optimize, limiar de WAL e `journal_size_limit`, verificando com testes de valores válidos, ausentes e inválidos
- [x] 1.3 Ligar a retenção de backup configurada à inicialização da persistência, preservando os padrões atuais quando a chave estiver ausente, verificando com teste de `initialize_persistence`
- [x] 1.4 Documentar a migração `0018_maintenance_runs` e as chaves do bloco `persistence` em `docs/misc/persistence.md`, verificando que o documento descreve cada chave e seu padrão

## 2. Diagnóstico operacional e referências ausentes

- [x] 2.1 Estender o snapshot de runtime com versão de schema, versão da aplicação e parâmetros efetivos de página/`journal_mode`, verificando com testes de `PersistenceDiagnostics.snapshot()`
- [x] 2.2 Implementar o relatório operacional read-only compondo runtime, tamanhos de `db`/`-wal`/`-shm`/backups, estado de backup, domínios de `cutover_state` e último resultado de integridade, verificando com testes de relatório completo e banco sem backups
- [x] 2.3 Implementar a consulta de referências ausentes reutilizando a lista de colunas do housekeeping, com distinção de referência ausente, URL ignorada, caminho inválido, backup de cutover ausente e payload de cache ausente, verificando com testes por classe
- [x] 2.4 Implementar estatísticas por tabela via `dbstat` quando disponível e fallback de indisponibilidade quando ausente, verificando com testes para os dois cenários
- [x] 2.5 Verificar que o diagnóstico operacional não executa `integrity_check` nem escreve no banco (teste com banco somente leitura/escritas monitoradas)
- [x] 2.6 Documentar o diagnóstico operacional e a taxonomia de ausências em `docs/misc/persistence.md`, verificando que o documento descreve as classes e a origem dos dados

## 3. Manutenção controlada

- [x] 3.1 Aplicar `wal_autocheckpoint` e `journal_size_limit` configurados em toda conexão operacional do `DatabaseManager`, verificando com teste de PRAGMAs efetivos
- [x] 3.2 Implementar o repositório do journal `maintenance_runs` e o serviço de manutenção com `PRAGMA optimize` e checkpoint/WAL automáticos em pontos de escrita/GUI background, respeitando intervalo registrado e sem disparar em leitura pura, verificando com testes de execução, intervalo vigente e leitura pura
- [x] 3.3 Implementar a verificação periódica de integridade em conexão própria/thread de fundo, registrando resultado, logando falha e expondo o último resultado no diagnóstico, verificando com testes de execução, intervalo vigente e falha detectada
- [x] 3.4 Implementar `VACUUM` explícito com confirmação, backup verificado prévio, checagem de espaço livre, relatório antes/depois e exclusividade coordenada com o lock de restauração, verificando com testes de sucesso, espaço insuficiente, confirmação ausente e concorrência
- [x] 3.5 Garantir o registro dos eventos e falhas de manutenção no logger `flowscope` nos níveis definidos (falha em `WARNING`/`ERROR`, rotina em `INFO`, no-op em `DEBUG`, sem dados sensíveis), verificando com testes de logging
- [x] 3.6 Documentar a política de manutenção, WAL, integridade periódica e `VACUUM` em `docs/misc/persistence.md`, verificando que o documento cobre cada operação e sua exclusividade

## 4. Retenção de transitórios e derivados

- [x] 4.1 Implementar a allowlist declarativa de retenção e o serviço de retenção em lotes transacionais com `--dry-run` e relatório por alvo, verificando com testes de simulação e remoção
- [x] 4.2 Garantir a preservação da última execução de importação por `(domain, dataset, source)`, de execuções `running` e de `import_items`, verificando com testes específicos
- [x] 4.3 Garantir que dados históricos de domínio (incluindo `fundamento_observacao`, analytics append-only e journal real do housekeeping) permanecem intactos, admitindo apenas remoção de `dry_run` antigos do housekeeping, verificando com testes de proteção
- [x] 4.4 Registrar eventos e falhas da retenção no logger conforme a spec de logging, verificando com testes de logging
- [x] 4.5 Documentar a allowlist e as regras de retenção em `docs/misc/persistence.md`, verificando que alvos elegíveis e protegidos estão explícitos

## 5. Superfície CLI

- [x] 5.1 Adicionar os subcomandos `persistencia diagnostico`, `integridade [--arquivo]`, `backup [--rotulo]`, `restaurar <arquivo> --confirmar`, `manutencao otimizar|checkpoint|vacuum` e `retencao [--dry-run]` em `cli_persistencia.py` com JSON em `stdout`, `--pretty`, erro em `stderr` e exit 1 em falha, verificando com testes em `tests/test_presentation/test_cli_persistencia.py`
- [x] 5.2 Exigir confirmação explícita em `restaurar` e `vacuum`, recusando sem confirmação, e implementar o alerta/bloqueio da restauração de backup anterior à importação quando o legado já foi removido, verificando com testes de CLI
- [x] 5.3 Verificar que nenhum subcomando de persistência aceita SQL livre ou carga de extensões e que o log não polui o JSON em `stdout`, verificando com testes de CLI
- [x] 5.4 Atualizar `docs/misc/persistence.md` e `CONTRIBUTING.md` com os novos comandos e verificações, verificando que os comandos documentados correspondem ao `--help`

## 6. GUI read-only na aba "Sobre"

- [x] 6.1 Exibir na aba "Sobre" a seção read-only de diagnóstico da persistência (versões, caminho, tamanhos, backups, último resultado de integridade e domínios), verificando com testes de apresentação da aba
- [x] 6.2 Adicionar o botão de abrir a pasta de backups com tratamento de indisponibilidade na barra de status, verificando com teste da ação
- [x] 6.3 Adicionar a ação de verificação de integridade em segundo plano via framework de background, atualizando a barra de status sem bloquear a interface, verificando com testes de background/status
- [x] 6.4 Garantir que a seção não expõe restauração, `VACUUM`, retenção ou SQL livre, verificando com teste de ausência dos controles
- [x] 6.5 Documentar o diagnóstico na aba "Sobre" em `docs/misc/persistence.md` e nas referências de GUI aplicáveis, verificando aderência à spec `gui-about`

## 7. Housekeeping de testes e critérios TRIMS

- [x] 7.1 Inventariar os testes que exercitam persistência legada (stores JSON, `latest.json`, arquivos de fundamentos/documentos/mapas mentais/calendário/rating) e classificar cada grupo com TRIMS como manter (importadores, equivalência, gate pré-cutover, rollback, backup/restauração ou store ainda alcançável), reapontar para SQLite/gate, condensar ou remover; verificar que o inventário cobre os grupos de persistência legada e preserva explicitamente as garantias de migração e rollback
- [x] 7.2 Reapontar, condensar ou remover apenas os candidatos aprovados pelo inventário (incluindo testes de apresentação/aplicação que usam store legado como dublê de runtime), sem reduzir cobertura de comportamento alcançável; verificar com a execução dos testes alterados e dos testes de regressão impactados
- [x] 7.3 Verificar que os testes mantidos e os novos atendem a TRIMS (determinismo/isolamento, nomes e assertivas informativas, baixo acoplamento/fakes mínimos, rapidez/headless e respeito ao teto de UI); verificar por revisão dos testes alterados e pelo teste arquitetural do orçamento de UI
- [x] 7.4 Documentar os critérios TRIMS e a política de housekeeping de testes em `CONTRIBUTING.md` (seção de qualidade e testes) e a nota correspondente em `docs/misc/persistence.md`; verificar que a documentação reflete os critérios, a preservação de cobertura e o teto de UI

## 8. Verificação de integração

- [x] 8.1 Executar `make lint`, `make complexity` e os testes relacionados/impactados das camadas de persistência, apresentação e logging, corrigindo falhas antes de concluir
- [x] 8.2 Revisar a documentação operacional consolidada (`docs/misc/persistence.md`, `docs/misc/datasources.md` e `CONTRIBUTING.md`) contra as specs da change, verificando que não há referência a SQL livre nem a domínios fora de escopo
- [x] 8.3 (Manual do usuário) Executar `make test` e/ou `make quality-gate` se desejar validação completa por precaução

## Workflow follow-up

- Arquivar a change após a implementação e as revisões do projeto serem satisfeitas.
- Verificar o resultado arquivado das specs.
