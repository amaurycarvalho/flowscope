# Tasks

## 1. Lógica pura de filtro

- [x] 1.1 Implementar o modelo de regras/filtro, validação, interpretação numérica/textual, operadores de conteúdo/lista/RegEx e combinação sequencial E/OU em `src/flowscope/application/fundamental/filtros.py`; verificar com `pytest tests/test_application/test_fundamental_filtros.py -q`
- [x] 1.2 Cobrir em `tests/test_application/test_fundamental_filtros.py` os operadores `=`, `>`, `<`, `>=`, `<=`, `<>`, texto/lista/RegEx, `N/A`, formato pt-BR com `%`/`x`/`d`/`R$`/`mi`/`bi`, validação de regra incompleta/RegEx inválida, preservação de ordem e ausência de mutação dos dados; verificar com `pytest tests/test_application/test_fundamental_filtros.py -q`
- [x] 1.3 Cobrir a avaliação sequencial com testes explícitos para `R1 E R2 OU R3` e `R1 OU R2 E R3`, incluindo conector da primeira regra desabilitado/ignorado; verificar com `pytest tests/test_application/test_fundamental_filtros.py -q`

## 2. Filtragem do payload de Performance

- [x] 2.1 Implementar helper puro na camada `application/performance` para restringir payload de performance aos tickers ativos, filtrando `ticker_types` e `results[benchmark]["tickers"]` e recalculando `benchmarks`/`default` com os tipos ativos; verificar com testes headless em `tests/test_application/`
- [x] 2.2 Cobrir cenários só FIIs (apenas IFIX/default IFIX), só ações (IBOV/IDIV/default IBOV), mistura, tickers sem dados de performance, conjunto ativo vazio e preservação de `index_available`/`return_basis`; verificar com `pytest` dos testes adicionados

## 3. Watchlist e Listbox sem filtro por seleção

- [x] 3.1 Remover do `TickerList` os botões `Selecionar Todos`/`Desmarcar Todos`, os métodos de seleção total e o snapshot de seleção edit→view; fazer `get_tickers()` no modo visualização retornar todos os tickers, `_save()` salvar a lista completa e a seleção visual não acionar filtro nem flash `Filtro aplicado!`; verificar com `pytest tests/test_presentation/test_ticker_list.py -q`
- [x] 3.2 Remover o encadeamento de `on_change` baseado em seleção do Listbox em `app_wiring.py`/controller quando aplicável, mantendo recarga por edição via `on_data_needed`/`on_content_changed`; verificar com os testes de `test_carga_principal.py`, `test_controller.py` e `test_fundamental_evolution_integration.py` atualizados
- [x] 3.3 Adicionar o botão `Filtrar Fundamentos` com `filter.png`, tooltip e posição no lugar do antigo `Selecionar Todos` na barra da watchlist, sempre visível e incluído em `all_buttons()`; verificar com testes de `test_ticker_list.py`/`test_app_wiring.py` e conferir bloqueio/restauração junto aos demais botões

## 4. Diálogo modal de filtro

- [x] 4.1 Implementar `src/flowscope/presentation/gui/charts/fundamental_filter_dialog.py` com linhas dinâmicas de regra (coluna, operador, valor, conector `E`/`OU`, remoção), combo da primeira regra desabilitado/ignorado, `Adicionar regra`, `Limpar`, `Cancelar`, `Aplicar` e tooltips; verificar com testes headless da lógica de formulário/validação e testes Tk mínimos dentro do teto de `tests/architecture/test_ui_test_budget.py`
- [x] 4.2 Integrar a abertura/fechamento do diálogo ao botão da watchlist e ao estado de filtro do host, restaurando regras aplicadas ao reabrir, descartando alterações em `Cancelar`, limpando formulário em `Limpar` e validando antes de `Aplicar`; verificar com testes de wiring/estado do diálogo e execução de `pytest tests/architecture/test_ui_test_budget.py -q`

## 5. Integração global nas sub-abas, Fundamentos e CSV

- [x] 5.1 Implementar no host da GUI o estado `_filtro_fundamental` e `_tickers_ativos()` (watchlist completa sem regras; subconjunto ordenado que satisfaz as regras com regras), reaplicando o filtro em `_do_update()`/`_update_especial()` para Fundamentos, VWAP, Quadrantes, Dominância, Rede de Correlação e Performance; verificar com testes headless de estado/atualização dos painéis
- [x] 5.2 Aplicar o payload filtrado de Performance e atualizar o contador (`Tickers (N)` vs `Exibindo M de N ativos`) quando o filtro é aplicado, alterado, limpo ou os dados são atualizados; verificar com testes de integração de Performance e contador
- [x] 5.3 Preservar o ticker apresentado na Análise do Ticker quando o filtro esconder sua linha, selecionar apenas linhas visíveis e só trocar para primeira linha visível/`None` quando o ticker deixar de existir nos dados; verificar com `pytest tests/test_presentation/test_fundamental_table.py -q` e testes de integração da Análise do Ticker atualizados
- [x] 5.4 Exibir `Nenhum ticker corresponde ao filtro.` na tabela de Fundamentos quando o conjunto ativo for vazio e manter estados vazios existentes nas demais sub-abas; verificar com testes de apresentação de Fundamentos e dos painéis impactados
- [x] 5.5 Atualizar `FundamentalTablePanel` para receber dados já filtrados, manter seleção espelhada/duplo clique em linhas visíveis e exibir estado vazio sem alterar o grid congelado; verificar com `pytest tests/test_presentation/test_fundamental_table.py -q`
- [x] 5.6 Restringir `_build_raw_csv` aos tickers ativos da Análise Geral e `_build_fundamental_csv` às linhas visíveis filtradas, sem fallback de primeiro ticker quando o conjunto ativo for vazio; verificar com `pytest tests/test_presentation/test_app_csv.py -q`
- [x] 5.7 Atualizar textos de orientação em `app_tabs.py` para mencionar o filtro global em Fundamentos, VWAP, Performance e Rede de Correlação, preservando os filtros locais; verificar com os testes de orientação impactados (`test_vwap_hist.py`, `test_performance_integration.py`, `test_fundamental_table.py`, `test_correlation_network_integration.py`)
- [x] 5.8 Atualizar testes de integração das sub-abas para afirmar que o filtro global restringe VWAP, Quadrantes, Dominância, Performance e Rede de Correlação e que a carga/cálculo continuam usando a watchlist completa; verificar com os testes impactados de apresentação/controller

## 6. Verificação integrada

- [x] 6.1 Executar `make lint` e verificar saída sem erros ou warnings
- [x] 6.2 Executar `make complexity` e verificar thresholds CC <= 10 e MI >= 30 (sem warnings bloqueantes)
- [x] 6.3 Executar os testes relacionados/impactados da mudança (aplicação, apresentação e arquitetura de teto de UI) e corrigir falhas; verificar com `pytest` dos arquivos alterados/adicionados

## 7. Ajustes complementares

- [x] 7.1 Adicionar `Inicia Com Texto` e `Não Inicia Com Texto` ao combo de operadores e à avaliação do filtro, sem diferenciar maiúsculas/minúsculas, com testes unitários e de formulário; verificar com `pytest tests/test_application/test_fundamental_filtros.py tests/test_presentation/test_fundamental_filter_dialog.py -q`
- [x] 7.2 Alternar o ícone do botão `Filtrar Fundamentos` entre `filter-clear.png` (sem filtro ativo) e `filter.png` (com filtro ativo) ao aplicar/limpar o filtro; verificar com testes de `test_ticker_list.py` e `test_filtro_global_integration.py`
- [x] 7.3 Executar `make lint`, `make complexity` e os testes impactados (`aplicação`, `apresentação` e `arquitetura`)

## Workflow follow-up

- Execução manual opcional do usuário: `make test` e/ou `make quality-gate` caso deseje validação completa por precaução; não executar automaticamente sem autorização explícita.
- Arquivar a change após a implementação e revisão atenderem aos requisitos do projeto.
- Commit e push somente quando explicitamente solicitados pelo usuário.
