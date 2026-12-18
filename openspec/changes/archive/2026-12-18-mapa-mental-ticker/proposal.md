# Proposal

## Why

O FlowScope já mantém documentos e notícias em cache, resumos e uma árvore de conhecimento navegável, mas não possui uma representação persistente, estruturada e rastreável do conhecimento construído sobre um ticker. Esta change adiciona um mapa mental investigativo por ticker, gerado manualmente com apoio de três analistas de IA, persistido em cache e navegável na GUI, no Chat AI e pelo servidor MCP.

## What Changes

- Nova sub-aba **"Mapa Mental"** na aba "Análise do Ticker", posicionada após "Documentos", com toolbar própria:
  - botão `Atualizar mapa`, habilitado somente com IA ativa e fora de execução;
  - botão `Copiar mapa`, que copia o mapa em cache como Markdown;
  - reuso do seletor de modelo e do botão de configuração de IA já existentes em Documentos;
  - treeview única com o ticker como raiz, rolagem horizontal, largura automática e painel lateral de detalhes em Markdown; clicar em um nó exibe o Markdown do nó e de todos os descendentes.
- Geração e atualização **manuais**: pelo botão `Atualizar mapa` e, ao final do botão `Atualizar todos os documentos` da watchlist, para os tickers do lote quando a IA estiver configurada. Sem item no treeview de Documentos, sem duplo clique e sem vínculo com o botão `Resumir pendentes`.
- Estado vazio da sub-aba com orientação de como gerar o mapa quando ainda não existe cache.
- Cache JSON por ticker em `~/.cache/flowscope/mind-maps/<TICKER>.json`, com versão de schema, versão de prompt, modelo, datas, hashes das fontes processadas, mapa consolidado, relações e evidências.
- Pipeline investigativo com três analistas (Questionador, Respondedor e Consolidador), incremental e limitado, usando documentos do ticker e notícias relacionadas (pré-filtro determinístico por ticker + triagem LLM cacheada por hash do item), processado em lotes de fontes e perguntas com proteção contra truncamento da consolidação.
- Integração de técnicas causais (RCA, 5 Whys, Ishikawa) e da estrutura A3 ao raciocínio e às relações do mapa, sem ramo A3 obrigatório.
- Estrutura do mapa organizada em agrupamentos (Empresa e contexto, Fatos relevantes, Fatos acessórios, Oportunidades, Riscos e ameaças, Relações com entidades, Questões em aberto, Perspectivas futuras e Análise SWOT), com relações transversais e classificação epistemológica (fato, declaração, interpretação, inferência, hipótese, expectativa).
- Novo ramo somente-leitura `/mapa-mental` na árvore de conhecimento do Chat AI.
- Disponibilização do mesmo ramo ao servidor MCP pelas tools `nav_*` existentes, sem novas tools.
- Mudanças de configuração de IA não alteram o cache; o mapa só é atualizado por decisão explícita do usuário.

## Capabilities

### New Capabilities

- `mapa-mental-ticker`: pipeline de três analistas, estrutura e classificação do mapa mental, cache incremental rastreável, interface da sub-aba "Mapa Mental", fontes do ticker, cópia em Markdown e regras de atualização manual.

### Modified Capabilities

- `gui-interface`: nova sub-aba "Mapa Mental" na "Análise do Ticker", após "Documentos", com orientação, restauração de sub-aba, troca de ticker e tratamento do botão global de cópia.
- `llm-chat-tree`: novo ramo `/mapa-mental` somente-leitura, manifesto e assinatura de estado sensíveis ao cache do mapa.
- `mcp-server`: disponibilização do ramo `/mapa-mental` pelas tools `nav_*` existentes, a partir da árvore compartilhada.

## Impact

- **Domínio e aplicação**: novas entidades/modelos do mapa, prompts e parsers dos três analistas, casos de uso de geração/atualização incremental, serialização Markdown, coleta de fontes do ticker e porta de persistência.
- **Infraestrutura**: store JSON atômico com lock para `mind-maps/<TICKER>.json`; leitura dos catálogos, resumos e textos de documentos e notícias; triagem de notícias cacheada.
- **Apresentação**: novo `MindMapPanel` e `MindMapTreeView`; registro e wiring da sub-aba; integração com `BackgroundManager`; job de atualização com guarda de escopo do ticker.
- **Chat AI e MCP**: nova fonte `FonteMapaMental` plugada em `ChatPanel.montar_arvore` e em `cli.montar_core_navegacao`, atualização do manifesto/playbook e da assinatura de estado.
- **Dependências**: nenhuma nova dependência obrigatória; reutiliza `LLMPort`, `litellm` opcional e `BackgroundManager`.
- **Lote da watchlist**: o job de `Atualizar todos os documentos` ganha, ao final e somente com IA configurada, uma fase de geração/atualização incremental dos mapas mentais dos tickers do lote, com isolamento de falhas, progresso e resumo no desfecho.
- **Sem alteração direta**: `DocumentTreePanel`, `ResumosActionsMixin` e o fluxo de `Resumir pendentes` permanecem sem vínculo com o mapa mental.
- **Verificação**: `make lint`, `make complexity` e testes direcionados de domínio, aplicação, store, painel headless/wiring, árvore do chat e MCP, respeitando o orçamento de testes Tk.
