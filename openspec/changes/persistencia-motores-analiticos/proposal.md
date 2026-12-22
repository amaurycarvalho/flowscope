# Proposal

**Proposta inicial — Etapa 4.** Depende de `persistencia-sqlite-fundacao`, `persistencia-mercado-ativos` e `persistencia-fundamentos`; será detalhada depois dessas etapas e da reavaliação das changes ativas relacionadas.

## Why

Os resultados de Graham/Buffett e o ledger de guidance usam JSON/JSONL por ticker, enquanto a análise técnica e a avaliação relativa ainda são propostas ativas com decisões próprias de persistência. É necessário um modelo versionado que preserve histórico, perfil, versão de algoritmo, fingerprint das entradas e execução, permita invalidação correta de cache e não recalcule resultados legados.

## What Changes

- Definir modelo de resultados analíticos com identidade lógica (ativo/ticker, data de referência, tipo de análise, versão do algoritmo, perfil/parâmetros e fingerprint das entradas) e histórico de execuções, distinguindo motores determinísticos de análises de IA não determinísticas.
- Migrar o máximo disponível do legado (`fundamental-ratings/*.jsonl`, `fundamental-ratings-simple/*.jsonl` e demais resultados conforme inventário, incluindo a decisão de fronteira para `guidance`) preservando versões, perfis, valores e histórico sem recalcular.
- Adaptar as changes ativas `analise-tecnica-ativos` e `avaliacao-fundamentalista-relativa` (e seus stores propostos em JSON/JSONL) à fundação SQLite antes de implementá-las; manter `llm-chat-rag` fora desta iniciativa.
- Implementar serviços de leitura/read-through e invalidação por mudança de dados, algoritmo ou perfil, com cache persistente e sem cálculo na renderização.
- Preencher a matriz decimal dos campos derivados/analíticos, preservando `Decimal` em TEXT canônico/payload quando a precisão variar, e atualizar specs de domínio/mapa mental afetadas.
- Não alterar critérios, recomendações, interpretações ou fórmulas dos motores existentes nem os resultados históricos.

## Capabilities

### New Capabilities

- `persistencia-motores-analiticos`: persistência histórica e versionada de resultados dos motores analíticos, perfis/parâmetros, fingerprints e execuções, com invalidação correta de cache.

### Modified Capabilities

- `relatorio-gerencial-guidance` (prevista): persistência do ledger de avaliações de guidance conforme decisão de fronteira do inventário.
- Specs de análise fundamentalista/técnica serão atualizadas quando as changes ativas correspondentes forem reavaliadas e detalhadas.

## Impact

- Depende da fundação, dos dados de mercado/fundamentos e da reavaliação prévia de `analise-tecnica-ativos` e `avaliacao-fundamentalista-relativa`.
- Novas tabelas, repositórios, codecs e importadores de resultados; consumidores de grid, evolução, mapa mental e serviços de leitura adaptados sem regressão.
- Documentação da política de versões, invalidação, histórico e representação decimal em `docs/misc/persistence.md`.
- Sem inclusão de `llm-chat-rag`, embeddings ou banco vetorial.
