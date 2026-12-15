# Proposal

## Why

O Fluxo de release atual depende de skills manuais (`release-version`, `release-push`, `changelog`), tags e branches `release/vX.Y.Z`, publica com `softprops/action-gh-release` e não aplica proteções de branch no repositório. Isso permite versionamento inconsistente, pushes diretos na `main`, duplicidade entre workflows de release e brechas de supply chain (actions sem SHA pin, permissões amplas e tokens sem escopo mínimo).

A adoção do `release-please` com GitHub App, Conventional Commits, Squash and Merge e histórico linear na `main` automatiza versão, changelog e criação da release, mantendo o merge do release PR manual pelo mantenedor e o build/publicação de artefatos separado no workflow de release.

## What Changes

- Adotar `release-please` no fluxo CI/CD com Conventional Commits, Semantic Versioning e changelog no formato padrão do release-please; remover as skills manuais `release-version`, `release-push` e `changelog`.
- Corrigir a configuração do release-please para o projeto `flowscope`, alinhar o manifest à versão corrente e usar as anotações do updater generic para `flowscope.spec` e para `__release_date__` (`x-release-please-date`), sem updater custom.
- Remover o workflow antigo `release.yml` e manter o build/publicação em `release-build.yml`, disparado pela publicação da release, validando a tag e anexando artefatos com `gh release upload` e nomes compatíveis com o projeto (`flowscope-*`).
- Substituir o PAT/Tokens manuais por GitHub App de escopo mínimo, com token mascarado explicitamente e armazenado no ambiente `release-automation`.
- Aplicar política de repositório: Squash and Merge exclusivo, histórico linear na `main`, PR obrigatório, 0 aprovações (mantenedor único), auto-merge desligado, sem bypass na `main`; rulesets de tag separando criação pelo App de proteção contra deleção/reescrita.
- Reorganizar o CI: commits em branches (exceto `main` e `release-please--*`, ignorando tags e deleções) executam lint e complexity em Python 3.12 e testes em 3.12/3.13; PRs para `main` executam `commit-lint` e quality gates completos sem duplicidade desnecessária.
- Validar Conventional Commits, trailers de autoria (`Co-authored-by` apenas para humanos e `Assisted-by` para ferramentas/agentes) e política de commits nos PRs.
- Atualizar as specs afetadas para refletir o novo fluxo e remover o fluxo manual obsoleto.

## Capabilities

### New Capabilities

- `release-automation`: automação de release com `release-please`, GitHub App de escopo mínimo, política de branches/tags, Squash and Merge e histórico linear.

### Modified Capabilities

- `ci-quality-gate`: triggers e jobs de CI para branches e PRs, validação de commits/PRs e eliminação de duplicidade desnecessária.
- `release-versioning`: atualização automática de versão e `__release_date__` pelo release-please, incluindo anotações em `flowscope.spec` e `src/flowscope/__init__.py`.
- `release-quality-gate`: workflow de build/publicação após a publicação da release, validação de tag e upload de artefatos com `gh release upload`.

## Impact

- Workflows `.github/workflows/ci.yml`, `.github/workflows/release-please.yml`, `.github/workflows/release-build.yml`; remoção de `.github/workflows/release.yml`.
- Configuração `release-please-config.json` e `.release-please-manifest.json`.
- Scripts `scripts/apply_repository_policy.sh`, `scripts/check_commit_message.py`, `scripts/conventional_commits.py`.
- `src/flowscope/__init__.py`, `flowscope.spec`, `pyproject.toml` (metadados de versão), `CHANGELOG.md` e `CHANGELOG-ARCHIVE.md`.
- Remoção de `.opencode/skills/release-version`, `.opencode/skills/release-push` e `.opencode/skills/changelog`.
- Configuração do repositório GitHub: GitHub App, ambiente `release-automation`, rulesets de branch/tag, permissões de Actions e SHA pinning.
- Skills/specs de documentação de processo (`docs/adrs/ADR-003.md` ou novo ADR, se necessário).
