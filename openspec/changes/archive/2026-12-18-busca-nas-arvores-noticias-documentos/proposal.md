# Proposal

## Why

As árvores das sub-abas "Notícias" e "Documentos" podem acumular muitos itens, e localizar um artigo ou documento pelo título, resumo ou texto exige expandir e inspecionar manualmente cada ramo. Uma busca sob demanda na própria árvore reduz esse esforço sem sair da sub-aba e sem acionar rede ou extração de documentos.

## What Changes

- Adicionar às barras de controles de "Notícias" e "Documentos", alinhado à direita e após "Resumir pendentes", um campo de busca com checkbox `Regex` (default falso) e botão de busca com o ícone `edit-find.png`, sem botão de limpeza; esvaziar completamente o campo de texto limpa o filtro e restaura a árvore.
- Executar a busca somente ao pressionar o botão de busca; digitação e alteração do checkbox não filtram a árvore, exceto esvaziar o campo por completo, que limpa o filtro.
- Validar a consulta antes de buscar: campo vazio é bloqueado em ambos os modos; sem regex, exigir no mínimo 3 caracteres contando espaços e buscar de forma case-insensitive; com regex, validar a expressão e protegê-la contra padrões catastróficos/timeout.
- Filtrar as árvores de "Notícias" e "Documentos" pelos rótulos dos nós e folhas, pelos resumos curto e longo e pelos textos extraídos já disponíveis no cache local, sem baixar nem extrair conteúdo durante a busca.
- Exibir apenas as folhas correspondentes e os ancestrais necessários como caminho; quando o rótulo de um nó de agrupamento corresponder, manter seus descendentes visíveis. Sem resultados, exibir estado informativo.
- Executar a leitura dos textos em cache e o casamento fora da thread do Tk, descartando buscas obsoletas e aplicando o filtro na thread da interface; preservar seleção/preview quando o item continuar visível e restaurar a árvore completa ao esvaziar o campo de busca.
- Atualizar os textos de orientação das sub-abas "Notícias" e "Documentos" para mencionar os controles e o comportamento da busca.

## Capabilities

### New Capabilities

Nenhuma nova capability.

### Modified Capabilities

- `noticias-panel`: inclui a busca na árvore de notícias, validação da consulta, filtragem por rótulos/resumos/texto extraído em cache, estado sem resultados e restauração da árvore.
- `documentos-ticker-panel`: inclui a busca em toda a árvore de documentos (Documentos, Guidance, Direitos e obrigações e títulos), com a mesma validação, filtragem em cache, preservação de seleção e restauração.
- `gui-interface`: define o cluster de busca alinhado à direita nas duas sub-abas, checkbox `Regex`, botão `edit-find.png`, limpeza ao esvaziar o campo e orientação atualizada.

## Impact

- Painéis e widgets: `noticias_panel.py`, `document_panel_build_mixin.py`, `document_tree_view.py`, `noticias_tree_view.py`, `document_flow_mixin.py` e `app_tabs.py`.
- Nova lógica headless compartilhada de validação/casamento/filtro e job de busca em segundo plano, reutilizando `BuscaRegex` e `BackgroundManager`.
- Specs: `noticias-panel`, `documentos-ticker-panel` e `gui-interface`.
- Testes headless de validação, filtragem, cache de texto, restauração, isolamento entre painéis e textos de orientação; o orçamento de testes de UI deve permanecer em `142`.
