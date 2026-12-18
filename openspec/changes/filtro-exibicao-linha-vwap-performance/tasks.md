# Tasks

## 1. Helper de filtro de linha

- [ ] 1.1 Criar `src/flowscope/presentation/gui/charts/line_filter.py` com as opções `Todos`, `Acima da linha` e `Abaixo da linha`, as mensagens direcionais de vazio e um predicado estrito (`> 0` acima, `< 0` abaixo, `0` fora de ambos); verificar com os testes unitários do grupo 1.2
- [ ] 1.2 Criar `tests/test_presentation/test_line_filter.py` cobrindo valor positivo, negativo e zero; verificar executando `pytest tests/test_presentation/test_line_filter.py`

## 2. Filtro de exibição na sub-aba VWAP

- [ ] 2.1 Adicionar em `VWAPHistChart` a barra de controles no topo com label `Exibir:`, combobox readonly com as três opções, default `Todos` e estado desabilitado quando não há dados; verificar com testes de widget/estado do combobox
- [ ] 2.2 Filtrar `DadosVwap` por `last_prices_pct` antes de `compute_violin_shapes`, posições X, limites do eixo Y e estado de hover, preservando `Todos` sem filtro e a seleção corrente quando válida em `update`; verificar com testes headless em `tests/test_presentation/test_vwap_hist.py` (contagem de tickers/violinos, hover e limites)
- [ ] 2.3 Implementar no VWAP as mensagens direcionais `Nenhum ticker acima da linha.` / `Nenhum ticker abaixo da linha.` quando o filtro zera o resultado, mantendo `Sem dados` sem dados e o combobox ativo; verificar com testes headless de estado vazio
- [ ] 2.4 Atualizar o helper headless `_headless_chart()` e os testes existentes de `test_vwap_hist.py` para os novos atributos e cobrir independência do Listbox/Performance e preservação do filtro; verificar executando `pytest tests/test_presentation/test_vwap_hist.py`

## 3. Filtro de exibição na sub-aba Performance

- [ ] 3.1 Adicionar em `PerformancePanel` o segundo combobox `Exibir:` na barra de controles existente, readonly, default `Todos`, com handler que apenas atualiza o estado e redesenha; verificar com testes de combobox no padrão de `tests/test_presentation/test_performance_panel.py`
- [ ] 3.2 Aplicar o filtro em `PerformanceFigure` sobre os tickers já elegíveis do benchmark, por sinal de `excess_pp`, antes de montar barras, hover e limites, mantendo tickers com excesso zero apenas em `Todos`; verificar com testes de figura para `Acima`/`Abaixo`/`Todos` e zero
- [ ] 3.3 Implementar em `PerformanceFigure` as mensagens direcionais de vazio distintas de `MENSAGEM_SEM_DADOS`, `MENSAGEM_SEM_ELEGIVEIS` e `MENSAGEM_BENCHMARK_INDISPONIVEL`; verificar com testes de estado vazio
- [ ] 3.4 Preservar o filtro selecionado ao trocar o benchmark e ao recalcular, mantendo o filtro independente do benchmark, do Listbox e do VWAP; verificar com testes em `test_performance_panel.py` e `test_performance_integration.py` e executando `pytest tests/test_presentation/test_performance_panel.py tests/test_presentation/test_performance_integration.py`

## 4. Textos de orientação

- [ ] 4.1 Atualizar em `src/flowscope/presentation/gui/app_tabs.py` a orientação das sub-abas VWAP e Performance para mencionar o filtro `Todos`/`Acima da linha`/`Abaixo da linha` e o critério de cada linha (último preço vs VWAP; excesso vs índice), incluindo que empate na linha aparece apenas em `Todos`; verificar com testes de `TAB_CONTENT` aplicáveis em `tests/test_presentation/` e `tests/test_application/test_chat_conhecimento.py`

## 5. Verificação da change

- [ ] 5.1 Executar os testes impactados da apresentação (`pytest tests/test_presentation/test_line_filter.py tests/test_presentation/test_vwap_hist.py tests/test_presentation/test_performance_panel.py tests/test_presentation/test_performance_integration.py`) e corrigir falhas
- [ ] 5.2 Executar `make lint` e `make complexity` e corrigir eventuais problemas introduzidos pela change

## Workflow follow-up

- Validar a change com `openspec validate filtro-exibicao-linha-vwap-performance --strict`.
- Smoke manual opcional na GUI: alternar os filtros nas sub-abas VWAP e Performance, conferir estado vazio direcional e independência entre os combos.
- Arquivar a change após a revisão e aprovação do projeto.
