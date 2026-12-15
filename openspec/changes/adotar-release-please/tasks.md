# Tasks

## 1. Preparação do GitHub App e ambiente

- [x] 1.1 (Manual, usuário) Criar o GitHub App `flowscope-release` com permissões `contents: write`, `pull_requests: write` e `issues: write`, instalado apenas no repositório `amaurycarvalho/flowscope`; verificar na tela de instalação que as permissões e o repositório estão corretos.
- [x] 1.2 (Manual, usuário) Criar o ambiente `release-automation` restrito à branch `main` e cadastrar as variables `RELEASE_APP_CLIENT_ID` e `RELEASE_APP_ID` e o secret `RELEASE_APP_PRIVATE_KEY`; verificar que o ambiente existe e que os nomes estão corretos, sem expor o valor do secret.
- [x] 1.3 (Manual, usuário) Habilitar no repositório a exigência de actions fixadas por SHA completo; verificar com `gh api repos/amaurycarvalho/flowscope/actions/permissions` que `sha_pinning_required` é `true`.

## 2. Configuração do release-please e arquivos de versão

- [x] 2.1 Corrigir `release-please-config.json` para `package-name: "flowscope"`, remover o `extra-files` inválido de `src/b3_selic_pre/__init__.py` e adicionar `extra-files` generic para `flowscope.spec`; verificar que o JSON é válido e que o caminho apontado existe.
- [x] 2.2 Atualizar `.release-please-manifest.json` para a versão corrente `1.8.2`; verificar que a versão coincide com `pyproject.toml` e `src/flowscope/__init__.py`.
- [x] 2.3 Adicionar `# x-release-please-version` às chaves `CFBundleShortVersionString` e `CFBundleVersion` em `flowscope.spec` e `# x-release-please-date` à linha de `__release_date__` em `src/flowscope/__init__.py`; verificar que as anotações estão presentes e que os valores atuais permanecem corretos.
- [x] 2.4 Migrar o conteúdo histórico atual de `CHANGELOG.md` para `CHANGELOG-ARCHIVE.md` e deixar `CHANGELOG.md` apenas com o cabeçalho compatível com o release-please; verificar que nenhuma entrada histórica foi perdida e que não restou seção `[Unreleased]` manual com links OpenSpec.
- [x] 2.5 Remover as skills `.opencode/skills/release-version`, `.opencode/skills/release-push` e `.opencode/skills/changelog`, incluindo `release-push.sh`; verificar que os três diretórios não existem mais.
- [x] 2.6 Atualizar a documentação de processo aplicável (`git-branch-pr-lifecycle` e ADR de release) para o fluxo release-please, mantenedor único/0 aprovações e trailers; verificar que não restam instruções de bump manual, `release/vX.Y.Z` ou skills removidas.

## 3. Workflows de CI e release

- [x] 3.1 Reorganizar `.github/workflows/ci.yml`: push de branches (exceto `main` e `release-please--*`, ignorando tags/deleções) com `branch-quality` 3.12 consolidando lint+complexity e `branch-tests` 3.12/3.13; PR com `commit-lint` e `quality-gate` (3.12 completo, 3.13 somente `make test`); verificar triggers, nomes dos jobs obrigatórios e ausência de instalação de quality tools na 3.13.
- [x] 3.2 Condicionar uploads no CI (cobertura nas duas versões; relatório de mutação apenas quando existir/3.12) e verificar que os nomes dos artefatos continuam `coverage-{python-version}` e `mutation-report-{python-version}`.
- [x] 3.3 Atualizar `.github/workflows/release-please.yml` para mascarar explicitamente o token do GitHub App (`::add-mask::`) antes do release-please-action e verificar que todas as actions estão fixadas por SHA completo.
- [x] 3.4 Corrigir `.github/workflows/release-build.yml` para artefatos `flowscope-linux`, `flowscope-windows.exe` e `flowscope-macos`, remover a referência a `b3-selic-pre.desktop` e validar que o upload usa `gh release upload`; verificar que os caminhos de build/renomeação correspondem ao PyInstaller.
- [x] 3.5 Remover `.github/workflows/release.yml`; verificar que não existe workflow concorrente disparado por tag `v*`.
- [x] 3.6 Revisar o check `commit-lint` para aceitar o release PR do release-please (título Conventional Commits e `Assisted-by: release-please`) e ajustar a allowlist de bot apenas para commits de release se a identidade do App exigir; verificar com um título/corpo e commit de release simulados via `python -m scripts.check_commit_message`.
- [x] 3.7 Adicionar ou atualizar testes unitários para `scripts/conventional_commits.py` e `scripts/check_commit_message.py` cobrindo Conventional Commits, `Co-authored-by` humano, `Assisted-by` e release commit do bot; executar o teste relacionado e verificar que passa.

## 4. Política de repositório e proteção de branches/tags

- [x] 4.1 Atualizar `scripts/apply_repository_policy.sh` para manter a `main` com 0 aprovações, PR obrigatório, squash exclusivo, histórico linear, auto-merge desligado e sem bypass, e separar os rulesets de tag em proteção contra deleção/reescrita (sem bypass) e criação `v*` com bypass apenas do App; verificar com `bash -n` e revisão dos JSONs gerados.
- [x] 4.2 (Manual, usuário) Executar `scripts/apply_repository_policy.sh` após criar o App/ambiente e conferir com `gh api` que os settings de merge, o ruleset `main-protection` e os rulesets de tag estão ativos conforme o desenho.

## 5. Verificação e documentação final

- [x] 5.1 Executar `make lint` e `make complexity` e verificar que não há erros; executar os testes relacionados aos scripts alterados e verificar que passam.
- [x] 5.2 (Manual, usuário) Executar a suíte completa `make test` e o quality gate completo `make quality-gate` para validação ampla do CI, quando desejado; registrar o resultado.
- [x] 5.3 Revisar os arquivos alterados de config/workflows com `git diff --check` e verificar que as specs e o design permanecem coerentes com os artefatos criados.

## Workflow follow-up

- Sincronizar/arquivar a change após o merge e atualizar o `Purpose` da spec `release-quality-gate` para refletir o build disparado pela publicação da release (não mais dependente de CI no workflow de release).
- Após o merge na `main`, verificar o primeiro release PR criado pelo release-please: título, footer `Assisted-by`, versão do manifest, `__release_date__`, `flowscope.spec` e `CHANGELOG.md`.
- Após a publicação da primeira release pelo release-please, validar o `release-build.yml` (preferencialmente também via `workflow_dispatch` de uma tag existente) e confirmar os anexos `flowscope-*` via `gh release view`.
