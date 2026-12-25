# Spec Delta

## MODIFIED Requirements

### Requirement: Colunas da tabela fundamentalista

A tabela fundamentalista DEVE exibir, nesta ordem, as colunas: Ticker, Nome, Tipo (`Papel`/`FII`), Sub-tipo, P (Cotação), Preço Típico, P / PT, Graham, Buffett, Análise técnica, VP (VP/Cota), P/VP, P/L, Dividend Yield, Última data-com, Último dividendo, Dividendo anterior, Tendência do dividendo, Shorts%, Volume de Shorts, Fechamento Shorts, Risco Fechamento, FFO/Receita (12m), FFO/Receita (3m), FFO Trend, Dividendos/Receita (12m), Dividendos/Receita (3m), Dividendos/FFO (12m), Dividendos/FFO (3m), Nº de cotas, Nº de cotistas, Classe de cotistas, Patrimônio, Classe de patrimônio, Data de referência, Informações adicionais e Dados fiscais. A coluna `Análise técnica` DEVE ocupar a posição imediatamente após `Buffett` e imediatamente antes de `VP (VP/Cota)`. As colunas de resultado `Graham`, `Buffett` e `Análise técnica` DEVEM ficar ocultas por padrão, podendo ser reexibidas pela seleção de colunas do diálogo `Filtrar Fundamentos`. A coluna `Nº de cotas` DEVE ser exibida imediatamente antes de `Nº de cotistas`, com a quantidade de cotas/ações emitidas formatada como inteiro com separador de milhar. As colunas `Shorts%`, `Volume de Shorts`, `Fechamento Shorts` e `Risco Fechamento` DEVEM ser exibidas imediatamente após `Tendência do dividendo` e imediatamente antes de `FFO/Receita (12m)`. As colunas `FFO Yield`, `P/FFO` e `Dividend Payout (DY/FFOY)` NÃO DEVEM mais ser exibidas.

#### Scenario: Colunas de identidade preenchidas
- **WHEN** a tabela é renderizada para um ticker conhecido
- **THEN** as colunas Ticker, Nome, Tipo e Sub-tipo DEVEM estar preenchidas

#### Scenario: Coluna Análise técnica posicionada após Buffett
- **WHEN** a tabela é renderizada
- **THEN** a coluna `Análise técnica` DEVE ocupar a posição imediatamente após `Buffett` e imediatamente antes de `VP (VP/Cota)`, ficando oculta por padrão

#### Scenario: Colunas de resultado ocultas por padrão
- **WHEN** a tabela é renderizada com dados para os tickers e o usuário não configurou colunas manualmente
- **THEN** as colunas `Graham`, `Buffett` e `Análise técnica` NÃO DEVEM ser exibidas por padrão, mas PODEM ser reexibidas pela seleção de colunas do diálogo `Filtrar Fundamentos`

#### Scenario: Coluna Nº de cotas posicionada antes de Nº de cotistas
- **WHEN** a tabela é renderizada
- **THEN** a coluna `Nº de cotas` DEVE ser exibida imediatamente antes da coluna `Nº de cotistas`

#### Scenario: Nº de cotas formatado como inteiro com milhar
- **WHEN** a quantidade de cotas/ações emitidas do ticker está disponível
- **THEN** a coluna `Nº de cotas` DEVE exibir o valor como inteiro com separador de milhar, ou `N/A` quando ausente

#### Scenario: Coluna de dividendo anterior
- **WHEN** o ticker possui dividendo anterior consolidado
- **THEN** a coluna `Dividendo anterior` DEVE exibir o valor do dividendo imediatamente anterior ao último

#### Scenario: Dividend Payout (DY/FFOY)
- **WHEN** a tabela é renderizada
- **THEN** a coluna `Dividend Payout (DY/FFOY)` NÃO DEVE mais ser exibida, sendo substituída por `Dividendos/FFO (12m)` e `Dividendos/FFO (3m)`

#### Scenario: Preço e VP/Cota
- **WHEN** a fonte fornece a cotação e o VP/Cota do ticker
- **THEN** as colunas `P (Cotação)` e `VP (VP/Cota)` DEVEM exibir esses valores

#### Scenario: Coluna P/L
- **WHEN** a tabela é renderizada
- **THEN** a coluna `P/L` DEVE ser exibida imediatamente após a coluna `P/VP`

#### Scenario: FFO Trend posicionado após a margem de 3 meses
- **WHEN** a tabela é renderizada
- **THEN** a coluna `FFO Trend` DEVE ser exibida imediatamente após a coluna `FFO/Receita (3m)`

#### Scenario: Razões exibidas em percentual com uma casa decimal
- **WHEN** as razões de um FII estão disponíveis
- **THEN** `FFO/Receita`, `Dividendos/Receita` e `Dividendos/FFO` (12m e 3m) DEVEM ser exibidos em notação percentual com uma casa decimal

#### Scenario: Insumo negativo exibe texto
- **WHEN** a Receita ou o FFO de um período é negativo
- **THEN** a célula da razão correspondente DEVE exibir `Receita negativa`, `FFO negativo` ou `Receita e FFO negativos`

#### Scenario: Colunas FFO vazias para não elegível
- **WHEN** o ticker é do tipo `Papel` ou a fonte não fornece os insumos das razões
- **THEN** as colunas `FFO/Receita`, `Dividendos/Receita` e `Dividendos/FFO` DEVEM exibir `N/A`

#### Scenario: Métricas preenchidas quando disponíveis
- **WHEN** a fonte fornece Receita, FFO e Rend. Distribuído do ticker
- **THEN** as razões `FFO/Receita`, `Dividendos/Receita` e `Dividendos/FFO` e o `FFO Trend` DEVEM ser exibidos

#### Scenario: Novas colunas de cotistas e patrimônio
- **WHEN** a tabela é renderizada
- **THEN** as colunas de cotistas, classificação de cotistas, tamanho patrimonial, classificação patrimonial e data de referência DEVEM ser exibidas

#### Scenario: Colunas de short interest posicionadas após Tendência do dividendo
- **WHEN** a tabela é renderizada
- **THEN** as colunas `Shorts%`, `Volume de Shorts`, `Fechamento Shorts` e `Risco Fechamento` DEVEM ser exibidas imediatamente após `Tendência do dividendo` e imediatamente antes de `FFO/Receita (12m)`

#### Scenario: Shorts% e Fechamento Shorts exibidos como numéricos
- **WHEN** o `Shorts%` e o `SIR` de um ticker estão disponíveis
- **THEN** `Shorts%` DEVE ser exibido em notação percentual com uma casa decimal e `Fechamento Shorts` em dias, como razão com uma casa decimal e sufixo `d`

#### Scenario: Volume de Shorts e Risco Fechamento exibem rótulos
- **WHEN** o `Shorts%` e o `SIR` de um ticker estão disponíveis
- **THEN** `Volume de Shorts` e `Risco Fechamento` DEVEM exibir um dos rótulos `Inexistente`, `Muito Baixo`, `Baixo`, `Alto` ou `Muito Alto`

#### Scenario: Colunas de short interest vazias sem dado
- **WHEN** o ticker não possui estoque de empréstimos ou denominador aplicável
- **THEN** `Shorts%` e `Fechamento Shorts` DEVEM exibir `N/A` e `Volume de Shorts` e `Risco Fechamento` DEVEM exibir `Inexistente`, sem impedir a exibição das demais colunas

#### Scenario: Graham e Buffett posicionadas entre P / PT e VP
- **WHEN** a tabela é renderizada
- **THEN** as colunas `Graham`, `Buffett` e `Análise técnica` DEVEM ocupar essa ordem imediatamente após `P / PT` e antes de `VP (VP/Cota)`, ocultas por padrão até serem marcadas no diálogo

#### Scenario: Recomendações conclusivas exibem recomendação e confiança
- **WHEN** existem avaliações conclusivas Graham ou Buffett no perfil simplificado para o ticker
- **THEN** as colunas `Graham` e `Buffett` DEVEM exibir, respectivamente, `{Recomendação} · confiança {alta|média|baixa}` com uma das recomendações padronizadas `Excelente oportunidade`, `Oportunidade`, `Aguardar preço` ou `Evitar`

#### Scenario: Recomendações inconclusivas exibem motivo curto
- **WHEN** a avaliação simplificada de uma filosofia é `Inconclusivo`
- **THEN** a coluna correspondente DEVE exibir `Inconclusivo · dados insuficientes` quando faltar cobertura/evidência ou `Inconclusivo · dados essenciais ausentes` quando houver pendência essencial de classe, risco ou setor

#### Scenario: Recomendação indisponível
- **WHEN** o ticker não possui avaliação para uma das filosofias
- **THEN** a coluna correspondente DEVE exibir `N/A`, sem impedir a exibição das demais colunas

## ADDED Requirements

### Requirement: Conteúdo da coluna Análise técnica

A coluna `Análise técnica` DEVE exibir somente a classificação consolidada do resultado persistido — `Favorável`, `Moderadamente favorável`, `Neutro`, `Moderadamente desfavorável`, `Desfavorável` ou `Indisponível` — sem textos extensos, sem cálculo na renderização e sem depender de cor por célula.

#### Scenario: Classificação consolidada exibida
- **WHEN** existe resultado técnico válido para o ticker
- **THEN** a célula DEVE exibir a classificação consolidada correspondente ao sinal persistido

#### Scenario: Dados insuficientes
- **WHEN** o resultado técnico do ticker tem status `insufficient_data`
- **THEN** a célula DEVE exibir `Indisponível` ou `N/A`, sem inventar classificação neutra

#### Scenario: Sem resultado ou análise desabilitada
- **WHEN** não existe resultado técnico persistido para o ticker ou a análise técnica está desabilitada
- **THEN** a célula DEVE exibir `N/A`, sem executar cálculo na renderização

#### Scenario: Renderização sem cálculo
- **WHEN** a tabela é atualizada, filtrada, ordenada ou redimensionada
- **THEN** nenhum indicador, movimento ou sinal técnico DEVE ser calculado pela apresentação

#### Scenario: Sem cor por célula
- **WHEN** a classificação técnica é exibida no grid
- **THEN** a distinção DEVE ser textual, mantendo o padrão visual das demais colunas, sem alterar a cor das demais células da linha

#### Scenario: Coluna oculta por padrão
- **WHEN** a tabela é renderizada com ou sem resultado técnico e o usuário não configurou a coluna manualmente
- **THEN** a coluna `Análise técnica` DEVE ficar oculta por padrão, podendo ser reexibida pela seleção de colunas do diálogo `Filtrar Fundamentos`

### Requirement: Orientação da análise técnica na sub-aba Fundamentos

O OrientationPanel da sub-aba Fundamentos DEVE explicar que a coluna `Análise técnica` resume uma avaliação técnica independente dos fundamentos, baseada em dados históricos de mercado, e que seus estados não constituem recomendação individual de compra ou venda.

#### Scenario: Orientação menciona a análise técnica
- **WHEN** o usuário seleciona a sub-aba Fundamentos
- **THEN** o OrientationPanel DEVE mencionar a coluna `Análise técnica` e sua independência em relação a Graham/Buffett

#### Scenario: Orientação não apresenta recomendação
- **WHEN** o OrientationPanel descreve a análise técnica
- **THEN** ele NÃO DEVE apresentá-la como recomendação individual de compra ou venda
