# release-automation Specification

## Purpose

Automatiza versionamento, changelog, criação de tags e releases com `release-please` e um GitHub App de escopo mínimo, mantendo o merge do release PR manual e o repositório protegido por regras de branch, tag e histórico linear.

## Requirements

### Requirement: Automatização de release com release-please

O repositório DEVE usar `release-please` para calcular a próxima versão SemVer a partir de Conventional Commits, atualizar o changelog, abrir o release PR e, após o merge manual, criar a tag `vX.Y.Z` e a GitHub Release. A configuração DEVE identificar o pacote como `flowscope`, manter o manifest alinhado à versão corrente e usar o formato padrão de changelog do release-please.

#### Scenario: Release PR criado após merge na main
- **WHEN** um PR é integrado por Squash and Merge na branch `main`
- **THEN** o release-please DEVE abrir ou atualizar um release PR contra `main`, com título Conventional Commits e trailer `Assisted-by: release-please`

#### Scenario: Release PR integrado manualmente
- **WHEN** o mantenedor faz merge manual do release PR
- **THEN** o release-please DEVE criar a tag `vX.Y.Z` e a GitHub Release correspondente

#### Scenario: Configuração alinhada ao projeto
- **WHEN** o release-please lê `release-please-config.json` e `.release-please-manifest.json`
- **THEN** o nome do pacote DEVE ser `flowscope`
- **AND** a versão base do manifest DEVE corresponder à versão corrente do projeto

#### Scenario: Changelog padrão do release-please
- **WHEN** o release-please gera uma entrada de changelog para uma nova versão
- **THEN** o `CHANGELOG.md` DEVE ser atualizado no formato padrão do release-please, derivado dos Conventional Commits

### Requirement: Autenticação por GitHub App de escopo mínimo

O workflow de release DEVE autenticar-se com um GitHub App instalado apenas neste repositório, sem Personal Access Token. O token DEVE ter apenas as permissões necessárias (`contents: write`, `pull_requests: write` e `issues: write` para labels), ser restrito ao repositório alvo e ser mascarado explicitamente nos logs antes de ser usado.

#### Scenario: Token gerado pelo GitHub App
- **WHEN** o workflow `release-please.yml` executa na branch `main`
- **THEN** ele DEVE gerar um token de instalação do GitHub App com acesso restrito a este repositório
- **AND** NÃO DEVE usar PAT

#### Scenario: Token mascarado nos logs
- **WHEN** o token do GitHub App é disponibilizado ao passo do release-please
- **THEN** seu valor DEVE ser registrado como segredo para mascaramento nos logs (`::add-mask::`)

#### Scenario: Permissões mínimas do App
- **WHEN** o token do GitHub App é emitido
- **THEN** ele DEVE permitir `contents: write`, `pull_requests: write` e `issues: write`
- **AND** NÃO DEVE possuir permissões administrativas ou de workflows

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

### Requirement: Proteção de tags de release

As tags `v*` DEVEM ter proteção contra deleção e reescrita sem bypass, enquanto a criação de tags DEVE ser permitida apenas pelo GitHub App de release.

#### Scenario: App cria tag de release
- **WHEN** o release-please cria a tag `vX.Y.Z`
- **THEN** a criação DEVE ser permitida pelo bypass exclusivo do GitHub App no ruleset de criação

#### Scenario: Tag não pode ser apagada ou reescrita
- **WHEN** qualquer ator tenta apagar ou mover uma tag `v*`
- **THEN** a operação DEVE ser bloqueada, inclusive para o GitHub App

### Requirement: Remoção do fluxo manual de release

As skills manuais de alteração de versão, geração de release e changelog DEVEM ser removidas, e o workflow manual `release.yml` NÃO DEVE mais existir. O release-please DEVE ser o único responsável por versão, changelog, tag e GitHub Release.

#### Scenario: Skills manuais ausentes
- **WHEN** o repositório é inspecionado após a mudança
- **THEN** as skills `release-version`, `release-push` e `changelog` NÃO DEVEM existir

#### Scenario: Workflow manual ausente
- **WHEN** o repositório é inspecionado após a mudança
- **THEN** `.github/workflows/release.yml` NÃO DEVE existir

#### Scenario: Release PR com autoria registrada
- **WHEN** o release-please gera o release PR
- **THEN** o corpo do PR DEVE conter o trailer `Assisted-by: release-please`
- **AND** NÃO DEVE atribuir `Co-authored-by` a bot ou ferramenta

### Requirement: Actions fixadas por SHA e permissões mínimas nos workflows

Todas as actions usadas nos workflows de CI e release DEVEM ser referenciadas pelo SHA completo do commit. Os workflows DEVEM declarar permissões explícitas e mínimas, concedendo escrita apenas aos jobs que precisam publicar ou criar recursos.

#### Scenario: Action referenciada por SHA completo
- **WHEN** um workflow referencia uma action de terceiros ou oficial
- **THEN** a referência DEVE usar o SHA completo do commit, com a versão documentada em comentário

#### Scenario: Permissões mínimas por workflow
- **WHEN** um workflow de CI ou release executa
- **THEN** o nível superior de permissões DEVE ser somente leitura ou vazio
- **AND** somente o job de upload DEVE receber `contents: write`
