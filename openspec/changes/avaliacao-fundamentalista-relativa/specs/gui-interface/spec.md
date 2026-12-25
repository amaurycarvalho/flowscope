# Spec Delta

## MODIFIED Requirements

### Requirement: Colunas da tabela fundamentalista

A tabela fundamentalista DEVE exibir, nesta ordem, as colunas: Ticker, Nome, Tipo (`Papel`/`FII`), Sub-tipo, P (Cotação), Preço Típico, P / PT, Graham, Buffett, VP (VP/Cota), P/VP, P/L, Dividend Yield, Última data-com, Último dividendo, Dividendo anterior, Tendência do dividendo, Shorts%, Volume de Shorts, Fechamento Shorts, Risco Fechamento, FFO/Receita (12m), FFO/Receita (3m), FFO Trend, Dividendos/Receita (12m), Dividendos/Receita (3m), Dividendos/FFO (12m), Dividendos/FFO (3m), Nº de cotas, Nº de cotistas, Classe de cotistas, Patrimônio, Classe de patrimônio, Data de referência, Informações adicionais e Dados fiscais. As colunas `Graham` e `Buffett` DEVEM ficar ocultas por padrão no perfil absoluto, podendo ser reexibidas pela seleção de colunas do diálogo `Filtrar Fundamentos`. A coluna `Nº de cotas` DEVE ser exibida imediatamente antes de `Nº de cotistas`, com a quantidade de cotas/ações emitidas formatada como inteiro com separador de milhar. As colunas `Shorts%`, `Volume de Shorts`, `Fechamento Shorts` e `Risco Fechamento` DEVEM ser exibidas imediatamente após `Tendência do dividendo` e imediatamente antes de `FFO/Receita (12m)`. As colunas `FFO Yield`, `P/FFO` e `Dividend Payout (DY/FFOY)` NÃO DEVEM mais ser exibidas. Quando o perfil ativo for `GB_RELATIVE_V1`, as colunas `Graham` e `Buffett` DEVEM ser substituídas por `Qualidade Relativa` e `Preço Relativo`, seguidas de `Confiança Relativa` antes de `VP (VP/Cota)`, com células de qualidade/preço exibindo classificação, percentil e universo, e `N/A` quando não houver avaliação; essas colunas relativas de resultado DEVEM ficar ocultas por padrão, podendo ser reexibidas pela seleção de colunas do diálogo.

#### Scenario: Colunas de identidade preenchidas
- **WHEN** a tabela é renderizada para um ticker conhecido
- **THEN** as colunas Ticker, Nome, Tipo e Sub-tipo DEVEM estar preenchidas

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
- **THEN** as colunas `Graham` e `Buffett` DEVEM ocupar essa ordem imediatamente após `P / PT` e imediatamente antes de `VP (VP/Cota)`, ficando ocultas por padrão no perfil absoluto até serem marcadas no diálogo

#### Scenario: Colunas de resultado ocultas por padrão
- **WHEN** a tabela é renderizada com dados para os tickers e o usuário não configurou colunas manualmente
- **THEN** no perfil absoluto, `Graham` e `Buffett` NÃO DEVEM ser exibidas por padrão, e no perfil relativo, `Qualidade Relativa`, `Preço Relativo` e `Confiança Relativa` NÃO DEVEM ser exibidas por padrão, podendo ser reexibidas pela seleção de colunas do diálogo `Filtrar Fundamentos`

#### Scenario: Recomendações conclusivas exibem recomendação e confiança
- **WHEN** existem avaliações conclusivas Graham ou Buffett no perfil simplificado para o ticker
- **THEN** as colunas `Graham` e `Buffett` DEVEM exibir, respectivamente, `{Recomendação} · confiança {alta|média|baixa}` com uma das recomendações padronizadas `Excelente oportunidade`, `Oportunidade`, `Aguardar preço` ou `Evitar`

#### Scenario: Recomendações inconclusivas exibem motivo curto
- **WHEN** a avaliação simplificada de uma filosofia é `Inconclusivo`
- **THEN** a coluna correspondente DEVE exibir `Inconclusivo · dados insuficientes` quando faltar cobertura/evidência ou `Inconclusivo · dados essenciais ausentes` quando houver pendência essencial de classe, risco ou setor

#### Scenario: Recomendação indisponível
- **WHEN** o ticker não possui avaliação para uma das filosofias
- **THEN** a coluna correspondente DEVE exibir `N/A`, sem impedir a exibição das demais colunas

#### Scenario: Perfil relativo substitui colunas absolutas
- **WHEN** a tabela é renderizada com `GB_RELATIVE_V1` ativo
- **THEN** as colunas `Graham` e `Buffett` NÃO DEVEM existir, e `Qualidade Relativa`, `Preço Relativo` e `Confiança Relativa` DEVEM ocupar seu lugar antes de `VP (VP/Cota)`, ocultas por padrão até serem marcadas no diálogo

#### Scenario: Célula relativa com classificação, percentil e universo
- **WHEN** existe avaliação relativa concluída para o ticker
- **THEN** a célula de qualidade ou preço DEVE exibir classificação, percentil e universo, e `Confiança Relativa` DEVE exibir o nível de confiança

#### Scenario: Célula relativa sem ranking
- **WHEN** o ticker está fora do universo ou a avaliação relativa é inconclusiva
- **THEN** a célula DEVE exibir o estado e motivo curto, sem percentil ou classificação de posição

#### Scenario: Cópia CSV respeita perfil ativo
- **WHEN** a tabela é copiada em CSV com o perfil relativo ativo
- **THEN** o CSV DEVE conter as colunas relativas ativas, sem colunas Graham/Buffett

### Requirement: Orientação das recomendações Graham e Buffett na tabela

O OrientationPanel da sub-aba Fundamentos DEVE explicar que as colunas `Graham` e `Buffett` exibem recomendações independentes das duas filosofias, que significam a combinação de Qualidade, Preço, bloqueios e cobertura de dados e que `Inconclusivo` não é reprovação. A orientação também DEVE informar que `N/A` indica ausência de avaliação, que recomendações podem vir acompanhadas de confiança/motivo curto e que a configuração do perfil de avaliação é interna à aplicação, sem exibir identificador/seletor ao usuário. Quando o perfil ativo for `GB_RELATIVE_V1`, a orientação DEVE explicar Qualidade e Preço Relativos, percentis, cobertura, confiança, universo, estado fora do universo e que a comparação relativa não é recomendação absoluta.

#### Scenario: Orientação menciona as duas filosofias
- **WHEN** o usuário seleciona a sub-aba Fundamentos
- **THEN** o OrientationPanel DEVE mencionar as colunas `Graham` e `Buffett`, a independência das avaliações e a possibilidade de resultados `Inconclusivo` e `N/A`

#### Scenario: Orientação explica confiança sem exibir perfil
- **WHEN** o OrientationPanel descreve as colunas `Graham` e `Buffett`
- **THEN** ele DEVE mencionar confiança/cobertura como informação distinta da recomendação e as aproximações declaradas, sem exibir identificador ou seletor de perfil

#### Scenario: Orientação não confunde recomendação com média
- **WHEN** o OrientationPanel descreve as colunas `Graham` e `Buffett`
- **THEN** ele NÃO DEVE descrever as recomendações como média entre Qualidade e Preço nem como uma única pontuação combinada

#### Scenario: Orientação no perfil relativo
- **WHEN** a sub-aba Fundamentos é exibida com `GB_RELATIVE_V1` ativo
- **THEN** a orientação DEVE explicar a comparação relativa, os percentis, a cobertura, a confiança e o universo, sem apresentar o resultado como recomendação absoluta

### Requirement: Detalhamento da avaliação fundamentalista

O detalhamento da avaliação fundamentalista DEVE exibir pontuação e cobertura de Qualidade e Preço, confiança global, critérios avaliados, reprovados, não aplicáveis e sem dados, pendências essenciais, aproximações, limitações, data de referência e justificativa da recomendação, sem exibir identificador/seletor de perfil e sem recalcular regras na apresentação ou misturar históricos. No perfil relativo, o detalhamento DEVE exibir universo, data de referência, quantidade de ativos comparados, indicadores utilizados, percentis individuais, pesos, cobertura, confiança, indicadores excluídos, motivos das exclusões e limitações da comparação, sem rótulos Graham/Buffett.

#### Scenario: Detalhamento sem exibição de perfil
- **WHEN** o usuário abre o detalhamento de uma avaliação fundamentalista
- **THEN** o painel DEVE exibir notas e coberturas, confiança global, critérios por estado, aproximações, pendências essenciais, limitações, data de referência e justificativa, sem identificador ou seletor de perfil

#### Scenario: Parametrização interna
- **WHEN** o perfil de avaliação é alterado em `config.json`
- **THEN** o sistema DEVE usar o perfil configurado na próxima inicialização, mantendo os históricos separados e sem alterar a interface para exibir a escolha

#### Scenario: Detalhamento do perfil relativo
- **WHEN** o detalhamento é aberto com `GB_RELATIVE_V1` ativo
- **THEN** o sistema DEVE exibir universo, data, amostra, indicadores, percentis, pesos, cobertura, confiança, exclusões, motivos e limitações, sem apresentar Graham/Buffett como resultado
