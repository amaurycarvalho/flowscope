# Proposal

## Why

A seleção de linhas no Listbox da watchlist é usada hoje como um filtro global de exibição, mas o mecanismo é pouco descoberto, exige marcar e desmarcar manualmente dezenas de tickers e se confunde com a seleção de linha usada na Análise do Ticker. Ao mesmo tempo, a sub-aba Fundamentos possui 34 colunas que permitem critérios de seleção muito mais expressivos do que uma seleção manual.

Esta change substitui o filtro por seleção do Listbox por um filtro declarativo de regras sobre as colunas de Fundamentos. O novo filtro atua como filtro global de exibição para todas as sub-abas com recorte por ticker, preserva a watchlist completa para carga, edição e salvamento e mantém a Análise do Ticker estável quando a linha do ticker apresentado é escondida pelo filtro.

## What Changes

- Remover o filtro por seleção do Listbox: selecionar linhas deixa de filtrar painéis, o contador baseado em seleção e os botões `Selecionar Todos` e `Desmarcar Todos` são removidos.
- Manter o Listbox exibindo todos os tickers da watchlist; a seleção passa a ser apenas visual e `get_tickers()` no modo visualização passa a devolver a watchlist completa.
- Adicionar o botão `Filtrar Fundamentos` no lugar de `Selecionar Todos`, na barra da watchlist, sempre visível e sujeito ao bloqueio de carregamento, usando `filter-clear.png` quando não há filtro ativo e `filter.png` quando há filtro ativo.
- Adicionar um diálogo modal de filtro com regras dinâmicas compostas por combo de coluna de Fundamentos, combo de operador, campo de valor e combo `E`/`OU` antes de cada regra, além de `Adicionar regra`, remoção por regra, `Limpar`, `Cancelar` e `Aplicar`.
- Aplicar as regras sobre os textos exibidos nas colunas de Fundamentos, com operadores `=`, `>`, `<`, `>=`, `<=`, `<>`, `Contém Texto`, `Não Contém Texto`, `Inicia Com Texto`, `Não Inicia Com Texto`, `Contém Lista`, `Não Contém Lista` e `RegEx`; a combinação é sequencial de cima para baixo, com o combo da primeira regra desabilitado/ignorado.
- Fazer o filtro resultante restringir os tickers ativos em todas as sub-abas com recorte por ticker: Fundamentos, VWAP, Quadrantes, Dominância do Pregão, Performance e Rede de Correlação.
- Na Performance, filtrar o payload pelos tickers ativos, recalcular benchmarks e default a partir dos tipos dos tickers ativos e manter o combo local `Exibir` aplicando depois.
- Preservar o ticker apresentado na Análise do Ticker quando a linha selecionada for escondida pelo filtro; trocar o ticker apenas por seleção de linha visível ou quando o ticker não existir mais nos dados.
- Atualizar o contador para `Exibindo M de N ativos` quando houver filtro ativo e `Tickers (N)` caso contrário.
- Fazer o CSV bruto da Análise Geral usar os tickers ativos e o CSV de Fundamentos copiar apenas as linhas visíveis filtradas.
- Manter carga, atualização de fundamentos e cálculo de performance sobre todos os tickers da watchlist; alterar filtro não dispara rede nem recálculo.
- Manter o filtro em memória durante a sessão, reaplicando-o em recargas/atualizações de fundamentos, sem persistência em `config.json`.
- Atualizar textos de orientação e specs afetadas; Notícias permanece global e o Chat AI continua usando a watchlist completa.

## Capabilities

### New Capabilities

- `fundamental-table-filter`: regras de filtro sobre colunas exibidas de Fundamentos, diálogo modal de configuração, combinação sequencial E/OU, operadores, validação, aplicação global aos tickers ativos, reaplicação em atualizações, estado vazio e composição com filtros locais.

### Modified Capabilities

- `gui-interface`: remoção do filtro por seleção e dos botões de seleção do Listbox; novo botão global na watchlist; contador baseado em filtro; Fundamentos, VWAP, Quadrantes e Rede de Correlação usando tickers ativos; orientações atualizadas.
- `ticker-view-mode`: Listbox sem semântica de filtro e sem controles de seleção total; `get_tickers()` no modo visualização devolve a watchlist completa; transição edição→visualização sem preservação de seleção.
- `ui-polish`: contador após filtro, mensagens de estado vazio, remoção/ajuste do duplo clique como filtro e cobertura de tooltips para o novo botão e diálogo.
- `clipboard-export`: CSV bruto da Análise Geral restrito aos tickers ativos; CSV de Fundamentos restrito às linhas visíveis após o filtro.
- `performance-index-panel`: filtro global aplicado antes do benchmark e do filtro local `Exibir`; benchmarks e default derivados dos tickers ativos; remoção de referências à seleção do Listbox.
- `correlation-network-panel`: rede calculada sobre os tickers ativos da watchlist filtrada em vez dos tickers selecionados no Listbox.
- `ticker-analysis`: preservação do ticker apresentado quando a linha é escondida pelo filtro; fallback para primeira linha visível apenas quando o ticker deixa de existir nos dados.

## Impact

- Nova lógica pura de filtragem em `src/flowscope/application/fundamental/` e helper de filtragem de payload de performance em `src/flowscope/application/performance/`.
- Novo diálogo de filtro em `src/flowscope/presentation/gui/charts/` e alterações em `ticker_list.py`, `fundamental_table.py`, `app_wiring.py`, `app_tab_actions.py`, `app_actions.py`, `app_csv.py`, `app_tabs.py`, `app_tab_layout.py` e no fluxo de apresentação da carga.
- Remoção de estado e callbacks ligados à seleção múltipla do Listbox; ajuste de `get_tickers()` e do salvamento da watchlist para sempre preservar a lista completa.
- Testes headless para regras/avaliação/filtragem de performance e atualização dos testes de apresentação impactados; respeito ao teto de testes de UI com `DISPLAY`.
- Sem novas dependências, sem migração de dados persistidos e sem alteração de CLI/MCP.
