# Proposal

**Proposta inicial — Etapa 7.** Depende das etapas 1–6; será detalhada após o inventário restante e a conclusão das migrações de domínio.

## Why

Depois das migrações de mercado, fundamentos, motores analíticos, documentos/notícias e conhecimento, ainda podem restar arquivos JSON/CSV e stores auxiliares (por exemplo, performance, calendário, carteiras e metadados de cache condicional). Esta etapa consolida o inventário, migra o máximo que for dado estruturado persistente, verifica oportunidades de indices de banco e elimina fontes de verdade duplicadas, sem mover arquivos nem remover mecanismos antes da validação.

## What Changes

- Revisar o inventário legado produzido na Etapa 1, classificar cada store restante como dado estruturado persistente, configuração, arquivo original, cache revalidável ou cache transitório e decidir migrar ou manter com justificativa.
- Migrar os dados estruturados persistentes restantes pelo framework de importação, incluindo stores que o inventário identificar (candidatos: snapshots/cache de performance, calendário e caches auxiliares), com importação idempotente, validação de equivalência e backup.
- Atualizar consumidores para os repositórios SQLite e remover a persistência antiga de cada domínio somente após regressão e validação; não manter duas fontes de verdade simultâneas.
- Preservar no filesystem configuração (`config.json`), arquivos originais e caches revalidáveis/transitórios que não devam virar tabela, documentando a decisão.
- Atualizar specs de domínio e `docs/misc/persistence.md`, mantendo referências em `CONTRIBUTING.md` e `docs/misc/datasources.md`; não incluir `llm-chat-rag`.

## Capabilities

### New Capabilities

- `persistencia-consolidacao-legado`: consolidação final dos mecanismos de persistência restantes, com classificação, migração de dados persistentes, remoção de stores antigos e manutenção de fontes não persistidas no filesystem.

### Modified Capabilities

- `calendario-feriados` e `performance-index-panel` (previstas): persistência/leitura dos dados consolidados conforme decisão do inventário.
- `conditional-data-cache` e `escrita-concorrente` (previstas): fronteira entre cache em arquivo, lock global e dados persistidos, se o detalhamento exigir ajuste de contrato.
- Outras specs de domínio que ainda fixarem persistência em JSON/CSV serão atualizadas conforme o inventário.

## Impact

- Depende das etapas 1–6; nenhuma remoção de mecanismo ocorre antes de validação e backup.
- Consolidação de consumidores, specs e documentação; arquivos legados não são movidos.
- Redução de fontes de verdade redundantes ao final do programa de migração.
- Nenhum item de `llm-chat-rag`, banco vetorial ou embeddings.
