# Spec Delta

## REMOVED Requirements

### Requirement: CI workflow reutilizavel via workflow_call
**Reason**: O workflow de release passou a ser disparado pela publicação da GitHub Release e não invoca mais o `ci.yml` como workflow reutilizável; o CI passa a atender pushes de branch e pull requests.
**Migration**: O `ci.yml` mantém os triggers de push e pull_request; o build/publicação ocorre em `release-build.yml` após checks verdes no PR que originou a release.

### Requirement: Job de lint dedicado
**Reason**: O lint passou a fazer parte dos checks de branch (Python 3.12) e do quality gate completo executado no PR, sem job isolado dependente de `test`.
**Migration**: O push de branch executa lint e complexity em Python 3.12; o PR executa o quality gate completo em Python 3.12.

### Requirement: Job de teste com matrix Python 3.12 e 3.13
**Reason**: A matrix de testes passou a ser usada nos testes de push de branch e no job de quality gate de PR, com o quality gate completo restrito ao Python 3.12.
**Migration**: Testes 3.12 e 3.13 rodam no push de branch e no PR; no PR, 3.12 executa o gate completo e 3.13 executa somente `make test`.

### Requirement: Job de quality gate com verificacoes completas
**Reason**: O quality gate de PR agora depende de `commit-lint`, executa o gate completo somente em Python 3.12 e roda testes em Python 3.13 sem instalar ferramentas de qualidade, mantendo os uploads de artefatos.
**Migration**: O job `quality-gate` mantém a matrix 3.12/3.13 com `make install-quality-tools` apenas em 3.12, `make quality-gate` em 3.12 e `make test` em 3.13.

## ADDED Requirements

### Requirement: CI executado em push de branches

O workflow `ci.yml` DEVE executar lint e complexidade em Python 3.12 e testes em Python 3.12 e 3.13 para cada push em branch, exceto `main` e branches `release-please--*`, ignorando pushes de tags e eventos de deleção de branch.

#### Scenario: Push em branch comum
- **WHEN** um commit é enviado para uma branch diferente de `main` e de `release-please--*`
- **THEN** o CI DEVE executar lint em Python 3.12, complexidade em Python 3.12 e testes em Python 3.12 e 3.13

#### Scenario: Push na main ignorado pelo CI de branch
- **WHEN** um commit é integrado na branch `main`
- **THEN** o CI de push de branch NÃO DEVE executar lint, complexidade ou testes

#### Scenario: Push em branch do release-please ignorado pelo CI de branch
- **WHEN** o release-please atualiza uma branch `release-please--*`
- **THEN** o CI de push de branch NÃO DEVE executar lint, complexidade ou testes

#### Scenario: Tag ou deleção ignoradas
- **WHEN** uma tag é enviada ou uma branch é deletada
- **THEN** o CI de push de branch NÃO DEVE executar checks de lint, complexidade ou testes

### Requirement: CI executado em pull request para main

O workflow `ci.yml` DEVE executar, em pull requests para `main`, o check `commit-lint` e o job `quality-gate` com matrix Python 3.12 e 3.13. Em Python 3.12 o quality gate completo DEVE executar lint, complexidade, duplicação, testes e segurança; em Python 3.13 DEVE executar somente `make test`.

#### Scenario: Pull request aberto ou atualizado
- **WHEN** um pull request é aberto ou atualizado contra `main`
- **THEN** o CI DEVE executar `commit-lint` e `quality-gate` em Python 3.12 e 3.13

#### Scenario: Quality gate completo em Python 3.12
- **WHEN** o job `quality-gate` executa em Python 3.12
- **THEN** ele DEVE instalar as ferramentas de qualidade e executar `make quality-gate`

#### Scenario: Testes em Python 3.13
- **WHEN** o job `quality-gate` executa em Python 3.13
- **THEN** ele DEVE executar somente `make test`, sem instalar ferramentas de qualidade desnecessárias

#### Scenario: Upload de artefatos
- **WHEN** os testes executam no quality gate
- **THEN** o relatório de cobertura DEVE ser enviado como artefato `coverage-{python-version}`
- **AND** o relatório de mutação DEVE ser enviado apenas quando existir

### Requirement: Validação de Conventional Commits e trailers de autoria

O check `commit-lint` DEVE validar o título e o corpo do PR e todos os commits do PR contra Conventional Commits e a política de trailers: `Co-authored-by` apenas para humanos e `Assisted-by` para ferramentas ou agentes. Commits de release gerados pelo release-please DEVEM ser aceitos com o trailer de bot permitido.

#### Scenario: Título de PR inválido
- **WHEN** o título do pull request não segue Conventional Commits
- **THEN** o check `commit-lint` DEVE falhar

#### Scenario: Commit de PR inválido
- **WHEN** algum commit do pull request não segue Conventional Commits ou viola a política de trailers
- **THEN** o check `commit-lint` DEVE falhar

#### Scenario: Ferramenta ou agente em Co-authored-by
- **WHEN** um commit ou corpo de PR usa `Co-authored-by` para uma ferramenta ou agente
- **THEN** o check `commit-lint` DEVE falhar e orientar o uso de `Assisted-by`

#### Scenario: Commit de release do release-please
- **WHEN** o pull request é o release PR do release-please
- **THEN** o check DEVE aceitar o título e o trailer `Assisted-by: release-please`
- **AND** o trailer de bot permitido em commit de release NÃO DEVE causar falha

### Requirement: Evitar duplicidade desnecessária no CI

O CI DEVE evitar execuções redundantes de lint, complexidade, testes e quality gate no mesmo evento, compartilhando instalação de ferramentas quando possível e limitando uploads e instalações ao que cada versão realmente executa.

#### Scenario: Quality gate 3.13 sem ferramentas de qualidade
- **WHEN** o job `quality-gate` executa em Python 3.13
- **THEN** ele NÃO DEVE instalar ferramentas de qualidade nem jscpd

#### Scenario: Lint e complexidade de branch consolidados
- **WHEN** o CI executa no push de branch
- **THEN** lint e complexidade em Python 3.12 DEVEM ser executados sem instalar dependências duplicadas em jobs independentes
- **AND** os testes DEVEM ser executados em Python 3.12 e 3.13

#### Scenario: Sem quality gate no build de release
- **WHEN** a GitHub Release é publicada e o `release-build.yml` executa
- **THEN** ele NÃO DEVE repetir lint, complexidade, testes ou quality gate já exigidos no PR de origem

#### Scenario: Workflow manual de release ausente
- **WHEN** uma tag `v*` é criada
- **THEN** NÃO DEVE existir um segundo workflow manual de build/release executando em paralelo ao `release-build.yml`
