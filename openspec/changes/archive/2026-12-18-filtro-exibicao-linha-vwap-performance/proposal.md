# Proposal

## Why

As sub-abas VWAP e Performance exibem todos os tickers elegíveis simultaneamente, dificultando isolar quem está do lado comprador (acima da linha de referência) ou vendedor (abaixo). Um filtro de exibição por sub-aba permite reduzir o ruído visual sem alterar a seleção global de tickers nem os cálculos.

## What Changes

- Adicionar à sub-aba VWAP um combobox de exibição com as opções `Todos`, `Acima da linha` e `Abaixo da linha`, classificando cada ticker pelo desvio percentual do último preço em relação ao VWAP do período (`last_prices_pct > 0` ou `< 0`).
- Adicionar à sub-aba Performance um combobox de exibição com as mesmas opções, classificando cada ticker pelo excesso de retorno vs índice (`excess_pp > 0` ou `< 0`) após a elegibilidade do benchmark selecionado.
- Manter os filtros independentes entre si: cada painel guarda sua própria seleção, o Listbox e a outra sub-aba não são afetados, e a seleção é preservada em memória entre atualizações enquanto válida, com default `Todos`.
- Tickers exatamente sobre a linha (`0`) não aparecem em `Acima da linha` nem em `Abaixo da linha`; aparecem apenas em `Todos`.
- Quando o filtro não deixa nenhum ticker, exibir mensagem específica da direção (`Nenhum ticker acima da linha.` ou `Nenhum ticker abaixo da linha.`), mantendo o combobox ativo.
- Atualizar a orientação das sub-abas VWAP e Performance para mencionar o filtro de exibição.
- Sem alterações em cálculo, cache, snapshot, CLI/headless, combos globais de período/amostragem ou seleção de tickers.

## Capabilities

### New Capabilities

### Modified Capabilities

- `gui-interface`: adiciona o filtro de exibição na sub-aba VWAP, ajusta o cenário de exibição de todos os tickers para o default `Todos`, esclarece que o novo combobox é filtro de exibição e não de seleção de tickers, e atualiza a mensagem de estado vazio e a orientação da sub-aba.
- `performance-index-panel`: adiciona o filtro de exibição na sub-aba Performance, define sua interação com o benchmark e a elegibilidade, atualiza o estado vazio e a orientação da sub-aba.

## Impact

- `src/flowscope/presentation/gui/charts/vwap_hist.py`: barra de controles e filtro de exibição no gráfico VWAP.
- `src/flowscope/presentation/gui/charts/performance_panel.py`: segundo combobox no painel Performance e filtragem no redesenho.
- `src/flowscope/presentation/gui/app_tabs.py`: textos de orientação das sub-abas VWAP e Performance.
- Testes de apresentação de VWAP e Performance (incluindo montagens headless via `__new__`).
- Sem mudança de contrato de dados, domínio, aplicação ou infraestrutura. A regra genérica de mensagem de vazio de `ui-polish` permanece aplicável ao filtro do Listbox.
