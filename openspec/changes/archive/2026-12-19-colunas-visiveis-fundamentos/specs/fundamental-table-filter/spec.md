# Spec Delta

## ADDED Requirements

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
