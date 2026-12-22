# Proposal

**Proposta inicial — Etapa 2.** Depende de `persistencia-sqlite-fundacao`; specs, design e tasks serão detalhados depois da conclusão da fundação.

## Why

Os dados de mercado e a identidade dos ativos estão espalhados em arquivos por ticker (`fund_identity/*.json`), carteiras em JSON e CSVs diários da B3 interpretados sob demanda. Não há histórico consultável em banco, e o ticker sozinho não representa identidade imutável em todos os contextos. A fundação SQLite permite migrar o máximo do que existe hoje sem mover os arquivos brutos, preservando a aquisição e a leitura offline.

## What Changes

- Criar schema e repositórios para identidade de instrumentos (chave substituta, ticker, mercado, categoria e aliases como CNPJ/ISIN/idFNET), cotações históricas OHLCV, dados consolidados da B3, histórico de índices de referência, proventos e eventos corporativos.
- Separar semanticamente data de negociação, data de referência, data de publicação e data de processamento; definir chaves naturais, índices e integridade referencial.
- Importar o máximo disponível do legado — identidade de fundos, carteiras em cache e CSVs diários existentes normalizados — usando o framework de importação, chaves naturais/hashes e importação idempotente; os arquivos brutos permanecem no local atual e continuam referenciados por caminho relativo.
- Preencher o inventário e a matriz decimal dos campos de mercado em `docs/misc/persistence.md` antes de fixar escalas; usar o componente central de decimais e não usar `float` para valores financeiros.
- Adaptar consumidores de mercado/identidade para os novos repositórios sem alterar cálculos, telas ou resultados, e atualizar as specs de ingestão/resolução afetadas.
- Não migrar ainda fundamentos, resultados analíticos, documentos, notícias, mapa mental nem qualquer item de `llm-chat-rag`.

## Capabilities

### New Capabilities

- `persistencia-mercado-ativos`: persistência local de identidade de instrumentos, cotações, índices de referência, proventos e eventos corporativos, com importação legada idempotente e preservação de arquivos brutos.

### Modified Capabilities

- `data-ingestion` (prevista): normalização de cotações e relação com arquivos brutos/cache após a persistência SQLite; detalhamento posterior.
- `ticker-resolution` (prevista): identidade do instrumento e aliases persistidos; detalhamento posterior.

## Impact

- Depende de `persistencia-sqlite-fundacao` concluída e do inventário legado/lote de decimais da fundação.
- Novas tabelas, repositórios, importadores e adaptação de consumidores de mercado/identidade; arquivos brutos e cache existentes permanecem no lugar.
- A change ativa `analise-tecnica-ativos` consome a série de mercado e deve ser reavaliada antes de sua implementação.
- Documentação atualizada em `docs/misc/persistence.md`, com referências mantidas em `CONTRIBUTING.md` e `docs/misc/datasources.md`.
