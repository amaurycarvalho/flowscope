# Spec Delta

## MODIFIED Requirements

### Requirement: Proteção da branch main

A branch `main` DEVE exigir PR para integração, com Squash and Merge exclusivo, histórico linear, deleção bloqueada, non-fast-forward bloqueado, auto-merge desligado e ausência de bypass actors. O número de aprovações obrigatórias DEVE ser zero, conforme decisão de mantenedor único. Os checks obrigatórios permanecem exigidos inclusive no release PR automático, que dispensa apenas a execução do quality gate.

#### Scenario: Push direto na main bloqueado
- **WHEN** alguém tenta fazer push direto na branch `main`
- **THEN** a integração DEVE ser rejeitada pela regra de PR obrigatório

#### Scenario: Merge commit ou rebase não permitidos
- **WHEN** um PR é integrado na `main`
- **THEN** o único método permitido DEVE ser Squash and Merge
- **AND** o histórico da `main` DEVE permanecer linear

#### Scenario: Auto-merge desabilitado
- **WHEN** o repositorio ou o release PR tenta habilitar auto-merge
- **THEN** o auto-merge DEVE estar desabilitado
- **AND** o merge DEVE ser executado manualmente pelo mantenedor

#### Scenario: Sem bypass na main
- **WHEN** uma regra de proteção da `main` é avaliada
- **THEN** NÃO DEVE existir bypass actor para o GitHub App, para o mantenedor ou para integrações

#### Scenario: Checks obrigatórios
- **WHEN** um PR para `main` é avaliado
- **THEN** os checks `commit-lint`, `quality-gate (3.12)` e `quality-gate (3.13)` DEVEM ser obrigatórios

#### Scenario: Release PR automático dispensa apenas o quality gate
- **WHEN** o PR é um release PR automático legítimo do release-please
- **THEN** o check `commit-lint` DEVE executar e ser obrigatório
- **AND** os checks `quality-gate (3.12)` e `quality-gate (3.13)` DEVEM permanecer obrigatórios e reportar sucesso sem executar as verificações de qualidade
