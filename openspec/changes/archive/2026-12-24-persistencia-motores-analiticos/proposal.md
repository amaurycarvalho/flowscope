# Proposal

**Proposta detalhada — Etapa 4.** Depende de `persistencia-sqlite-fundacao`, `persistencia-mercado-ativos` e `persistencia-fundamentos`, já implementadas. As changes ativas `analise-tecnica-ativos` e `avaliacao-fundamentalista-relativa` tiveram as decisões provisórias de persistência reconciliadas com esta proposta e só podem ser implementadas depois dela.

## Why

Os resultados de Graham/Buffett e do perfil simplificado usam JSONL append-only por ticker, enquanto a análise técnica e a avaliação relativa ainda são propostas ativas com decisões próprias de persistência em JSON/JSONL. É necessário um modelo versionado que preserve histórico, perfil, versão de algoritmo, fingerprint das entradas e execução, permita invalidação correta de cache e não recalcule resultados legados.

As avaliações por documento (`guidance` e inferências de direitos/obrigações) também são persistidas em JSON, mas sua identidade é o documento (hash/caminho do Relatório Gerencial), que só ganha representação canônica na Etapa 5. Por isso ficam fora desta etapa, junto com a avaliação qualitativa de IA da Etapa 6, e o `llm-chat-rag` permanece fora da iniciativa.

## What Changes

- Definir modelo persistente genérico e versionado para resultados de motores determinísticos, com identidade lógica (instrumento/ticker, tipo de análise, perfil/parâmetros, versão do algoritmo, data de referência e fingerprint das entradas), histórico append-only de execuções, status explícito e payload versionado por codec de motor.
- Distinguir resultados determinísticos (cacheáveis por fingerprint) das avaliações não determinísticas de IA, que não fazem parte desta capability nesta etapa.
- Modelar snapshots analíticos imutáveis endereçados por hash para insumos compartilhados, como a composição de universo da avaliação relativa, referenciados pelos resultados.
- Migrar o legado `fundamental-ratings/*.jsonl` e `fundamental-ratings-simple/*.jsonl` pelo framework de importação, preservando versões, perfis, valores, fingerprints existentes e histórico sem recalcular; resultados sem fingerprint permanecem recuperáveis como histórico/último conhecido, sem atuar como cache hit.
- Adaptar as changes ativas `analise-tecnica-ativos` e `avaliacao-fundamentalista-relativa` para usar os mesmos repositórios SQLite, sem JSONL próprio, antes de implementá-las.
- Implementar serviços de leitura/read-through e invalidação por mudança de dados, algoritmo ou perfil, com cache persistente e sem cálculo na renderização.
- Preencher a matriz decimal classificando cada campo analítico por uso real: campos usados em cálculo, comparação, ordenação ou agregação vão para tipo escalado com unidade/escala documentadas; campos apenas de apresentação ou metadado permanecem em payload/TEXT canônico; exceções de precisão variável sem escala segura ficam como TEXT canônico documentado.
- Não alterar critérios, recomendações, interpretações ou fórmulas dos motores existentes nem os resultados históricos, e não migrar `guidance`, inferências de direitos/obrigações, qualitativa, mind-maps ou `llm-chat-rag` nesta etapa.

## Capabilities

### New Capabilities

- `persistencia-motores-analiticos`: persistência histórica e versionada de resultados dos motores determinísticos, perfis/parâmetros, fingerprints, status, execuções e snapshots analíticos, com invalidação correta de cache, importação legada sem recálculo e cutover explícito.

### Modified Capabilities

- `analise-fundamentalista` (prevista): a persistência do histórico de avaliações passa a usar o repositório de motores analíticos pela fonte ativa do domínio, mantendo resultado e histórico recuperáveis.
- `analise-fundamentalista-simplificada` (prevista): o histórico próprio do perfil `GB_SIMPLE_V1` passa a ser separado por tipo/perfil no repositório único de motores analíticos, sem misturar históricos.
- `persistencia-decimal` (prevista): a matriz/inventário decimal registra a classificação por uso dos campos analíticos, incluindo derivados de precisão variável e exceções em TEXT canônico.

Fora desta etapa: `relatorio-gerencial-guidance` e inferências de direitos/obrigações passam para a Etapa 5, condicionados à identidade canônica de documento; qualitativa e mind-maps permanecem na Etapa 6.

## Impact

- Depende da fundação, dos dados de mercado/fundamentos e da reavaliação prévia de `analise-tecnica-ativos` e `avaliacao-fundamentalista-relativa`.
- Novas tabelas, repositórios, codecs/adaptadores e importadores de resultados; consumidores de grid, evolução, mapa mental e serviços de leitura adaptados sem regressão.
- Novo domínio `motores_analiticos` em `cutover_state` com validação de equivalência, backup, cutover e rollback explícitos; arquivos legados permanecem no lugar até a Etapa 7.
- Documentação da política de versões, invalidação, histórico e representação decimal em `docs/misc/persistence.md`, com atualização do inventário para mover `guidance` e inferências para a Etapa 5.
- Sem inclusão de `llm-chat-rag`, embeddings, banco vetorial ou de avaliações por documento/IA nesta etapa.
