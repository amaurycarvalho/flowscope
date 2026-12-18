# Spec Delta

## MODIFIED Requirements

### Requirement: Sub-aba Performance na Análise Geral

O sistema DEVE adicionar a sub-aba "Performance" ao sub-notebook da aba "Análise Geral", posicionada entre "Dominância do Pregão" e "Rede de Correlação". A sub-aba DEVE ser atualizada ao ser selecionada e DEVE usar os tickers ativos definidos pelo filtro global da watchlist.

#### Scenario: Sub-aba presente na Análise Geral
- **WHEN** o usuário navega para a aba "Análise Geral"
- **THEN** o sistema DEVE exibir a sub-aba "Performance" entre "Dominância do Pregão" e "Rede de Correlação"

#### Scenario: Seleção da sub-aba renderiza o gráfico
- **WHEN** o usuário seleciona a sub-aba "Performance" com tickers ativos e dados já carregados
- **THEN** o sistema DEVE exibir o gráfico de excesso de retorno para os tickers elegíveis dentre os tickers ativos

### Requirement: Filtro de exibição acima/abaixo da linha na Performance

A sub-aba Performance DEVE exibir um combobox read-only de exibição com `Todos`, `Acima da linha` e `Abaixo da linha` (default `Todos`). O filtro local DEVE ser aplicado após o filtro global da watchlist e após a elegibilidade do benchmark selecionado, classificando pelo sinal do excesso de retorno (`excess_pp`): acima quando > 0, abaixo quando < 0; em 0 aparece apenas em `Todos`. O filtro NÃO DEVE alterar o cálculo, o benchmark, o filtro global da watchlist nem outras sub-abas.

#### Scenario: Filtro Acima da linha exibe apenas tickers acima do índice
- **WHEN** há um ticker com excesso positivo e outro com excesso negativo e o usuário seleciona `Acima da linha`
- **THEN** o gráfico DEVE exibir apenas o ticker com excesso positivo

#### Scenario: Filtro Abaixo da linha exibe apenas tickers abaixo do índice
- **WHEN** há um ticker com excesso positivo e outro com excesso negativo e o usuário seleciona `Abaixo da linha`
- **THEN** o gráfico DEVE exibir apenas o ticker com excesso negativo

#### Scenario: Ticker com excesso zero aparece apenas em Todos
- **WHEN** o excesso de retorno de um ticker é exatamente 0 p.p.
- **THEN** esse ticker DEVE aparecer apenas com o filtro `Todos`, e NÃO DEVE aparecer em `Acima da linha` nem em `Abaixo da linha`

#### Scenario: Filtro aplicado após a elegibilidade do benchmark
- **WHEN** o filtro `Acima da linha` está selecionado e existem tickers não elegíveis ao benchmark (ETF, BDR ou tipo desconhecido)
- **THEN** os tickers não elegíveis NÃO DEVEM aparecer, mesmo que tenham excesso positivo na fonte

#### Scenario: Troca de benchmark mantém o filtro de exibição
- **WHEN** o usuário está com um filtro de exibição selecionado e troca o benchmark
- **THEN** o filtro de exibição DEVE ser mantido e reaplicado aos tickers elegíveis do novo benchmark

#### Scenario: Filtro é independente das demais sub-abas e do Listbox
- **WHEN** o usuário altera o filtro de exibição da sub-aba Performance
- **THEN** o benchmark selecionado, o filtro global da watchlist, a seleção visual do Listbox e o filtro da sub-aba VWAP NÃO DEVEM ser alterados

#### Scenario: Seleção do filtro preservada em atualizações
- **WHEN** os dados são recalculados ou a sub-aba é atualizada com um filtro selecionado
- **THEN** o filtro selecionado DEVE ser mantido e reaplicado aos novos resultados, com default `Todos` na primeira exibição

### Requirement: Seleção do benchmark e elegibilidade por tipo de ativo

O combobox de benchmark DEVE oferecer IFIX quando houver ao menos um FII entre os tickers ativos e IBOV e IDIV quando houver ao menos uma ação. O default DEVE ser IFIX para o primeiro ticker ativo FII e IBOV para o primeiro ticker ativo ação. As opções e o default DEVEM ser derivados dos tickers ativos após o filtro global e recalculados quando o filtro mudar.

#### Scenario: Watchlist só com FIIs
- **WHEN** os tickers ativos são todos FIIs
- **THEN** o combobox DEVE oferecer apenas IFIX

#### Scenario: Watchlist só com ações
- **WHEN** os tickers ativos são todos ações
- **THEN** o combobox DEVE oferecer IBOV e IDIV, sem IFIX

#### Scenario: Default pelo primeiro ticker
- **WHEN** o primeiro ticker ativo é um FII
- **THEN** o benchmark inicial DEVE ser IFIX

#### Scenario: Default para ação
- **WHEN** o primeiro ticker ativo é uma ação
- **THEN** o benchmark inicial DEVE ser IBOV

#### Scenario: Filtro global restringe benchmarks disponíveis
- **WHEN** o filtro global deixa apenas FIIs ativos
- **THEN** o combobox de benchmark DEVE oferecer apenas IFIX e usar IFIX como default

#### Scenario: Filtro global sem tickers elegíveis
- **WHEN** o filtro global não deixa nenhum ticker FII ou ação ativo
- **THEN** o combobox de benchmark DEVE ficar desabilitado e o painel DEVE exibir estado vazio sem barras

### Requirement: Elegibilidade dos tickers por benchmark

Apenas tickers do tipo correspondente ao benchmark DEVEM entrar no gráfico: FII no IFIX; ação no IBOV ou IDIV. ETF, BDR e tickers de tipo desconhecido NÃO DEVEM entrar no gráfico.

#### Scenario: IFIX exibe apenas FIIs
- **WHEN** o benchmark selecionado é IFIX
- **THEN** apenas tickers ativos do tipo FII DEVEM ser exibidos

#### Scenario: IBOV e IDIV exibem apenas ações
- **WHEN** o benchmark selecionado é IBOV ou IDIV
- **THEN** apenas tickers ativos do tipo ação DEVEM ser exibidos

#### Scenario: Tipos não elegíveis ficam fora
- **WHEN** os tickers ativos contêm ETF, BDR ou ticker de tipo desconhecido
- **THEN** esses tickers NÃO DEVEM aparecer no gráfico

### Requirement: Orientação da sub-aba

O OrientationPanel DEVE exibir o conteúdo da sub-aba "Performance" com objetivo, pergunta respondida, indicadores envolvidos, como interpretar, a limitação de eventos societários, a menção ao filtro global da watchlist e a menção ao filtro de exibição acima/abaixo da linha baseado no excesso de retorno em relação ao índice.

#### Scenario: Conteúdo da orientação
- **WHEN** o usuário seleciona a sub-aba "Performance"
- **THEN** o OrientationPanel DEVE exibir o título e o texto explicativo da sub-aba

#### Scenario: Orientação descreve o filtro de exibição
- **WHEN** o usuário seleciona a sub-aba "Performance"
- **THEN** o OrientationPanel DEVE mencionar o combobox `Todos`/`Acima da linha`/`Abaixo da linha` e explicar que o critério é o sinal do excesso de retorno em relação ao benchmark

#### Scenario: Orientação descreve o filtro global
- **WHEN** o usuário seleciona a sub-aba "Performance"
- **THEN** o OrientationPanel DEVE mencionar que os tickers ativos vêm do filtro global da watchlist e que os benchmarks são derivados desses tickers
