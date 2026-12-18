# Spec Delta

## ADDED Requirements

### Requirement: Separador e ícone de Atualizar fundamentos na watchlist

A barra da watchlist DEVE exibir um separador vertical antes do grupo de ações de atualização. O botão "Atualizar fundamentos" DEVE usar o ícone `view-refresh-plus.png`, manter o tooltip "Atualizar fundamentos" e continuar visível apenas na sub-aba Fundamentos.

#### Scenario: Separador e novo ícone em Fundamentos

- **WHEN** o usuário observa a barra da watchlist na sub-aba Fundamentos
- **THEN** o botão "Atualizar fundamentos" DEVE exibir o ícone `view-refresh-plus.png` e o tooltip "Atualizar fundamentos", precedido por um separador vertical do grupo de ações

#### Scenario: Atualizar fundamentos fora de Fundamentos

- **WHEN** o usuário está em outra sub-aba que não Fundamentos
- **THEN** o botão "Atualizar fundamentos" NÃO DEVE ser exibido

### Requirement: Botão Atualizar todos os documentos na watchlist

O sistema DEVE exibir o botão "Atualizar todos os documentos" com o ícone `insert-object.png` e tooltip "Atualizar todos os documentos". O botão DEVE ficar ao lado de "Atualizar fundamentos" quando este estiver visível, ocupar a primeira posição do grupo de ações quando ele estiver oculto e permanecer visível em todas as abas. O botão DEVE ser desabilitado no modo de edição e durante operações de carga, sendo restaurado ao estado anterior.

#### Scenario: Posição ao lado de Atualizar fundamentos

- **WHEN** o usuário observa a barra da watchlist na sub-aba Fundamentos
- **THEN** o botão "Atualizar todos os documentos" DEVE aparecer imediatamente à direita de "Atualizar fundamentos", após o separador do grupo de ações

#### Scenario: Visível nas demais abas

- **WHEN** o usuário está em outra sub-aba que não Fundamentos
- **THEN** o botão "Atualizar todos os documentos" DEVE continuar visível e ocupar a primeira posição do grupo de ações, após o separador

#### Scenario: Aparência e tooltip

- **WHEN** o usuário passa o mouse sobre o botão "Atualizar todos os documentos"
- **THEN** o botão DEVE usar o ícone `insert-object.png` e exibir o tooltip "Atualizar todos os documentos"

#### Scenario: Bloqueio no modo de edição e em operações

- **WHEN** o modo de edição da watchlist é ativado ou uma operação de carga bloqueia os controles
- **THEN** o botão "Atualizar todos os documentos" DEVE ser desabilitado junto com os demais botões da watchlist e restaurado ao estado anterior ao término
