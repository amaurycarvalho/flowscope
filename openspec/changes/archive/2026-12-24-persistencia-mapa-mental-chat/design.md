# Design

## Context

Ver `proposal.md` para motivação e `specs/` para os contratos. Hoje o mapa mental e as avaliações qualitativas vivem em JSON no cache:

- `JsonMindMapStore` implementa a porta `MindMapStore` (`obter`, `salvar`, `tickers`, `paths`, `caminho`) em `mind-maps/<TICKER>.json`; o `MapaMental` é estado corrente por ticker, com `evolucao` e `investigacao` dentro do payload.
- `JsonQualitativeEvaluationStore` fornece avaliações por `(ticker, criterio)` ao `RatingService`; não há escritor no repositório atual.
- `FonteMapaMental` monta `/mapa-mental` na árvore do Chat/CLI/MCP lendo a porta.
- A assinatura de estado do Chat deriva de caminhos de arquivo e `mtime`; o mapa mental contribui com `paths()`.
- O índice FTS5 cobre `/documentos` e `/notícias`; o pré-filtro de notícias do mapa mental já o consome.
- As etapas 2–5 fixaram o padrão: repositório SQLite, `cutover_state` por domínio, framework de importação, validação de equivalência, backup obrigatório, rollback, CLI explícita e adaptadores gateados sem dual-write.

## Goals / Non-Goals

**Goals:**

- Persistir o mapa mental corrente por ticker em SQLite, com payload canônico versionado e projeções consultáveis derivadas.
- Persistir as avaliações qualitativas estruturadas com valores e proveniência exatos.
- Migrar os JSONs legados sem recálculo, com equivalência, backup, cutover e rollback independentes por domínio.
- Manter intactos os contratos de geração, apresentação, Chat, CLI e MCP, selecionando a fonte ativa por gate.
- Garantir invalidação correta do Chat quando um mapa é criado ou atualizado em qualquer fonte.

**Non-Goals:**

- Histórico de snapshots completos do mapa por atualização; só o estado corrente e o histórico de evolução já existente no domínio são persistidos.
- Índice FTS5 ou escopo `buscar_textual` para `/mapa-mental`.
- Inferência, embeddings, banco vetorial ou qualquer item de `llm-chat-rag`.
- Remoção dos arquivos legados (fica para a Etapa 7).
- Alterar regras de geração, validação ou apresentação do mapa mental e do motor fundamentalista.

## Decisions

### 1. Estado corrente com payload canônico e projeções derivadas

O mapa é gravado em `mapa_mental` (um registro corrente por ticker, ligado a `instrumento_id` quando resolúvel), com `payload_json` versionado produzido pelo codec existente (`mind_map_codec`). O payload é a fonte de verdade para round-trip; qualquer projeção é derivada e reconstruível a partir dele.

Alternativas descartadas: apenas payload sem projeções (não atende consulta a evidências/relações); apenas tabelas normalizadas (perde fidelidade de campos aninhados e a compatibilidade com o domínio/JSON atual); snapshots append-only por atualização (duplica payloads grandes sem consumidor atual).

### 2. Esquema SQLite

Nova migração após a `0012_documentos_noticias_fts`:

- `mapa_mental`: `id`, `instrumento_id` (FK opcional), `ticker` único, `schema_version`, `prompt_version`, `modelo`, `criado_em`, `atualizado_em`, `hash_conteudo`, `payload_json`.
- `mapa_mental_fonte`: `mapa_id`, `chave`, `tipo`, `titulo`, `caminho`, `data`, `hash`, `processado_em`; chave `(mapa_id, chave)`.
- `mapa_mental_elemento`: `mapa_id`, `elemento_id`, `grupo`, `subgrupo`, `titulo`, `texto`, `classificacao`, `confianca`, `materialidade`, `horizonte`, `atualizado_em`; chave `(mapa_id, elemento_id)`.
- `mapa_mental_relacao`: `mapa_id`, `relacao_id`, `origem_id`, `destino_id`, `tipo`, `sentido`, `descricao`, `certeza`; chave `(mapa_id, relacao_id)`.
- `mapa_mental_evidencia`: `mapa_id`, `contexto_tipo` (`elemento`/`relacao`), `contexto_id`, `ordem`, `id_fonte`, `tipo_fonte`, `titulo`, `caminho_ou_url`, `data`, `trecho`, `documento_id` (FK opcional para `documento`); chave determinística por contexto e ordem.
- `mapa_mental_questao`: `mapa_id`, `ordem`, `texto`.
- `mapa_mental_evolucao`: `mapa_id`, `ordem`, `data`, `elemento_id`, `interpretacao_anterior`, `nova_evidencia`, `motivo`.
- `avaliacao_qualitativa`: `id`, `instrumento_id` (FK opcional), `ticker`, `criterio`, `data_referencia`, `modelo`, `prompt_version`, `confianca`, `valor_rubrica`, `contraditoria`, `valido_ate`, `recomendacao`, `hash_conteudo`, `payload_json`; chave única `(ticker, criterio)`.
- `avaliacao_qualitativa_evidencia`: `avaliacao_id`, `ordem`, `id_fonte`, `fonte`, `trecho`, `data`; reconstruível do payload.

`investigacao` e `triagem_noticias` permanecem apenas no payload do mapa (estado interno do pipeline, já limitado). As projeções são substituídas na mesma transação do upsert do payload; falha reverte ambas. Um método de reconstrução regenera as projeções a partir do payload.

Evidências vinculam `documento_id` somente quando `caminho_ou_url`/`id_fonte` resolvem para documento persistido existente; caso contrário preservam a referência bruta sem inventar vínculo. Tickers são resolvidos pela identidade I1 (alias vigente ou instrumento mínimo com alias observado e fonte `MAPA_MENTAL`/`AVALIACAO_QUALITATIVA`).

### 3. Política decimal

- `mapa_mental_elemento.confianca`: escore aproximado da LLM, `REAL` com justificativa explícita na matriz, seguindo `direitos_obrigacoes_inferencia.confianca`.
- `avaliacao_qualitativa.confianca` e `valor_rubrica`: `TEXT` decimal canônico exato via componente central, sem `float` e sem arredondamento; o payload preserva o mesmo valor.
- A matriz em `docs/misc/persistence.md` e o registro de inventário decimal do domínio são atualizados junto com a migração.

### 4. Avaliações qualitativas em domínio próprio

Apesar de a capability agrupar mapa mental e qualitativas, o cutover usa dois domínios independentes em `cutover_state`: `mapa_mental` e `avaliacoes_qualitativas`. Cada um tem importação, equivalência, backup e rollback próprios, como a Etapa 3 fez com fundamentos e direitos/obrigações. Isso evita que o rollback do motor fundamentalista dependa do estado do mapa mental.

A leitura continua sem revalidar nem recalcular: o adaptador reconstrói `AvaliacaoQualitativaIA` do payload e tolera ausência/registro inválido retornando `None`.

### 5. Gate de fonte ativa e adaptadores

- `SQLiteMindMapStore` implementa `MindMapStore`; `GatedMindMapStore` delega a `JsonMindMapStore` em `legacy` e ao SQLite em `sqlite`.
- `GatedQualitativeEvaluationStore` implementa `QualitativeEvaluationProvider` com o mesmo gate.
- `montar_adaptadores_mapa_mental` recebe `repo`/`gate` como os montadores de documentos, e o provedor qualitativo recebe seu gate na composição.
- Nenhum consumidor escreve nas duas fontes: após o cutover, `salvar` grava apenas no SQLite e os arquivos legados não são lidos como fonte de verdade.

### 6. Assinatura de estado do Chat por tokens

`assinatura_estado` passa a incorporar tokens determinísticos de estado além dos caminhos com `mtime` dos demais stores. A porta `MindMapStore` ganha um método de tokens de estado:

- legado: tokens derivados do arquivo (ticker + hash/mtime);
- SQLite: tokens `(ticker, hash_conteudo)` lidos do repositório;
- gate: delega ao ativo.

Assim o manifesto é invalidado em criação/atualização sem depender de arquivo após o cutover. `paths()` permanece compatível para o legado, mas o Chat/CLI usam os tokens da fonte ativa.

### 7. FTS5 sem novo índice

Nenhuma tabela FTS5 nova é criada e `buscar_textual` mantém os escopos `/documentos` e `/notícias`. O mapa mental continua pesquisável por `buscar` sobre os campos da árvore e continua usando o FTS5 apenas como pré-filtro de notícias na coleta. Isso evita sincronizar um segundo índice com o payload e preserva `busca-textual-fts5` sem alteração.

### 8. Importação, equivalência e operação

- `mapas_mentais`: lê `mind-maps/*.json` em modo somente leitura com o framework existente, chave natural `TICKER`, hash de conteúdo, sem recalcular; JSON inválido/schema desconhecido vira inconsistente.
- `avaliacoes_qualitativas`: lê `fundamental-qualitative/*.json`, chave `TICKER|criterio`, preservando evidências, datas, versões e decimais exatos; entradas inválidas viram inconsistentes.
- Equivalência do mapa compara metadados, fontes, triagem, investigação, elementos, relações, evidências, questões, evolução e projeções; a qualitativa compara todos os campos e valores exatos. Divergência bloqueia o cutover.
- CLI: `flowscope persistencia migrar-mapa-mental` e `flowscope persistencia migrar-avaliacoes-qualitativas`, com relatório JSON, backup obrigatório, reexecução idempotente e rollback explícito. O arranque não importa nem altera `cutover_state`.

## Risks / Trade-offs

- [Divergência entre payload e projeções] -> projeções são substituídas na mesma transação e há reconstrução determinística a partir do payload; equivalência valida as duas visões.
- [Payload JSON grande por ticker] -> um registro corrente por ticker, sem snapshots por atualização; `investigacao` continua limitada a 200 unidades.
- [Assinatura não detectar mudança em menos de um segundo] -> o token SQLite inclui `hash_conteudo`, não apenas timestamp.
- [Vínculo de evidência incorreto] -> só vincula documento existente resolvido por chave/caminho canônico; ausência preserva a referência bruta.
- [Registro legado corrompido] -> importação contabiliza inconsistente; leitura retorna ausência com aviso, sem derrubar painel, Chat ou motor.
- [Arquivos legados ficarem obsoletos após o cutover] -> permanecem intactos por contrato até a Etapa 7; nenhum consumidor os lê como fonte de verdade após o cutover.

## Migration Plan

1. Adicionar a migração de schema e o inventário decimal do domínio.
2. Implementar codecs/repositórios SQLite do mapa e das qualitativas, com projeções transacionais e reconstrução.
3. Implementar os adaptadores gateados e ajustar a composição, a porta de estado do mapa e a assinatura do Chat.
4. Implementar importadores, validação de equivalência e serviços de migração dos dois domínios, além dos comandos CLI.
5. Atualizar `docs/misc/persistence.md` e `docs/misc/datasources.md` conforme necessário; atualizar testes de persistência, Chat, CLI/MCP e composição.
6. Implantar sem importar no arranque. Cada domínio só muda para `active_source='sqlite'` pelo comando explícito após validação e backup; em falha, o rollback restaura o backup e volta a fonte a `legacy`.
