# Tasks

## 1. Nome de exibição e sugestão de salvamento

- [x] 1.1 Criar no `WatchlistTitleMixin` uma consulta única do nome de exibição da lista atual (nome-base do arquivo, `<ÍNDICE>.txt` ou `Nova lista.txt`) e usá-la também na composição do título; verificar com testes headless em `tests/test_presentation/test_window_title.py` cobrindo arquivo carregado, índice e lista sem arquivo.
- [x] 1.2 Expor o nome atual ao `TickerList` por callback/provider e passar `initialfile` em `asksaveasfilename`, mantendo `initialdir` e `defaultextension=".txt"`; verificar em `tests/test_presentation/test_ticker_list.py` capturando os kwargs do diálogo para arquivo carregado, lista de índice e `Nova lista.txt`.
- [x] 1.3 Atualizar os testes de título para o cenário pós-"Novo" (`Nova lista.txt` sem asterisco) e garantir que os cenários existentes de carregar/salvar/índice permaneçam verdes com `.venv/bin/python3 -m pytest tests/test_presentation/test_window_title.py tests/test_presentation/test_ticker_list.py -q`.

## 2. Botão Novo e criação de lista

- [x] 2.1 Adicionar o botão "Novo" em `TickerList._build_toolbar()` antes de `_btn_load`, com ícone `document-new.png`, tooltip e inclusão em `all_buttons()`; verificar ordem, tooltip e desabilitação/restauração no loading state nos testes de `tests/test_presentation/test_ticker_list.py` (reutilizando classes gated existentes).
- [x] 2.2 Implementar a detecção de edição pendente no `TickerList` comparando o texto normalizado do editor com o snapshot atual e adicionar o callback de criação de nova lista orquestrado pelo app; verificar com testes headless que texto igual não marca pendência, texto diferente marca e o cancelamento do diálogo não altera estado.
- [x] 2.3 Implementar a operação de nova lista: limpar listbox/editor/snapshot, entrar em modo de edição, focar o campo de texto no início e sinalizar a transição; no app, após confirmação, limpar `_watchlist_file`, `_index_name`, `_watchlist_dirty` e `last_ticker_file` persistido, salvar preferências e atualizar o título para `Nova lista.txt`; verificar com testes headless de título/preferências e teste de UI na classe gated existente para foco/modo, sem criar arquivo em disco.
- [x] 2.4 Cobrir a confirmação de descarte com `messagebox.askyesno` (confirmado e cancelado) e a atualização de `config.json` em `tests/test_presentation/test_window_title.py`, `tests/test_presentation/test_preferences.py` e `tests/test_presentation/test_ticker_list.py`; verificar com `.venv/bin/python3 -m pytest tests/test_presentation/test_window_title.py tests/test_presentation/test_preferences.py tests/test_presentation/test_ticker_list.py -q`.

## 3. Trava do modo de edição e bloqueio de carga

- [x] 3.1 Adicionar transição notificada de entrada/saída do modo de edição no `TickerList`, acionada tanto pelo toggle "Editar" quanto pelo botão "Novo"; verificar com testes headless que a notificação ocorre nas duas entradas e na saída, mantendo o toggle de edição fora do bloqueio.
- [x] 3.2 Implementar snapshot próprio da trava de edição para desabilitar Novo, Abrir, Salvar, Filtrar Fundamentos, botões de índice, ações da watchlist, "Hoje" e "Carregar", preservando estados anteriores de controles desabilitados/ocultos; verificar em `tests/test_presentation/test_button_state.py` com widgets fake e em `tests/test_presentation/test_ticker_list.py` para os botões do widget.
- [x] 3.3 Integrar a trava de edição com `disable_all_buttons()`/`restore_all_buttons()` do loading state, reaplicando a trava após restauração de carga e sem reabilitar controles travados ao sair da edição; verificar com testes headless de idempotência e sobreposição lógica em `tests/test_presentation/test_button_state.py`.
- [x] 3.4 Bloquear os caminhos alternativos de carga durante a edição (`F5`/`_on_load_data`, `Enter` no DateEntry e recarga automática por período/amostragem) e liberar a trava antes de `on_data_needed`/`on_content_changed` ao sair da edição; verificar com testes headless de guards em `tests/test_presentation/test_app_actions_calendar.py` ou novo módulo headless e com `.venv/bin/python3 -m pytest tests/test_presentation/test_button_state.py tests/test_presentation/test_ticker_list.py tests/test_presentation/test_app_actions_calendar.py -q`.

## 4. Integração e verificações

- [x] 4.1 Executar os testes relacionados à change com `.venv/bin/python3 -m pytest tests/test_presentation/test_window_title.py tests/test_presentation/test_ticker_list.py tests/test_presentation/test_preferences.py tests/test_presentation/test_button_state.py tests/test_presentation/test_app_actions_calendar.py tests/architecture/test_ui_test_budget.py -q` e confirmar que o orçamento de UI permanece em 142 testes e todos passam (ou são marcados como skip sem display quando aplicável).
- [x] 4.2 Executar `make lint` e `make complexity` e corrigir qualquer violação, garantindo CC <= 10 e MI >= 30 nos arquivos alterados.
- [x] 4.3 Revisar o diff final e confirmar que `src/flowscope/icons/document-new.png` (versão atual acordada) e os artefatos da change estão coerentes com as specs, sem alterações fora do escopo.

## Workflow follow-up

- Iniciar a implementação somente quando o usuário solicitar o fluxo de apply.
- Arquivar a change após revisão e verificações aprovadas.
