# Proposal

## Why

A tabela de Fundamentos exibe todas as 34 colunas mesmo quando parte delas está inteiramente preenchida com `N/A`, o que gera ruído visual e exige rolagem horizontal para colunas sem informação útil. Além disso, o diálogo `Filtrar Fundamentos` só permite definir regras de filtro, sem controle sobre quais colunas da tabela ficam visíveis.

## What Changes

- O diálogo `Filtrar Fundamentos` passa a listar as colunas selecionáveis da tabela e permite marcar ou desmarcar quais colunas ficam visíveis no grid de Fundamentos.
- As colunas `Ticker` e `Nome` ficam de fora da lista de seleção e permanecem sempre visíveis, coerentes com o congelamento à esquerda.
- Por padrão, colunas cujo conteúdo é `N/A` em todas as linhas exibidas são ocultadas automaticamente; o usuário pode reexibi-las (ou ocultar colunas com conteúdo) pelo diálogo.
- As escolhas do usuário são mantidas como ajustes sobre o padrão automático: ao aplicar apenas regras de filtro sem alterar colunas, o comportamento automático continua valendo para novas cargas; ao marcar explicitamente uma coluna `N/A` ou desmarcar uma coluna com conteúdo, a decisão é preservada.
- A seleção de colunas vale apenas para a exibição no grid; a cópia CSV continua exportando todas as colunas.
- O estado de seleção de colunas permanece em memória, sem persistência em `config.json`, seguindo o mesmo critério do filtro global.

## Capabilities

### New Capabilities

(nenhuma)

### Modified Capabilities

- `fundamental-table-filter`: o diálogo de filtro passa a incluir a seleção de colunas visíveis, com ocultação automática por padrão de colunas inteiramente `N/A` e reexibição sob demanda.
- `gui-interface`: a tabela fundamentalista exibe Ticker e Nome sempre visíveis e, entre as demais colunas, apenas as selecionadas/resolvidas pelo padrão automático, preservando a ordem das colunas.

## Impact

- Código afetado: novo modelo de seleção em `src/flowscope/application/fundamental/colunas.py`; integração em `app_filter_actions.py`, `app_actions.py` e `app.py`; seletor no diálogo em `fundamental_filter_dialog.py`; aplicação das colunas visíveis em `fundamental_table.py`; testes de aplicação e apresentação correspondentes.
- Sem novas dependências, sem alteração do CSV e sem novas chaves de preferência.
- Mudança de comportamento visível: a tabela de Fundamentos inicia com colunas totalmente `N/A` ocultas, e o usuário pode controlar a visibilidade das colunas pelo botão `Filtrar Fundamentos`.
