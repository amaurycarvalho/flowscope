# Proposal

**Proposta inicial — Etapa 5.** Depende de `persistencia-sqlite-fundacao` e `persistencia-mercado-ativos`; será detalhada depois dessas etapas.

## Why

Metadados de documentos e notícias, resumos, textos extraídos, hashes de conteúdo e mapas de URLs estão distribuídos em JSON e shards por ticker/ano/mês. Os arquivos PDF/HTML originais devem permanecer no filesystem, mas a recuperação lexical precisa de índice consistente e consultável. Esta etapa centraliza esses metadados e textos no SQLite com FTS5, sem incluir o `llm-chat-rag` (vetores/embeddings/RAG).

## What Changes

- Modelar documentos, notícias, fontes, versões/hash de conteúdo, vínculos com ativos/empresas, eventos e evidências, preservando caminhos relativos à raiz lógica do acervo; PDFs e HTML permanecem no local atual.
- Migrar o máximo disponível do legado: `document-summaries`, `document-texts` (incluindo shards e o formato antigo `NOTICIAS.json`), `noticias/index.json`, `document-hashes`, `url-downloads` e metadados correlatos, com importação idempotente e preservação da proveniência.
- Resolver explicitamente a identidade de documento versus hash de conteúdo, reconciliando o requisito vigente de reutilizar o texto quando o arquivo é substituído no mesmo caminho.
- Implementar FTS5 lexical na base central com conteúdo externo, tokenizer adequado ao português, sincronização/rebuild, escape/sanitização de consultas e ranking/snippets; preservar a busca atual por substring/regex como contrato separado.
- Adaptar catálogos, painéis, resumos e extrações para os novos repositórios e índice lexical, mantendo a funcionalidade offline de leitura do acervo existente.
- Atualizar specs de documentos/notícias afetadas e documentar a estratégia de busca, limites e identidade em `docs/misc/persistence.md`.

## Capabilities

### New Capabilities

- `persistencia-documentos-noticias`: persistência de metadata de documentos, notícias, resumos, textos extraídos, hashes, URLs e relacionamentos, com importação legada idempotente.
- `busca-textual-fts5`: recuperação lexical sincronizada com o conteúdo persistido, sem dependência de banco vetorial ou embeddings.

### Modified Capabilities

- `documento-texto-cache` (prevista): o cache de texto passa a ter representação persistente no SQLite, preservando as regras de conversão e reutilização.
- `documentos-catalogo` e `noticias-panel` (previstas): leitura de metadados/resumos e integração com o catálogo e a busca lexical.
- Specs de aquisição/indexação de notícias/documentos que fixarem contratos de persistência serão atualizadas no detalhamento.

## Impact

- Depende da fundação SQLite e da identidade de ativos da Etapa 2.
- Novas tabelas, repositórios, importadores e índice FTS5; arquivos PDF/HTML/CSV/ZIP permanecem no filesystem e não são movidos.
- Nenhum VectorStore, embedding, RAG ou alteração em `llm-chat-rag`; a porta de busca fica desacoplada para evolução futura.
- Documentação atualizada em `docs/misc/persistence.md` e revisão de `docs/misc/datasources.md`.
