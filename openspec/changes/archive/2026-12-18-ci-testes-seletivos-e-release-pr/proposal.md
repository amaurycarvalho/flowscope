# Proposal

## Why

O CI de push em branches executa a suíte completa de testes em Python 3.12 e 3.13 a cada commit, mesmo quando a alteração é localizada, gerando custo e tempo desnecessários. Além disso, o release PR automático do release-please repete o quality gate completo que já foi executado no PR de origem, atrasando o merge manual do release sem agregar verificação nova.

## What Changes

- Adicionar o target `make test-ci` e um seletor de testes por arquivos alterados no push, com fallback fail-safe para a suíte completa.
- Alterar o job `branch-tests` do `ci.yml` para executar `make test-ci` em vez de `make test`; `branch-quality` e o fluxo de PR permanecem inalterados.
- Na execução do CI para release PR automático do release-please, executar apenas `commit-lint`, sem executar o quality gate, mantendo os checks obrigatórios reportando sucesso.
- Restringir a dispensa do quality gate a PRs criados pelo GitHub App de release no próprio repositório, garantindo que PRs comuns e forks não possam se beneficiar da exceção.

## Capabilities

### New Capabilities

### Modified Capabilities

- `ci-quality-gate`: CI de push passa a executar testes seletivos via `make test-ci`; release PR automático do release-please executa apenas `commit-lint`.
- `release-automation`: checks obrigatórios do release PR automático refletem a execução apenas do `commit-lint`.

## Impact

- `.github/workflows/ci.yml`
- `Makefile`
- Novo script seletor de testes em `scripts/`
- Novos testes unitários em `tests/test_scripts/`
- Sem alteração de API pública ou dependências externas.
