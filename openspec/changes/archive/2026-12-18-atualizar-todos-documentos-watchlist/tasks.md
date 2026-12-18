# Tasks

## 1. Barra de ações da watchlist

- [x] 1.1 Adicionar em `TickerList` um separador de ações antes do grupo de ações, preservando a ordem de `pack`, o repack após alternância de modo e a posição dos botões de índice; verificar com testes em `tests/test_presentation/test_ticker_list.py` cobrindo ordem, ocultação de ação e restauração
- [x] 1.2 Garantir que o separador e os botões de ação permaneçam cobertos por `all_buttons()`, pelo bloqueio do modo de edição e pelo bloqueio global de carga; verificar com testes em `test_ticker_list.py` e `test_button_state.py`

## 2. Núcleo headless compartilhado de pendências e resumo

- [x] 2.1 Extrair de `presentation/cli_resumos.py` a fachada headless do lote e a detecção de pendentes de um ticker para um módulo compartilhado sem dependência de Tk, preservando resumo ausente/truncado, guidance, ausência definitiva de texto e inferência pendente; verificar com testes unitários de pendências e de persistência de resumo
- [x] 2.2 Fazer `cli_resumos.py` usar o módulo compartilhado sem alterar o contrato dos subcomandos de resumo; verificar com a suíte existente de `tests/test_presentation/test_cli_acoes.py` e testes de resumo da CLI

## 3. Job de atualização em lote e resumo automático

- [x] 3.1 Implementar o trabalho de atualização em lote da watchlist reutilizando os executores por ticker existentes, com documentos, títulos quando habilitados, deduplicação, ordem da watchlist, isolamento de falhas, progresso por ticker/etapa e cancelamento cooperativo; verificar com testes novos do job cobrindo múltiplos tickers, ordem, falha parcial e cancelamento
- [x] 3.2 Implementar no mesmo job a fase de resumo automático após a atualização: checar disponibilidade de IA, detectar pendências por ticker, executar o lote headless com persistência imediata, pular sem IA ou sem pendências, tratar cota/falha/cancelamento e contabilizar extrações não conclusivas sem diálogo; verificar com testes de job para todos os cenários
- [x] 3.3 Implementar a agregação pura do desfecho do lote e a formatação das mensagens finais, distinguindo atualização, ausência de novidades, falhas por ticker, resumo executado e itens não conclusivos; verificar com testes unitários de agregação e mensagens

## 4. Integração com a interface gráfica

- [x] 4.1 Atualizar `app_wiring.py` para trocar o ícone de "Atualizar fundamentos" para `view-refresh-plus.png` e adicionar "Atualizar todos os documentos" com `insert-object.png`, tooltip e callback ao lado; verificar com testes de toolbar/wiring cobrindo ícone, posição, visibilidade em todas as abas e tooltip
- [x] 4.2 Adicionar a ação da watchlist que lê a watchlist completa e a data de referência, ignora filtro/seleção, não inicia com lista vazia, submete o job em grupo próprio cancelável com política `LATEST_WINS` e publica progresso/desfecho na barra de status; verificar com testes de apresentação da submissão, bloqueio, progresso e conclusão
- [x] 4.3 Integrar o novo grupo ao predicado de atividade de "Resumir pendentes" e às guardas de submissão de documentos, e agendar ao término a recarga do painel do ticker apresentado e a reavaliação do botão; verificar com testes de estado do botão, recarga do painel e troca de ticker durante o lote

## 5. Verificação integrada

- [x] 5.1 Executar `make lint` e verificar que o comando termina sem erros
- [x] 5.2 Executar `make complexity` e verificar que o comando termina sem erros
- [x] 5.3 Executar os testes relacionados/impactados (`test_ticker_list.py`, `test_button_state.py`, `test_app_resumos_actions.py`, `test_resumos_job.py`, `test_cli_acoes.py` e os novos testes do lote) e verificar que todos passam
- [x] 5.4 Executar `openspec validate "atualizar-todos-documentos-watchlist"` e verificar que a change está válida
