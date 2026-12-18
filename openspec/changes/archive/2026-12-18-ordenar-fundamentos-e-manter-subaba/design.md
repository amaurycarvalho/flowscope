# Design

## Context

Ver `proposal.md` — Why e as specs `ordenar-fundamentos` e `gui-interface` para os requisitos. Estado atual relevante:

- `FundamentalTablePanel` (`src/flowscope/presentation/gui/charts/fundamental_table.py`) usa dois `ttk.Treeview` sincronizados (congelado com `Ticker`/`Nome` e rolável com as demais colunas), compartilhando o `iid` igual ao ticker. `update()` apaga e reinsere as linhas; a seleção é espelhada e notificada via `<<TreeviewSelect>>`.
- Os títulos são configurados em `_configurar_coluna` sem `command`; o duplo clique é associado a `<Double-1>` nos dois `Treeview` e dispara `on_row_activated(ticker)`.
- `_on_fundamental_row_activated` (`src/flowscope/presentation/gui/app_tab_actions.py`) fixa `_ticker_selecionado`, seleciona a aba `Análise do Ticker` e força a sub-aba `Evolução dos Fundamentos`.
- As linhas chegam ao painel como tuplas de strings formatadas por `montar_linhas` (`src/flowscope/application/fundamental/linhas.py`). A interpretação numérica pt-BR já existe em `application/fundamental/filtros_numericos.py` (`interpretar_numero`), com suporte a `%`, `x`, `d`, `R$`, milhar e `mi`/`bi`.
- As larguras de coluna são persistidas em preferências, mas não existe estado de ordenação.
- A arquitetura exige lógica pura em `application` e testes de UI limitados ao wiring/estado de widget, com teto de testes `@needs_display` que não pode aumentar.

## Goals / Non-Goals

**Goals:**

- Ordenar a tabela por clique em qualquer título de coluna, nos dois painéis, com ciclo crescente/decrescente e indicador visual.
- Definir chaves de ordenação adequadas a cada tipo de coluna (numérica, data, ordinal, texto), com `N/A` ao final e estabilidade em empates.
- Preservar seleção, sincronização dos painéis e ordenação ativa em recargas/filtros da sessão.
- Navegar no duplo clique para a aba `Análise do Ticker` preservando a sub-aba nela ativa e garantir que o duplo clique em título não acione a linha.

**Non-Goals:**

- Persistir coluna/direção de ordenação no arquivo de configuração.
- Alterar a ordem ou o conteúdo do CSV copiado.
- Mudar os dados, cálculos, filtro global, formato das células ou larguras de coluna.
- Introduzir ordenação em outras tabelas ou painéis.

## Decisions

### 1. Lógica de ordenação pura em `application/fundamental`

Criar um módulo puro (por exemplo `src/flowscope/application/fundamental/ordenacao.py`) que recebe as linhas exibidas, a coluna e a direção e devolve a ordem dos tickers (ou as linhas reordenadas). A chave de cada coluna será derivada do tipo do dado:

- Numérica: reutilizar `interpretar_numero`, preservando a semântica de `%`/`x`/`d`/`R$`/milhar/`mi`/`bi`.
- Data: interpretar `DD/MM/AAAA` como data cronológica.
- Ordinal: mapear os rótulos exibidos de tendência do dividendo, tendência do FFO, classe de cotistas, classe de patrimônio, volume de shorts e risco de fechamento para a ordem semântica do domínio.
- Texto: comparar com `casefold()`.
- Ausente (`N/A`): chave especial ordenada após qualquer valor, em crescente e decrescente.

Motivo: a regra é testável sem Tk e respeita a fronteira `presentation -> application -> domain`, além de manter a tabela consistente com a interpretação numérica já usada pelo filtro global. Alternativa descartada: comparar diretamente as strings formatadas no painel (ordena mal números com separadores, percentuais e datas, e mistura lógica de negócio na apresentação). Alternativa descartada: refazer `montar_linhas` para emitir valores brutos junto às strings, o que ampliaria o contrato e os testes de formatação sem necessidade, já que os valores exibidos contêm a informação necessária.

### 2. Ordenar as chaves por metadados centralizados das colunas

A identificação de coluna como numérica, data, ordinal ou texto fica centralizada junto à lógica de ordenação (ou em metadados exportados ao lado de `_COLUNAS`), não espalhada por callbacks da GUI. Empates mantêm a ordem relativa anterior via ordenação estável nativa do Python; a direção decrescente é aplicada sem colocar `N/A` no topo (chave de ausência sempre por último).

### 3. Estado de ordenação no painel e reordenação dos dois `Treeview`

`FundamentalTablePanel` guarda a coluna ativa e a direção, além da ordem corrente dos tickers. Clicar em um título chama o mesmo handler para qualquer coluna dos dois painéis:

- Alterna a direção se a coluna já está ativa; caso contrário, inicia em crescente.
- Reordena as linhas e move os itens em ambos os `Treeview` com `tree.move(iid, "", posicao)` para manter o mesmo alinhamento, sem recriar os itens e sem perder a seleção.
- Atualiza o indicador `▲`/`▼` no título ativo e restaura o texto original do título anterior. O texto base dos cabeçalhos vem de `_COLUNAS`.
- Em `update()`, aplica a ordenação ativa antes de inserir as novas linhas; `reset()` mantém o critério ativo para a próxima carga.

Motivo: `tree.move` preserva seleção e foco, evitando o efeito colateral de recriar itens e perder o estado. Alternativa descartada: ordenar apenas um dos `Treeview`, o que desalinharia as colunas congeladas das roláveis.

### 4. Guarda de região no duplo clique

O handler `_on_row_double_click` só deve acionar `on_row_activated` quando o clique estiver em uma célula/linha de dados; cliques na região de título (`identify_region(...) == "heading"`) são ignorados para navegação. Eventos sintéticos de teste sem coordenadas continuam aceitos para preservar a testabilidade existente.

Motivo: o duplo clique rápido em um título usado para ordenar não pode abrir a `Análise do Ticker`. Alternativa descartada: depender apenas do binding de `<Double-1>`, que também recebe cliques no cabeçalho.

### 5. Navegação do duplo clique sem forçar sub-aba

`_on_fundamental_row_activated` continua fixando `_ticker_selecionado` com o ticker clicado e selecionando a aba `Análise do Ticker`, mas deixa de chamar `_select_tab` no `_ticker_notebook`. O `ttk.Notebook` já conserva a sub-aba selecionada enquanto está oculto; ao trocar a aba principal, `<<NotebookTabChanged>>` executa `_on_tab_changed`, que atualiza o painel da sub-aba ativa com o ticker atual. Se a `Análise do Ticker` nunca foi visitada, permanece a sub-aba padrão do notebook.

Motivo: cumpre exatamente a expectativa de retomar o trabalho na sub-aba ativa, sem criar estado duplicado de sub-aba nem persistir nova preferência. Alternativa descartada: guardar separadamente a última sub-aba da `Análise do Ticker` em `_prefs`, desnecessário porque o próprio notebook mantém essa seleção durante a sessão.

### 6. Estratégia de testes

Cobrir a lógica de ordenação (chaves numéricas, datas, ordinais, texto, `N/A`, empates, direção, colunas de ambos os painéis, preservação de ordem original) em testes headless em `tests/test_application/test_fundamental_ordenacao.py`. Na apresentação, ajustar os testes `@needs_display` existentes em `tests/test_presentation/test_fundamental_table.py` e `tests/test_presentation/test_fundamental_evolution_integration.py` para verificar wiring dos headings, reordenação dos dois `Treeview`, seleção preservada e navegação do duplo clique, sem aumentar a contagem do teto em `tests/architecture/test_ui_test_budget.py`.

## Risks / Trade-offs

- [Ordenar por valores já formatados perde precisão além das casas exibidas] → O usuário ordena pelo valor que vê; empates caem na ordem estável. Aceitável e consistente com o filtro global.
- [Rótulos ordinais mudarem no formatter e divergirem do mapa de ordenação] → Centralizar o mapa de ordem junto à definição da coluna e cobrir cada grupo com teste; se um rótulo desconhecido aparecer, ordenar como texto.
- [Atualização da tabela durante uma ordenação ativa] → Reaplicar a ordenação antes de reinserir as linhas e preservar a seleção via rotina existente de sincronização.
- [Duplo clique em título ainda disparar `<<Double-1>>`] → Guardar a região do evento no handler e testar explicitamente que o título não abre a `Análise do Ticker`.
- [Coluna `Informações adicionais` e `Dados fiscais` têm texto composto] → Ordenar como texto casefold, pois não possuem interpretação numérica única.
- [Orçamento de testes de UI] → Não adicionar novos testes `@needs_display`; estender os testes existentes e concentrar a lógica nova em testes headless.

## Migration Plan

Nenhuma migração de dados ou configuração. A ordenação é estado apenas em memória e o CSV copiado não muda. Rollback = reverter os arquivos de aplicação/apresentação e as specs; nenhum dado persistido é afetado.
