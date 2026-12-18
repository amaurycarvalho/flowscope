## Purpose

Define the per-ticker analysis interface, including ticker selection via TickerList and sub-tabs for price dominance, financial flow, institutional participation, movement efficiency, and a general summary.

## Requirements

### Requirement: Seleção de ticker via tabela de Fundamentos

O sistema DEVE derivar o ticker analisado na aba "Análise do Ticker" da linha selecionada na tabela da sub-aba "Fundamentos" (aba "Análise Geral"). A seleção da tabela DEVE ser a única fonte do ticker para todas as sub-abas de indicadores e para a cópia CSV da "Análise do Ticker".

Quando houver dados de fundamentos, o sistema DEVE selecionar automaticamente a primeira linha visível da tabela; quando não houver dados ou o filtro global não deixar linhas visíveis, NÃO DEVE haver linha selecionada. Se o filtro global esconder a linha do ticker atual, o ticker analisado DEVE ser preservado; ao limpar o filtro, a linha DEVE ser reselecionada se o ticker continuar nos dados. Se o ticker atual deixar de existir nos dados, o sistema DEVE adotar a primeira linha visível ou ficar sem ticker analisado se não houver linha visível.

#### Scenario: Linha selecionada define o ticker analisado

- **WHEN** o usuário seleciona a linha do ticker VALE3 na tabela de Fundamentos e navega para "Análise do Ticker"
- **THEN** todas as sub-abas de indicadores DEVEM exibir dados de VALE3

#### Scenario: Seleção inicial automática

- **WHEN** a análise fundamentalista conclui com dados para PETR4, VALE3 e ITUB4 e nenhuma linha está selecionada
- **THEN** o sistema DEVE selecionar automaticamente a primeira linha visível (PETR4) e usá-la como ticker analisado

#### Scenario: Sem dados não há ticker analisado

- **WHEN** não há dados de fundamentos carregados
- **THEN** a tabela NÃO DEVE ter linha selecionada e as sub-abas da "Análise do Ticker" NÃO DEVEM exibir indicadores de nenhum ticker

#### Scenario: Seleção desvinculada da TickerList

- **WHEN** o usuário altera a seleção visual na TickerList sem alterar a linha selecionada na tabela de Fundamentos
- **THEN** o ticker analisado nas sub-abas da "Análise do Ticker" DEVE permanecer o da tabela de Fundamentos

#### Scenario: Duplo-clique seleciona e navega

- **WHEN** o usuário dá duplo-clique em uma linha visível da tabela de Fundamentos
- **THEN** o sistema DEVE selecionar o ticker da linha e mudar o foco para "Análise do Ticker", preservando a sub-aba que já estava ativa nessa aba

#### Scenario: Seleção preservada após recarga

- **WHEN** os dados de fundamentos são recarregados e o ticker antes selecionado continua presente e visível na tabela
- **THEN** a linha desse ticker DEVE permanecer selecionada e continuar sendo o ticker analisado

#### Scenario: Filtro esconde a linha do ticker atual

- **WHEN** o filtro global de Fundamentos deixa de exibir a linha do ticker atualmente selecionado
- **THEN** a linha desse ticker deixa de estar selecionada na tabela, mas o ticker DEVE continuar sendo o ticker analisado nas sub-abas da "Análise do Ticker"

#### Scenario: Limpeza do filtro restaura a seleção

- **WHEN** o filtro global é removido e o ticker analisado continua presente nos dados
- **THEN** a linha desse ticker DEVE voltar a ser selecionada na tabela de Fundamentos

#### Scenario: Filtro sem resultados preserva o ticker analisado

- **WHEN** o filtro global não deixa nenhuma linha visível na tabela de Fundamentos e existe um ticker analisado corrente
- **THEN** a tabela NÃO DEVE ter linha selecionada e o ticker analisado DEVE permanecer o mesmo nas sub-abas da "Análise do Ticker"

#### Scenario: Ticker atual ausente nos novos dados

- **WHEN** os dados de fundamentos são recarregados sem o ticker atualmente analisado
- **THEN** o sistema DEVE selecionar a primeira linha visível como novo ticker analisado, ou ficar sem ticker analisado se não houver linha visível

### Requirement: Ordem das sub-abas da Análise do Ticker

As sub-abas de primeiro nível da "Análise do Ticker" DEVEM ser exibidas na ordem: "Evolução", "Documentos" e "Mapa Mental". A sub-aba "Evolução" DEVE conter as sub-abas internas, nesta ordem: "Fundamentos", "Dominância", "Amplitude de Preço" e "Fluxo Financeiro". Somente sub-abas com painel implementado DEVEM ser renderizadas; sub-abas sem painel implementado NÃO DEVEM aparecer, nem mesmo como abas desabilitadas.

#### Scenario: Ordem das sub-abas

- **WHEN** o usuário navega para "Análise do Ticker"
- **THEN** a primeira sub-aba DEVE ser "Evolução", seguida por "Documentos" e "Mapa Mental"

#### Scenario: Ordem das sub-abas internas de Evolução

- **WHEN** o usuário seleciona "Evolução"
- **THEN** as sub-abas internas DEVEM ser "Fundamentos", "Dominância", "Amplitude de Preço" e "Fluxo Financeiro", nesta ordem

#### Scenario: Sub-abas sem painel não são exibidas

- **WHEN** o usuário navega para "Análise do Ticker"
- **THEN** as sub-abas "Participação Institucional", "Eficiência do Movimento" e "Resumo Geral" NÃO DEVEM estar presentes no notebook

### Requirement: Atualização ao trocar seleção

O sistema DEVE atualizar as sub-abas da "Análise do Ticker" quando o ticker selecionado na tabela de Fundamentos mudar. A atualização DEVE ocorrer ao exibir a aba ou quando a seleção mudar enquanto a aba estiver visível, inclusive quando a aba ativa estiver dentro de "Evolução".

#### Scenario: Troca de ticker atualiza abas

- **WHEN** o usuário está na sub-aba "Evolução → Dominância" visualizando PETR4, volta para a tabela de Fundamentos, seleciona VALE3 e retorna para "Análise do Ticker"
- **THEN** o gráfico DEVE atualizar para mostrar dados de VALE3

#### Scenario: Mesmo ticker mantém os painéis

- **WHEN** o usuário retorna para "Análise do Ticker" sem alterar a linha selecionada na tabela de Fundamentos
- **THEN** os painéis DEVEM continuar exibindo o mesmo ticker

### Requirement: Placeholder para Amplitude de Preço

A sub-aba "Amplitude de Preço", contida em "Evolução", DEVE exibir os indicadores de preço: Range, Range%, Typical Price, Median Price, Weighted Close.

#### Scenario: Exibição dos indicadores de preço

- **WHEN** o usuário seleciona a sub-aba "Amplitude de Preço" em "Evolução"
- **THEN** o sistema DEVE exibir Range, Range%, Typical Price, Median Price e Weighted Close para o ticker selecionado

### Requirement: Gauge horizontal divergente do Daily Money Flow

O sistema DEVE exibir um gauge horizontal divergente centrado em 0, onde o Daily Money Flow do último pregão é representado como uma barra colorida que se estende para a direita (fluxo comprador, verde) ou para a esquerda (fluxo vendedor, vermelho).

#### Scenario: Fluxo comprador exibido à direita

- **WHEN** o Daily Money Flow do último pregão é +R$ 8.100.000
- **THEN** o gauge DEVE exibir uma barra verde à direita do centro, proporcional à magnitude do valor

#### Scenario: Fluxo vendedor exibido à esquerda

- **WHEN** o Daily Money Flow do último pregão é -R$ 3.200.000
- **THEN** o gauge DEVE exibir uma barra vermelha à esquerda do centro, proporcional à magnitude do valor

#### Scenario: Fluxo neutro

- **WHEN** o Daily Money Flow do último pregão é R$ 0
- **THEN** o gauge DEVE exibir apenas o centro, sem barras coloridas

### Requirement: Classificação qualitativa do fluxo financeiro

O sistema DEVE classificar o fluxo financeiro usando score normalizado `score = daily_money_flow / fin_vol` do último pregão, com os seguintes thresholds simétricos:

- `score > +0,15`: "Fluxo Muito Forte" (comprador)
- `+0,08 < score <= +0,15`: "Fluxo Forte"
- `+0,03 < score <= +0,08`: "Fluxo Moderado"
- `+0,01 < score <= +0,03`: "Fluxo Fraco"
- `-0,01 <= score <= +0,01`: "Neutro"
- `-0,03 <= score < -0,01`: "Fluxo Fraco" (vendedor)
- `-0,08 <= score < -0,03`: "Fluxo Moderado"
- `-0,15 <= score < -0,08`: "Fluxo Forte"
- `score < -0,15`: "Fluxo Muito Forte" (vendedor)

#### Scenario: Score +0,12 classifica como Fluxo Forte

- **WHEN** daily_money_flow = +R$ 8.100.000 e fin_vol = R$ 67.500.000 (score = +0,12)
- **THEN** a classificação DEVE ser "Fluxo Forte" com score +0,12

#### Scenario: Score -0,05 classifica como Fluxo Moderado (vendedor)

- **WHEN** daily_money_flow = -R$ 2.500.000 e fin_vol = R$ 50.000.000 (score = -0,05)
- **THEN** a classificação DEVE ser "Fluxo Moderado" com score -0,05

#### Scenario: Score +0,005 classifica como Neutro

- **WHEN** daily_money_flow = +R$ 200.000 e fin_vol = R$ 40.000.000 (score = +0,005)
- **THEN** a classificação DEVE ser "Neutro" com score +0,005

### Requirement: Money Flow Volume acumulado como contexto

O sistema DEVE exibir o Money Flow Volume acumulado do período como texto de contexto no mesmo eixo do gauge principal, com o rótulo "Acum. {N}d: R$ {valor}".

#### Scenario: Acumulado de 7 dias exibido no gauge

- **WHEN** o período tem 7 pregões e money_flow_volume acumulado = +R$ 52.300.000
- **THEN** o texto "Acum. 7d: +R$ 52.300.000" DEVE ser exibido no canto inferior direito do gauge

#### Scenario: Período de 1 dia

- **WHEN** o período tem apenas 1 pregão
- **THEN** o texto DEVE ser "Acum. 1d: R$ {valor}" (não "7d")

### Requirement: Marcador de CLV no gauge principal

O sistema DEVE exibir um marcador visual (triângulo ou linha vertical) sobreposto ao gauge, indicando a posição do CLV do último pregão na escala de -1 a +1.

#### Scenario: CLV +0,81 mostra marcador à direita

- **WHEN** o CLV do último pregão é +0,81
- **THEN** o gauge DEVE exibir um marcador na posição +0,81, próximo ao extremo direito

#### Scenario: CLV -0,32 mostra marcador à esquerda

- **WHEN** o CLV do último pregão é -0,32
- **THEN** o gauge DEVE exibir um marcador na posição -0,32, no lado esquerdo

### Requirement: Barra empilhada de Buying Pressure vs Selling Pressure

O sistema DEVE exibir uma barra horizontal empilhada mostrando a proporção entre Buying Pressure e Selling Pressure do último pregão, com cores verde (compra) e vermelha (venda).

#### Scenario: Buying Pressure 72%, Selling Pressure 28%

- **WHEN** Buying Pressure = 0,72 e Selling Pressure = 0,28
- **THEN** a barra DEVE exibir 72% verde à esquerda e 28% vermelha à direita, com labels "Compra 72%" e "Venda 28%"

#### Scenario: Buying Pressure 100%

- **WHEN** Buying Pressure = 1,0 e Selling Pressure = 0,0
- **THEN** a barra DEVE ser inteiramente verde com label "Compra 100%"

### Requirement: Range Percentual como contexto auxiliar

O sistema DEVE exibir o Range Percentual do último pregão como texto de contexto, indicando a amplitude relativa do dia.

#### Scenario: Range Percentual de 2,5% exibido como contexto

- **WHEN** range_percentual do último pregão = 2,5%
- **THEN** o valor DEVE ser exibido como texto de contexto, ex.: "Range: 2,5%"

### Requirement: Hover tooltip com detalhes do pregão

O sistema DEVE exibir um tooltip ao passar o mouse sobre o gauge principal, mostrando valores numéricos do pregão.

#### Scenario: Mouse sobre o gauge exibe tooltip

- **WHEN** o usuário move o mouse sobre a área do gauge
- **THEN** o tooltip DEVE exibir: Daily Money Flow, Money Flow Volume acumulado, CLV, Score, Classificação, Volume Financeiro, Range Percentual

### Requirement: Summary callback para resumo textual

O sistema DEVE aceitar um `summary_callback` no construtor e invocá-lo durante `update()` com um texto-resumo em português descrevendo o fluxo financeiro do ticker.

#### Scenario: Summary gerado para fluxo comprador forte

- **WHEN** daily_money_flow = +R$ 8.100.000, score = +0,12 (Fluxo Forte), CLV = +0,81, Buying Pressure = 72%
- **THEN** o callback DEVE receber texto contendo "fluxo financeiro comprador forte" e "elevada convicção"

#### Scenario: Summary gerado para fluxo vendedor fraco

- **WHEN** daily_money_flow = -R$ 500.000, score = -0,01 (Neutro), CLV = -0,10, Buying Pressure = 48%
- **THEN** o callback DEVE receber texto contendo "fluxo equilibrado" e "baixa convicção"

### Requirement: Classificador MoneyFlow isolado em módulo próprio

O sistema DEVE implementar o classificador de fluxo financeiro em `src/flowscope/domain/strategies/classifiers/money_flow.py`, seguindo o mesmo padrão de `dominance.py` e `conviction.py`.

#### Scenario: Módulo exporta MoneyFlowClassification e classify_money_flow

- **WHEN** um painel importa `from flowscope.domain.strategies.classifiers.money_flow import classify_money_flow, MoneyFlowClassification`
- **THEN** a função `classify_money_flow(score: float)` DEVE retornar uma `MoneyFlowClassification` com `label`, `short_label`, `color` e `score`
