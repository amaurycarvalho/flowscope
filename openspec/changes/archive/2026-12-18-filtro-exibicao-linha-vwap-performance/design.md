# Design

## Context

Ver `proposal.md` para a motivação e as delta specs em `specs/` para o contrato de comportamento.

- `VWAPHistChart` (`src/flowscope/presentation/gui/charts/vwap_hist.py`) hoje não possui barra de controles; recebe o dicionário de dados dos tickers e monta `DadosVwap` via `collect_ticker_data`, desenhando todos os tickers válidos.
- `PerformancePanel` (`src/flowscope/presentation/gui/charts/performance_panel.py`) já tem uma barra de controles com o combobox de benchmark; a figura pura `PerformanceFigure` desenha as barras a partir do resultado do benchmark selecionado.
- Testes de apresentação montam os painéis sem Tk usando `object.__new__`/`PerformancePanel.__new__`, com canvas stub e atributos preenchidos manualmente.
- `gui-interface` exige que a seleção de tickers seja feita exclusivamente pelo Listbox; o novo controle é filtro de exibição e não pode reintroduzir seleção de tickers.
- `ui-polish` mantém a mensagem genérica `Nenhum ticker corresponde ao filtro.` para o filtro global do Listbox; esta change não altera `ui-polish`.

## Goals / Non-Goals

**Goals:**
- Adicionar um combobox de exibição independente em cada sub-aba, com classificação estrita pelo sinal do valor em relação à linha zero.
- Manter todas as séries, marcadores, hover, limites de eixo e estado vazio coerentes com o subconjunto filtrado.
- Permitir testes headless da regra de filtro sem depender de widgets Tk.

**Non-Goals:**
- Alterar cálculos de VWAP, performance, cache, snapshot, CLI/headless ou payloads.
- Persistir o filtro em preferências ou compartilhar estado entre sub-abas.
- Criar novas opções de filtro além de `Todos`, `Acima da linha` e `Abaixo da linha`.

## Decisions

### D1: Helper compartilhado de opções e classificação

Criar um módulo de apresentação pequeno (`presentation/gui/charts/line_filter.py`) com as constantes de opções (`Todos`, `Acima da linha`, `Abaixo da linha`), rótulos/mensagens e uma função pura de decisão baseada em valor numérico e direção (`valor > 0` para acima, `valor < 0` para abaixo; zero fica fora de ambos).

- **Por quê:** garante rótulos e semântica idênticos nas duas sub-abas e permite testes unitários puros, sem Tk.
- **Alternativa descartada:** duplicar constantes e predicados em cada painel; simples, porém sujeito a divergência de texto/semântica.

### D2: VWAP filtra a read-model completa antes de calcular as formas

Em `VWAPHistChart.update`, após `collect_ticker_data(data)`, aplicar o filtro selecionado sobre `dados.last_prices_pct` e reconstruir `DadosVwap` fatiando todas as séries paralelas (`tickers`, `violin_data`, `vwap_values_abs`, `min_prices_pct`, `max_prices_pct`, `last_prices_pct`). Só então calcular `compute_violin_shapes`, posições X, limites do eixo Y e estado de hover com o subconjunto.

- **Critério:** sinal de `last_prices_pct` (último preço da data mais recente em relação ao VWAP do período).
- **Por quê:** fatiar antes evita dessincronização entre violinos, marcadores e hover; posições e limites refletem apenas o que está visível.
- **Alternativa descartada:** filtrar apenas no desenho, mantendo formas/limites globais; mais complexo e sujeito a índices desalinhados. Recálculo da escala para o subconjunto é aceito como comportamento esperado de um filtro de exibição.
- **Alternativa descartada:** classificar por Min/Max ou média do violino; ambíguo quando a distribuição cruza a linha zero.

### D3: Performance filtra os tickers elegíveis após o benchmark

Em `PerformanceFigure`, a filtragem ocorre dentro da renderização do benchmark, depois de resolver o resultado e a disponibilidade do índice e depois que o payload já foi elegido pelo benchmark, antes de `_draw_bars`. O filtro atua sobre `excess_pp` e a lista filtrada alimenta barras, hover, eixo e limites.

- **Por quê:** preserva as mensagens existentes de benchmark indisponível/sem elegíveis e distingue o caso em que o filtro de exibição zera um conjunto que tinha elegíveis.
- **Alternativa descartada:** filtrar no use case ou no payload; o filtro é visual, não deve contaminar cache/snapshot/headless.

### D4: Controles Tk e preservação de estado

- `VWAPHistChart` ganha uma barra de controles no topo do `frame` (padrão semelhante ao `PerformancePanel`) com label `Exibir:` e combobox `readonly` (`state="readonly"` quando há dados/opções; `disabled` sem dados ou quando não há tickers? Manter ativo quando há estado vazio filtrado, conforme spec; desabilitar apenas sem dados/opções carregadas).
- `PerformancePanel` ganha segundo combobox na barra de controles existente, ao lado do benchmark.
- Cada painel mantém sua própria variável/atributo de filtro, default `Todos`, sem persistência. Em atualizações, o valor atual é preservado se ainda for válido; caso contrário, volta a `Todos`.
- Em Performance, alterar o benchmark mantém o filtro selecionado e reaplica-o ao novo benchmark.
- O evento de seleção apenas altera o estado do painel e redesenha; não chama recarga de dados nem toca no Listbox.

### D5: Mensagens de estado vazio

- Sem dados/tickers válidos: mantém o estado vazio existente (`Sem dados` no VWAP; mensagens atuais de Performance para ausência de dados/elegíveis/benchmark indisponível).
- Com filtro ativo sem resultado: `Nenhum ticker acima da linha.` ou `Nenhum ticker abaixo da linha.`, mantendo o combobox ativo para o usuário voltar a `Todos`.
- A mensagem `Nenhum ticker corresponde ao filtro.` de `ui-polish` permanece associada ao filtro global do Listbox, não ao novo filtro de exibição.

### D6: Testes headless e de widget

- Testar o helper de filtro para `> 0`, `< 0` e `== 0`.
- VWAP headless: séries filtradas, contagem de violinos/polygons e hover coerentes, mensagens de vazio por direção, preservação do filtro em `update`.
- Performance pura: filtro aplicado após elegibilidade do benchmark, zero apenas em `Todos`, troca de benchmark preservando o filtro, mensagens direcionais, barras/limites recalculados.
- Cascas Tk/comboboxes: opções, readonly, default e handlers usando o padrão de stubs/MagicMock já adotado nos testes de `PerformancePanel`; atualizar helpers `__new__` existentes para incluir os novos atributos.
- Atualizar testes de orientação de VWAP e Performance para o texto do filtro.

## Risks / Trade-offs

- **Escala e limites mudam ao filtrar** → esperado num filtro de exibição; documentar na orientação e validar em teste de figura. Se o usuário quiser escala fixa global, será uma decisão futura.
- **Testes headless via `__new__` quebram por atributos novos** → manter os acessos tolerantes a atributos ausentes (default `Todos`) ou atualizar os fixtures de teste; cobrir ambos os caminhos.
- **Ticker exatamente sobre a linha desaparece em ambos os filtros direcionais** → comportamento explícito nas specs e na orientação; coberto por teste.
- **State do combobox resetando a cada recarga** → preservar o valor atual quando válido e cobrir com teste de atualização repetida.
- **Conflito textual com specs antigas sobre "todos os tickers" e comboboxes** → deltas de `gui-interface` ajustam os requisitos para distinguir filtro de exibição de seleção de tickers.

## Migration Plan

Nenhuma migração de dados ou persistência. A mudança é apenas de apresentação e pode ser revertida removendo os controles e a filtragem.
