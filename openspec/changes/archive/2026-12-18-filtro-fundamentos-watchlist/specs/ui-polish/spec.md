# Spec Delta

## MODIFIED Requirements

### Requirement: Contador de tickers
O sistema DEVE exibir um contador de tickers ao lado da lista, atualizado automaticamente após carregar dados e após aplicar ou limpar o filtro global da watchlist.

#### Scenario: Contador após carregamento
- **WHEN** 37 tickers são carregados
- **THEN** o sistema DEVE exibir "Tickers (37)" no título da lista

#### Scenario: Contador após filtro
- **WHEN** o filtro global de Fundamentos deixa 15 tickers ativos de 37 totais
- **THEN** o sistema DEVE exibir "Exibindo 15 de 37 ativos"

#### Scenario: Contador após limpar o filtro global
- **WHEN** o filtro global é removido com 37 tickers na watchlist
- **THEN** o sistema DEVE voltar a exibir "Tickers (37)"

### Requirement: Mensagem de ausência de dados
Quando o filtro global eliminar todos os tickers ativos, as sub-abas com recorte por ticker DEVEM exibir uma mensagem textual de estado vazio em vez de gráfico ou tabela vazios, usando a mensagem específica de cada painel; a tabela de Fundamentos DEVE exibir `Nenhum ticker corresponde ao filtro.`.

#### Scenario: Filtro sem resultados
- **WHEN** o filtro global remove todos os tickers ativos e a sub-aba Fundamentos é exibida
- **THEN** a tabela DEVE exibir a mensagem "Nenhum ticker corresponde ao filtro."

#### Scenario: Filtro global sem resultados em gráfico
- **WHEN** o filtro global remove todos os tickers ativos e o usuário abre uma sub-aba com gráfico
- **THEN** o gráfico DEVE exibir uma mensagem textual de estado vazio em vez de ficar em branco

## REMOVED Requirements

### Requirement: Double-click na lista de tickers

**Reason**: O filtro por seleção do Listbox foi removido; o duplo clique na lista não deve mais aplicar um filtro de ticker.

**Migration**: Usar o diálogo `Filtrar Fundamentos` para restringir os tickers ativos e o duplo clique na tabela de Fundamentos para abrir a evolução do ticker, conforme a capability `gui-interface`.
