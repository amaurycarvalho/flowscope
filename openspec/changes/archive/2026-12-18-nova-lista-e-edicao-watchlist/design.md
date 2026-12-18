# Design

## Context

Ver `proposal.md` — Why — e as delta specs em `specs/`. Estado atual relevante:

- `TickerList` (`src/flowscope/presentation/gui/widgets/ticker_list.py`) concentra a toolbox da watchlist, os modos visualização/edição, os diálogos de abrir/salvar e o snapshot usado para detectar mudanças ao sair da edição. Hoje `_save()` chama `asksaveasfilename` sem `initialfile`.
- `WatchlistTitleMixin` (`src/flowscope/presentation/gui/app.py`) mantém `_watchlist_file`, `_index_name`, `_watchlist_dirty` e compõe o título com `Nova lista.txt` como fallback. `_on_watchlist_content_changed` só é acionado ao aplicar edições; o texto digitado enquanto o modo de edição está ativo pode divergir do snapshot sem que `_watchlist_dirty` mude.
- `TickerList` é construído em `LayoutMixin._build_main_area` e tem callbacks religados em `WiringMixin._wire_controllers`. Os botões "Hoje" e "Carregar" ficam em `LayoutMixin._build_top_bar`; os combos de período/amostragem e `F5`/`Enter` também disparam carregamento.
- `LayoutMixin._bind_shortcuts` registra `F5` e `Enter`; `ActionsMixin._on_load_data` é o ponto central do carregamento manual, enquanto `_on_period_combo_changed`/`_on_sampling_combo_changed` podem chamar o controller diretamente quando já há dados.
- `StatusMixin._disable_all_buttons`/`_restore_all_buttons` já capturam estados em `_button_states`, desabilitam todos os botões (inclusive `TickerList.all_buttons()`) e restauram os estados originais. `TickerList.all_buttons()` hoje inclui `_edit_toggle`.
- O baseline de testes de UI gated é `142` (`tests/architecture/ui_test_budget.txt`) e não pode subir.

## Goals / Non-Goals

**Goals:**

- Centralizar a origem do nome de exibição da lista atual para título, persistência e sugestão do diálogo de salvar.
- Detectar alterações não salvas também quando o texto em edição ainda não foi aplicado ao snapshot.
- Coordenar o bloqueio do modo de edição com o loading state sem perder estados anteriores nem reabilitar controles travados.
- Bloquear os caminhos alternativos de carga durante a edição sem impedir a carga legítima disparada pela aplicação das edições ao sair do modo.

**Non-Goals:**

- Alterar o formato do arquivo de watchlist, o normalizador de tickers ou o loading state em si.
- Criar um arquivo em disco ao clicar em "Novo".
- Persistir o estado de edição entre sessões ou alterar o comportamento do filtro global.
- Introduzir uma opção "Salvar" no diálogo de confirmação de descarte.
- Aumentar o teto de testes de UI gated.

## Decisions

### 1. Nome de exibição único no app

Adicionar ao `WatchlistTitleMixin` um método de consulta do nome de exibição atual, derivado de `_watchlist_file.name`, `_index_name` ou `_WATCHLIST_PADRAO` (`Nova lista.txt`), e usá-lo tanto em `_update_window_title` quanto como provider passado ao `TickerList` para preencher `initialfile` em `asksaveasfilename`.

Motivo: evita duas regras divergentes para "nome da lista atual" e mantém `TickerList` sem conhecer detalhes do título/preferências. Alternativa descartada: guardar uma cópia do nome dentro de `TickerList`, que ficaria dessincronizada após carregar, salvar, clicar em índice ou iniciar.

### 2. Botão Novo orquestrado pelo app, edição no widget

Adicionar o botão Novo em `TickerList._build_toolbar` antes de `_btn_load`, com `document-new.png`, tooltip e inclusão em `all_buttons()`. O clique delega para um callback do app (`on_new` ou equivalente) porque a decisão de confirmar envolve `_watchlist_dirty`, título, associação de arquivo e preferências.

O app verifica alterações pendentes com `_watchlist_dirty or ticker_list.tem_edicao_pendente()`, onde a segunda condição compara o texto normalizado do editor com o snapshot/listbox atual. Se o usuário cancelar, nada muda. Se confirmar, o app chama uma operação do `TickerList` que limpa listbox/editor, zera o snapshot, ativa o modo de edição, foca o `Text` no início e notifica a transição de modo; em seguida o app limpa `_watchlist_file`, `_index_name`, `_watchlist_dirty` e `last_ticker_file` persistido, salva as preferências e atualiza o título para `Nova lista.txt` sem asterisco.

Motivo: o widget não deve decidir sobre descarte de alterações que afetam o estado global, mas deve continuar responsável pelo próprio editor. Alternativa descartada: fazer `TickerList` abrir `messagebox` e limpar preferências diretamente, o que acoplaria o widget ao arquivo de configuração.

### 3. Fonte de alteração pendente sem alterar o asterisco em tempo real

A confirmação de "Novo" considera tanto o estado já aplicado (`_watchlist_dirty`) quanto o buffer de edição ainda não aplicado. O asterisco do título continua seguindo a regra atual de conteúdo aplicado; a edição em andamento é detectada pela comparação normalizada entre `get_tickers()` no modo edição e o snapshot da lista. Ao sair do modo de edição, o fluxo existente aplica o texto, dispara `on_content_changed`/`on_data_needed` e atualiza o título normalmente.

Motivo: atende à proteção contra perda de edição sem exigir binding de teclado ou atualização do título a cada caractere. Alternativa descartada: marcar `_watchlist_dirty` a cada tecla, o que mudaria o comportamento do título e aumentaria o custo de UI sem necessidade da solicitação.

### 4. Trava do modo de edição como snapshot independente

Adicionar ao app/`TickerList` uma transição notificada ao entrar/sair do modo de edição (tanto pelo toggle "Editar" quanto pelo "Novo"). Na entrada, capturar o estado atual dos controles a bloquear — botões da watchlist exceto `_edit_toggle` (Novo, Abrir, Salvar, Filtrar Fundamentos, índices e ações) e `_today_button`/`_load_button` — em um snapshot próprio da trava de edição e desabilitá-los. Na saída, restaurar o estado capturado de cada controle; controles ocultos permanecem ocultos e controles que já estavam desabilitados continuam desabilitados.

Motivo: `StatusMixin` já usa `_button_states` para o loading state; reutilizar o mesmo dicionário misturaria ciclos de vida. Alternativa descartada: forçar `state=normal` na saída, que reabilitaria controles que deveriam continuar desabilitados (por exemplo, Copiar Dados sem dados ou ação fundamentalista indisponível).

### 5. Convivência explícita com o loading state

Manter o snapshot da trava de edição separado do snapshot de carregamento. A restauração de uma operação de carga deve reaplicar a trava de edição se ela estiver ativa; ao sair da edição, a restauração não deve sobrescrever controles que estejam no snapshot de carga em andamento. Como o botão de edição e o botão Novo ficam desabilitados durante cargas, a transição de entrada em edição concorrente com loading é evitada na UI; ainda assim, a lógica deve ser idempotente e segura para chamadas programáticas.

Motivo: preserva o contrato do loading state sem criar estados presos. Alternativa descartada: desabilitar tudo com `disable_all_buttons()` também na edição, que desabilitaria o próprio botão Editar e impediria a saída do modo.

### 6. Bloqueio dos caminhos alternativos de carga

Adicionar uma verificação de modo de edição no ponto central de carregamento (`_on_load_data`) e nos handlers de mudança de período/amostragem antes de chamar o controller para recarga. Os atalhos `F5` e `Enter` continuam registrados, mas não iniciam carga enquanto a edição estiver ativa; ao sair da edição o fluxo normal é restaurado. A notificação de saída do modo deve ocorrer antes de eventual `on_data_needed` disparado pela aplicação das edições, para não bloquear a carga legítima resultante de sair da edição com tickers novos.

Motivo: desabilitar apenas botões não impede `F5`, `Enter` no DateEntry ou recarga automática pelos combos. Alternativa descartada: desabilitar os combos e o DateEntry, que ampliaria o escopo visual e ainda deixaria atalhos globais a guardar.

### 7. Estratégia de testes sem elevar o teto de UI

Concentrar a lógica testável sem display: nome de exibição/título, detecção de edição pendente, transição de estado do editor e snapshot/restauração da trava com widgets fake. Estender os testes gated existentes apenas dentro de classes já marcadas com `@needs_display` para ordem/tooltip do botão e foco do editor, sem criar novo `@needs_display` que aumente o baseline `142`. Ajustar `tests/test_presentation/test_window_title.py`, `tests/test_presentation/test_ticker_list.py`, `tests/test_presentation/test_button_state.py` e `tests/test_presentation/test_preferences.py` conforme impacto.

Motivo: respeita o teto de UI e mantém a maior parte da cobertura executável sem display. Alternativa descartada: novos módulos de teste gated para cada cenário, que reprovariam `tests/architecture/test_ui_test_budget.py`.

## Risks / Trade-offs

- [Detecção de edição pendente gerar falso positivo por espaços, caixa ou duplicatas] → Comparar listas normalizadas via `normalize_tickers`/`get_tickers()` contra o snapshot normalizado, com testes de texto igual, vazio e alterado.
- [Trava de edição e loading state restaurarem estados em ordem trocada] → Snapshots separados e reaplicação da trava ao fim de `_restore_all_buttons`, com testes de idempotência e concorrência lógica sem Tk.
- [Botão Novo ou atalhos contornarem a trava] → Incluir `_btn_new` no bloqueio, manter o toggle de edição fora do bloqueio e guardar os pontos centrais de carga e recarga.
- [Sair da edição não disparar a carga esperada por causa do guard de edição] → Remover a trava/notificar saída antes de `on_data_needed`/`on_content_changed`; cobrir com teste de transição.
- [Preferência antiga continuar exibindo arquivo anterior após "Novo"] → Limpar `last_ticker_file` também no estado persistido e testar restauração do título após reinício lógico.
- [Foco no `Text` variar em ambiente sem display] → Testar estado do modo e chamada de foco em host fake; manter a verificação visual apenas no teste gated existente.
- [Asset `document-new.png` divergente do HEAD] → Incluir a versão atual do ícone no commit da implementação, conforme acordado na proposta.
