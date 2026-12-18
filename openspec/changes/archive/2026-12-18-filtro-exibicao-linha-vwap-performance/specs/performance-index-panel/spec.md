# Spec Delta

## ADDED Requirements

### Requirement: Filtro de exibição acima/abaixo da linha na Performance

A sub-aba Performance DEVE exibir um combobox read-only de exibição com `Todos`, `Acima da linha` e `Abaixo da linha` (default `Todos`). O filtro DEVE ser aplicado após a elegibilidade do benchmark selecionado, classificando pelo sinal do excesso de retorno (`excess_pp`): acima quando > 0, abaixo quando < 0; em 0 aparece apenas em `Todos`. O filtro NÃO DEVE alterar o cálculo, o benchmark, a seleção do Listbox nem outras sub-abas.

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
- **THEN** o benchmark selecionado, a seleção de tickers no Listbox e o filtro da sub-aba VWAP NÃO DEVEM ser alterados

#### Scenario: Seleção do filtro preservada em atualizações
- **WHEN** os dados são recalculados ou a sub-aba é atualizada com um filtro selecionado
- **THEN** o filtro selecionado DEVE ser mantido e reaplicado aos novos resultados, com default `Todos` na primeira exibição

### Requirement: Estado vazio do filtro de exibição da Performance

Quando o filtro de exibição da Performance não deixar nenhum ticker, o painel DEVE manter o combobox ativo e exibir a mensagem específica da direção: `Nenhum ticker acima da linha.` ou `Nenhum ticker abaixo da linha.`, distinta das mensagens de ausência de dados e de benchmark indisponível.

#### Scenario: Sem tickers acima da linha
- **WHEN** o filtro `Acima da linha` está selecionado e nenhum ticker elegível tem excesso positivo
- **THEN** o painel DEVE exibir `Nenhum ticker acima da linha.` e manter o combobox ativo

#### Scenario: Sem tickers abaixo da linha
- **WHEN** o filtro `Abaixo da linha` está selecionado e nenhum ticker elegível tem excesso negativo
- **THEN** o painel DEVE exibir `Nenhum ticker abaixo da linha.` e manter o combobox ativo

## MODIFIED Requirements

### Requirement: Orientação da sub-aba

O OrientationPanel DEVE exibir o conteúdo da sub-aba "Performance" com objetivo, pergunta respondida, indicadores envolvidos, como interpretar, a limitação de eventos societários e a menção ao filtro de exibição acima/abaixo da linha baseado no excesso de retorno em relação ao índice.

#### Scenario: Conteúdo da orientação
- **WHEN** o usuário seleciona a sub-aba "Performance"
- **THEN** o OrientationPanel DEVE exibir o título e o texto explicativo da sub-aba

#### Scenario: Orientação descreve o filtro de exibição
- **WHEN** o usuário seleciona a sub-aba "Performance"
- **THEN** o OrientationPanel DEVE mencionar o combobox `Todos`/`Acima da linha`/`Abaixo da linha` e explicar que o critério é o sinal do excesso de retorno em relação ao benchmark
