# Tasks

## 1. Inventário, matriz decimal e migrações de schema

- [x] 1.1 Atualizar `docs/misc/persistence.md` com a classificação fechada da Etapa 2 (identidade/mercado/proventos em DSP; CSV bruto como original; caches HTML do Fundamentus como REV/origem; `informe-mensal`, PDFs BDR e catálogo documental como ORIG da Etapa 5; valores fundamentalistas na Etapa 3) e verificar que nenhum store conhecido fica sem classificação ou etapa
- [x] 1.2 Medir nos dados reais/fixtures a precisão e magnitude de preços, `NtlFinVol`, quantidades, short interest, fechamento de índice, `valor_por_unidade` de provento e participação opcional; registrar a matriz decimal em `docs/misc/persistence.md` e verificar que cada campo tem estratégia, unidade/escala e política de arredondamento e que o registro do `DecimalInventory` corresponde ao documento
- [x] 1.3 Adicionar migrações versionadas para `instrumento`, `instrumento_alias`/nomes, `arquivo_mercado_b3`, `cotacao_diaria`, snapshots/ítens de carteira e listagem de fundos, `indice_fechamento`, `short_interest`, `provento`/evidência, com chaves naturais, índices, FKs e unicidade de aliases ativos; verificar com testes de banco vazio, reexecução idempotente, upgrade e falha com rollback, além de restrições de FK/unicidade
- [x] 1.4 Documentar no `design.md` ou em `docs/misc/persistence.md` as decisões de chave natural/hash de provento e de histórico de aliases conforme implementado; verificar que os cenários da capability `persistencia-mercado-ativos` têm teste ou verificação correspondente

## 2. Portas, codecs e repositórios SQLite

- [x] 2.1 Definir as portas orientadas ao domínio em `application/` para identidade/aliases, cotações e disponibilidade de datas, carteiras, fechamentos de índice, short interest e proventos; verificar com testes de contrato/fakes e com os testes arquiteturais existentes que `domain` e `application` não importam SQLite e que a transação é controlada pela aplicação
- [x] 2.2 Implementar o registro e os codecs decimais de mercado usando o componente central de `decimals.py`; verificar ida e volta exata, negativos quando aplicável, overflow de 64 bits, precisão acima da escala rejeitada e ausência de `float`
- [x] 2.3 Implementar os repositórios SQLite de identidade/aliases, cotações/proveniência, snapshots e itens de carteira/listagem, fechamentos de índice, short interest e proventos/evidências, atrás das portas; verificar resolução por alias, upsert idempotente, snapshot mais recente, listagem completa prevalecendo sobre incompleta, consultas por intervalo e integridade referencial
- [x] 2.4 Implementar codecs/mapeadores linha-modelo que reconstroem `TradeDay`, `IndexClose`, `FundIdentityRecord`/identidade e `DividendoConsolidado` a partir do banco; verificar equivalência com os modelos e parsers atuais em testes de round-trip

## 3. Importação legada, equivalência e cutover

- [x] 3.1 Implementar importadores de domínio pelo framework existente para identidades de fundos/listagens/classes/resolução/codeCVM, carteiras, listagens de fundos, CSVs diários, séries de índice e short interest; a fonte DEVE ser somente leitura e usar caminhos relativos/hashes; verificar idempotência, retomada após falha, rollback de lote, arquivos legados intactos e campos ausentes como nulos/desconhecidos
- [x] 3.2 Implementar as verificações de equivalência por conjunto/dataset e registrá-las no fluxo de validação; verificar aprovação com dados equivalentes e reprovação para divergência de contagem, datas, tickers, identidade, carteira, fechamentos, short interest e proventos representativos
- [x] 3.3 Implementar o caso de uso explícito de migração do domínio (importar → validar → backup → cutover → rollback), idempotente e fora do arranque; verificar cenários de sucesso, validação reprovada mantendo `legacy`, backup obrigatório, ativação de `sqlite`, rollback restaurando backup e ausência de efeito no startup
- [x] 3.4 Atualizar `docs/misc/persistence.md` com importadores, chaves naturais/hash, execução/retomada, validação e cutover/rollback do domínio de mercado; verificar que o documento corresponde aos testes e não contém contradição com a fundação

## 4. Adaptação da aquisição e dos consumidores

- [x] 4.1 Adaptar a aquisição da B3/Fundamentos/BDR para, após o cutover, gravar dados estruturados no SQLite e manter no cache apenas originais e metadados de revalidação/frescor; capturar opcionalmente quantidade/participação da carteira e ISIN/empresa/tipo/mercado do short interest sem alterar os contratos atuais; verificar testes de aquisição, TTL/revalidação, ausência de dual-write de payload e enriquecimento quando a fonte trouxer os campos
- [x] 4.2 Adaptar os consumidores (`DataRepository`, `IndexHistoryRepository`, `LoadIndexPortfolioUseCase`, `B3FundRepository`/identidade, short interest, Fundamentos/dividendos e Performance) para usar as portas e o gate de `cutover_state`; verificar equivalência de `TradeDay`, `IndexClose`, carteira, identidade, saldos e proventos antes/depois do cutover e preservação do comportamento legado enquanto `legacy`
- [x] 4.3 Ajustar e ampliar os testes relacionados às specs `data-ingestion`, `ticker-resolution`, `b3-fii-extraction` e `fundamental-source-fallback` afetadas pela persistência; verificar que cálculos, telas e resultados permanecem inalterados
- [x] 4.4 Atualizar `docs/misc/persistence.md` com portas/repositórios, adaptação de consumidores, fronteira documental e convivência com caches de revalidação; verificar coerência com `CONTRIBUTING.md` e `docs/misc/datasources.md`

## 5. Subcomando CLI de migração

- [x] 5.1 Implementar `flowscope persistencia migrar-mercado` com relatório JSON estruturado, execução explícita fora do arranque e erro sem ativar SQLite quando importação/validação falhar; verificar sucesso, validação reprovada, falha de lote, reexecução após cutover e ausência de efeito no arranque
- [x] 5.2 Cobrir a ajuda/contrato do novo subcomando com testes de apresentação e confirmar que argumentos inválidos são rejeitados sem executar migração ou tocar no banco

## 6. Verificação e documentação final

- [x] 6.1 Executar os testes relacionados/impactados pela mudança, `make lint` e `make complexity`, corrigindo falhas sem ampliar o escopo; verificar saída limpa antes de encerrar
- [x] 6.2 Revisar `docs/misc/persistence.md`, `CONTRIBUTING.md` e `docs/misc/datasources.md` ao final para confirmar inventário, matriz decimal, decisões de cutover, referências e escopo (sem documentos/fundamentos/`llm-chat-rag`)
- [x] 6.3 (Manual, usuário) Executar a suíte completa (`make test`) ou o quality gate completo (`make quality-gate`) se desejar ou considerar a mudança ampla o suficiente; registrar o resultado sem torná-lo pré-requisito automático

## Workflow follow-up

- Reavaliar e adaptar `analise-tecnica-ativos` e `avaliacao-fundamentalista-relativa` aos novos repositórios de mercado/identidade antes de implementá-las; `llm-chat-rag` permanece fora desta iniciativa.
- A remoção/consolidação dos stores JSON legados e a superfície ampla de diagnóstico/manutenção ficam para as Etapas 7 e 8.
- Arquivar esta change somente após a implementação aprovada e as verificações exigidas serem concluídas.
