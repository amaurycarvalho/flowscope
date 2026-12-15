# Spec Delta

## REMOVED Requirements

### Requirement: Release workflow depende de CI
**Reason**: O workflow antigo baseado em tag `v*` e `softprops/action-gh-release` foi removido; o novo `release-build.yml` é disparado pela publicação da GitHub Release criada pelo release-please, após o PR de origem ter passado pelos gates de CI.
**Migration**: O gate de qualidade é exigido no PR que origina a release; o `release-build.yml` valida a tag e constrói/publica os artefatos após o evento `release: published`, sem repetir o quality gate.

## ADDED Requirements

### Requirement: Build disparado pela publicação da release

O workflow `release-build.yml` DEVE ser disparado pelo evento `release: published` e também por `workflow_dispatch` para reconstruir uma tag existente. Ele NÃO DEVE ser disparado por tag push por um workflow manual concorrente.

#### Scenario: Release publicada pelo release-please
- **WHEN** o release-please publica a GitHub Release da tag `vX.Y.Z`
- **THEN** o workflow `release-build.yml` DEVE iniciar o build dos artefatos

#### Scenario: Rebuild manual de tag existente
- **WHEN** o workflow é executado via `workflow_dispatch` com uma tag `vX.Y.Z`
- **THEN** ele DEVE validar a tag e refazer o build/publicação

#### Scenario: Workflow manual de release removido
- **WHEN** uma tag `v*` é criada
- **THEN** NÃO DEVE existir `.github/workflows/release.yml` executando build ou release em paralelo

### Requirement: Validação da tag de release

O workflow DEVE validar que a tag segue o formato `^vMAJOR.MINOR.PATCH$`, existe no repositório e aponta para um commit alcançável a partir de `origin/main` antes de iniciar qualquer build.

#### Scenario: Tag inválida
- **WHEN** a tag não segue `vMAJOR.MINOR.PATCH`
- **THEN** o workflow DEVE falhar antes do build

#### Scenario: Tag inexistente
- **WHEN** a tag informada não existe no repositório
- **THEN** o workflow DEVE falhar antes do build

#### Scenario: Tag fora da main
- **WHEN** a tag aponta para um commit que não é ancestral de `origin/main`
- **THEN** o workflow DEVE falhar antes do build

### Requirement: Build multiplataforma e upload de artefatos

O workflow DEVE compilar os binários PyInstaller em Linux, Windows e macOS a partir do commit da tag validada e anexar os artefatos à GitHub Release existente com `gh release upload`, usando nomes compatíveis com o projeto (`flowscope-linux`, `flowscope-windows.exe` e `flowscope-macos`).

#### Scenario: Build nas três plataformas
- **WHEN** a validação da tag passa
- **THEN** os builds DEVEM executar em Linux, Windows e macOS
- **AND** cada build DEVE usar o commit apontado pela tag validada

#### Scenario: Upload com gh release upload
- **WHEN** todos os builds terminam com sucesso
- **THEN** os artefatos DEVEM ser anexados à GitHub Release da tag com `gh release upload`
- **AND** NÃO DEVE ser usada uma action de terceiros para criar ou publicar a release

#### Scenario: Nomes dos artefatos
- **WHEN** os binários são renomeados para publicação
- **THEN** os artefatos DEVEM ser nomeados `flowscope-linux`, `flowscope-windows.exe` e `flowscope-macos`
- **AND** NÃO DEVE ser exigido arquivo `.desktop` inexistente no upload

#### Scenario: Falha em qualquer plataforma
- **WHEN** o build falha em qualquer uma das plataformas
- **THEN** o job de upload NÃO DEVE executar

### Requirement: Permissões mínimas no workflow de release build

O workflow `release-build.yml` DEVE declarar permissões de leitura no nível superior e conceder `contents: write` somente ao job responsável pelo upload dos artefatos. As actions DEVEM estar fixadas por SHA completo.

#### Scenario: Job de upload com permissão de escrita
- **WHEN** o job de upload executa `gh release upload`
- **THEN** ele DEVE usar um token com permissão `contents: write`
- **AND** os demais jobs DEVEM permanecer com `contents: read`

#### Scenario: Actions fixadas por SHA
- **WHEN** os workflows de release build são inspecionados
- **THEN** todas as actions DEVEM referenciar o SHA completo do commit
