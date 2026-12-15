# Design

## Context

O projeto está em `flowscope` (`pyproject.toml`, pacote em `src/flowscope/`) e possui hoje um fluxo manual de release baseado nas skills `release-version`, `release-push` e `changelog`, além de um workflow antigo `release.yml` disparado por tags e por `softprops/action-gh-release`. Há também um WIP não versionado com `release-please-config.json`, manifest, workflows novos e script de política de repositório, mas com identidade antiga (`b3-selic-pre`), manifest em `1.5.0`, versão real em `1.8.2`, artefatos de build com nomes antigos e regras ainda não aplicadas no GitHub.

Restrições confirmadas:
- Mantenedor único: a `main` usa 0 aprovações obrigatórias, com merge manual e sem auto-merge.
- Single source of truth de versão: `pyproject.toml`, `src/flowscope/__init__.py` e `flowscope.spec`.
- `release_date` deve ser mantido pelo próprio release-please via updater generic, sem código custom.
- O changelog passa a usar o formato padrão do release-please, substituindo o fluxo manual e os links para changes OpenSpec.

## Goals / Non-Goals

**Goals:**
- Automatizar versão, changelog, tag e GitHub Release com `release-please`.
- Manter CI para branches e PRs sem duplicidade desnecessária.
- Proteger `main` e tags contra push direto, histórico não linear, auto-merge e reescrita.
- Publicar artefatos somente após a release criada pelo release-please, com `gh release upload`.
- Eliminar skills e workflows manuais conflitantes.
- Usar GitHub App de escopo mínimo, actions fixadas por SHA e tokens mascarados.

**Non-Goals:**
- Exigir aprovação humana obrigatória na `main` (decisão: mantenedor único, 0 aprovações).
- Implementar updater custom ou fork do `release-please`.
- Preservar o formato atual do `CHANGELOG.md` ou links de changes OpenSpec no changelog.
- Alterar a estratégia de mutação ou revisar thresholds do quality gate além do necessário para o CI.
- Assinatura de binários, notarização ou distribuição fora do GitHub Releases.

## Decisions

### 1. Configuração do release-please e arquivos versionados

- `release-please-config.json`:
  - `release-type: "python"`, `include-component-in-tag: false`.
  - `package-name: "flowscope"`.
  - Remover o `extra-files` atual (`src/b3_selic_pre/__init__.py`), pois o strategy Python atualiza automaticamente `pyproject.toml` e `src/flowscope/__init__.py` (`__version__`) a partir do nome do projeto em `pyproject.toml`.
  - Adicionar `extra-files` com `type: "generic"` para `flowscope.spec`.
  - Manter `pull-request-footer` com `Assisted-by: release-please`.
- `.release-please-manifest.json` passa a ser `{".": "1.8.2"}`, alinhado à versão corrente.
- `flowscope.spec`: anotar `CFBundleShortVersionString` e `CFBundleVersion` com `# x-release-please-version`.
- `src/flowscope/__init__.py`: anotar a linha de `__release_date__` com `# x-release-please-date`.
- `__release_date__` passa a refletir a data de geração/atualização do release PR, alinhada à data do cabeçalho do changelog gerado no mesmo run. Não é a data do merge; decisão aceita.
- Alternativa rejeitada: updater custom. O release-please não expõe registro de updater custom por configuração; exigiria fork/wrapper do action, aumentando risco de supply chain. A ação v5.0.2 já embarca release-please 17.12.0 com `x-release-please-date`.
- Alternativa rejeitada: manter `extra-files` para `__init__.py`; o strategy Python já cobre o arquivo e o caminho antigo não existe.

### 2. Changelog e remoção do fluxo manual

- O release-please assume o `CHANGELOG.md` no formato padrão (conventional-changelog), gerado a partir dos títulos de squash dos PRs.
- Migrar o conteúdo manual histórico atual para `CHANGELOG-ARCHIVE.md` e iniciar `CHANGELOG.md` limpo, apenas com cabeçalho compatível com o release-please, para evitar mistura de formatos e a seção `[Unreleased]` com links OpenSpec.
- Remover `.opencode/skills/release-version`, `.opencode/skills/release-push` e `.opencode/skills/changelog`.
- Remover `.github/workflows/release.yml`.
- Atualizar a documentação de processo (`git-branch-pr-lifecycle` e ADR aplicável) para refletir que o release-please é o dono de versão, changelog, tag e release.

### 3. Autenticação e permissões do GitHub App

- Criar um GitHub App instalado somente neste repositório, com permissões:
  - `contents: write` (tags/releases);
  - `pull_requests: write` (release PR);
  - `issues: write` (labels `autorelease: pending/tagged`, aplicadas via API de issues).
- Guardar `RELEASE_APP_CLIENT_ID` e `RELEASE_APP_ID` como variables e `RELEASE_APP_PRIVATE_KEY` como secret no ambiente `release-automation`, com branch policy restrita a `main`.
- Gerar o token com `actions/create-github-app-token` (fixada por SHA), restrito a `owner` e ao repositório atual.
- Adicionar máscara explícita `::add-mask::` para o token antes de passá-lo ao `release-please-action`, mitigando a issue de mascaramento da action.
- Manter o workflow `release-please.yml` com permissões de leitura no topo; o token do App fornece as permissões de escrita.
- Alternativa rejeitada: PAT; escopo excessivo e gestão manual de expiração/revogação.

### 4. Política de repositório, branch e tags

- Configurações do repositório: `allow_squash_merge=true`, `allow_merge_commit=false`, `allow_rebase_merge=false`, `allow_auto_merge=false`, `delete_branch_on_merge=true`.
- Ruleset `main-protection`:
  - PR obrigatório com `required_approving_review_count: 0`;
  - `deletion`, `non_fast_forward`, `required_linear_history`;
  - `allowed_merge_methods: ["squash"]`;
  - checks obrigatórios: `commit-lint`, `quality-gate (3.12)`, `quality-gate (3.13)`;
  - sem `bypass_actors`.
- Rulesets de tag separados:
  1. deleção e `non_fast_forward` de `refs/tags/v*` sem bypass;
  2. `creation` de `refs/tags/v*` com bypass exclusivo do GitHub App de release.
- Habilitar no repositório a exigência de actions fixadas por SHA completo, como defesa adicional.
- Alternativa rejeitada: um único ruleset de tag com bypass `always` para o App; permitiria ao App apagar/reescrever tags caso o token fosse comprometido.
- Limitação aceita: com 0 aprovações, um token comprometido do App com escrita poderia tentar merge via API; mitigado por ausência de auto-merge, ausência de bypass na `main`, ação que não faz merge e permissões escopadas.

### 5. Workflow de release build

- `release-build.yml` dispara em `release: published` e `workflow_dispatch` (tag existente).
- Job `validate`: valida formato `^vMAJOR.MINOR.PATCH$`, existência da tag e ancestralidade em `origin/main`.
- Job `build`: matrix Linux, Windows e macOS, checkout no SHA da tag, `make install` e `make build`.
- Artefatos e upload alinhados ao projeto: `flowscope-linux`, `flowscope-windows.exe`, `flowscope-macos`; remover referência ao `.desktop` inexistente.
- Job `upload`: `contents: write`, baixa artefatos e executa `gh release upload "$TAG" --repo "$REPO" --clobber ...` com `GH_TOKEN: ${{ github.token }}`.
- O workflow não repete quality gate; confia nos checks obrigatórios do PR de release que originou a tag.
- Actions fixadas por SHA em todo o workflow.

### 6. CI para branches e PRs

- `ci.yml`:
  - `push`: ignora `main`, `release-please--*` e tags; jobs de branch ignoram eventos de deleção.
  - `pull_request`: apenas para `main`.
- Push de branch:
  - consolidar lint e complexidade em um job Python 3.12 (`branch-quality`) instalando as ferramentas de qualidade uma vez;
  - executar testes em matrix Python 3.12 e 3.13 em job separado (`branch-tests`), sem dependência do job de qualidade para que os testes rodem em todo commit;
  - usar cache de `.venv` com chaves distintas por finalidade/versão quando aplicável.
- Pull request:
  - `commit-lint` em Python 3.12 valida título, corpo e commits do PR; aceita título/commit de release do release-please e trailer de bot permitido apenas em commit de release;
  - `quality-gate` matrix:
    - 3.12: instala ferramentas de qualidade e executa `make quality-gate`;
    - 3.13: instala apenas dependências de desenvolvimento e executa `make test`;
    - upload de cobertura nas duas versões; relatório de mutação apenas quando existir (3.12).
- Duplicidade aceita: um push em branch com PR aberto dispara os checks de push e os checks de PR. É consequência direta do requisito de rodar checks a cada commit em branch e do gate completo no PR; a consolidação de instalação/cache reduz o custo sem alterar os contratos.
- Alternativa rejeitada: condicionar checks de push à existência de PR; exigiria consulta à API e quebraria o requisito literal de validação por commit em branch.
- Observação fora de escopo: o alvo `make quality-gate` atualmente não executa `mutation-check`, embora `quality_gate.py` execute; a divergência não será alterada nesta change para não mudar o custo/estratégia de mutação.

## Risks / Trade-offs

- [Auto-merge/malicious bot com 0 aprovações] → Mitigação: auto-merge desligado, nenhum bypass na `main`, App sem permissões administrativas, instalação restrita ao repositório, ambiente restrito à `main` e revisão manual obrigatória do merge; risco residual documentado.
- [Data do release PR diferente da data do merge] → Mitigação: aceitar a semântica do release PR, manter `__release_date__` e changelog gerados no mesmo run; mergear o PR próximo da abertura/atualização.
- [Perda de links OpenSpec no changelog] → Mitigação: histórico preservado em `CHANGELOG-ARCHIVE.md`; rastreabilidade permanece nos commits e no diretório `openspec/`.
- [Configuração antiga `b3-selic-pre`/manifest `1.5.0`] → Mitigação: corrigir config, manifest e nomes de artefatos antes de habilitar o workflow; validar com um release PR de teste/dry-run.
- [App sem `issues: write`] → Mitigação: incluir a permissão necessária para labels; não desativar labeling, pois o release-please depende de labels para localizar/gerenciar o release PR.
- [Duplicidade de CI entre push de branch e PR] → Mitigação: consolidar lint/complexity, instalar somente o necessário por versão, usar cache e manter concurrency; custo aceito pelo requisito.
- [Token em logs por issue upstream do release-please-action] → Mitigação: `::add-mask::` explícito, não habilitar debug, fixar action por SHA e acompanhar a issue.
- [Formulação do release-please com bots/trailers] → Mitigação: rodar `commit-lint` em um release PR real ou simulado e ajustar a allowlist de bot apenas para commits de release, se o App usar identidade diferente de `github-actions[bot]`.

## Migration Plan

1. Criar o GitHub App com as permissões definidas, instalar no repositório e criar o ambiente `release-automation` restrito à `main` com variables/secret do App.
2. Corrigir `release-please-config.json`, `.release-please-manifest.json`, anotações em `flowscope.spec` e `src/flowscope/__init__.py`.
3. Migrar o conteúdo histórico de `CHANGELOG.md` para `CHANGELOG-ARCHIVE.md` e preparar o `CHANGELOG.md` para o formato do release-please.
4. Remover as skills manuais e o workflow `release.yml`.
5. Atualizar `ci.yml`, `release-please.yml` e `release-build.yml`; corrigir nomes de artefatos; adicionar masking do token e SHA pinning.
6. Atualizar e aplicar `scripts/apply_repository_policy.sh` (settings, rulesets da main e de tags em duas camadas) e habilitar a exigência de SHA pinning no repositório.
7. Validar com um PR comum (commit-lint, quality gates e checks de branch), verificar a geração do release PR pelo release-please e testar o `release-build.yml` via `workflow_dispatch` em uma tag existente.
8. Rollback: reverter os commits desta change restaura workflows/skills anteriores; rulesets e configurações do App devem ser revertidos manualmente no GitHub, mantendo o histórico de releases existente.
