## Purpose

Define the continuous integration quality gate pipeline: a reusable CI workflow with dedicated lint, test matrix, and quality gate jobs enforcing lint, complexity, duplication, coverage, mutation, and security thresholds as defined in RFC-005.

## Requirements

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

### Requirement: Makefile com targets de qualidade

O projeto DEVE conter um Makefile com todos os targets de qualidade definidos na RFC-005, incluindo:

| Target | Descricao |
|--------|-----------|
| `venv` | Cria virtualenv |
| `install` | Instala o projeto em modo editavel |
| `install-quality-tools` | Instala dependencias do grupo `[quality]` + jscpd global via npm |
| `quality-gate` | Orchestrator: lint + complexity + duplication + test + mutation-check + security |
| `lint` | ruff check src/ + flake8 --select=B,A,D |
| `test` | pytest com --cov, --cov-report=xml, --cov-fail-under=85 |
| `complexity` | radon cc + complexity_metrics.py + xenon + lizard |
| `duplication` | jscpd com thresholds 10% (blocking) e 7% (warning) |
| `mutation-run` | mutmut run + export-cicd-stats |
| `mutation-check` | Verifica score de mutacao >= 80% |
| `mutation-stats` | Export stats + verificacao nao-bloqueante |
| `mutation-results` | Gera log de mutantes sobreviventes |
| `security` / `security-all` | semgrep scan com ERROR blocking e WARNING reportado |
| `security-changed` | semgrep ci apenas em src/ |

#### Scenario: Target quality-gate executa todas as verificacoes
- **WHEN** `make quality-gate` e executado
- **THEN** os targets `lint`, `complexity`, `duplication`, `test`, `mutation-check` e `security` DEVEM ser executados em sequencia

#### Scenario: Target build mantido como PyInstaller
- **WHEN** `make build` e executado
- **THEN** o comando DEVE instalar pyinstaller e executar `PyInstaller flowscope.spec`

### Requirement: Scripts de qualidade em scripts/

O projeto DEVE conter tres scripts Python auxiliares no diretorio `scripts/`:

#### Scenario: quality_gate.py executa e reporta todas as metricas
- **WHEN** `python scripts/quality_gate.py` e executado
- **THEN** o script DEVE executar cada check (lint, complexity, duplication, test, mutation, security)
- **AND** DEVE emitir um relatorio consolidado com status PASS/FAIL por metrica
- **AND** DEVE retornar exit code 0 se todos passarem, 1 se algum blocking falhar

#### Scenario: complexity_metrics.py implementa Contract 2 do MI
- **WHEN** `python scripts/complexity_metrics.py` e executado
- **THEN** DEVE calcular Maintainability Index via radon
- **AND** MI < 30 DEVE falhar com exit 1 (blocking)
- **AND** 30 <= MI < 70 DEVE passar com warning (exit 0)
- **AND** MI >= 70 DEVE passar (exit 0)
- **AND** MI unparseable (sem modulos) DEVE falhar com exit 1 (fail-loud)

#### Scenario: check-mutation-score.py verifica threshold de 80%
- **WHEN** `python scripts/check-mutation-score.py` e executado
- **AND** o arquivo `mutants/mutmut-cicd-stats.json` existe
- **THEN** DEVE calcular score = killed / (killed + survived + timeout + suspicious) * 100
- **AND** score >= 80% DEVE retornar exit 0
- **AND** score < 80% DEVE retornar exit 1

### Requirement: pyproject.toml com grupos dev e quality

O `pyproject.toml` DEVE conter:

- Grupo `[project.optional-dependencies] dev` expandido com: ruff, flake8, flake8-bugbear, flake8-annotations, flake8-docstrings, pytest, pytest-cov, responses
- Grupo `[project.optional-dependencies] quality` com: ruff, flake8, flake8-bugbear, flake8-annotations, flake8-docstrings, radon, xenon, lizard, pytest, pytest-cov, mutmut, semgrep
- Secao `[tool.ruff]` ou `[tool.ruff.lint]` com ignore de BLE001, S110, B008
- Secao `[tool.pytest.ini_options]` com `testpaths = ["tests"]` e markers para `slow`
- Secao `[tool.mutmut]` com `source_paths = ["src/"]`, runner = "pytest", paths a nao mutar e padroes
- Secao `[tool.coverage.run]` e `[tool.coverage.report]`
- Secao `[tool.coverage.run]` com `source = ["src"]` e `omit` para `src/flowscope/presentation/gui/*` e `src/flowscope/icons/*` (camada GUI tkinter/matplotlib nao e coberta por testes automatizados; o gate mede a cobertura do codigo de dominio, aplicacao e infraestrutura)
- Secao `[tool.coverage.report]` com `fail_under = 85`

#### Scenario: pip install -e ".[dev]" instala ferramentas de desenvolvimento
- **WHEN** `pip install -e ".[dev]"` e executado
- **THEN** ruff, flake8 com plugins, pytest, pytest-cov e responses DEVEM ser instalados

#### Scenario: pip install -e ".[quality]" instala ferramentas de qualidade
- **WHEN** `pip install -e ".[quality]"` e executado
- **THEN** todas as ferramentas do grupo dev MAIS radon, xenon, lizard, mutmut e semgrep DEVEM ser instalados

### Requirement: RFC-005 atualizada para refletir a realidade do codigo

O documento `docs/rfcs/RFC-005*.md` DEVE ser atualizado para:
- Corrigir a secao 4.2: target `build` do Makefile DEVE ser PyInstaller (`pyinstaller flowscope.spec`), nao wheel (`python -m build`)
- Remover todas as mencoes a `build-wheel.yml` (workflow nao sera criado)

#### Scenario: Secao 4.2 do Makefile reflete build como PyInstaller
- **WHEN** a RFC-005 e lida na secao 4.2 (Enhanced Makefile)
- **THEN** o target `build` DEVE conter `pip install -q pyinstaller` e `python -m PyInstaller flowscope.spec`

#### Scenario: RFC-005 nao menciona build-wheel.yml
- **WHEN** busca-se por `build-wheel.yml` no documento
- **THEN** nao DEVE haver ocorrencias do termo
