# Proposal

**Proposta consolidada — Etapa 7.** Depende das etapas 1–6 e incorpora as decisões de consolidação, migração/cutover automáticos, housekeeping com TTL e persistência dos caches no SQLite.

## Why

Depois das migrações de mercado, fundamentos, motores analíticos, documentos/notícias e conhecimento, restam stores estruturados em JSON/CSV — em especial performance, calendário e metadados de frescor —, além dos arquivos legados preservados para a consolidação final. A exibição de gráficos ainda depende de caches fora do banco, a migração depende de comandos manuais e os arquivos já migrados ocupam espaço indefinidamente.

Esta etapa consolida o inventário, leva ao SQLite os stores estruturados restantes e os caches que alimentam as exibições, automatiza importação/validação/backup/cutover na máquina do usuário e introduz housekeeping automático com TTL para remover arquivos brutos já migrados, sem transformar o processo em ETL genérico nem perder dados ainda não persistidos.

## What Changes

- Revisar o inventário legado e classificar cada store restante como dado estruturado persistente (DSP), configuração (CFG), arquivo original (ORIG), cache revalidável (REV) ou transitório (TRANS), mantendo a classificação documentada em `docs/misc/persistence.md`.
- Migrar para SQLite, com o framework de importação, os stores estruturados restantes identificados no inventário:
  - snapshot estável e cache pré-calculado de Performance, com valores numéricos aproximados em `REAL` justificado na matriz decimal (sem `TEXT`/string);
  - calendário de feriados por ano, preservando TTL por recência, proveniência, marcador negativo e retenção própria;
  - metadados de frescor/revalidação dos caches condicionais, mantendo payloads grandes e arquivos originais fora do banco.
- **BREAKING**: tornar a migração e o cutover automáticos para os domínios ainda em `legacy`, disparados pelo uso normal da aplicação sob exclusividade de escrita, com importação idempotente/retomável, validação de equivalência, backup obrigatório verificado e ativação automática de `active_source='sqlite'`; os comandos explícitos de migração permanecem disponíveis para operação manual e relatório.
- Tornar o cutover **one-way**: após a ativação de SQLite, o domínio NÃO DEVE mais voltar a ler/gravar pelos stores legados. O backup do cutover e o backup pré-migração continuam automáticos, verificados e com retenção, e a restauração de backup permanece explícita apenas para recuperação de dados/integridade, mantendo o SQLite como fonte de tratamento.
- Manter o caminho legado apenas como bootstrap de migração: em máquina ainda não migrada, falha de importação/validação mantém o domínio pendente e recuperável, sem servir banco vazio nem apagar arquivos. Os importadores/validadores legados permanecem isolados como única camada autorizada a ler arquivos legados.
- Executar a retirada final das rotinas legadas de runtime dos domínios migrados (gates, stores JSON/JSONL, fallbacks de leitura/escrita, metadados JSON, caches/locks de arquivo de Performance e calendário) somente após validação, TTL e regressão aprovados, sem remover os importadores necessários ao bootstrap de instalações antigas.
- Consolidar todos os consumidores dos caches de exibição no SQLite (usando o gate apenas como bootstrap enquanto houver migração pendente), eliminando instâncias diretas de stores legados em GUI, CLI, MCP e exportações; verificar e adicionar índices de banco justificados por consultas reais.
- Implementar housekeeping automático de arquivos brutos migrados, com TTL configurável contado a partir do cutover/backup verificado, allowlist de stores, rechecagem de hash, proteção de referências e journal de execuções; a remoção só ocorre após importação, equivalência, backup, TTL e ausência de referências, preservando originals, CVM bruto, caches REV de providers e configuração.
- Permitir que o housekeeping faça backfill de histórico apenas pelos importadores de domínio existentes (framework de importação), bloqueando a remoção quando houver pendência, divergência ou falha; não criar ETL genérico nem mover arquivos legados.
- Atualizar specs de domínio, `docs/misc/persistence.md`, `CONTRIBUTING.md` e `docs/misc/datasources.md`; manter `llm-chat-rag`, banco vetorial e embeddings fora do escopo.

## Capabilities

### New Capabilities

- `persistencia-consolidacao-legado`: consolidação final dos stores restantes, housekeeping automático com TTL, backfill controlado pelo framework de importação, cutover one-way sem retorno ao tratamento legado, retirada final das rotinas legadas de runtime, classificação definitiva do inventário e revisão de índices de banco.

### Modified Capabilities

- `calendario-feriados`: persistência/leitura dos feriados, TTL, proveniência, marcador negativo, housekeeping de anos e concorrência passam a usar SQLite após o cutover, com gate de fonte ativa.
- `performance-index-panel`: snapshot estável e cache pré-calculado passam ao SQLite, com `REAL` justificado para retornos/excessos aproximados e leitura gateada por todos os consumidores.
- `conditional-data-cache`: metadados de frescor, revalidação, validadores, versão de parser e retenção passam ao SQLite, mantendo payloads e arquivos originais no filesystem.
- `escrita-concorrente`: gravações SQLite de metadados de cache, migração automática e housekeeping passam a se coordenar com o lock global e os arquivos de cache.
- `persistencia-decimal`: campos de retornos/excessos de Performance explicitamente classificados como aproximados podem usar `REAL` justificado na matriz, preservando a regra de exatidão para valores financeiros exatos.
- `migracao-persistencia-legada`: migração e cutover automáticos one-way por domínio, retomada após falha, relatório, backup automático e restauração de dados sem retorno ao tratamento legado.
- `persistencia-mercado-ativos`, `persistencia-fundamentos`, `persistencia-direitos-obrigacoes`, `persistencia-motores-analiticos`, `persistencia-documentos-noticias`, `persistencia-mapa-mental-chat`: cutover deixa de ser exclusivamente explícito/fora do arranque e passa a ocorrer automaticamente após importação e validação aprovadas.
- `cli-interface`: comandos explícitos de migração permanecem como operação manual/relatório, sem impedir a automação no arranque.
- `data-ingestion`: retenção do CSV bruto como origem/proveniência passa a respeitar o TTL do housekeeping após o cutover e a validação de importação.

## Impact

- Depende das etapas 1–6; nenhuma remoção ocorre antes de importação, validação de equivalência, backup verificado, TTL e proteção de referências.
- Novas tabelas e índices SQLite para Performance, calendário, metadados de frescor e controle de housekeeping; atualização da matriz decimal e do inventário.
- Mudança de contrato dos fluxos de migração: o cutover automático one-way deixa de depender de comando manual e não retorna ao tratamento legado, exigindo atualização das specs das etapas 2–6, testes de retomada/concorrência, modo de bootstrap seguro e retirada controlada das rotinas legadas.
- Consolidação de consumidores em GUI/CLI/MCP; redução de leituras de JSON/CSV em caminhos de exibição; remoção de fontes duplicadas após o TTL e retirada final das rotinas legadas de runtime.
- Housekeeping automático com TTL configurável, journal e dry-run; preservação de arquivos originais, CVM bruto, caches REV de providers, configuração e backups.
- Nenhum item de `llm-chat-rag`, banco vetorial ou embeddings; nenhum arquivo original é movido.
