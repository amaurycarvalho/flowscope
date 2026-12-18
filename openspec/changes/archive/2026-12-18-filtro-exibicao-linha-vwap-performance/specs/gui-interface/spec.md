# Spec Delta

## ADDED Requirements

### Requirement: Filtro de exibição acima/abaixo da linha no VWAP

A sub-aba VWAP DEVE exibir um combobox read-only de exibição com `Todos`, `Acima da linha` e `Abaixo da linha` (default `Todos`). O filtro DEVE ser aplicado sobre os tickers selecionados no Listbox, classificando pelo sinal do desvio percentual do último preço em relação ao VWAP do período: acima quando > 0, abaixo quando < 0; em 0 aparece apenas em `Todos`. NÃO DEVE alterar a seleção do Listbox nem outras sub-abas.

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
- **THEN** a seleção de tickers no Listbox, o filtro da sub-aba Performance e as demais sub-abas NÃO DEVEM ser alterados

#### Scenario: Seleção do filtro preservada em atualizações
- **WHEN** os dados são recarregados ou a sub-aba é atualizada com um filtro selecionado
- **THEN** o filtro selecionado DEVE ser mantido e reaplicado aos novos dados, com default `Todos` na primeira exibição

#### Scenario: Resultado vazio pelo filtro mantém o combobox ativo
- **WHEN** o filtro selecionado não deixa nenhum ticker para exibir
- **THEN** o combobox DEVE permanecer ativo e o gráfico DEVE exibir `Nenhum ticker acima da linha.` ou `Nenhum ticker abaixo da linha.`, conforme a direção selecionada

### Requirement: Orientação da sub-aba VWAP menciona o filtro de exibição

O texto de orientação da sub-aba VWAP DEVE mencionar o combobox de exibição `Todos`/`Acima da linha`/`Abaixo da linha` e explicar que o critério é o último preço em relação ao VWAP do período.

#### Scenario: Orientação descreve o filtro
- **WHEN** o usuário seleciona a sub-aba VWAP
- **THEN** o OrientationPanel DEVE mencionar o filtro de exibição acima/abaixo da linha e o critério baseado no último preço frente ao VWAP

## MODIFIED Requirements

### Requirement: Gráfico de distribuição de preços VWAP
O sistema DEVE exibir um violin plot horizontal com o ticker no eixo X e o valor do desvio percentual do TradAvrgPric em relação ao VWAP no eixo Y, calculado como `(TradAvrgPric - VWAP) / VWAP × 100`. A largura do violino em cada faixa DEVE ser proporcional à soma de FinInstrmQty para aquele ticker em todo o período. Sobreposto ao violin plot, DEVE haver:
- Uma barra vertical (`vlines`) do menor MinPric ao maior MaxPric, normalizados pelo VWAP, com um marcador em 0% indicando o VWAP
- Um scatter plot destacando o LastPric de cada ticker normalizado pelo VWAP, referente à data mais recente do período
- Uma linha horizontal tracejada em Y = 0% representando o VWAP

O eixo Y DEVE exibir o rótulo "Diferença do VWAP (%)" e os limites DEVEM ser simétricos em torno de 0%.

#### Scenario: Exibição do violin plot com eixo normalizado
- **WHEN** dados de múltiplos tickers são carregados e a sub-aba VWAP está selecionada
- **THEN** o sistema DEVE exibir um violin plot horizontal com perfil de volume (largura ∝ Σ FinInstrmMty por bucket), barra vertical vlines (MinPric–MaxPric normalizados, marcador VWAP em 0%), scatter (LastPric normalizado), e linha tracejada em Y = 0%

#### Scenario: Ticker com dados de um único dia
- **WHEN** um ticker possui dados em apenas 1 dia
- **THEN** o violin plot DEVE exibir uma forma estreita centrada em 0% (TradAvrgPric = VWAP), com barra vertical mostrando MinPric = MaxPric normalizados e VWAP = TradAvrgPric em 0%

#### Scenario: Sem dados para exibir
- **WHEN** não há dados carregados
- **THEN** o sistema DEVE exibir o estado vazio com a mensagem "Sem dados"

### Requirement: Comboboxes de ticker da Análise Geral removidos
Os comboboxes de seleção de ticker nas abas VWAP, Quadrantes e Dominância do Pregão foram removidos. A seleção de tickers é feita exclusivamente pelo Listbox no TickerList. Todos os gráficos da Análise Geral usam os tickers selecionados no Listbox.

A regra de exibição de setas (quiver) no gráfico de Quadrantes é mantida: setas são exibidas quando apenas 1 ticker está selecionado no Listbox.

#### Scenario: VWAP exibe todos os tickers selecionados
- **WHEN** o usuário seleciona 5 tickers no Listbox, mantém o filtro de exibição no default `Todos` e navega para a aba VWAP
- **THEN** o histograma VWAP DEVE exibir dados para todos os 5 tickers

#### Scenario: Quadrantes com setas quando 1 ticker selecionado
- **WHEN** o usuário seleciona exatamente 1 ticker no Listbox e navega para a aba Quadrantes
- **THEN** o gráfico de quadrantes DEVE exibir setas (quiver) para o ticker selecionado

#### Scenario: Quadrantes sem setas quando múltiplos tickers
- **WHEN** o usuário seleciona 3 tickers no Listbox e navega para a aba Quadrantes
- **THEN** o gráfico de quadrantes DEVE exibir pontos sem setas
