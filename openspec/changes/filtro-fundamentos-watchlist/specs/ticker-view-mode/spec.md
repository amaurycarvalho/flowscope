# Spec Delta

## ADDED Requirements

### Requirement: Transição edit→view com atualização da watchlist

Ao sair do modo edição, o sistema DEVE ler os tickers do Text widget, comparar com a lista anterior, substituir o conteúdo do Listbox pela lista lida e, se a lista mudou, disparar a recarga de dados. A transição NÃO DEVE preservar estado de seleção do Listbox, pois a seleção não controla mais os painéis.

#### Scenario: Atualização da lista após edição

- **WHEN** o usuário entra em edição adicionando G e removendo F e volta ao modo visualização
- **THEN** o Listbox DEVE exibir a lista atualizada e a recarga de dados DEVE ser disparada

#### Scenario: Edição sem mudança de conteúdo não recarrega

- **WHEN** o usuário entra em edição e volta ao modo visualização sem alterar os tickers
- **THEN** a recarga de dados NÃO DEVE ser disparada

## MODIFIED Requirements

### Requirement: Modo visualização com Listbox de seleção múltipla

O sistema DEVE prover um modo visualização no TickerList onde a lista de tickers é exibida em um `tk.Listbox` com todos os tickers da watchlist. A seleção de linhas é apenas visual e NÃO DEVE filtrar painéis nem alterar o conjunto ativo. O modo visualização DEVE ser o padrão ao abrir o programa e após qualquer carga de dados. Neste modo, o método `get_tickers()` DEVE retornar todos os tickers da watchlist.

#### Scenario: Listbox exibido no modo visualização

- **WHEN** o usuário carrega dados para 30 tickers
- **THEN** o TickerList DEVE exibir um Listbox com todos os 30 tickers da watchlist

#### Scenario: get_tickers retorna seleção no modo visualização

- **WHEN** o usuário seleciona ou desmarca linhas no Listbox com 30 tickers carregados
- **THEN** `get_tickers()` DEVE continuar retornando os 30 tickers da watchlist

#### Scenario: Seleção no Listbox não filtra painéis

- **WHEN** o usuário seleciona uma linha no Listbox
- **THEN** o conjunto ativo e as sub-abas NÃO DEVEM ser alterados

### Requirement: Botão toggle "Editar lista de tickers"

O sistema DEVE exibir um botão do tipo toggle (checkbutton com `indicatoron=0`) com o ícone `document-edit.png` na barra superior entre "Salvar" e "Filtrar Fundamentos". Botão marcado = modo edição; desmarcado = modo visualização.

#### Scenario: Alternância visual entre modos

- **WHEN** o usuário clica no botão "Editar lista de tickers"
- **THEN** o TickerList DEVE alternar entre modo visualização e modo edição

### Requirement: Separadores entre grupos de botões

Dois separadores verticais DEVEM ser exibidos na barra superior:

1. Entre "Salvar" e "Editar"
2. Entre o grupo de ações da watchlist (Editar + Filtrar Fundamentos) e os botões de índice (IBOV, IDIV, IFIX)

#### Scenario: Separadores visíveis na barra superior

- **WHEN** o TickerList é exibido
- **THEN** os dois separadores verticais DEVEM estar visíveis entre "Salvar"/"Editar" e entre o grupo de ações da watchlist e os botões de índice

## REMOVED Requirements

### Requirement: Botões "Selecionar Todos" e "Desmarcar Todos"

**Reason**: O filtro por seleção do Listbox foi substituído pelo filtro global de regras sobre Fundamentos; os botões de seleção total perderam a função.

**Migration**: Usar o diálogo `Filtrar Fundamentos` para definir os tickers ativos e `Limpar` seguido de `Aplicar` para restaurar todos os tickers; salvar e carregar continuam usando a watchlist completa.

### Requirement: Transição edit→view com preservação de seleção

**Reason**: A seleção do Listbox deixou de controlar os painéis e não há mais estado de seleção a preservar.

**Migration**: A saída do modo edição apenas atualiza a lista e dispara recarga quando o conteúdo muda, conforme o requisito de transição edit→view com atualização da watchlist.
