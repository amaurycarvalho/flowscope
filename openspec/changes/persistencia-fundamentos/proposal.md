# Proposal

**Proposta inicial — Etapa 3.** Depende de `persistencia-sqlite-fundacao` e `persistencia-mercado-ativos`; será detalhada depois dessas etapas.

## Why

Os dados fundamentalistas e seus históricos vivem hoje em JSON por ticker, com versões de schema e retenção própria, enquanto as fontes entregam dados correntes de classes heterogêneas (ações, FIIs, FIAGROs, ETFs, BDRs e renda fixa). É necessário persistir indicadores, demonstrativos, períodos de referência e proveniência de forma consultável, sem criar um modelo genérico artificial nem alterar os cálculos existentes.

## What Changes

- Modelar dados fundamentalistas por domínio/classe, com colunas tipadas para chaves, datas, indicadores e períodos e payload JSON versionado para particularidades, fontes e metadados; preservar diferenças entre ausência de dado e valor zero.
- Migrar o máximo disponível do legado fundamentalista (`fundamentos/<TICKER>.json` e demais observações disponíveis em cache) pelo framework de importação, preservando `schema_version`, valores e histórico sem recalcular.
- Definir política de retenção dos históricos de fundamentos (incluindo a convivência com a retenção atual de 365 dias) e documentar a decisão.
- Criar repositórios orientados ao domínio e adaptar os consumidores existentes (grid de Fundamentos, evolução, mapa mental e fallbacks) mantendo os mesmos dados e cálculos.
- Preencher o inventário e a matriz decimal dos campos fundamentalistas em `docs/misc/persistence.md` antes de definir escalas; usar o componente central de decimais e preservar a representação exata.
- Atualizar specs de domínio afetadas e remover a persistência antiga somente após validação de equivalência e backup.

## Capabilities

### New Capabilities

- `persistencia-fundamentos`: persistência estruturada de fundamentos financeiros, histórico de observações, metadados de fontes/períodos e particularidades por classe de ativo.

### Modified Capabilities

- `fundamental-history-cache` (prevista): persistência, versionamento e retenção do histórico fundamentalista passam a usar a fundação SQLite.
- Specs de provedores/fontes fundamentalistas que fixarem contratos de cache/persistência serão atualizadas no detalhamento.

## Impact

- Depende da fundação SQLite e da identidade de instrumentos da Etapa 2.
- Novas tabelas, repositórios e importadores; consumidores de fundamentos passam a ler do banco sem alteração funcional.
- Decisões de retenção, modelagem por classe e representação decimal documentadas em `docs/misc/persistence.md`.
- Nenhuma alteração nos critérios ou resultados dos motores analíticos nesta etapa; nenhum item de `llm-chat-rag`.
