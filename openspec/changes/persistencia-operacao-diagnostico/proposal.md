# Proposal

**Proposta inicial — Etapa 8.** Depende das etapas 1–7; será detalhada após a consolidação dos dados no SQLite.

## Why

A fundação já entrega backup, restauração, integridade e diagnóstico básicos, mas operação contínua exige superfícies e rotinas para verificar integridade, acompanhar versões e tamanhos, identificar referências órfãs, aplicar retenção e executar manutenção com segurança. É necessário consolidar esses recursos sem transformar a aplicação em ferramenta de administração arbitrária de banco.

## What Changes

- Expor diagnóstico e operações de persistência em CLI/GUI (quando aplicável), incluindo versões de schema/aplicação/SQLite, estado de backup, limites/segurança efetivos, estatísticas de armazenamento e tamanho de banco/arquivos auxiliares.
- Disponibilizar verificação de integridade, backup manual/automático com retenção, restauração guiada e consulta de registros órfãos ou referências de arquivo ausentes.
- Definir e aplicar políticas de retenção e limpeza para dados transitórios/derivados justificados pelo domínio, sem apagar dados históricos protegidos.
- Implementar manutenção controlada (`PRAGMA optimize`, verificação periódica de integridade, política de checkpoint/tamanho do WAL e `VACUUM` apenas sob comando), registrando falhas de persistência em log.
- Avaliar e executar housekeeping seletivo da suíte de testes após a consolidação SQLite: remover, condensar ou reapontar testes que só validam persistência JSON legada não mais alcançável no runtime ou que duplicam cobertura sem valor, preservando a cobertura de importadores, equivalência, gates pré-cutover, rollback, backup/restauração e código legado ainda alcançável. Adotar o critério TRIMS (Targeted/Direcionado, Reliable/Confiável, Informative/Informativo, Maintainable/Sustentável, Speedy/Rápido) para permanência e novos testes.
- Atualizar `docs/misc/persistence.md`, referências em `CONTRIBUTING.md`/`docs/misc/datasources.md` e specs de CLI/GUI/observabilidade afetadas; manter `llm-chat-rag` fora do escopo.

## Capabilities

### New Capabilities

- `persistencia-operacao-diagnostico`: operação, diagnóstico, backup/restauração e manutenção controlada da persistência SQLite, com políticas de retenção e integridade.

### Modified Capabilities

- `cli-interface` (prevista): subcomandos de diagnóstico/manutenção e saída legível/máquina.
- `gui-about` e `gui-interface` (previstas): exposição de diagnóstico/estado de persistência, se aprovado no detalhamento.
- `logging` (prevista): registro de falhas e eventos relevantes de persistência sem dados sensíveis.
- `engineering-standards` (prevista): exigir critérios TRIMS nos testes e housekeeping seletivo de testes obsoletos após a consolidação SQLite.

## Impact

- Depende das etapas 1–7 e da fundação de backup/integridade/diagnóstico já existente.
- Superfícies operacionais e políticas de retenção; não altera regras de negócio nem o schema funcional dos domínios.
- Nenhuma administração arbitrária de banco, nada de `llm-chat-rag`, sem mover arquivos legados.
- Housekeeping de testes não remove cobertura de comportamento alcançável: testes de importadores, equivalência, gates pré-cutover, rollback e de stores legados ainda usados por eles permanecem; a suíte completa/quality gate continua fora das tasks automáticas do agente.
- Documentação operacional consolidada em `docs/misc/persistence.md` e critérios TRIMS em `CONTRIBUTING.md`.
