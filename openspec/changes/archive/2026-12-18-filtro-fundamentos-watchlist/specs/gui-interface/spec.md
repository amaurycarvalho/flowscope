# Spec Delta

## ADDED Requirements

### Requirement: Orientações das sub-abas mencionam o filtro global

Os textos de orientação das sub-abas com recorte por ticker DEVEM mencionar que o filtro global da watchlist restringe os tickers ativos exibidos, sem alterar a watchlist completa, a carga ou os cálculos. A orientação de Fundamentos DEVE mencionar o botão `Filtrar Fundamentos` e sua atuação global.

#### Scenario: Orientação de Fundamentos menciona o filtro global

- **WHEN** o usuário seleciona a sub-aba Fundamentos
- **THEN** o OrientationPanel DEVE mencionar o botão `Filtrar Fundamentos` e que as regras definidas nele restringem os tickers ativos em todas as sub-abas com recorte por ticker

#### Scenario: Orientação do VWAP menciona o filtro global e o filtro local

- **WHEN** o usuário seleciona a sub-aba VWAP
- **THEN** o OrientationPanel DEVE mencionar que o filtro global restringe os tickers ativos e que o combo Exibir aplica o filtro local acima/abaixo da linha sobre esse conjunto

#### Scenario: Orientação da Performance menciona o filtro global e o filtro local

- **WHEN** o usuário seleciona a sub-aba Performance
- **THEN** o OrientationPanel DEVE mencionar que o filtro global restringe os tickers ativos e que o combo Exibir aplica o filtro local acima/abaixo da linha sobre o benchmark

#### Scenario: Orientação da Rede de Correlação menciona os tickers ativos

- **WHEN** o usuário seleciona a sub-aba Rede de Correlação
- **THEN** o OrientationPanel DEVE mencionar que a rede usa os tickers ativos da watchlist após o filtro global

## MODIFIED Requirements

### Requirement: Filtro de exibição acima/abaixo da linha no VWAP

A sub-aba VWAP DEVE exibir um combobox read-only de exibição com `Todos`, `Acima da linha` e `Abaixo da linha` (default `Todos`). O filtro DEVE ser aplicado sobre os tickers ativos da watchlist (após o filtro global de Fundamentos), classificando pelo sinal do desvio percentual do último preço em relação ao VWAP do período: acima quando > 0, abaixo quando < 0; em 0 aparece apenas em `Todos`. NÃO DEVE alterar o filtro global, a seleção do Listbox nem outras sub-abas.

#### Scenario: Filtro Acima da linha exibe apenas tickers acima do VWAP
- **WHEN** há um ticker com último preço acima do VWAP (> 0%) e outro abaixo (< 0%) e o usuário seleciona `Acima da linha`
- **THEN** o gráfico DEVE exibir apenas o ticker com desvio positivo

#### Scenario: Filtro Abaixo da linha exibe apenas tickers abaixo do VWAP
- **WHEN** há um ticker com último preço acima do VWAP (> 0%) e outro abaixo (< 0%) e o usuário seleciona `Abaixo da linha`
- **THEN** o gráfico DEVE exibir apenas o ticker com desvio negativo

#### Scenario: Ticker exatamente na linha aparece apenas em Todos
- **WHEN** o último preço de um ticker coincide com o VWAP do período (desvio 0%)
- **THEN** esse ticker DEVE aparecer apenas com o filtro `Todos`, e NÃO DEVE aparecer em `Acima da linha` nem em `Abaixo da linha`

#### Scenario: Filtro é apenas de exibição
- **WHEN** o usuário altera o filtro de exibição da sub-aba VWAP
- **THEN** o filtro global da watchlist, a seleção de tickers no Listbox, o filtro da sub-aba Performance e as demais sub-abas NÃO DEVEM ser alterados

#### Scenario: Seleção do filtro preservada em atualizações
- **WHEN** os dados são recarregados ou a sub-aba é atualizada com um filtro selecionado
- **THEN** o filtro selecionado DEVE ser mantido e reaplicado aos novos dados, com default `Todos` na primeira exibição

#### Scenario: Resultado vazio pelo filtro mantém o combobox ativo
- **WHEN** o filtro selecionado não deixa nenhum ticker para exibir
- **THEN** o combobox DEVE permanecer ativo e o gráfico DEVE exibir `Nenhum ticker acima da linha.` ou `Nenhum ticker abaixo da linha.`, conforme a direção selecionada

### Requirement: Orientação da sub-aba VWAP menciona o filtro de exibição

O texto de orientação da sub-aba VWAP DEVE mencionar o combobox de exibição `Todos`/`Acima da linha`/`Abaixo da linha` e explicar que o critério é o último preço em relação ao VWAP do período. Também DEVE mencionar que o filtro global da watchlist restringe os tickers ativos sobre os quais o filtro local é aplicado.

#### Scenario: Orientação descreve o filtro
- **WHEN** o usuário seleciona a sub-aba VWAP
- **THEN** o OrientationPanel DEVE mencionar o filtro de exibição acima/abaixo da linha e o critério baseado no último preço frente ao VWAP

#### Scenario: Orientação descreve o filtro global
- **WHEN** o usuário seleciona a sub-aba VWAP
- **THEN** o OrientationPanel DEVE mencionar que o filtro global da watchlist restringe os tickers ativos exibidos

### Requirement: Contagem de tickers
O sistema DEVE exibir um label ao lado do campo de tickers indicando a quantidade total ou ativa, dependendo do modo atual e do filtro global:
- Modo visualização: "Tickers (N)" com N = total de tickers no Listbox; "Exibindo M de N ativos" quando houver filtro global ativo, com M = tickers ativos
- Modo edição: "Tickers (N)" com N = total de tickers no Text widget

#### Scenario: Label no modo visualização com todos marcados
- **WHEN** dados de 37 tickers são carregados e não há filtro global ativo
- **THEN** o label DEVE mostrar "Tickers (37)"

#### Scenario: Label no modo visualização com seleção parcial
- **WHEN** o filtro global deixa 15 dos 37 tickers ativos
- **THEN** o label DEVE mostrar "Exibindo 15 de 37 ativos"

#### Scenario: Label no modo edição
- **WHEN** o usuário alterna para modo edição com 37 tickers carregados
- **THEN** o label DEVE mostrar "Tickers (37)"

### Requirement: Botões de índice IBOV, IDIV e IFIX

O sistema DEVE exibir três botões — "IBOV", "IDIV" e "IFIX" — na barra superior do TickerList, após um separador vertical do grupo de ações da watchlist (Editar e Filtrar Fundamentos). Cada botão, quando pressionado, DEVE baixar a carteira teórica diária do respectivo índice via API B3 e **substituir** o conteúdo do Listbox pelos tickers obtidos. Durante todo o processo de download e análise, todos os botões da aplicação DEVEM ser desabilitados e restaurados ao estado anterior ao finalizar (conforme especificado em `loading-state-management`).

#### Scenario: Botão IBOV carrega carteira do IBOV com loading state
- **WHEN** o usuário clica no botão "IBOV"
- **THEN** o sistema DEVE desabilitar todos os botões, baixar a carteira do IBOV, preencher o campo de tickers com os tickers obtidos, processar os dados, e restaurar os botões ao estado anterior

#### Scenario: Botão IFIX carrega carteira do IFIX com loading state
- **WHEN** o usuário clica no botão "IFIX"
- **THEN** o sistema DEVE desabilitar todos os botões, baixar a carteira do IFIX, preencher o campo de tickers com os tickers obtidos, processar os dados, e restaurar os botões ao estado anterior

#### Scenario: Falha no download de um índice
- **WHEN** o usuário clica em um botão de índice, o download falha, e a lista de tickers NÃO é alterada
- **THEN** o sistema DEVE exibir uma mensagem de erro na barra de status e restaurar os botões ao estado anterior

### Requirement: Preenchimento automático com IDIV quando lista vazia

O sistema DEVE, quando a lista de tickers estiver vazia e o usuário pressionar "Carregar", buscar automaticamente a carteira do **IDIV** e preencher o Listbox com os tickers do índice. Durante esta operação, todos os botões DEVEM ser desabilitados.

#### Scenario: Carregar com lista vazia desabilita botões
- **WHEN** a lista de tickers está vazia e o usuário clica em "Carregar"
- **THEN** o sistema DEVE desabilitar todos os botões, buscar a carteira IDIV, preencher o Listbox com os tickers obtidos, manter todos os tickers ativos, carregar os dados, e restaurar os botões

#### Scenario: Erro na busca IDIV com lista vazia restaura botões
- **WHEN** a lista de tickers está vazia, o sistema tenta buscar IDIV, a busca falha, e NÃO carrega dados
- **THEN** o sistema DEVE exibir uma mensagem de erro e restaurar os botões ao estado anterior

#### Scenario: Lista já preenchida mantém loading state
- **WHEN** a lista de tickers contém tickers e o usuário clica em "Carregar"
- **THEN** o sistema DEVE desabilitar todos os botões, carregar os dados para todos os tickers existentes no Listbox, e restaurar os botões ao finalizar

### Requirement: Comboboxes de ticker da Análise Geral removidos
Os comboboxes de seleção de ticker nas abas VWAP, Quadrantes e Dominância do Pregão foram removidos. A seleção dos tickers exibidos na Análise Geral é definida pelo filtro global da watchlist, com default de todos os tickers. Todos os gráficos da Análise Geral usam os tickers ativos definidos pelo filtro global.

A regra de exibição de setas (quiver) no gráfico de Quadrantes é mantida: setas são exibidas quando apenas 1 ticker está ativo.

#### Scenario: VWAP exibe todos os tickers selecionados
- **WHEN** a watchlist possui 5 tickers, não há filtro global ativo, o filtro de exibição está no default `Todos` e o usuário navega para a aba VWAP
- **THEN** o histograma VWAP DEVE exibir dados para todos os 5 tickers

#### Scenario: Quadrantes com setas quando 1 ticker selecionado
- **WHEN** o filtro global deixa exatamente 1 ticker ativo e o usuário navega para a aba Quadrantes
- **THEN** o gráfico de quadrantes DEVE exibir setas (quiver) para o ticker ativo

#### Scenario: Quadrantes sem setas quando múltiplos tickers
- **WHEN** o filtro global deixa 3 tickers ativos e o usuário navega para a aba Quadrantes
- **THEN** o gráfico de quadrantes DEVE exibir pontos sem setas

### Requirement: Carga de dados usa todos os tickers da lista
O método `_ensure_tickers()` DEVE usar `get_all_listbox_tickers()` para obter a lista completa de tickers, independentemente do filtro global ativo. O filtro global só afeta a exibição nos painéis, não a carga de dados.

#### Scenario: Carga com tickers desmarcados
- **WHEN** o usuário tem 30 tickers no Listbox, o filtro global deixa 20 tickers ativos e o usuário clica em "Carregar"
- **THEN** os dados DEVEM ser carregados para todos os 30 tickers (não apenas os 20 ativos)

### Requirement: Sub-aba Fundamentos na Análise Geral
O sistema DEVE adicionar uma sub-aba "Fundamentos" como a **primeira** sub-aba do sub-notebook da aba "Análise Geral", exibindo uma tabela fundamentalista para os tickers ativos da watchlist (todos por default, restritos pelo filtro global). A sub-aba "Fundamentos" DEVE preceder "VWAP", "Quadrantes" e "Dominância do Pregão".

#### Scenario: Sub-aba Fundamentos é a primeira
- **WHEN** o usuário navega para a aba "Análise Geral"
- **THEN** a primeira sub-aba do sub-notebook DEVE ser "Fundamentos"

#### Scenario: Sub-aba Fundamentos exibe tabela
- **WHEN** o usuário navega para a aba "Análise Geral" e seleciona a sub-aba "Fundamentos"
- **THEN** o sistema DEVE exibir uma tabela com uma linha por ticker ativo da watchlist

#### Scenario: Tabela usa os tickers do Listbox
- **WHEN** o filtro global deixa 5 de 20 tickers ativos e o usuário navega para a sub-aba "Fundamentos"
- **THEN** a tabela DEVE exibir os dados fundamentalistas para os 5 tickers ativos
