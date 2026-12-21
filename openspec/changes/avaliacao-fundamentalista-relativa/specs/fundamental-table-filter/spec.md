# Spec Delta

## MODIFIED Requirements

### Requirement: Regras sobre colunas exibidas de Fundamentos

Cada regra DEVE selecionar uma das colunas exibidas na tabela de Fundamentos no perfil ativo, um operador e um valor textual. A avaliação DEVE comparar o valor com o texto completo exibido na célula — incluindo ` · confiança <nível>` ou ` · dados essenciais ausentes`/`dados insuficientes` nas colunas `Graham` e `Buffett`, no perfil absoluto, e classificação, percentil, universo, confiança ou motivo de status nas colunas relativas —, com interpretação numérica quando aplicável, e NÃO DEVE alterar os valores armazenados nem os cálculos.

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

- **WHEN** o perfil ativo é absoluto e o usuário cria uma regra na coluna `Graham` ou `Buffett` com o operador `=` e o valor `Oportunidade · confiança média`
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

#### Scenario: Colunas relativas disponíveis no perfil relativo

- **WHEN** o perfil ativo é `GB_RELATIVE_V1` e o diálogo de filtro é aberto
- **THEN** `Qualidade Relativa`, `Preço Relativo` e `Confiança Relativa` DEVEM estar disponíveis, e `Graham` e `Buffett` NÃO DEVEM existir entre as colunas filtráveis

#### Scenario: Filtro por texto relativo
- **WHEN** o perfil ativo é relativo e a regra é `Qualidade Relativa` `Contém Texto` `IBOV`
- **THEN** a linha DEVE casar quando o texto completo da célula relativa contiver o universo `IBOV`, sem alterar os valores armazenados

#### Scenario: Filtro por confiança relativa
- **WHEN** o perfil ativo é relativo e a regra é `Confiança Relativa` `=` `média`
- **THEN** a linha DEVE casar apenas quando a célula de confiança relativa exibir `média`

### Requirement: Seleção de colunas visíveis no diálogo de filtro

O diálogo `Filtrar Fundamentos` DEVE listar as colunas selecionáveis da tabela de Fundamentos do perfil ativo com a opção de marcar ou desmarcar cada uma. As colunas `Ticker` e `Nome` NÃO DEVEM entrar na lista e DEVEM permanecer sempre visíveis. A seleção DEVE ser aplicada à tabela somente ao acionar `Aplicar`, preservada ao reabrir o diálogo e descartada em `Cancelar`. O estado de seleção de colunas NÃO DEVE ser persistido em arquivo de configuração.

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

#### Scenario: Seleção de colunas do perfil relativo
- **WHEN** o usuário abre o diálogo com `GB_RELATIVE_V1` ativo
- **THEN** as opções selecionáveis DEVEM corresponder às colunas do perfil relativo, sem `Graham` ou `Buffett`
