# Design

## Context

Ver `proposal.md` para a motivação. O estado atual relevante:

- `.github/workflows/ci.yml` executa `make test` na suíte completa em `branch-tests` (push) e no job `quality-gate` de PR (3.12/3.13).
- O release PR automático é criado pelo GitHub App `flowscope-release` na branch `release-please--*`, com título `chore(main): release X.Y.Z`, a partir da `main` deste repositório.
- A proteção da `main` exige os checks `commit-lint`, `quality-gate (3.12)` e `quality-gate (3.13)`.
- O `Makefile` já possui targets de qualidade; não existe `test-ci` nem seletor de testes por diff.
- Specs usam português e "DEVE"; os testes de scripts ficam em `tests/test_scripts/`.

## Goals / Non-Goals

**Goals:**

- Reduzir o custo dos testes de push executando apenas testes afetados pelas alterações, com fallback fail-safe para a suíte completa.
- Evitar repetição do quality gate no release PR automático sem liberar PRs comuns, forks ou PRs com identidade falsa.
- Preservar os checks obrigatórios da `main` e o quality gate completo nos PRs normais.

**Non-Goals:**

- Alterar o quality gate de PRs comuns ou o threshold de cobertura de 85%.
- Alterar `branch-quality` (lint/complexidade completos no push) ou checks de segurança.
- Adicionar dependência de terceiros para seleção de testes ou cache de estado de testes.

## Decisions

### Seletor estático de testes por diff no `Makefile`

Criar `scripts/select_changed_tests.py` e o target `make test-ci`. O seletor resolve o intervalo do push (`before..after`; fallback para merge-base com `main`; fallback final para suíte completa), aplica regras fail-safe por caminho e usa o grafo de imports estáticos entre módulos de `src/` e arquivos de teste para encontrar testes direta ou transitivamente relacionados.

- Arquivos globais (`.github/`, `Makefile`, `pyproject.toml`, `scripts/`, `conftest.py`, fixtures/helpers de teste) forçam suíte completa.
- Arquivos `tests/**/test_*.py` alterados são executados diretamente.
- Código em `src/` sem teste mapeado força suíte completa.
- Apenas docs, ícones e OpenSpec resultam em nenhum teste executado.
- `make test-ci` executa pytest sem `--cov-fail-under=85`; cobertura e segurança continuam no quality gate do PR.

Alternativa considerada: `pytest-testmon`. Rejeitado por exigir nova dependência, cache de banco de dependências e risco de estado obsoleto em runners novos; o grafo estático com fallback fail-safe é auditável e suficiente porque o PR mantém o gate completo.

Alternativa considerada: seleção apenas por nome de arquivo. Rejeitada por não capturar dependências transitivas e gerar falsos negativos.

### `fetch-depth` e variáveis de diff no job de push

O job `branch-tests` precisa do histórico para calcular o diff. O checkout passa a usar `fetch-depth: 0` (sem persistir credenciais) e o job recebe as referências do evento de push. O intervalo é calculado dentro do seletor, com fallback para suíte completa quando a base não existir.

### Identidade estrita do release PR automático

A dispensa do quality gate usa condição baseada em dados do evento, não apenas no título:

- evento `pull_request` para `main`;
- repositório de origem igual ao repositório base (bloqueia forks);
- branch de origem iniciada por `release-please--`;
- autor igual ao GitHub App de release (`flowscope-release`, verificando o formato de login retornado pelo GitHub para o App);
- título iniciado por `chore(main): release `.

### Checks obrigatórios preservados com no-op bem-sucedido

Manter os jobs `quality-gate (3.12)` e `quality-gate (3.13)` presentes e concluindo com sucesso no release PR, mas com as etapas de instalação e execução do gate condicionadas a não ser release PR. Assim a proteção da `main` continua exigindo os mesmos três checks sem alteração de ruleset e sem executar as verificações pesadas.

Alternativa considerada: pular o job inteiro com `if` no nível do job. Rejeitada por risco de o check obrigatório ficar pendente/ausente na proteção da branch.

## Risks / Trade-offs

- [Mapeamento estático pode deixar de capturar dependências dinâmicas] → fallback fail-safe para suíte completa quando não há correspondência inequívoca, além do quality gate completo no PR.
- [Mudança futura nas condições do release PR pode liberar exceção indevida] → condição exige repositório próprio, branch padrão do release-please, autor do App e título; qualquer PR comum ou fork executa o gate.
- [Custo de checkout completo no push aumenta levemente] → trade-off aceito para permitir diff confiável sem depender de API externa.
- [Sem execução do gate no release PR pode ocultar regressão introduzida apenas pelo bump] → release PR contém apenas versão/changelog gerados pelo release-please e o commit de origem já passou pelo quality gate; `commit-lint` continua validando o PR.
