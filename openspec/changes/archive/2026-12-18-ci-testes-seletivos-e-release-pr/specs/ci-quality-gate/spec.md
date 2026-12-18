# Spec Delta

## MODIFIED Requirements

### Requirement: CI executado em push de branches

O workflow `ci.yml` DEVE executar lint e complexidade em Python 3.12 e testes seletivos via `make test-ci` em Python 3.12 e 3.13 para cada push em branch, exceto `main` e branches `release-please--*`, ignorando pushes de tags e eventos de deleção de branch.

#### Scenario: Push em branch comum
- **WHEN** um commit é enviado para uma branch diferente de `main` e de `release-please--*`
- **THEN** o CI DEVE executar lint em Python 3.12, complexidade em Python 3.12 e `make test-ci` em Python 3.12 e 3.13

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

O workflow `ci.yml` DEVE executar, em pull requests para `main`, o check `commit-lint` e o job `quality-gate` com matrix Python 3.12 e 3.13. Em Python 3.12 o quality gate completo DEVE executar lint, complexidade, duplicação, testes e segurança; em Python 3.13 DEVE executar somente `make test`. Release PRs automáticos do release-please são a única exceção e DEVEM executar apenas `commit-lint`.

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

## ADDED Requirements

### Requirement: Seleção de testes impactados no push

O target `make test-ci` DEVE selecionar os testes a partir dos arquivos alterados no push, executando testes direta ou transitivamente relacionados às mudanças em `src/` e os próprios testes alterados. Alterações apenas em documentação, ícones ou OpenSpec NÃO DEVEM executar testes.

#### Scenario: Alteração em código-fonte mapeada para testes
- **WHEN** o push altera um módulo em `src/` e existem testes que o importam direta ou transitivamente
- **THEN** `make test-ci` DEVE executar somente os testes impactados

#### Scenario: Alteração em arquivo de teste
- **WHEN** o push altera um arquivo `tests/**/test_*.py`
- **THEN** `make test-ci` DEVE executar esse arquivo de teste

#### Scenario: Alteração sem impacto em testes
- **WHEN** o push altera apenas documentação, ícones ou artefatos OpenSpec
- **THEN** `make test-ci` NÃO DEVE executar testes e o job DEVE concluir com sucesso

### Requirement: Fallback fail-safe do test-ci

O `make test-ci` DEVE executar a suíte completa quando a seleção não puder ser feita de forma inequívoca, preservando a cobertura e a segurança no quality gate do PR. O `test-ci` NÃO DEVE impor o threshold de cobertura de 85%, que permanece exclusivo do quality gate completo.

#### Scenario: Alteração em arquivo global
- **WHEN** o push altera `.github/`, `Makefile`, `pyproject.toml`, `scripts/`, `conftest.py`, fixtures ou helpers de teste
- **THEN** `make test-ci` DEVE executar a suíte completa

#### Scenario: Intervalo de diff indeterminado
- **WHEN** a branch é nova, houve force push sem base confiável ou o intervalo de diff não pode ser resolvido
- **THEN** `make test-ci` DEVE executar a suíte completa

#### Scenario: Código alterado sem testes mapeados
- **WHEN** um módulo em `src/` foi alterado e nenhum teste foi mapeado para ele
- **THEN** `make test-ci` DEVE executar a suíte completa

#### Scenario: Threshold de cobertura fora do test-ci
- **WHEN** `make test-ci` executa um subconjunto de testes
- **THEN** ele NÃO DEVE falhar por cobertura abaixo de 85%

### Requirement: Dispensa de quality gate em release PR automático

O job `quality-gate` NÃO DEVE executar lint, complexidade, duplicação, testes ou segurança em release PRs automáticos do release-please, mantendo o `commit-lint` obrigatório. A exceção DEVE ser restrita a PR do próprio repositório, com branch `release-please--*`, autor do GitHub App de release e título `chore(main): release ...`.

#### Scenario: Release PR automático legítimo
- **WHEN** o PR é criado pelo GitHub App de release neste repositório, na branch `release-please--*`, com título `chore(main): release ...`
- **THEN** o `commit-lint` DEVE executar e o `quality-gate` NÃO DEVE executar suas verificações

#### Scenario: Checks obrigatórios preservados
- **WHEN** o quality gate é dispensado no release PR automático
- **THEN** os checks `quality-gate (3.12)` e `quality-gate (3.13)` DEVEM reportar sucesso sem executar as verificações de qualidade

#### Scenario: PR comum ou fork não recebe exceção
- **WHEN** o PR não satisfaz todas as condições de identidade do release PR automático
- **THEN** o quality gate DEVE executar normalmente

#### Scenario: Commit-lint sempre executado
- **WHEN** o release PR automático é aberto ou atualizado
- **THEN** o check `commit-lint` DEVE validar título, corpo e commits contra Conventional Commits e trailers
