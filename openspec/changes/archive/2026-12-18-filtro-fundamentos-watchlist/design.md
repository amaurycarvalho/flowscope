# Design

## Context

Ver `proposal.md - Why` para a motivação. O estado atual relevante é:

- A seleção múltipla do `Listbox` da watchlist alimenta `get_tickers()` e o callback `on_change`, que atualizam os painéis da Análise Geral.
- O `Listbox` já exibe a watchlist completa; a carga B3 usa `get_all_listbox_tickers()` e ignora a seleção.
- A sub-aba Fundamentos exibe 34 colunas formatadas a partir de dados por ticker; a tabela usa dois `Treeview` sincronizados com colunas `Ticker` e `Nome` congeladas.
- A Análise do Ticker deriva o ticker apresentado da linha selecionada na tabela de Fundamentos.
- A Performance recebe um payload com `ticker_types`, `benchmarks`, `default` e `results[benchmark]["tickers"]`, e hoje ignora a seleção do Listbox.
- A Rede de Correlação e as demais sub-abas da Análise Geral recebem o dicionário de dados filtrado pelo conjunto de tickers.

## Goals / Non-Goals

**Goals:**
- Substituir o filtro por seleção do Listbox por regras declarativas sobre os textos exibidos nas colunas de Fundamentos.
- Ter um único conjunto ativo de tickers, usado por todas as sub-abas com recorte por ticker, sem alterar carga, cálculos, watchlist ou persistência.
- Manter a Performance consistente com o filtro global, compondo-o com o benchmark e o filtro local `Exibir`.
- Preservar o ticker apresentado na Análise do Ticker quando o filtro esconder sua linha.
- Manter a lógica de filtragem pura e testável sem `DISPLAY`.

**Non-Goals:**
- Persistir regras de filtro em `config.json` ou entre sessões.
- Adicionar parênteses ou precedência booleana avançada ao combinador de regras.
- Recalcular indicadores, fundamentos ou performance ao aplicar/alterar o filtro.
- Filtrar a sub-aba Notícias ou o contexto do Chat AI por ticker.
- Alterar o layout de colunas, congelamento, persistência de larguras ou cálculo de indicadores.

## Decisions

### 1. Lógica pura de regras na camada de aplicação

Criar um módulo puro de filtragem em `src/flowscope/application/fundamental/filtros.py`, responsável por:

- representar regra (coluna, operador, valor, conector) e filtro (lista de regras);
- validar regras e `RegEx`;
- interpretar o texto exibido das colunas (numérico no formato pt-BR com `%`, `x`, `d`, `R$`, milhar e `mi`/`bi`, com fallback textual para `=`/`<>`);
- avaliar operadores de conteúdo, início de texto, lista e RegEx;
- combinar regras sequencialmente de cima para baixo com o conector de cada regra;
- devolver o subconjunto filtrado preservando a ordem de entrada.

A avaliação usa `montar_linhas()`/os textos exibidos na tabela, não recalcula domínio nem altera os objetos de análise. Alternativa considerada: filtrar diretamente sobre `AnaliseFundamental`; descartada porque o usuário configura e lê valores formatados e porque colunas sintéticas/compostas não têm todos os campos brutos.

### 2. Conjunto ativo centralizado no host da GUI

O host da GUI mantém o filtro vigente em memória (`_filtro_fundamental`). Uma rotina `_tickers_ativos()` calcula o subconjunto ativo:

```text
sem regras -> todos os tickers da watchlist
com regras -> tickers da watchlist presentes em _fundamental_data e que satisfazem as regras
```

O resultado é usado em `_do_update()` para montar `filtered` e alimentar Fundamentos, VWAP, Quadrantes, Dominância, Rede de Correlação e os CSVs. Sempre que aplicável, a ordem da watchlist é preservada.

Alternativa considerada: o `FundamentalTablePanel` guardar o estado do filtro. Descartada porque o filtro agora é global e os CSVs/Performance/outras sub-abas precisam do mesmo conjunto ativo; manter no host evita duplicação e mantém o painel burro.

### 3. Botão e diálogo

- O botão `Filtrar Fundamentos` entra na posição do antigo `Selecionar Todos` (após `Editar`) na barra da watchlist e é criado como botão de ação do `TickerList`, entrando automaticamente em `all_buttons()` para bloqueio/restauração durante cargas. O ícone reflete o estado do filtro: `filter-clear.png` quando não há filtro ativo e `filter.png` quando há filtro ativo, atualizado ao aplicar ou limpar o filtro.
- `Selecionar Todos` e `Desmarcar Todos` são removidos da barra e das APIs do `TickerList`; `Editar` permanece no mesmo lugar.
- O diálogo fica em `src/flowscope/presentation/gui/charts/fundamental_filter_dialog.py` como `tk.Toplevel` modal (`transient`, `grab_set`), no padrão do diálogo de configuração de LLM.
- Cada linha de regra contém combo de coluna (rótulos das 34 colunas), combo de operador (13 opções), `Entry` de valor, combo `E`/`OU` e botão de remoção. A primeira linha tem o combo de conector desabilitado/ignorado.
- Botões `Adicionar regra`, `Limpar`, `Cancelar` e `Aplicar`, com tooltips. `Limpar` limpa o formulário; `Cancelar` fecha sem alterar o filtro vigente; `Aplicar` valida e devolve o filtro por callback, fechando o diálogo.
- O diálogo recebe o filtro vigente ao abrir para restaurar as regras aplicadas.

### 4. Listbox e watchlist sem filtro por seleção

- O `Listbox` continua com todos os tickers e mantém seleção apenas visual; o callback de mudança de seleção deixa de acionar `on_change`/`_on_ticker_edit` e não há mais flash `Filtro aplicado!` por seleção.
- `get_tickers()` no modo visualização passa a devolver todos os tickers do Listbox; no modo edição continua devolvendo os tickers do Text widget.
- Remover `_btn_all`, `_btn_none`, `_select_all_listbox`, `_deselect_all_listbox` e o snapshot de seleção na transição edit→view. A transição apenas repopula o Listbox e dispara recarga quando o conteúdo muda.
- `TickerList._save()` passa a salvar a lista completa da watchlist em ambos os modos.
- O contador usa o total da watchlist e o número de ativos quando houver filtro: `Tickers (N)` ou `Exibindo M de N ativos`.
- Alternativa considerada: ocultar no Listbox os tickers não ativos. Descartada para preservar a watchlist completa para edição/salvamento e evitar confusão com o conjunto exibido nos painéis.

### 5. Performance filtrada pelo conjunto ativo

Criar um helper puro na camada de aplicação de performance que recebe o payload (`benchmarks`, `default`, `ticker_types`, `results`) e o conjunto de tickers ativos e devolve um payload equivalente restrito:

- filtra `ticker_types` pelos ativos;
- restringe `results[benchmark]["tickers"]` aos ativos;
- recalcula `benchmarks` via `benchmarks_disponiveis` e `default` via `benchmark_padrao` usando os tipos dos ativos;
- quando não há ativos elegíveis, devolve payload sem benchmarks para o painel exibir estado vazio.

O painel continua aplicando seu filtro local `Exibir` (`Todos`/`Acima`/`Abaixo`) depois da elegibilidade do benchmark. A mudança de filtro global não recalcula performance; apenas filtra o payload já calculado. Alternativa considerada: recalcular o job de performance a cada filtro; descartada por custo e por contrato de filtro ser apenas de exibição.

### 6. Fundamentos, seleção de linha e CSV

- `_update_especial` passa a enviar a `FundamentalTablePanel.update()` apenas os dados dos tickers ativos.
- O painel exibe `Nenhum ticker corresponde ao filtro.` sobre a área da tabela quando não há linhas por causa do filtro (label sobreposto com `place`, sem alterar o grid dos dois Treeviews).
- `_sincronizar_selecao_fundamental` deve preservar `_ticker_selecionado` quando o ticker ainda existe em `_fundamental_data`, mesmo que escondido pelo filtro; só seleciona linha visível se ela existir. Se o ticker não existe mais nos dados, usa a primeira linha visível ou `None`.
- `_build_fundamental_csv` usa o mesmo subconjunto filtrado/ativo; `_build_raw_csv` usa os tickers ativos da Análise Geral. Quando o conjunto ativo é vazio, não copia e mantém a mensagem de ausência de tickers.
- Duplo clique em linha visível continua abrindo a Evolução dos Fundamentos; o requisito legado de duplo clique como filtro é removido.

### 7. Orientações e textos

Atualizar os textos de `TAB_CONTENT` para mencionar o filtro global nas sub-abas com recorte por ticker (Fundamentos, VWAP, Performance e Rede de Correlação), mantendo a descrição dos filtros locais existentes. Notícias e Chat AI permanecem com seus textos atuais.

## Risks / Trade-offs

- **Combinação sequencial sem precedência pode surpreender** → documentar explicitamente no diálogo/orientação e cobrir com testes de `R1 E R2 OU R3` e `R1 OU R2 E R3`.
- **Filtro sobre texto formatado acopla-se à formatação das células** → centralizar a interpretação numérica e testar formatos com `%`, `x`, `d`, `R$`, milhar e `mi`/`bi`; mudanças futuras de formatação exigem revisão dos testes.
- **Fundamentos ainda não disponíveis podem deixar o conjunto ativo vazio** → exibir estados vazios e manter o filtro disponível para limpeza; reaplicar automaticamente quando os dados chegarem.
- **Performance com benchmark default alterado pelo filtro** → derivar `benchmarks`/`default` dos `ticker_types` ativos e manter o filtro local; cobrir cenários só FII, só ação e sem elegíveis.
- **Remoção de controles de seleção pode afetar testes e costumes de uso** → manter a seleção visual do Listbox e o salvamento da watchlist completa; atualizar specs e testes explicitamente.
- **Novo botão/dialogo precisa respeitar bloqueio de carregamento e tooltips** → incluir o botão em `all_buttons()` e reaproveitar `ToolTip` em todos os controles do diálogo.

## Migration Plan

Não há migração de dados nem alteração de schema persistido. A implementação deve remover o comportamento de filtro por seleção e os botões correspondentes, adicionar o botão/diálogo e atualizar os fluxos de atualização dos painéis/CSV. Rollback é o revert da change, sem resíduos em `config.json`; filtros são apenas de sessão.

## Open Questions

Nenhuma. Todas as decisões de escopo, interação, precedência e composição com filtros locais foram resolvidas na proposta e nas specs.
