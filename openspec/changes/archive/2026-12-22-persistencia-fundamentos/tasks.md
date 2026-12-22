# Tasks

## 1. Inventário, matriz decimal e migrações de schema

- [x] 1.1 Atualizar `docs/misc/persistence.md` com a classificação fechada da Etapa 3: `fundamentos/<TICKER>.json` e `direitos-obrigacoes/<TICKER>.json` como DSP migrado; `informe-mensal`, catálogo/HTML, brutos/metadados CVM, inferências, ratings, guidance, qualitative e mind-maps fora desta etapa; decisões R3b (arquivo preservado, leitura em 365 dias), I1 (identidade), gates `fundamentos`/`direitos_obrigacoes`; verificar que nenhum store conhecido fica sem classificação ou etapa
- [x] 1.2 Medir nos dados reais/fixtures as versões de `schema_version` presentes, formatos de registro, precisão e magnitude dos 24 indicadores promovidos e dos decimais da carteira de direitos; preencher a matriz decimal em `docs/misc/persistence.md` e o `DecimalInventory` correspondente, com estratégia, unidade/escala, precisão e política de arredondamento; verificar que cada campo tipado tem entrada e que derivados usam `text_canonical` até justificativa de escala fixa
- [x] 1.3 Adicionar migrações versionadas para `fundamento_observacao` (chave natural `(instrumento_id, data)`, FK, colunas tipadas anuláveis, índices por instrumento/data) e `direitos_obrigacoes_snapshot` (`instrumento_id` único, FK, cabeçalho tipado, payload); verificar com testes de banco vazio, reexecução idempotente, upgrade, falha com rollback, FK/unicidade e distinção `NULL`/`0`
- [x] 1.4 Documentar no `design.md`/`docs/misc/persistence.md` o schema implementado e as chaves naturais/hashes de importação conforme as specs `persistencia-fundamentos` e `persistencia-direitos-obrigacoes`; verificar que cada cenário das specs tem teste ou verificação correspondente

## 2. Codecs, repositórios SQLite e portas

- [x] 2.1 Implementar o codec/escritor único de `fundamento_observacao` que reconstrui a `AnaliseFundamental` do registro legado, gera o payload versionado e a projeção tipada dos 24 indicadores + metadados, usando o componente central de decimais e preservando `NULL` vs `0`; verificar round-trip exato, derivados em `text_canonical`, escalados após medição, `float` rejeitado, classes heterogêneas, versões antigas e coerência coluna x payload
- [x] 2.2 Implementar o repositório SQLite que cumpre a porta `FundamentalHistoryStore` (obter, historico, datas, obter_em_ou_antes, registrar), com read-through restrito à versão atual/365 dias, consultas históricas tolerantes na mesma janela, arquivo além de 365 dias preservado sem expurgo, imutabilidade/parcialidade/bypass e escrita atômica; verificar R3b, ausência/zero, falha total não registrada, rollback, registro inválido e testes arquiteturais de fronteira (sem SQLite em `domain`/`application`)
- [x] 2.3 Implementar o codec e o repositório SQLite do snapshot corrente de direitos/obrigações cumprindo a porta `TitulosRepository` (`ler`/`gravar`), com cabeçalho tipado + payload completo, substituição atômica por instrumento e decimais exatos sem `float`; verificar reconstrução fiel de `CarteiraTitulos` (fontes, obrigações, direitos, agregados, ausências), `NULL` vs `0`, ausência de histórico automático e atomicidade em falha
- [x] 2.4 Quebrar os codecs/repositórios nos módulos de persistência/fundação conforme o padrão da Etapa 2, mantendo mapeamento linha/modelo na infraestrutura e transação controlada pela aplicação; verificar testes de contrato/fakes e ausência de conversão decimal própria fora do componente central

## 3. Importação legada, equivalência e cutover

- [x] 3.1 Implementar o importador legado de fundamentos pelo framework existente, resolvendo identidade por alias ativo, depois histórico, e criando instrumento mínimo com alias de ticker quando necessário (I1), com lotes transacionais, hash/chave natural, checkpoint/retomada, contagem de inconsistentes e fonte somente leitura; verificar preservação sem recálculo, reexecução idempotente, retomada, arquivos legados intactos e contagens de identidade no relatório
- [x] 3.2 Implementar as verificações de equivalência de fundamentos e o cutover explícito do domínio `fundamentos` (importar → validar → backup → cutover → rollback), bloqueando ativação por divergência e sem efeito no arranque; verificar contagens, datas, versões, payload decodificado, coerência da projeção, ausência/zero, backup obrigatório, rollback e reexecução idempotente
- [x] 3.3 Implementar o importador legado de direitos/obrigações pelo framework existente com I1, hash/chave natural por instrumento, lote transacional, checkpoint/retomada e fonte somente leitura; verificar preservação de `parser_version`, `data_referencia`, `adquirido_em`, assinatura, fontes e coleções sem recálculo, reexecução idempotente, retomada e arquivos intactos
- [x] 3.4 Implementar as verificações de equivalência de direitos/obrigações e o cutover explícito do domínio `direitos_obrigacoes` (importar → validar → backup → cutover → rollback), independente do domínio `fundamentos` e sem efeito no arranque; verificar comparação campo a campo da carteira/cabeçalho, bloqueio por divergência, backup, rollback e reexecução idempotente
- [x] 3.5 Atualizar `docs/misc/persistence.md` com importadores, chaves/hashes, identidade I1, execução/retomada, validação de equivalência e cutover/rollback dos dois domínios; verificar coerência com os testes e com a fundação/Etapa 2

## 4. Gates e preservação dos consumidores

- [x] 4.1 Implementar os adaptadores gateados na composição para `FundamentalHistoryStore` e `TitulosRepository`, selecionando legado ou SQLite por `cutover_state` de cada domínio, sem dual-write após o cutover; verificar comportamento legado inalterado antes, leitura/escrita somente SQLite depois e arquivos legados preservados
- [x] 4.2 Ajustar e ampliar os testes relacionados às specs `fundamental-history-cache`, `fundamental-evolution-panel`, `fundamental-table-filter`, `fundamental-source-fallback`, `mapa-mental-ticker`, `direitos-obrigacoes` e `cvm-renda-fixa`; verificar mesmos valores/cálculos antes e depois do cutover, painel de evolução ainda em 365 dias (R3b) e ausência de downloads na navegação de direitos/obrigações
- [x] 4.3 Atualizar `docs/misc/persistence.md` e `docs/misc/datasources.md` com portas, gates, convivência pós-cutover e fronteira documental da Etapa 3; verificar que não há contradição com `CONTRIBUTING.md` e com as specs modificadas

## 5. Subcomandos CLI de migração

- [x] 5.1 Implementar `flowscope persistencia migrar-fundamentos` e `flowscope persistencia migrar-direitos-obrigacoes` com relatório JSON estruturado, execução explícita fora do arranque e erro sem ativar SQLite quando importação/validação falhar; verificar sucesso, validação reprovada, falha de lote, reexecução após cutover e ausência de efeito no arranque
- [x] 5.2 Cobrir ajuda/contrato dos dois subcomandos com testes de apresentação e confirmar que argumentos inválidos são rejeitados sem executar migração ou tocar no banco

## 6. Verificação e documentação final

- [x] 6.1 Executar os testes relacionados/impactados pela mudança, `make lint` e `make complexity`, corrigindo falhas sem ampliar o escopo; verificar saída limpa antes de encerrar
- [x] 6.2 Revisar `docs/misc/persistence.md`, `CONTRIBUTING.md` e `docs/misc/datasources.md` ao final para confirmar inventário, matriz decimal, retenção R3b, identidade I1, gates, comandos e escopo (sem documentos/notícias, motores analíticos, mapa mental/chat, `llm-chat-rag` ou remoção de legado)
- [x] 6.3 (Manual, usuário) Executar a suíte completa (`make test`) ou o quality gate completo (`make quality-gate`) se desejar ou considerar a mudança ampla o suficiente; registrar o resultado sem torná-lo pré-requisito automático

## Workflow follow-up

- A remoção/consolidação dos stores JSON legados (`fundamentos/`, `direitos-obrigacoes/` incluindo inferências na Etapa 4) e a superfície ampla de diagnóstico/manutenção ficam para as Etapas 4, 6, 7 e 8 conforme o inventário.
- Exposição explícita do arquivo de fundamentos além de 365 dias e política de poda configurável ficam para evolução posterior, sem alterar o contrato atual.
- Arquivar esta change somente após a implementação aprovada e as verificações exigidas serem concluídas.
