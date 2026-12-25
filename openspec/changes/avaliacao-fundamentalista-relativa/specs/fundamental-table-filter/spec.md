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

#### Scenario: Colunas de resultado desmarcadas por padrão no diálogo
- **WHEN** o usuário abre o diálogo sem ajuste manual de colunas
- **THEN** as colunas de resultado ocultas por padrão DEVEM aparecer desmarcadas: `Graham` e `Buffett` no perfil absoluto e `Qualidade Relativa`, `Preço Relativo` e `Confiança Relativa` no perfil relativo

### Requirement: Ocultação padrão de colunas inteiramente N/A

Por padrão, colunas selecionáveis inteiramente `N/A` DEVEM ficar ocultas; colunas com alguma célula preenchida DEVEM ficar visíveis, exceto as de resultado — `Graham`/`Buffett` no perfil absoluto e `Qualidade Relativa`/`Preço Relativo`/`Confiança Relativa` no relativo —, que DEVEM ficar ocultas por padrão. As ocultas PODEM ser reexibidas pelo diálogo e as visíveis ocultadas manualmente; sem linhas, nada é ocultado.

#### Scenario: Coluna toda N/A fica oculta por padrão

- **WHEN** a tabela de Fundamentos é exibida com uma coluna preenchida com `N/A` em todas as linhas e o usuário não configurou colunas manualmente
- **THEN** essa coluna NÃO DEVE ser exibida no grid

#### Scenario: Coluna com algum conteúdo permanece visível

- **WHEN** uma coluna que não seja de resultado fundamentalista possui ao menos uma célula diferente de `N/A` nas linhas exibidas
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

- **WHEN** o usuário marcou manualmente uma coluna oculta por padrão ou desmarcou uma coluna com conteúdo e os dados são atualizados
- **THEN** essa decisão manual DEVE ser preservada, enquanto as colunas não ajustadas continuam seguindo o padrão automático

#### Scenario: Graham e Buffett ocultas quando todas N/A

- **WHEN** todas as células exibidas das colunas `Graham` e `Buffett` forem `N/A` e o usuário não configurou essas colunas manualmente
- **THEN** ambas DEVEM ficar ocultas no grid

#### Scenario: Graham e Buffett visíveis com conteúdo

- **WHEN** o usuário marca manualmente `Graham` ou `Buffett` no diálogo após essas colunas terem conteúdo no perfil absoluto
- **THEN** a coluna correspondente DEVE ficar visível no grid, respeitando o ajuste manual do usuário

#### Scenario: Graham e Buffett ocultas por padrão mesmo com conteúdo

- **WHEN** o perfil ativo é absoluto, ao menos uma linha exibida tem valor diferente de `N/A` em `Graham` ou `Buffett`, e o usuário não configurou essas colunas manualmente
- **THEN** ambas DEVEM ficar ocultas no grid por padrão

#### Scenario: Colunas relativas ocultas por padrão mesmo com conteúdo

- **WHEN** o perfil ativo é `GB_RELATIVE_V1`, há avaliação relativa preenchida e o usuário não configurou as colunas manualmente
- **THEN** `Qualidade Relativa`, `Preço Relativo` e `Confiança Relativa` DEVEM ficar ocultas no grid por padrão

#### Scenario: Reexibir coluna de resultado ocultada por padrão

- **WHEN** o usuário marca no diálogo uma coluna de resultado oculta do perfil ativo e aciona `Aplicar`
- **THEN** a coluna DEVE voltar a ser exibida no grid

#### Scenario: Regra de ocultação respeita o perfil ativo

- **WHEN** o perfil ativo muda entre absoluto e `GB_RELATIVE_V1`
- **THEN** o padrão de ocultação DEVE considerar apenas as colunas de resultado do perfil ativo, sem aplicar regra de coluna inexistente no perfil

#### Scenario: Colunas ocultas continuam filtráveis e exportáveis

- **WHEN** o usuário cria regra de filtro, ordena ou copia CSV usando uma coluna de resultado oculta por padrão
- **THEN** a coluna DEVE continuar disponível nessas operações sem precisar estar visível no grid
