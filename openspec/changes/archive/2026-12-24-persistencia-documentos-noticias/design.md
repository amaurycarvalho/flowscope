# Design

## Context

Ver `proposal.md` — Why. O estado atual relevante:

- A fundação SQLite, os domínios de mercado, fundamentos e motores analíticos já possuem framework de importação, matriz decimal, validação de equivalência, gate por `cutover_state`, backup/rollback e operação explícita de migração.
- Documentos e notícias usam chave estável por caminho relativo e stores JSON por ticker/shards (`document-texts`, `document-summaries`, `document-hashes`, `url-downloads`, `noticias/index.json`, `noticias/hashes.json`, `noticias/url-downloads.json`). PDFs e HTML permanecem no filesystem.
- A deduplicação por conteúdo mantém `hash -> caminho canônico` ("primeiro hash vence") e `url -> caminho canônico`; `documento-texto-cache` exige não invalidar o texto quando o arquivo é substituído no mesmo caminho.
- `guidance` (`guidance/<TICKER>.json`) e inferências (`direitos-obrigacoes/inferencias/<TICKER>.json`) são ledgers por documento cuja identidade definitiva depende da identidade canônica de documento desta etapa.
- O filtro das árvores de Documentos/Notícias usa substring literal case-insensitive (mínimo 3 caracteres) ou regex sobre rótulos, resumos, guidance e texto em cache; o chat usa `buscar` por regex sobre campos do nó e `buscar_semantico` opcional. Nenhum deles será substituído pelo FTS5.
- A geração do mapa mental coleta documentos do ticker e notícias que mencionam o ticker; `ColetorNoticiasMapa` hoje carrega todos os shards e testa a menção por regex; `IndiceLexical` recupera evidências em memória sobre as fontes já coletadas e truncadas.
- `NavegacaoCore` é reusado pelo chat, CLI `nav` e servidor MCP (tools `nav_*`); o MCP não é usado pela geração do mapa mental.

## Goals / Non-Goals

**Goals:**

- Identidade canônica de documento compatível com chave estável por caminho e com versões de conteúdo por hash, sem quebrar a reutilização de texto/resumo na substituição do arquivo.
- Domínio único `documentos_noticias` com importação fiel/idempotente, equivalência, cutover/rollback e gate sem dual-write.
- FTS5 lexical em português com consulta sanitizada, ranking/snippets, sincronização transacional e rebuild.
- Operação `buscar_textual` compartilhada por chat, CLI e MCP; uso no pré-filtro de notícias do mapa mental com equivalência e fallback.
- Adaptações dos consumidores preservando comportamento offline e contratos existentes de busca (substring/regex) e `buscar_semantico`.

**Non-Goals:**

- Remover arquivos legados ou stores antes da Etapa 7; mover PDFs/HTML/CSV/ZIP do filesystem.
- Vetores, embeddings, RAG ou qualquer alteração em `llm-chat-rag`.
- Substituir o filtro substring/regex das árvores ou o `buscar` regex do chat pelo FTS5.
- Migrar o mapa mental como domínio persistente (Etapa 6) ou mudar a recuperação de evidências do `IndiceLexical`.
- Administração/diagnóstico de manutenção do banco (Etapa 8) ou retenção/histórico além do comportamento atual dos ledgers.

## Decisions

### 1. Identidade em dois níveis: slot lógico e versão de conteúdo

```
documento (escopo, chave_estavel, metadados, caminho_relativo)   <- identidade do documento
  |-- documento_conteudo (hash_sha256, tamanho, origem)          <- versões de conteúdo
  |-- documento_texto (texto/marcador, hash_origem opcional)     <- derivado do documento
  `-- documento_resumo (short_summary, long_summary)             <- derivado do documento
```

- `documento` é o slot lógico identificado por `(escopo, chave_estavel)`, onde a chave é o caminho relativo à raiz lógica (ex.: `bdr/ALZR11/2026/02/10.pdf`, `noticias/2026/09/<hash>.html`). Inclui tipo (`documento`/`noticia`), ticker/seção, fonte/categoria, ano/mês, tipo de arquivo, URL (notícias), título/data de publicação (notícias) e `instrumento_id` quando resolvível.
- `documento_conteudo` registra cada hash SHA-256 observado para o slot, tamanho e origem. Substituir o arquivo no mesmo caminho cria nova versão de conteúdo, mas não invalida `documento_texto`/`documento_resumo` já persistidos (contrato vigente). A coluna opcional `hash_origem` no texto permite diagnóstico/proveniência sem mudar a reutilização.
- Alternativa descartada: documento = hash. Quebraria a chave estável por caminho usada por resumos, textos, catálogo, índice de notícias e `guidance`, além da regra de não invalidar texto na substituição.
- Alternativa descartada: descartar o hash como identidade secundária. Perderia deduplicação, valor canônico e rastreabilidade de substituições.

### 2. Domínio único `documentos_noticias`, incluindo guidance e inferências

- Um único `cutover_state` para documentos, notícias, textos, resumos, índice, hashes, URLs, `guidance` e inferências. Eles compartilham a identidade canônica de documento e participam dos mesmos fluxos de aquisição/resumo/dedup/chat.
- Ordem de importação: metadados/arquivos e registros de hash/URL → textos/resumos → índice de notícias → `guidance` → inferências. Depois constrói-se/valida-se o FTS5 e a equivalência de candidatos do mapa mental.
- Alternativa descartada: domínios separados para documentos, notícias e avaliações. Criaria estados incoerentes (texto em SQLite e resumo em legado, ou documento sem ledger), mais gates e mais operações de migração.
- `guidance` e inferências entram nesta etapa porque a Etapa 4 as postergou condicionadas à identidade canônica de documento. Seus ledgers atuais são pequenos e passam a referenciar `documento_id` (nullable quando a origem legada não permitir resolução, preservando `v1`/`legacy`).

### 3. Reconciliação das chaves legadas com a identidade canônica

- Chaves de `document-summaries`/`document-texts` (caminho relativo) e de `noticias/index.json` mapeiam diretamente para `documento(escopo, chave_estavel)`.
- `document-hashes` e `url-downloads` importam para registros de escopo/hash/URL apontando para o caminho canônico; quando o caminho corresponde a um `documento`, o registro referencia o documento canônico. O hash do conteúdo é vinculado como versão de conteúdo; documentos sem hash registrado permanecem sem versão inventada (o housekeeping posterior pode registrar quando varrer o arquivo).
- Shards `NOTICIAS-<ANO>-<MES>` e o formato anterior `NOTICIAS.json` são lidos na importação sem reconverter arquivos, deduplicando por chave. Os marcadores `geral_mais_antiga`/`geral_referencia` do índice são preservados como estado persistido da carga incremental.
- `guidance` tem chave por hash/caminho do RG (ou `legacy` no v1): resolve-se para `documento_id` pelo hash (via versão de conteúdo) ou pelo caminho relativo; sem correspondência, mantém-se a identidade textual do RG com vínculo nulo. O valor de `caminho_pdf` e a proveniência são preservados.
- Inferências referenciam `chave_documento` (caminho), `hash_resumo`, `parser_version`, trecho, confiança e data; a importação resolve `chave_documento` para `documento_id`, preservando itens cujo documento não possa ser resolvido em tabela de pendência/registro consistente, sem descartar silenciosamente.
- Alternativa descartada: criar documentos fictícios para chaves órfãs. Mascararia inconsistências do legado; melhor reportar e preservar o registro com vínculo nulo.

### 4. Registros de hash, URL, deduplicação e poda

- Tabelas de registro por escopo (`documentos:<TICKER>` e `noticias` global): hash SHA-256 → caminho canônico e URL normalizada → caminho canônico, independentes entre si, com guarda de conteúdo e unicidade por escopo.
- A poda de deduplicação/ housekeeping remove, na mesma unidade de trabalho, o documento/derivados (resumo, texto, índice), suas versões/registros de hash aplicáveis, as URLs que apontam para o caminho e as entradas do FTS5. O arquivo original continua sendo removido do filesystem sob `ActionLock`; a transação de banco é curta e não envolve rede, download ou parsing.
- `provento_evidencia.documento_relativo` e outros vínculos existentes continuam usando caminho relativo; a resolução para `documento_id` canônico ocorre na consulta/registro de vínculos, sem mover ou duplicar o modelo de proventos.

### 5. Vínculos com ativos, eventos e evidências

- `documento.instrumento_id` (nullable, FK para `instrumento`) registra o ativo resolvido por identidade I1 quando houver ticker resolvível; nunca inventa CNPJ/ISIN/alias.
- Metadados de fonte, categoria, seção e tipo/categoria de notícia documentam o evento/categoria do documento. Para vínculos múltiplos e evidências, uma tabela enxuta `documento_vinculo(documento_id, tipo, referencia, origem)` cobre ligações com ativo, evento e evidência sem remodelar os domínios existentes; evidências de `provento_evidencia` são reconciliadas por caminho relativo.
- Alternativa descartada: modelar um domínio completo de eventos nesta etapa. Não há consumidor que exija mais do que vínculo e proveniência; aprofundar fica para a Etapa 6 (conhecimento/chat).

### 6. Schema, migrações e matriz decimal

- Novas migrações na sequência de `0010_analytics_results`: uma para as tabelas do domínio (documento, conteúdo, texto, resumo, registros de hash/URL, índice de notícias, guidance, inferências, vínculos e índices de consulta) e outra para a projeção pesquisável/FTS5. Triggers de imutabilidade não são necessários nesta etapa; escritas são transacionais e o índice é derivado.
- Antes do schema, medir o maior texto e o volume total do legado (documentos e notícias) para verificar os limites efetivos (`LENGTH`, `SQL_LENGTH`) e dimensionar o índice/backup, sem truncar dados. Ajustes de limite, se necessários, são documentados e testados.
- Valores de guidance (`valor_min`, `valor_max`) são campos decimais financeiros: entram na matriz/inventário de `docs/misc/persistence.md` e usam o componente central de decimais. A `confianca` das inferências é um escore aproximado da LLM; pode usar representação aproximada (REAL) somente com justificativa explícita na matriz, sem ser tratada como valor financeiro. `float` é rejeitado para os campos financeiros.
- Alternativa descartada: guardar payloads JSON inteiros para textos/resumos/avaliações. Impediria consulta por escopo/ticker/data, FTS externo e privilégios de identidade; payload versionado só se justifica em campos variáveis (ex.: nenhum bloco grande necessário aqui).

### 7. FTS5 lexical, sincronização e rebuild

- Tabela virtual FTS5 com conteúdo externo `content='documento_busca', content_rowid='documento_id'`, colunas `titulo`, `resumo` e `texto`. `documento_busca` é uma projeção mantida a partir de metadados, resumo e texto persistidos; o FTS é derivado e nunca fonte de verdade.
- Tokenizer `unicode61` com `remove_diacritics=2` (caixa e acentos indiferentes, tokens alfanuméricos preservados para tickers). Não há stemmer de português embutido no SQLite; `trigram` foi descartado porque altera a semântica para substring, infla o índice e conflita com a busca por palavras. O filtro substring/regex atual continua separado.
- Sincronização explícita na unidade de trabalho: ao gravar/remover texto, resumo ou metadados que compõem a projeção, o repositório atualiza `documento_busca` e o FTS na mesma transação. Na importação em lote/cutover, o conteúdo é carregado e o índice é reconstruído/validado uma vez ao final. Um comando interno de rebuild (`rebuild`) repara divergência. Alternativa descartada: triggers automáticos, que complicam importação em lote, testes e controle transacional.
- Consultas usam `MATCH ?` parametrizado com termos sanitizados/escapados; operadores FTS do usuário são tratados como texto. Consulta vazia/inválida/acima de 500 caracteres → erro estruturado `consulta_invalida`. Máximo 20 resultados, trecho de até 200 caracteres sem marcação, truncamento sinalizado. Relevância por `bm25` com pesos (`titulo` > `resumo` > `texto`) e desempate determinístico por caminho e campo; cursor por deslocamento na ordem ordenada.
- O caminho de cada resultado é resolvido pelo mesmo adaptador de árvore (`chave_curta_documento`/notícia) e validado contra os nós existentes; hits sem nó são omitidos. O caminho de filtro `/documentos[ /<ticker>]` e `/noticias[ /<grupo>]` é traduzido para filtros de escopo/ticker/seção no índice.

### 8. Operação `buscar_textual` no núcleo, MCP, CLI e chat

- A operação é canônica em `NavegacaoCore` (`buscar_textual(caminho, consulta, max, cursor)`) e usa uma porta de backend lexical injetada em `ArvoreConhecimento`, análoga ao backend semântico opcional; não é um tool isolado no MCP.
- `caminho` é obrigatório e validado contra os prefixos suportados; `caminho` inexistente ou fora dos prefixos → erro estruturado de caminho inválido. Sem fonte SQLite/FTS ativa ou antes do cutover, devolve `indice_indisponivel` com dica de `buscar`/`obter`.
- Exposição: tool `nav_buscar_textual` em `CATALOGO_NAV` (read-only, schema estrito `caminho`, `consulta`, `max` 1..20 padrão 10, `cursor`), subcomando CLI `nav buscar-textual` por paridade e manifesto/protocolo do chat com a nova operação. `fontes.py` passa a derivar fontes dos resultados de `buscar_textual` como em `buscar`/`buscar_semantico`.
- `buscar` (regex, campos, teto 50) e `buscar_semantico` (vetorial, `indice_indisponivel` sem backend) permanecem inalterados.
- Alternativa descartada: criar a tool apenas no MCP. O chat não usa MCP (usa o núcleo em processo) e a CLI ficaria divergente.

### 9. Mapa mental (opção B): FTS como pré-filtro de notícias

- `ColetorNoticiasMapa` recebe opcionalmente a porta lexical e a fonte ativa. Com fonte `sqlite` e índice ativo, a coleta consulta o índice restrita a `/noticias` pelo token do ticker em `titulo`/`resumo`/`texto`, obtém os candidatos, ordena-os conforme a ordem atual do catálogo de notícias, aplica o teto atual de candidatas e valida a menção exata com `menciona_ticker`; somente então carrega o texto dos candidatos do repositório.
- `ColetorFontesMapa` mantém a seleção de documentos pelo catálogo (ordem/cap atuais) e lê o texto do ticker do repositório; não usa FTS para ordenar documentos.
- `IndiceLexical` e `recuperar_evidencias` continuam em memória sobre as fontes coletadas/triadas e truncadas. Alternativa descartada: consultar o FTS global para evidências; traria trechos fora do conjunto triado, alterando orçamentos, rastreabilidade e o contrato de proveniência do mapa.
- Sem índice ativo, fonte legada ou falha na consulta, a coleta usa a varredura legada e registra a falha, sem interromper a geração. A validação de equivalência da importação compara, para tickers representativos, candidatos encontrados pelo índice (com validação exata) contra a varredura legada no corpus importado, mitigando diferenças de tokenização.

### 10. Adaptação dos consumidores e cutover

- Os adaptadores concretos de texto, resumo, índice de notícias, hash, URL, `guidance` e inferências passam a ser gateados pela fonte ativa do domínio `documentos_noticias`: antes do cutover mantêm exatamente o comportamento legado; depois leem/gravam apenas SQLite, sem dual-write. `DocumentCatalog`, `NoticiasCatalog`, aquisição, resumo, dedup e painéis continuam com seus contratos, apenas trocando a fonte.
- O filtro substring/regex das árvores continua usando o mesmo `ConsultaBusca`; apenas os textos passam a ser lidos do repositório persistido, sem carregar/mergear shards JSON inteiros.
- `flowscope persistencia migrar-documentos-noticias` segue o contrato das etapas anteriores: importar → validar → backup obrigatório → cutover, relatório JSON estruturado, reexecução idempotente e rollback explícito pelo backup. Nada é importado ou alterado no arranque.

## Risks / Trade-offs

- **Volume de textos e do índice FTS5** (banco/backup maiores, tempo de rebuild) → medir maior texto e volume antes do schema; importação em lotes, rebuild único após importação, sem truncar dados; rever limites da fundação apenas com medição documentada.
- **Reconciliação entre identidade por caminho, hash e substituição de arquivo** → manter texto/resumo no slot lógico (contrato vigente), versionar conteúdo separadamente e registrar `hash_origem` para diagnóstico; cenários cobrem substituição e dedup.
- **Divergência de tokenização entre FTS e `menciona_ticker`** (ex.: caractere Unicode colado ao ticker) → validação exata pós-FTS, fallback legado em falha e verificação de equivalência de candidatos na importação; teste com corpus representativo.
- **Resolver caminho do hit para nó da árvore** → reusar o mesmo cálculo de chave curta/seção; hits sem nó existente são omitidos; testes de consistência árvore × índice.
- **Mudanças de contrato em núcleo/MCP/chat/manifesto** → deltas de spec explícitos, paridade CLI/MCP/chat e teste do teto de tokens do manifesto; operação aditiva não altera `buscar`/`buscar_semantico`.
- **Ledgers legados sem hash/caminho resolvível** → vínculo nulo + identidade textual preservada + reporte na importação; v1 de `guidance` lido como determinístico.
- **Concorrência entre lote de resumos, pré-visualização e aquisição** → transações curtas, `BEGIN IMMEDIATE` com retry limitado, sem esperar lock/rede/parse dentro de transação; manter locks/estado existentes de resumo.
- **Regressão do comportamento offline/read-only do chat e mapa mental** → FTS e operação são somente leitura local; mapa mental mantém ausência de download/extração e fontes triadas.

## Migration Plan

1. Medir volume/maior texto do legado e matriz decimal (guidance/confiança); criar migrações das tabelas do domínio, projeção pesquisável e FTS5.
2. Implementar codecs, repositórios, portas, gate de fonte ativa, sincronização/rebuild do FTS e adaptadores para catálogos, stores, aquisição, dedup, `guidance` e inferências.
3. Implementar importadores legados pelo framework, verificações de equivalência (incluindo candidatos de notícias por ticker), gateway/cutover/rollback e CLI `persistencia migrar-documentos-noticias`; reconstruir/validar o FTS após importação.
4. Adaptar `NavegacaoCore`, `ArvoreConhecimento`, servidor MCP, CLI `nav`, manifesto/protocolo/fontes do chat e `NavegacaoCore` para `buscar_textual`; adaptar `ColetorNoticiasMapa`/`ColetorFontesMapa` ao pré-filtro lexical com fallback.
5. Atualizar consumidores/painéis e documentação (`docs/misc/persistence.md`, `docs/misc/datasources.md`, `CONTRIBUTING.md` quando citarem os stores), testes e verificação da alteração.
6. Rollback: `flowscope persistencia` restaura o backup verificado e volta `active_source='legacy'`; o índice FTS é derivado e pode ser reconstruído; nenhuma remoção de arquivo legado ocorre nesta etapa.
