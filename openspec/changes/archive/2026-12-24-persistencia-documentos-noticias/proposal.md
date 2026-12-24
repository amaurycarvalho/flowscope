# Proposal

**Proposta detalhada — Etapa 5.** Depende de `persistencia-sqlite-fundacao`, `persistencia-mercado-ativos`, `persistencia-fundamentos` e `persistencia-motores-analiticos`, já implementadas.

## Why

Metadados de documentos e notícias, resumos, textos extraídos, hashes de conteúdo e mapas de URL estão distribuídos em JSON e shards por ticker/ano/mês. Os arquivos PDF/HTML originais devem permanecer no filesystem, mas a recuperação lexical precisa de índice consistente e consultável. Além disso, `guidance` e inferências de direitos/obrigações são ledgers por documento que dependiam da identidade canônica de documento para migrar. Esta etapa centraliza esses dados no SQLite com FTS5, sem incluir o `llm-chat-rag` (vetores/embeddings/RAG).

## What Changes

- Modelar documentos e notícias como slots lógicos identificados por escopo e chave estável (caminho relativo à raiz lógica), com versões de conteúdo endereçadas por hash SHA-256; resumos, textos extraídos, `guidance` e inferências pertencem ao documento, preservando a regra vigente de reutilizar o texto quando o arquivo é substituído no mesmo caminho. PDFs e HTML permanecem no local atual.
- Migrar o máximo disponível do legado pelo framework de importação: `document-summaries`, `document-texts` (incluindo shards e o formato antigo `NOTICIAS.json`), `noticias/index.json`, `document-hashes`, `url-downloads`, `guidance` e `direitos-obrigacoes/inferencias`, com importação idempotente, preservação da proveniência e domínio único de cutover `documentos_noticias`.
- Implementar índice FTS5 lexical no banco central com conteúdo externo, tokenizer adequado ao português, sincronização/rebuild, escape/sanitização de consultas, ranking/snippets e disponibilidade apenas quando a fonte persistida estiver ativa.
- Expor uma nova operação canônica `buscar_textual` no núcleo de navegação, backed pelo FTS5, disponível ao Chat AI, ao CLI `nav` e ao servidor MCP (`nav_buscar_textual`), com filtro por prefixo de caminho, paginação e fallback `indice_indisponivel`; preservar `buscar` (substring/regex) e `buscar_semantico` como contratos separados.
- Usar o FTS5 na geração do mapa mental para pré-filtrar notícias candidatas que mencionam o ticker, preservando ordem determinística, tetos atuais e validação exata da menção, com fallback ao caminho legado; `IndiceLexical` de evidências permanece em memória sobre as fontes coletadas.
- Adaptar catálogos, painéis, resumos, aquisição e deduplicação para os novos repositórios e para a fonte ativa, mantendo a funcionalidade offline de leitura do acervo existente.
- Atualizar specs de documentos/notícias, navegação, MCP, chat e mapa mental afetadas, e documentar identidade, estratégia de busca, limites e matriz decimal em `docs/misc/persistence.md`.

## Capabilities

### New Capabilities

- `persistencia-documentos-noticias`: persistência de metadados de documentos e notícias, resumos, textos extraídos, versões/hash de conteúdo, URLs, `guidance`, inferências de direitos/obrigações e vínculos com ativos/eventos/evidências sob identidade canônica de documento, com importação legada idempotente, equivalência e cutover explícitos.
- `busca-textual-fts5`: índice lexical FTS5 sincronizado com o conteúdo persistido, com consulta sanitizada, ranking/snippets, operação canônica `buscar_textual` no núcleo/MCP/chat e uso como pré-filtro de notícias na geração do mapa mental.

### Modified Capabilities

- `documento-texto-cache`: o texto extraído passa a residir no repositório persistente quando a fonte ativa é SQLite, mantendo identidade por documento, regras de conversão/reutilização e caminhos legados antes do cutover.
- `documentos-catalogo`: os resumos passam a ser lidos/gravados no repositório persistente pela fonte ativa, preservando a chave estável por caminho e a leitura tolerante.
- `noticias-acquisition`: o índice de metadados das notícias passa a ser persistido no repositório central pela fonte ativa, preservando gravação atômica/em lotes, reparo e retomada.
- `noticias-panel`: a carga inicial lê o estado local persistido (índice, textos e resumos) sem rede, preservando o comportamento offline e a dependência de HTML em cache.
- `navegacao-core`: inclui a operação `buscar_textual`, com ordenação por relevância determinística, paginação por cursor e limites canônicos próprios.
- `mcp-server`: expõe a tool somente-leitura `nav_buscar_textual` e seu schema estrito no catálogo `nav_*`.
- `llm-chat-tree`: o protocolo e o manifesto aceitam `buscar_textual`, com dica de fallback quando indisponível, e derivam fontes consultadas dos seus resultados.
- `relatorio-gerencial-guidance`: o ledger de guidance passa a ser persistido no repositório central quando a fonte ativa é SQLite, associado à identidade canônica do documento e preservando v1, proveniência e derivação do guidance corrente.
- `inferencia-direitos-obrigacoes`: as inferências passam a ser persistidas no repositório central pela fonte ativa, preservando proveniência, reutilização por hash/versão e precedência do dado oficial.
- `mapa-mental-ticker`: a coleta de notícias candidatas usa o índice lexical persistido como pré-filtro determinístico pelo ticker, com validação exata, mesmos tetos/ordem e fallback legado.

## Impact

- Depende das etapas 1–4 e da identidade canônica de documento introduzida nesta etapa.
- Novas migrações SQLite, tabelas de documentos/notícias/textos/resumos/versões/URLs/avaliações, índice FTS5, repositórios, codecs, importadores, validação de equivalência, cutover e rollback do domínio `documentos_noticias`.
- Adaptação de aquisição, catálogos, resumos, deduplicação, `guidance`, inferências, mapa mental, núcleo de navegação, MCP, CLI e Chat AI; arquivos PDF/HTML/CSV/ZIP permanecem no filesystem.
- Nenhum VectorStore, embedding, RAG ou alteração em `llm-chat-rag`; a porta de busca lexical fica desacoplada para evolução futura.
- Documentação atualizada em `docs/misc/persistence.md` e revisão de `docs/misc/datasources.md` e `CONTRIBUTING.md` quando citarem os stores migrados.
