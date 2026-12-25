# Proposal

**Proposta inicial — Etapa 6.** Depende das etapas 1–5; será detalhada depois da consolidação de documentos/notícias e dos motores analíticos.

## Why

O mapa mental e as avaliações qualitativas de IA são persistidos em JSON por ticker, enquanto o Chat AI precisa recuperar ativos, empresas, documentos, notícias, eventos, evidências e resultados analíticos de forma contextual. É necessário um modelo de conhecimento consultável que preserve a distinção entre informação extraída, interpretação, hipótese e conclusão, sem transformar o SQLite em mecanismo de inferência e sem incluir o `llm-chat-rag`.

## What Changes

- Migrar o máximo disponível do legado de mapa mental (`mind-maps/*.json`), avaliações qualitativas e relacionamentos/evidências existentes, preservando valores, versões e proveniência sem recalcular conclusões.
- Modelar o mapa mental como payload versionado associado a vínculos/evidências consultáveis (ativos, empresas, documentos, notícias, eventos, resultados), com classificação explícita da origem das afirmações e histórico de conclusões.
- Integrar o mapa mental e o Chat AI aos repositórios persistidos, mantendo o comportamento existente de navegação. O índice FTS5 permanece restrito aos escopos `/documentos` e `/noticias` e continua servindo ao pré-filtro de notícias do mapa mental, sem novo índice para o mapa nem novo escopo de `buscar_textual`.
- Manter o SQLite como fonte de dados/evidências: os agentes continuam responsáveis pela análise; não adicionar inferência, embeddings, banco vetorial ou qualquer item de `llm-chat-rag`.
- Adaptar os construtores/apresentação do mapa mental, contexto do Chat AI e specs relacionadas, atualizando a documentação de proveniência/evidência em `docs/misc/persistence.md`.

## Capabilities

### New Capabilities

- `persistencia-mapa-mental-chat`: persistência de mapas mentais, evidências, relacionamentos e conclusões versionadas, com consumo pelo mapa mental e pelo Chat AI via repositórios e busca lexical.

### Modified Capabilities

- `mapa-mental-ticker`: a persistência do mapa passa a selecionar o store JSON legado ou o repositório SQLite pela fonte ativa do domínio `mapa_mental`, sem alterar o comportamento de geração, apresentação ou cópia.
- `llm-chat-tree`: o ramo `/mapa-mental` e a assinatura de estado passam a ler a fonte ativa do mapa mental, usando tokens de estado determinísticos quando a fonte for SQLite, sem mudar o protocolo de navegação.
- `llm-chat-context` e `noticias-chat-context` não exigem delta: seus contratos já são compatíveis e não fixam persistência em JSON do mapa mental ou das avaliações qualitativas.
- Nenhuma spec existente fixa persistência em JSON das avaliações qualitativas; a persistência delas fica definida na nova capability.

## Impact

- Depende das etapas 1–5 concluídas e validadas.
- Novas tabelas, repositórios, codecs e importadores; mapa mental e Chat AI passam a ler do banco e do FTS5.
- Proveniência e distinção fato/interpretação/hipótese/conclusão permanecem explícitas no modelo e na apresentação.
- `llm-chat-rag` continua fora desta iniciativa e será tratada em change específica futura.
