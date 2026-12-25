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
- `persistencia-direitos-obrigacoes`: persistência do snapshot corrente por instrumento dos títulos de renda fixa (obrigações, direitos, agregados, ausências e fontes), com importação legada e cutover próprios.

### Modified Capabilities

- `fundamental-history-cache` (prevista): leitura read-through e consultas de histórico passam a usar a fonte ativa (legado antes do cutover, SQLite depois), separando a janela de leitura de 365 dias da preservação do arquivo no banco.
- `cvm-renda-fixa` (prevista): o contrato de cache por ticker passa a usar a fonte ativa, gravando no arquivo legado antes do cutover e no snapshot SQLite depois.

## Impact

- Depende da fundação SQLite e da identidade de instrumentos da Etapa 2.
- Novas tabelas, repositórios e importadores; consumidores de fundamentos passam a ler do banco sem alteração funcional.
- Decisões de retenção, modelagem por classe e representação decimal documentadas em `docs/misc/persistence.md`.
- Nenhuma alteração nos critérios ou resultados dos motores analíticos nesta etapa; nenhum item de `llm-chat-rag`.
