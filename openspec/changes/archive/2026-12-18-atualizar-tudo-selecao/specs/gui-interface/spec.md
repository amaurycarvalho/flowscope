# Spec Delta

## RENAMED Requirements

- FROM: `### Requirement: Botão Atualizar todos os documentos na watchlist`
- TO: `### Requirement: Botão Atualizar tudo na watchlist`

## MODIFIED Requirements

### Requirement: Botão Atualizar tudo na watchlist

O sistema DEVE exibir o botão "Atualizar tudo" com o ícone `insert-object.png` e tooltip "Atualizar tudo". O botão DEVE ficar ao lado de "Atualizar fundamentos" quando este estiver visível, ocupar a primeira posição do grupo de ações quando ele estiver oculto e permanecer visível em todas as abas. Ao ser acionado em condições válidas, DEVE abrir o diálogo de seleção de etapas. O botão DEVE ser desabilitado no modo de edição e durante operações de carga, sendo restaurado ao estado anterior.

#### Scenario: Posição ao lado de Atualizar fundamentos

- **WHEN** o usuário observa a barra da watchlist na sub-aba Fundamentos
- **THEN** o botão "Atualizar tudo" DEVE aparecer imediatamente à direita de "Atualizar fundamentos", após o separador do grupo de ações

#### Scenario: Visível nas demais abas

- **WHEN** o usuário está em outra sub-aba que não Fundamentos
- **THEN** o botão "Atualizar tudo" DEVE continuar visível e ocupar a primeira posição do grupo de ações, após o separador

#### Scenario: Aparência e tooltip

- **WHEN** o usuário passa o mouse sobre o botão "Atualizar tudo"
- **THEN** o botão DEVE usar o ícone `insert-object.png` e exibir o tooltip "Atualizar tudo"

#### Scenario: Bloqueio no modo de edição e em operações

- **WHEN** o modo de edição da watchlist é ativado ou uma operação de carga bloqueia os controles
- **THEN** o botão "Atualizar tudo" DEVE ser desabilitado junto com os demais botões da watchlist e restaurado ao estado anterior ao término

#### Scenario: Acionamento abre o diálogo de etapas

- **WHEN** o usuário aciona o botão "Atualizar tudo" com watchlist não vazia e sem lote ativo
- **THEN** o sistema DEVE abrir o diálogo de seleção de etapas antes de iniciar o processamento
