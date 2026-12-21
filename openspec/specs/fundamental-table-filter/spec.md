# fundamental-table-filter Specification

## Purpose

Define o filtro global de exibição da watchlist configurado por regras sobre as colunas de Fundamentos, determinando os tickers ativos usados por todas as sub-abas com recorte por ticker.

## Requirements

### Requirement: Filtro global de exibição da watchlist

O sistema DEVE permitir filtrar a exibição da watchlist por regras aplicadas às colunas exibidas da sub-aba Fundamentos. Os tickers que satisfazem as regras formam o conjunto ativo usado por todas as sub-abas com recorte por ticker: Fundamentos, VWAP, Quadrantes, Dominância do Pregão, Performance e Rede de Correlação. A watchlist completa, a carga e os cálculos NÃO DEVEM ser alterados pelo filtro.

#### Scenario: Regras restringem todas as sub-abas com recorte por ticker

- **WHEN** o usuário aplica uma regra que deixa apenas 2 de 20 tickers ativos
- **THEN** Fundamentos, VWAP, Quadrantes, Dominância do Pregão, Performance e Rede de Correlação DEVEM considerar apenas esses 2 tickers ativos

#### Scenario: Sem filtro todos os tickers estão ativos

- **WHEN** nenhuma regra de filtro foi aplicada
- **THEN** o conjunto ativo DEVE conter todos os tickers da watchlist

#### Scenario: Carga e cálculo continuam usando a watchlist completa

- **WHEN** o filtro deixa apenas 2 de 20 tickers ativos e o usuário inicia uma carga ou atualização
- **THEN** os dados DEVEM ser carregados e calculados para todos os 20 tickers da watchlist, não apenas para os 2 ativos

### Requirement: Escopo não afetado pelo filtro

O filtro NÃO DEVE alterar a watchlist exibida no Listbox, o conteúdo carregado ou salvo, o cálculo dos indicadores, o Chat AI, que continua usando a watchlist completa, nem a sub-aba Notícias, que não possui recorte por ticker. A Análise do Ticker mantém o ticker apresentado quando o filtro esconde sua linha.

#### Scenario: Listbox permanece com a watchlist completa

- **WHEN** o filtro deixa 5 de 20 tickers ativos
- **THEN** o Listbox DEVE continuar exibindo todos os 20 tickers da watchlist

#### Scenario: Chat AI continua com a watchlist completa

- **WHEN** o filtro está ativo e o usuário consulta o Chat AI
- **THEN** o contexto do Chat AI DEVE continuar cobrindo a watchlist completa

#### Scenario: Notícias permanece sem recorte por ticker

- **WHEN** o filtro está ativo e o usuário navega para a sub-aba Notícias
- **THEN** o painel de Notícias NÃO DEVE ser restringido pelos tickers ativos

#### Scenario: Ticker apresentado na Análise do Ticker é preservado

- **WHEN** o ticker apresentado na Análise do Ticker tem sua linha escondida pelo filtro
- **THEN** as sub-abas da Análise do Ticker DEVEM continuar exibindo o mesmo ticker

### Requirement: Regras sobre colunas exibidas de Fundamentos

Cada regra DEVE selecionar uma das 36 colunas exibidas na tabela de Fundamentos, um operador e um valor textual. A avaliação DEVE comparar o valor com o texto completo exibido na célula — incluindo ` · confiança <nível>` ou ` · dados essenciais ausentes`/`dados insuficientes` nas colunas `Graham` e `Buffett` —, com interpretação numérica quando aplicável, e NÃO DEVE alterar os valores armazenados nem os cálculos.

#### Scenario: Regra compara o texto exibido na célula

- **WHEN** a regra é `Dividend Yield` `>=` `8`
- **THEN** a avaliação DEVE usar o texto exibido na coluna `Dividend Yield`, com interpretação numérica do valor formatado

#### Scenario: Coluna textual composta é comparada pelo texto exibido

- **WHEN** a regra usa a coluna `Informações adicionais` com `Contém Texto` `Guidance`
- **THEN** a avaliação DEVE buscar `Guidance` no texto composto exibido na célula

#### Scenario: N/A não satisfaz comparação numérica

- **WHEN** a célula exibe `N/A` e a regra usa um operador numérico de igualdade, ordem ou desigualdade
- **THEN** a linha NÃO DEVE satisfazer a regra

#### Scenario: Aplicar filtro não recalcula indicadores

- **WHEN** o usuário aplica ou altera o filtro
- **THEN** o sistema NÃO DEVE alterar os dados fundamentalistas nem recalcular indicadores

#### Scenario: Filtro pelas colunas Graham e Buffett

- **WHEN** o usuário cria uma regra na coluna `Graham` ou `Buffett` com o operador `=` e o valor `Oportunidade · confiança média`
- **THEN** a linha DEVE casar quando a célula exibida tiver exatamente esse texto e NÃO DEVE casar quando exibir `Inconclusivo · dados insuficientes` ou `N/A`

#### Scenario: Filtro por recomendação com confiança diferente

- **WHEN** a regra é `Graham` `=` `Oportunidade` e a célula exibe `Oportunidade · confiança média`
- **THEN** a linha NÃO DEVE casar por igualdade, pois a comparação usa o texto completo exibido

#### Scenario: Filtro por texto das recomendações

- **WHEN** a regra é `Buffett` `Contém Texto` `Aguardar preço` e a célula exibe `Aguardar preço · confiança baixa`
- **THEN** a linha DEVE casar usando o texto completo exibido na célula, e NÃO DEVE casar quando a célula exibir `Oportunidade · confiança média`

#### Scenario: Filtro por confiança ou motivo

- **WHEN** a regra usa `Graham` `Contém Texto` `dados essenciais ausentes` ou `Buffett` `Contém Texto` `confiança alta`
- **THEN** a linha DEVE casar quando esse trecho constar do texto completo exibido na célula, independentemente do perfil interno que gerou o texto

#### Scenario: Filtro por N/A nas recomendações

- **WHEN** a regra é `Graham` `=` `N/A`
- **THEN** as linhas cuja célula `Graham` exibir `N/A` DEVEM casar pela comparação textual, sem alterar as demais colunas

### Requirement: Combinação sequencial de regras com conectores E/OU

O diálogo DEVE exibir um combo `E`/`OU` antes de cada regra. As regras DEVEM ser avaliadas sequencialmente de cima para baixo, sem precedência booleana nem parênteses: o conector da primeira regra é desabilitado ou ignorado; cada conector seguinte combina o resultado acumulado com a regra atual.

#### Scenario: Primeira regra ignora o conector

- **WHEN** a primeira regra tem o combo exibido como `E` desabilitado e a regra é verdadeira
- **THEN** o resultado acumulado DEVE ser verdadeiro, sem aplicar um conector anterior inexistente

#### Scenario: Sequência E seguida de OU é avaliada da esquerda para a direita

- **WHEN** as regras são `R1`, `E R2`, `OU R3` com R1 verdadeira, R2 falsa e R3 verdadeira
- **THEN** o resultado DEVE ser `(R1 E R2) OU R3`, ou seja, verdadeiro

#### Scenario: Ordem das regras altera o resultado

- **WHEN** as regras são `R1`, `OU R2`, `E R3` com R1 verdadeira, R2 falsa e R3 falsa
- **THEN** o resultado DEVE ser `(R1 OU R2) E R3`, ou seja, falso, sem aplicar precedência de `E` sobre `OU`

### Requirement: Operadores de igualdade e ordenação

Os operadores `=`, `<>`, `>`, `<`, `>=` e `<=` DEVEM comparar numericamente quando célula e valor forem reconhecidos como números no formato exibido (incluindo `%`, `x`, `d`, `R$`, separador de milhar e sufixos `mi`/`bi`). Quando não houver interpretação numérica, `=` e `<>` DEVEM comparar texto sem diferenciar maiúsculas/minúsculas e os operadores de ordem NÃO DEVEM casar.

#### Scenario: Comparação numérica com percentual formatado

- **WHEN** a regra é `Dividend Yield` `>=` `8` e a célula exibe `8,16%`
- **THEN** a linha DEVE casar, pois `8,16` é maior ou igual a `8`

#### Scenario: Comparação numérica com sufixo e unidade

- **WHEN** a regra é `Patrimônio` `>` `1 bi` e a célula exibe `R$ 2,94 bi`
- **THEN** a linha DEVE casar, interpretando o sufixo `bi` como escala de bilhões

#### Scenario: Igualdade textual sem diferenciar maiúsculas

- **WHEN** a regra é `Tipo` `=` `fii` e a célula exibe `FII`
- **THEN** a linha DEVE casar

#### Scenario: Desigualdade textual

- **WHEN** a regra é `Tipo` `<>` `FII` e a célula exibe `Papel`
- **THEN** a linha DEVE casar

#### Scenario: Operador de ordem em texto não casa

- **WHEN** a regra é `Nome` `>` `Petrobras` e a célula exibe um nome textual
- **THEN** a linha NÃO DEVE casar, pois não há interpretação numérica para o operador de ordem

#### Scenario: Texto pode ser buscado literalmente como N/A

- **WHEN** a regra é `P/VP` `=` `N/A`
- **THEN** as linhas cuja célula exibe `N/A` DEVEM casar pela comparação textual

### Requirement: Operadores de conteúdo textual e expressão regular

Os operadores `Contém Texto` e `Não Contém Texto` DEVEM buscar substring sem diferenciar maiúsculas/minúsculas. `Inicia Com Texto` e `Não Inicia Com Texto` DEVEM verificar se o texto da célula começa com o valor, sem diferenciar maiúsculas/minúsculas. `Contém Lista` e `Não Contém Lista` DEVEM dividir o valor por vírgulas, ignorar itens vazios e casar quando qualquer item aparecer ou nenhum item aparecer, respectivamente. `RegEx` DEVE usar busca de expressão regular sem diferenciar maiúsculas/minúsculas e rejeitar expressão inválida.

#### Scenario: Inicia Com Texto

- **WHEN** a regra é `Nome` `Inicia Com Texto` `petro` e a célula exibe `Petrobras Energia`
- **THEN** a linha DEVE casar

#### Scenario: Não Inicia Com Texto

- **WHEN** a regra é `Nome` `Não Inicia Com Texto` `vale` e a célula exibe `Petrobras Energia`
- **THEN** a linha DEVE casar

#### Scenario: Contém Texto

- **WHEN** a regra é `Nome` `Contém Texto` `energia` e a célula exibe `Petrobras Energia`
- **THEN** a linha DEVE casar

#### Scenario: Não Contém Texto

- **WHEN** a regra é `Nome` `Não Contém Texto` `energia` e a célula exibe `Petrobras Energia`
- **THEN** a linha NÃO DEVE casar

#### Scenario: Contém Lista com vários itens

- **WHEN** a regra é `Tipo` `Contém Lista` `FII, Papel` e a célula exibe `Papel`
- **THEN** a linha DEVE casar porque ao menos um item da lista aparece na célula

#### Scenario: Não Contém Lista

- **WHEN** a regra é `Tipo` `Não Contém Lista` `FII, Papel` e a célula exibe `ETF`
- **THEN** a linha DEVE casar porque nenhum item da lista aparece na célula

#### Scenario: Expressão regular

- **WHEN** a regra é `Ticker` `RegEx` `^PETR[34]$` e a célula exibe `PETR4`
- **THEN** a linha DEVE casar

#### Scenario: RegEx inválida

- **WHEN** o usuário informa uma expressão regular inválida e aciona `Aplicar`
- **THEN** o sistema NÃO DEVE aplicar o filtro e DEVE exibir uma mensagem de validação no diálogo

### Requirement: Botão e diálogo modal de configuração de regras

O botão `Filtrar Fundamentos`, com tooltip, na barra da watchlist no lugar de `Selecionar Todos`, DEVE abrir um diálogo modal. O ícone do botão DEVE ser `filter-clear.png` quando não houver filtro ativo e `filter.png` quando houver filtro ativo, sendo atualizado ao aplicar ou limpar o filtro. O diálogo DEVE listar regras dinâmicas com coluna, operador, valor, conector e remoção, oferecer `Adicionar regra`, `Limpar`, `Cancelar` e `Aplicar`, restaurar as regras aplicadas ao reabrir e exibir a primeira regra com conector desabilitado ou ignorado.

#### Scenario: Botão na barra da watchlist

- **WHEN** a interface é exibida sem filtro ativo
- **THEN** o botão `Filtrar Fundamentos` com o ícone `filter-clear.png` e tooltip DEVE ocupar a posição do antigo botão `Selecionar Todos` na barra da watchlist, fora das sub-abas

#### Scenario: Ícone do botão reflete o filtro ativo

- **WHEN** o usuário aplica um filtro válido e depois o remove com `Limpar` e `Aplicar`
- **THEN** o botão DEVE alternar de `filter-clear.png` para `filter.png` ao aplicar e voltar para `filter-clear.png` ao remover o filtro

#### Scenario: Diálogo modal abre ao acionar o botão

- **WHEN** o usuário clica no botão `Filtrar Fundamentos`
- **THEN** o diálogo modal de regras DEVE ser aberto e bloquear a interação com a janela principal até ser fechado

#### Scenario: Adicionar e remover regras

- **WHEN** o usuário aciona `Adicionar regra` ou remove uma regra existente
- **THEN** o diálogo DEVE incluir ou remover a linha de regra correspondente com seus combos e campo de valor

#### Scenario: Reabrir restaura as regras aplicadas

- **WHEN** o usuário reabre o diálogo após aplicar regras
- **THEN** as regras aplicadas DEVEM ser exibidas novamente no formulário

#### Scenario: Controles do diálogo expõem tooltips

- **WHEN** o mouse passa sobre o botão de filtro, os botões do diálogo ou seus controles sem rótulo textual
- **THEN** cada controle DEVE exibir um tooltip descrevendo sua ação

### Requirement: Aplicação, limpeza, cancelamento e validação

`Aplicar` DEVE validar as regras e confirmar o filtro, inclusive sem regras para removê-lo; `Limpar` DEVE limpar apenas o formulário do diálogo; `Cancelar` DEVE descartar alterações e preservar o filtro vigente. Regra incompleta ou `RegEx` inválida DEVE impedir `Aplicar` com mensagem no diálogo. O filtro vigente NÃO DEVE ser persistido em arquivo de configuração.

#### Scenario: Aplicar com regras válidas

- **WHEN** o usuário preenche regras válidas e aciona `Aplicar`
- **THEN** o filtro DEVE ser confirmado, o diálogo fechado e as sub-abas atualizadas

#### Scenario: Aplicar sem regras remove o filtro

- **WHEN** o filtro está ativo, o usuário limpa todas as regras e aciona `Aplicar`
- **THEN** o filtro vigente DEVE ser removido e todos os tickers da watchlist voltarem a ficar ativos

#### Scenario: Limpar limpa apenas o formulário

- **WHEN** o usuário aciona `Limpar` no diálogo
- **THEN** as regras exibidas no formulário DEVEM ser removidas sem fechar o diálogo nem alterar o filtro vigente até `Aplicar`

#### Scenario: Cancelar preserva o filtro vigente

- **WHEN** o usuário altera regras no diálogo e aciona `Cancelar`
- **THEN** o filtro anteriormente aplicado DEVE permanecer ativo sem alterações

#### Scenario: Regra incompleta bloqueia Aplicar

- **WHEN** existe regra sem coluna, operador ou valor preenchido e o usuário aciona `Aplicar`
- **THEN** o filtro NÃO DEVE ser aplicado e o diálogo DEVE exibir uma mensagem de validação

#### Scenario: Filtro não é persistido entre sessões

- **WHEN** o usuário aplica um filtro e fecha e reabre a aplicação
- **THEN** o filtro NÃO DEVE estar ativo na nova sessão

### Requirement: Reaplicação do filtro em atualizações

O filtro vigente DEVE ser mantido em memória e reaplicado automaticamente quando os dados de fundamentos forem recarregados ou atualizados, sem disparar nova carga de dados, nova aquisição de fundamentos nem recálculo de indicadores. Enquanto os fundamentos da carga corrente ainda não estiverem disponíveis, regras que dependem deles podem deixar o conjunto ativo vazio.

#### Scenario: Atualização de fundamentos reaplica o filtro

- **WHEN** os dados de fundamentos são recarregados ou atualizados com um filtro ativo
- **THEN** o filtro vigente DEVE ser reaplicado aos novos dados exibidos na tabela e nas sub-abas

#### Scenario: Alterar filtro não dispara carga nem recálculo

- **WHEN** o usuário aplica ou altera o filtro com dados já carregados
- **THEN** o sistema NÃO DEVE iniciar nova carga de dados, nova aquisição de fundamentos nem recálculo de indicadores

#### Scenario: Fundamentos ainda indisponíveis na carga

- **WHEN** uma carga está em andamento com filtro ativo e os fundamentos ainda não chegaram
- **THEN** o conjunto ativo pode ficar vazio até que os dados de fundamentos estejam disponíveis para avaliação

### Requirement: Tickers ativos nas sub-abas e filtros locais

A mudança do filtro DEVE atualizar todas as sub-abas com recorte por ticker usando o conjunto ativo. Na Performance, o filtro global DEVE ser aplicado antes do benchmark e do filtro local `Exibir`, e as opções e o default de benchmark DEVEM ser derivados dos tickers ativos. Os filtros locais `Exibir` do VWAP e da Performance DEVEM continuar aplicando sobre o conjunto ativo.

#### Scenario: VWAP, Quadrantes, Dominância e Rede usam os tickers ativos

- **WHEN** o filtro global deixa apenas 2 tickers ativos
- **THEN** VWAP, Quadrantes, Dominância do Pregão e Rede de Correlação DEVEM exibir apenas esses 2 tickers

#### Scenario: Performance usa os tickers ativos

- **WHEN** o filtro global deixa apenas 2 tickers ativos com dados de performance
- **THEN** a Performance DEVE exibir apenas os tickers ativos elegíveis ao benchmark selecionado

#### Scenario: Performance recalcula benchmarks e default pelos tickers ativos

- **WHEN** o filtro global deixa apenas FIIs ativos
- **THEN** o combobox de benchmark DEVE oferecer apenas IFIX e usar IFIX como default

#### Scenario: Filtro global combinado com filtro local Exibir

- **WHEN** o filtro global deixa um ticker com excesso positivo e outro com excesso negativo e o usuário seleciona `Acima da linha` na Performance
- **THEN** apenas o ticker ativo com excesso positivo DEVE ser exibido

#### Scenario: Limpar filtro global restaura todos os tickers

- **WHEN** o filtro global é removido
- **THEN** todas as sub-abas DEVEM voltar a usar todos os tickers da watchlist, preservando seus filtros locais válidos

### Requirement: Contador e estado vazio do filtro

Com filtro ativo, o contador da watchlist DEVE exibir `Exibindo M de N ativos`; sem filtro, DEVE exibir `Tickers (N)`. Quando o conjunto ativo ficar vazio, a tabela de Fundamentos DEVE exibir `Nenhum ticker corresponde ao filtro.` e as demais sub-abas DEVEM exibir seu estado vazio existente, mantendo os controles de filtro disponíveis para limpeza.

#### Scenario: Contador com filtro ativo

- **WHEN** o filtro global deixa 15 de 37 tickers ativos
- **THEN** o contador da watchlist DEVE exibir `Exibindo 15 de 37 ativos`

#### Scenario: Contador sem filtro

- **WHEN** nenhum filtro está ativo e há 37 tickers na watchlist
- **THEN** o contador da watchlist DEVE exibir `Tickers (37)`

#### Scenario: Filtro sem resultados em Fundamentos

- **WHEN** o filtro global não deixa nenhum ticker ativo e a sub-aba Fundamentos é exibida
- **THEN** a tabela DEVE exibir `Nenhum ticker corresponde ao filtro.`

#### Scenario: Filtro sem resultados nas demais sub-abas

- **WHEN** o filtro global não deixa nenhum ticker ativo e o usuário navega para outra sub-aba com recorte por ticker
- **THEN** o painel DEVE exibir seu estado vazio existente sem erro e o botão de filtro DEVE permanecer disponível para limpeza

#### Scenario: Limpar filtro restaura a exibição

- **WHEN** o usuário remove o filtro que deixava o conjunto ativo vazio
- **THEN** a tabela e as demais sub-abas DEVEM voltar a exibir os tickers da watchlist

### Requirement: Watchlist e seleção visual sem filtro

O Listbox DEVE continuar exibindo todos os tickers da watchlist. Selecionar linhas NÃO DEVE filtrar painéis nem alterar o conjunto ativo; a seleção é apenas visual. Salvar, carregar, editar e a carga de dados DEVEM continuar usando a watchlist completa.

#### Scenario: Selecionar linha no Listbox não filtra painéis

- **WHEN** o usuário seleciona uma ou várias linhas no Listbox
- **THEN** o conjunto ativo e as sub-abas NÃO DEVEM ser alterados

#### Scenario: Salvar watchlist grava todos os tickers

- **WHEN** o filtro global deixa apenas alguns tickers ativos e o usuário salva a watchlist
- **THEN** o arquivo salvo DEVE conter todos os tickers da watchlist, não apenas os ativos

#### Scenario: Modo edição continua usando a lista completa

- **WHEN** o usuário entra no modo edição com filtro ativo
- **THEN** o campo de texto DEVE conter todos os tickers da watchlist, não apenas os ativos

### Requirement: Seleção de colunas visíveis no diálogo de filtro

O diálogo `Filtrar Fundamentos` DEVE listar as colunas selecionáveis da tabela de Fundamentos com a opção de marcar ou desmarcar cada uma. As colunas `Ticker` e `Nome` NÃO DEVEM entrar na lista e DEVEM permanecer sempre visíveis. A seleção DEVE ser aplicada à tabela somente ao acionar `Aplicar`, preservada ao reabrir o diálogo e descartada em `Cancelar`. O estado de seleção de colunas NÃO DEVE ser persistido em arquivo de configuração.

#### Scenario: Diálogo lista colunas selecionáveis sem Ticker e Nome

- **WHEN** o usuário abre o diálogo `Filtrar Fundamentos`
- **THEN** o diálogo DEVE listar as demais colunas da tabela com a opção de marcar ou desmarcar cada uma, sem incluir `Ticker` ou `Nome`

#### Scenario: Colunas Ticker e Nome sempre visíveis

- **WHEN** o usuário desmarca todas as colunas selecionáveis e aciona `Aplicar`
- **THEN** a tabela de Fundamentos DEVE continuar exibindo as colunas `Ticker` e `Nome`

#### Scenario: Aplicar atualiza a visibilidade do grid

- **WHEN** o usuário altera as colunas marcadas e aciona `Aplicar`
- **THEN** a tabela de Fundamentos DEVE passar a exibir exatamente as colunas selecionadas, além de `Ticker` e `Nome`

#### Scenario: Reabrir restaura a seleção aplicada

- **WHEN** o usuário reabre o diálogo após aplicar uma seleção de colunas
- **THEN** as marcações das colunas DEVEM refletir a seleção vigente

#### Scenario: Cancelar descarta alterações de colunas

- **WHEN** o usuário altera as colunas marcadas e aciona `Cancelar`
- **THEN** a visibilidade das colunas na tabela DEVE permanecer como antes da abertura do diálogo

### Requirement: Ocultação padrão de colunas inteiramente N/A

Por padrão, colunas selecionáveis cujo conteúdo seja `N/A` em todas as linhas exibidas DEVEM ficar ocultas na tabela de Fundamentos; colunas com ao menos uma célula preenchida DEVEM ficar visíveis. Colunas ocultadas pelo padrão PODEM ser reexibidas pelo diálogo, e colunas visíveis PODEM ser ocultadas manualmente. Sem linhas exibidas, nenhuma coluna é ocultada pelo padrão.

#### Scenario: Coluna toda N/A fica oculta por padrão

- **WHEN** a tabela de Fundamentos é exibida com uma coluna preenchida com `N/A` em todas as linhas e o usuário não configurou colunas manualmente
- **THEN** essa coluna NÃO DEVE ser exibida no grid

#### Scenario: Coluna com algum conteúdo permanece visível

- **WHEN** uma coluna possui ao menos uma célula diferente de `N/A` nas linhas exibidas
- **THEN** essa coluna DEVE ser exibida por padrão

#### Scenario: Reexibir coluna toda N/A

- **WHEN** o usuário marca no diálogo uma coluna que estava oculta por estar toda em `N/A` e aciona `Aplicar`
- **THEN** a coluna DEVE voltar a ser exibida no grid

#### Scenario: Ocultar manualmente coluna com conteúdo

- **WHEN** o usuário desmarca no diálogo uma coluna com conteúdo e aciona `Aplicar`
- **THEN** a coluna DEVE deixar de ser exibida no grid

#### Scenario: Aplicar apenas regras mantém o padrão automático

- **WHEN** o usuário aplica apenas regras de filtro sem alterar as colunas
- **THEN** o padrão automático DEVE continuar valendo para as colunas não ajustadas nas próximas cargas

#### Scenario: Ajustes manuais preservados em nova atualização

- **WHEN** o usuário marcou manualmente uma coluna toda `N/A` ou desmarcou uma coluna com conteúdo e os dados são atualizados
- **THEN** essa decisão manual DEVE ser preservada, enquanto as colunas não ajustadas continuam seguindo o padrão automático

#### Scenario: Graham e Buffett ocultas quando todas N/A

- **WHEN** todas as células exibidas das colunas `Graham` e `Buffett` forem `N/A` e o usuário não configurou essas colunas manualmente
- **THEN** ambas DEVEM seguir a regra das demais colunas e ficar ocultas no grid

#### Scenario: Graham e Buffett visíveis com conteúdo

- **WHEN** ao menos uma linha exibida tiver valor diferente de `N/A` em `Graham` ou `Buffett`
- **THEN** a coluna correspondente DEVE ficar visível pelo padrão automático, respeitando eventual ajuste manual do usuário
