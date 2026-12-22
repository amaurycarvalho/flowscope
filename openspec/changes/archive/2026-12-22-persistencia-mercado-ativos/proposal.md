# Proposal

**Etapa 2 do programa de persistência.** Depende de `persistencia-sqlite-fundacao`,
concluída e arquivada.

## Why

Os dados de mercado e a identidade dos ativos estão espalhados em arquivos por
ticker (`fund_identity/*.json`), listagens e carteiras em JSON e CSVs diários da
B3 interpretados sob demanda. Não há histórico consultável em banco, e o ticker
sozinho não representa identidade imutável em todos os contextos. A fundação
SQLite permite migrar o máximo do que existe hoje sem mover os arquivos brutos,
preservando a aquisição e a leitura offline.

## What Changes

- Criar schema, portas e repositórios para um registro geral de instrumentos
  (chave substituta, categoria, mercado e aliases como ticker, CNPJ, ISIN,
  idFNET, codeCVM e tipo BDR), com `ticker` tratado como alias histórico e
  proveniência ausente marcada como desconhecida.
- Normalizar cotações diárias com os campos reais dos arquivos consolidados da
  B3 (mínimo, máximo, médio, último, negócios, volume financeiro e quantidade de
  instrumentos), sem inventar `open`/OHLCV; registrar a proveniência do arquivo
  bruto por caminho relativo e hash.
- Modelar snapshots observados para carteiras de índice e listagens de fundos,
  série histórica de fechamento dos índices e short interest, com chaves
  naturais, histórico e semântica explícita de datas de negociação, referência,
  publicação e processamento.
- Persistir proventos estruturados com proveniência e referência ao documento
  de origem, incluindo eventos de dividendo de BDR como provento; eventos
  societários sem fonte disponível ficam fora do schema desta etapa.
- Importar o máximo disponível do legado pelo framework de importação
  (idempotente, retomável e com validação de equivalência), deixando os arquivos
  brutos e originais no lugar; campos que o legado descartou ficam nulos e
  passam a ser capturados pelas novas aquisições.
- Ativar o domain de mercado por cutover explícito baseado em
  `cutover_state`: após o cutover, SQLite é a única fonte estruturada e os
  consumidores leem somente os novos repositórios, com disparo por subcomando
  CLI dedicado. A remoção/consolidação dos stores antigos fica para a Etapa 7.
- Preencher o inventário e a matriz decimal em `docs/misc/persistence.md` antes
  de fixar escalas, usando o componente central de decimais e sem `float` para
  valores financeiros.
- Adaptar consumidores de mercado/identidade sem alterar cálculos, telas ou
  resultados, e atualizar as specs de ingestão, resolução e extração afetadas.
- Não migrar fundamentos, resultados analíticos, documentos, notícias, mapa
  mental nem qualquer item de `llm-chat-rag`; `informe-mensal` e o catálogo de
  documentos ficam na Etapa 5 (metadados) / Etapa 3 (valores fundamentalistas),
  e os PDFs de avisos BDR permanecem originais referenciados por proventos.

## Capabilities

### New Capabilities

- `persistencia-mercado-ativos`: persistência local de identidade de
  instrumentos, cotações normalizadas, proveniência dos arquivos da B3,
  snapshots de carteiras/listagens, séries de índices, short interest e
  proventos, com importação legada idempotente, cutover explícito e preservação
  dos arquivos originais.

### Modified Capabilities

- `data-ingestion`: cotações, carteiras e séries de índice passam a ser lidas
  dos dados persistidos; o CSV bruto permanece como arquivo de origem e o
  frescor vira metadado de revalidação.
- `ticker-resolution`: identidade e aliases persistem no registro de
  instrumentos; o cache de resolução passa a ser metadado de frescor.
- `b3-fii-extraction`: identidade persistida do fundo usa o registro de
  instrumentos em vez do store JSON por ticker, preservando fallback e
  resolução de atributos.
- `cli-interface`: novo subcomando para disparar importação/validação/cutover do
  domínio de mercado.
- `fundamental-source-fallback`: a janela de mercado usada no fallback de preço
  típico vem dos dados persistidos, sem novo acesso à B3.

## Impact

- Depende de `persistencia-sqlite-fundacao` concluída e do inventário legado e
  da matriz decimal da fundação.
- Novas tabelas, migrações, repositórios, codecs e importadores; adaptação de
  consumidores de mercado/identidade; subcomando CLI de migração; remoção dos
  stores JSON como fonte de verdade após o cutover, sem apagar arquivos legados.
- `analise-tecnica-ativos` e `avaliacao-fundamentalista-relativa` consomem série
  de mercado/carteiras e devem ser reavaliadas à luz dos novos repositórios
  antes de suas implementações; `llm-chat-rag` permanece fora.
- Documentação atualizada em `docs/misc/persistence.md` (inventário, matriz
  decimal, modelo, cutover e operação), com referências mantidas em
  `CONTRIBUTING.md` e `docs/misc/datasources.md`.
