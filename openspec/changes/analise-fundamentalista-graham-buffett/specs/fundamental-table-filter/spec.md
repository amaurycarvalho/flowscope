## MODIFIED Requirements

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
