# Tasks

## 1. Estrutura declarativa e textos das abas

- [x] 1.1 Atualizar `src/flowscope/presentation/gui/app_tabs.py` com a hierarquia de "Análise do Ticker" (Evolução, Documentos, Mapa Mental), a ordem interna de Evolução (Fundamentos, Dominância, Amplitude de Preço, Fluxo Financeiro) e os rótulos renomeados em `TAB_CONFIGS`/`ENABLED_TABS`, verificando as constantes e a ordem em `tests/test_presentation/test_fundamental_evolution_integration.py`
- [x] 1.2 Reindexar `TAB_CONTENT` para as folhas renomeadas (`("Análise do Ticker", "Fundamentos")` e `("Análise do Ticker", "Dominância")`), preservando os textos explicativos existentes, e verificar presença/conteúdo das orientações em `tests/test_presentation/test_fundamental_evolution_integration.py`

## 2. Hierarquia de notebooks e painéis

- [x] 2.1 Criar o `_evolution_notebook` em `src/flowscope/presentation/gui/app_tab_layout.py`, montar "Evolução" como primeira sub-aba de `_ticker_notebook` e registrar as quatro sub-abas internas com seus painéis (`FundamentalEvolutionPanel`, `DominanceTimelineChart`, `PriceRangePanel` e `FinancialFlowPanel`), verificando a árvore e a ordem em teste headless de `_build_ticker_tabs`
- [x] 2.2 Atualizar `src/flowscope/presentation/gui/app_layout.py` para vincular `<<NotebookTabChanged>>` também ao `_evolution_notebook` e mapear `_TICKER`/`_ticker_charts`/`_all_charts` pelas novas folhas, verificando que todos os painéis são alcançados pelo despacho de abas e de cópia de gráfico
- [x] 2.3 Ajustar `src/flowscope/presentation/gui/app_tab_actions.py` e `src/flowscope/presentation/gui/app_actions.py` para resolver a folha ativa quando "Evolução" estiver selecionada (com fallback para hosts sem `_evolution_notebook`) em `_current_tabs`, `_resolve_current_chart`, `_resolve_chart` e `_deve_atualizar`, verificando seleção/troca em "Evolução" e atualização do painel interno ativo

## 3. Persistência, compatibilidade e ações dependentes da aba ativa

- [x] 3.1 Atualizar `_restore_tabs` em `src/flowscope/presentation/gui/app_tab_layout.py` para restaurar folhas de primeiro nível e internas de "Evolução", incluindo o mapeamento legado ("Evolução dos Fundamentos" → "Fundamentos", "Evolução da Dominância" → "Dominância", "Amplitude de Preço"/"Fluxo Financeiro" → folha em "Evolução") e fallback sem erro para abas inexistentes, verificando cada cenário em testes de apresentação
- [x] 3.2 Atualizar os gatilhos dependentes da aba ativa (`_atualizar_evolucao_se_visivel` em `app_actions.py`, `_show_summary` em `app_tab_actions.py`, estado do botão de cópia e cópia CSV) para usar a folha resolvida, verificando "Evolução → Fundamentos" e "Evolução → Fluxo Financeiro" em `tests/test_presentation/test_fundamental_evolution_integration.py` e `tests/test_presentation/test_app_csv.py`
- [x] 3.3 Atualizar os testes de apresentação restantes que enumeram sub-abas, mapeiam painéis ou dependem dos nomes antigos (`test_button_state.py`, `test_document_tree_panel.py`, `test_mapa_mental_panel.py`, `test_chat_integration.py`, `test_startup_gate.py`, entre outros impactados), verificando `pytest` dos arquivos alterados
- [x] 3.4 Atualizar a documentação de usuário (`README.md`, `docs/PRD.md`, `docs/misc/panels.md`, `docs/misc/indicators.md`) para a hierarquia e os rótulos novos, verificando que não restam referências ativas a "Evolução dos Fundamentos" e "Evolução da Dominância" como rótulos de sub-aba

## 4. Verificação de integração e qualidade

- [x] 4.1 Executar os testes direcionados de apresentação impactados (`pytest tests/test_presentation/test_fundamental_evolution_integration.py tests/test_presentation/test_button_state.py tests/test_presentation/test_app_csv.py tests/test_presentation/test_document_tree_panel.py tests/test_presentation/test_mapa_mental_panel.py`) e corrigir regressões
- [x] 4.2 Executar `make lint`, `make complexity` e `openspec validate reorganizar-evolucao-ticker` e corrigir os alertas introduzidos pela mudança
