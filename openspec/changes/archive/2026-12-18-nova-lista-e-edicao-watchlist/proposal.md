# Proposal

## Why

A watchlist hoje permite abrir e salvar arquivos, mas não oferece uma ação explícita para começar uma lista nova: o usuário precisa limpar a lista, entrar no modo de edição e salvar manualmente, com risco de sobrescrever o arquivo anterior ou de perder alterações não salvas. Além disso, o diálogo de salvamento não sugere o nome da lista atual e o modo de edição ainda deixa os demais controles ativos, permitindo abrir, salvar, carregar ou trocar a lista enquanto há edição em andamento.

## What Changes

- Adicionar o botão "Novo" (`document-new.png`) antes do botão "Abrir" na toolbox da watchlist, com tooltip e participação no bloqueio/restauração de botões.
- Ao clicar em "Novo", se a lista atual tiver alterações não salvas — incluindo edições ainda presentes no campo de texto —, exibir um diálogo de confirmação antes de descartar a lista atual.
- Ao confirmar ou quando não houver alterações pendentes, limpar o conteúdo da watchlist, ativar o modo de edição, posicionar o foco/cursor no campo de texto e registrar `Nova lista.txt` como nome da nova lista, sem criar arquivo em disco até o salvamento.
- Desassociar o arquivo atual ao criar uma nova lista e limpar `last_ticker_file` persistido, para que o próximo início não reutilize o nome do arquivo anterior.
- Fazer o botão "Salvar" sugerir no diálogo o nome da lista atual — nome-base do arquivo carregado/salvo, `<ÍNDICE>.txt` após botão de índice ou `Nova lista.txt` — mantendo o diretório inicial e a extensão `.txt`.
- Ao entrar no modo de edição (pelo botão "Editar" ou pelo botão "Novo"), desabilitar todos os demais botões da toolbox da watchlist e os botões "Hoje" e "Carregar", mantendo apenas o botão de edição habilitado para encerrar o modo. Ao sair, restaurar os estados anteriores de cada controle.
- Enquanto o modo de edição estiver ativo, impedir caminhos alternativos de carga (`F5`, `Enter` no DateEntry e recargas automáticas dos combos de período/amostragem), de modo que a trava não seja contornada.
- Garantir convivência idempotente entre a trava do modo de edição e o bloqueio/restauração de controles do loading state, sem reabilitar controles que devem permanecer bloqueados.

## Capabilities

### New Capabilities

Nenhuma.

### Modified Capabilities

- `gui-interface`: nova ação "Novo" na toolbox da watchlist, confirmação de descarte de alterações não salvas, transição para modo de edição com lista vazia/foco/`Nova lista.txt`, sugestão do nome atual no diálogo de salvamento e bloqueio dos demais botões da watchlist, "Hoje" e "Carregar" enquanto a edição estiver ativa.
- `ui-polish`: título da janela passa a refletir `Nova lista.txt` sem asterisco após "Novo", e a regra de alterações não salvas considera também edições em andamento no campo de texto.
- `ticker-list-persistence`: a criação de nova lista desassocia o arquivo atual e limpa `last_ticker_file` persistido sem gravar arquivo até o salvamento; o diálogo de salvamento recebe o nome atual como sugestão.

## Impact

- UI: `src/flowscope/presentation/gui/widgets/ticker_list.py`, `src/flowscope/presentation/gui/app.py`, `src/flowscope/presentation/gui/app_layout.py`, `src/flowscope/presentation/gui/app_wiring.py`, `src/flowscope/presentation/gui/app_status.py` e mixins de ações/atalhos conforme necessário.
- Persistência: preferências em `~/.flowscope/config.json` (`last_ticker_file`) e diálogo de salvamento de tickers.
- Testes: novos testes headless para detecção de alterações, sugestão de nome, título e máquina de bloqueio/restauração; ajustes nos testes de UI existentes sem aumentar o teto de `tests/architecture/ui_test_budget.txt`.
- Asset: `src/flowscope/icons/document-new.png` já existente; a versão atual modificada no working tree será adotada como ícone do botão.
