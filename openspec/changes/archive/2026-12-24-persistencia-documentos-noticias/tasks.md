# Tasks

## 1. Schema, medição e matriz decimal

- [x] 1.1 Medir o maior texto e o volume total do legado de documentos/notícias e inventariar os campos decimais (valores de `guidance` e confiança das inferências), registrando limites efetivos, escalas e justificativas em `docs/misc/persistence.md`; verificar que todo campo decimal proposto tem classificação/estratégia e que os limites suportam o maior texto medido sem truncamento.
- [x] 1.2 Criar as migrações SQLite do domínio `documentos_noticias` (documento, conteúdo versionado, texto, resumo, registros de hash/URL, índice de notícias, `guidance`, inferências, vínculos, projeção pesquisável e FTS5) com índices e constraints; verificar com testes de banco vazio, upgrade idempotente, checksum divergente e rollback em falha.
- [x] 1.3 Implementar codecs e repositórios SQLite de documentos/notícias, textos, resumos, hashes, URLs, índice de notícias, `guidance` e inferências com identidade em dois níveis (slot lógico + versão de conteúdo), decimais centrais e confinamento de caminhos; verificar round-trip fiel, preservação de texto/resumo na substituição do arquivo, rejeição de `float` financeiro, v1 de `guidance`, ausência/corrupção toleradas e rejeição de traversal.

## 2. Portas, gate de fonte ativa e consumidores de conteúdo

- [x] 2.1 Definir portas orientadas ao domínio em `application` e o gate de fonte ativa do domínio `documentos_noticias` em `cutover_state`, sem dual-write; verificar testes arquiteturais de que `domain`/`application` não importam `sqlite3` e de comportamento legado/SQLite antes e depois do cutover.
- [x] 2.2 Adaptar catálogos, stores de texto/resumo/índice de notícias/hash/URL, aquisição, resumo, housekeeping/poda e painéis de Documentos/Notícias para os repositórios gateados; verificar com testes de catálogo offline, ausência/entrada sem HTML, gravação preservando demais itens, poda coerente de derivados/URL/índice, ausência de leitura dos JSON legados após o cutover e filtro substring/regex das árvores inalterado.
- [x] 2.3 Adaptar o ledger de `guidance` e as inferências de direitos/obrigações ao repositório gateado, incluindo árvore/chat/exibição e fluxos de lote; verificar preservação de v1/proveniência, identidade canônica do RG, derivação do guidance corrente, reutilização/invalidação por hash e versão do prompt, precedência do dado oficial e ausência de efeitos colaterais.

## 3. FTS5, sincronização/rebuild e porta de busca lexical

- [x] 3.1 Implementar a projeção pesquisável e o índice FTS5 de conteúdo externo com tokenizer `unicode61` + `remove_diacritics=2`, sincronização transacional na escrita/remoção, rebuild de reparo, sanitização/escape de consultas, ranking `bm25` com desempate determinístico, snippet de até 200 caracteres, limites e cursor; verificar com testes de sincronização/remoção/rebuild, acentos e caixa, ticker como token, operadores FTS tratados como texto, consulta vazia/inválida/longa, truncamento em 20 e determinismo/ranking.
- [x] 3.2 Implementar a porta `BuscaTextualPort` na aplicação e o adaptador de consulta com filtros de escopo (`/`, `/documentos`, `/documentos/<ticker>`, `/noticias`, `/noticias/<grupo>`) e resolução/validação de hits para caminhos canônicos existentes na árvore; verificar escopo, omissão de hits sem nó, `indice_indisponivel` antes do cutover/em falha, erro estruturado recuperável e fallback.
- [x] 3.3 Documentar em `docs/misc/persistence.md` a estratégia FTS5 (conteúdo externo, tokenizer, ranking/snippet, limites, sincronização/rebuild, disponibilidade e semântica separada de `buscar`/`buscar_semantico`); verificar que o documento corresponde ao comportamento implementado e testado.

## 4. Importação legada, equivalência, cutover e CLI

- [x] 4.1 Implementar os importadores legados de `document-summaries`, `document-texts` (shards e `NOTICIAS.json`), `noticias/index.json`, `document-hashes`, `url-downloads`, `guidance` e `direitos-obrigacoes/inferencias` pelo framework existente, com reconciliação à identidade canônica, lotes/checkpoint/retomada/idempotência, proveniência e fonte intacta; verificar round-trip fiel, reexecução idempotente, retomada após falha, entradas corrompidas/órfãs reportadas e arquivos legados inalterados.
- [x] 4.2 Implementar a validação de equivalência do domínio (contagens, chaves, metadados, resumos, textos, hashes, URLs, `guidance`, inferências, ausência versus vazio e candidatos de notícias por ticker FTS × legado) e o gateway de importação/validação/backup/cutover/rollback; verificar que divergência bloqueia o cutover, que o backup é obrigatório e verificado, que o rollback restaura `legacy`, que nada é migrado no arranque e que a reexecução pós-cutover não duplica dados.
- [x] 4.3 Expor `flowscope persistencia migrar-documentos-noticias` com relatório JSON estruturado, construção/validação do FTS após a importação e tratamento de reexecução/rollback; verificar com testes de CLI para sucesso, falha de importação/validação, reexecução pós-cutover e relatório.

## 5. Operação `buscar_textual` no núcleo, MCP, CLI e Chat AI

- [x] 5.1 Implementar `buscar_textual` no `NavegacaoCore`/`ArvoreConhecimento` com backend lexical injetado, validação de caminho/escopo, `consulta` obrigatória, `max`/`cursor`, ordenação por relevância determinística, limites canônicos e erros estruturados (`consulta_invalida`, `caminho_invalido`, `indice_indisponivel`); verificar com testes de operação canônica, escopos, paginação, truncamento, cursor inválido, paridade de superfícies e não-regressão de `buscar`/`buscar_semantico`.
- [x] 5.2 Expor `nav_buscar_textual` no servidor MCP (catálogo alfabético, schema estrito, anotações read-only) e o subcomando CLI `nav buscar-textual`, reusando o núcleo; verificar schema inválido, listagem determinística, paginação por cursor, erros recuperáveis e paridade CLI/MCP.
- [x] 5.3 Atualizar o manifesto, o protocolo e a derivação de fontes do Chat AI para aceitar `buscar_textual` e orientar o fallback quando indisponível; verificar com testes do protocolo, dica de fallback, inclusão dos resultados em fontes consultadas, teto de tokens do manifesto e preservação das operações existentes.

## 6. Busca lexical no mapa mental

- [x] 6.1 Adaptar `ColetorNoticiasMapa`/`ColetorFontesMapa` para usar a porta lexical e o gate quando a fonte SQLite/FTS estiver ativa, preservando ordem determinística, tetos atuais, validação exata de `menciona_ticker`, carregamento de texto apenas dos candidatos e fallback legado em fonte `legacy`/indisponibilidade/falha; verificar equivalência de candidatos, descarte de falso positivo, fallback sem índice, ausência de download/extração e inalterabilidade da seleção de documentos.
- [x] 6.2 Garantir que `IndiceLexical`/recuperação de evidências continue em memória sobre as fontes coletadas e triadas, sem consultar o FTS global; verificar com testes de proveniência/evidências existentes e ausência de chamadas ao índice global nesse fluxo.

## 7. Integração, documentação e verificação da alteração

- [x] 7.1 Atualizar `docs/misc/persistence.md` (arquitetura/módulos, schema, identidade, FTS5, importação/equivalência/cutover, matriz decimal e inventário movendo os stores para a Etapa 5) e revisar referências em `CONTRIBUTING.md` e `docs/misc/datasources.md`; verificar consistência das referências e ausência de descrições desatualizadas.
- [x] 7.2 Executar `make lint`, `make complexity` e os testes relacionados/impactados (documentos, notícias, deduplicação, resumo, guidance, inferências, mapa mental, navegação, MCP, chat, persistência e arquitetura); verificar que todos passam sem regressão.

## Workflow follow-up

- Execução manual do usuário, se desejar, de `make test` e `make quality-gate` (suíte completa não é executada pelo agente sem autorização explícita).
- Arquivar a change após revisão e aprovação; a persistência do mapa mental e o consumo de contexto pelo Chat AI continuam nas etapas posteriores previstas.
