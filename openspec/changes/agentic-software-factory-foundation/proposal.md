# Proposal

## Why

O FlowScope já dispõe de OpenSpec, OpenCode, quality gates e automações de CI/release, mas não possui um contrato único, auditável e human-guided para transformar uma issue governada em uma execução isolada de engenharia. A fundação da Agentic Software Factory (ASF) define esse contrato antes de qualquer automação executável, preservando o processo de release e os controles existentes.

## What Changes

- Definir a arquitetura de referência da ASF, em que Hermes supervisiona e orquestra, OpenCode executa trabalho de engenharia, OpenSpec mantém a verdade técnica e GitHub governa issues, PRs e labels.
- Especificar o contrato de despacho e homologação entre Hermes e OpenCode, preservando as skills e comandos OPSX existentes sem pressupor equivalência entre os conjuntos de skills.
- Definir ciclo de vida, identidade, isolamento, concorrência, retomada e limpeza recuperável de branch, worktree e sessão por execução.
- Definir máquina de estados completa, validada pelo OpenSpec, desde intake até archive e evidências de conclusão; labels do GitHub são projeções de governança reconciliáveis.
- Estabelecer pré-voo contextual por operação e políticas de autorização por escopo, ação, alvo e expiração.
- Especificar auditoria com convenção de integridade verificável, recuperação de falhas e integração futura, somente observacional inicialmente, com os workflows `ci.yml` e `release.yml`.
- Registrar decisões e homologações humanas necessárias, além da decomposição incremental de changes futuras; esta change não autoriza a implementação dessas changes.

## Capabilities

### New Capabilities

- `agentic-software-factory-governance`: governa o despacho local e auditável de issues para mudanças OpenSpec, com isolamento de execução, autorizações, integração de estados e recuperação.

### Modified Capabilities

- Nenhuma.

## Impact

O escopo desta change é exclusivamente de arquitetura, contratos, políticas, requisitos, critérios de aceite e plano incremental. Não autoriza implementação de configuração, adaptadores, automação GitHub, worktrees, sessões ou testes operacionais da ASF. Não altera `ci.yml`, `release.yml`, skills existentes, comandos OPSX, código de produção, dependências, governança vigente de PR/atribuição de contribuições ou processo de release. A estação atual possui OpenSpec 1.15.0 e OpenCode 1.19.4; Hermes não está instalado e o `gh` não está autenticado, logo ambos são lacunas explícitas de pré-voo para changes futuras.

## Aplicação bloqueada até revisão completa

Esta change NÃO PODE ser aplicada sem uma revisão completa dela. A revisão DEVE confrontar proposal, design, spec e tasks com o estado atual da `main` (incluindo OpenSpec, skills em `.agents/skills/` e `.opencode/skills/`, comandos OPSX, `ci.yml`, automação de release, governança de PR/contribuições e specs vigentes) antes de qualquer aplicação, aprovação ou início de implementação. A change foi elaborada antes de mudanças posteriores do repositório e pode conter premissas, caminhos e contratos desatualizados. Até que essa revisão seja concluída e registrada, o status desta change permanece bloqueado para aplicação.
