# Spec Delta

## ADDED Requirements

### Requirement: Exibição seletiva das colunas da tabela fundamentalista

A tabela de Fundamentos DEVE manter as colunas `Ticker` e `Nome` sempre visíveis e exibir, entre as demais, apenas as colunas visíveis resolvidas pela seleção do usuário e pelo padrão automático, preservando a ordem definida para todas as colunas. A cópia CSV da sub-aba Fundamentos NÃO DEVE ser afetada pela visibilidade das colunas.

#### Scenario: Colunas exibidas respeitam a seleção e a ordem

- **WHEN** a tabela de Fundamentos é exibida com um subconjunto de colunas visíveis
- **THEN** as colunas visíveis DEVEM ser exibidas como `Ticker` e `Nome` congeladas à esquerda seguidas das demais colunas visíveis na ordem original da tabela

#### Scenario: Colunas com N/A em todas as linhas não aparecem por padrão

- **WHEN** uma coluna selecionável está preenchida com `N/A` em todas as linhas exibidas e não foi marcada manualmente pelo usuário
- **THEN** a coluna NÃO DEVE ser apresentada no grid

#### Scenario: Cópia CSV continua completa

- **WHEN** o usuário aciona "Copiar dados CSV" na sub-aba Fundamentos com colunas ocultas no grid
- **THEN** o conteúdo copiado DEVE continuar contendo todas as colunas da tabela, incluindo as ocultas
