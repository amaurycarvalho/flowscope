# Tasks

## 1. Modelo de seleção de colunas

- [x] 1.1 Criar `src/flowscope/application/fundamental/colunas.py` com colunas fixas/selecionáveis, cálculo de conteúdo não `N/A`, resolução de colunas efetivas e preferência por overrides; verificar com testes puros em `tests/test_application/test_fundamental_colunas.py`
- [x] 1.2 Cobrir ocultação padrão de colunas todas `N/A`, reexibição manual, ocultação manual, colunas fixas sempre visíveis, linhas vazias e round-trip da seleção em `tests/test_application/test_fundamental_colunas.py`

## 2. Diálogo de filtro de Fundamentos

- [x] 2.1 Adicionar ao diálogo a lista rolável de colunas selecionáveis com `Checkbutton`, excluindo `Ticker` e `Nome`, e expor a seleção no `Aplicar` sem alterar `Limpar`/`Cancelar`; verificar com testes de integração do diálogo em `tests/test_presentation/test_fundamental_filter_dialog.py`
- [x] 2.2 Passar ao diálogo as colunas visíveis efetivas ao abrir e armazenar a seleção aplicada como preferência em memória no `FilterActionsMixin`; verificar que a abertura recebe as colunas e que a seleção preserva overrides em `tests/test_presentation/test_fundamental_filter_dialog.py` e `tests/test_presentation/test_filtro_global_integration.py`

## 3. Visibilidade no painel e atualização global

- [x] 3.1 Adicionar `set_visible_columns` ao `FundamentalTablePanel` usando `displaycolumns` no Treeview rolável e aplicar o padrão automático no `update` quando não houver seleção explícita; verificar ocultação/reapresentação de colunas e manutenção de `Ticker`/`Nome` em `tests/test_presentation/test_fundamental_table.py`
- [x] 3.2 Integrar `app_actions` e `app.py` para calcular as colunas efetivas sobre os tickers ativos e aplicá-las antes de atualizar a tabela; verificar com testes de `_do_update` e aplicação de colunas em `tests/test_presentation/test_filtro_global_integration.py`
- [x] 3.3 Garantir que o CSV continue usando todas as colunas e que nenhuma preferência nova seja persistida em `config.json`; verificar com os testes existentes de CSV e preferências

## 4. Verificação da change

- [x] 4.1 Executar os testes relacionados (`pytest tests/test_application/test_fundamental_colunas.py tests/test_presentation/test_fundamental_filter_dialog.py tests/test_presentation/test_fundamental_table.py tests/test_presentation/test_filtro_global_integration.py tests/test_presentation/test_preferences.py -q`) e verificar que passam
- [x] 4.2 Executar `make lint` e `make complexity` e verificar que passam sem erros

## Workflow follow-up

- Arquivar a change após os requisitos de revisão do projeto serem atendidos.
- Verificar o resultado arquivado.
