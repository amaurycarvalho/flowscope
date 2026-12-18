# Tasks

## 1. Aprovação da Foundation

- [ ] 1.1 Confirmar que proposal, design e spec delimitam a Foundation a arquitetura, contratos, políticas, requisitos, critérios de aceite e plano incremental, verificando que não autorizam implementação da ASF
- [ ] 1.2 Aprovar a máquina de estados e as guardas de PR, merge na `main`, archive e conclusão por evidências, verificando a tabela de transições no design e os cenários da spec
- [ ] 1.3 Aprovar as políticas propostas de pré-voo contextual, autorização e auditoria, verificando que DeepSeek é tratado como provider/modelo e que a integridade append-only é apresentada como convenção verificável
- [ ] 1.4 Registrar as decisões humanas pendentes para que cada change futura tenha escopo e critérios de aceite determinados antes de sua criação

## 2. Critérios de aceite das futuras entregas

- [ ] 2.1 Aprovar que nenhuma change futura é iniciada sem homologar a versão Hermes, mecanismo documentado Hermes/OpenCode, despacho, retorno, cancelamento, timeout e retomada
- [ ] 2.2 Aprovar que a futura entrega de núcleo local demonstra pré-voo contextual, manifesto com cadeia de hashes, redaction de segredos e bloqueio seguro por testes próprios
- [ ] 2.3 Aprovar que a futura entrega de isolamento demonstra exclusividade issue/change/recurso, preservação de execução interrompida e recuperação/limpeza autorizada por testes próprios
- [ ] 2.4 Aprovar que a futura entrega GitHub demonstra leitura separada de escrita, autorização por escopo/ação/alvo/expiração, criação de PR autorizada, confirmação de merge e archive pós-integração
- [ ] 2.5 Aprovar que qualquer entrega futura preserva OpenSpec, skills e OPSX existentes, `ci.yml`, `release.yml`, versionamento, release e políticas vigentes de PR/atribuição de contribuições, verificando o diff de cada change futura

## 3. Decomposição proposta para changes futuras — não autorizadas nesta change

- Propor `asf-local-preflight-and-audit`: núcleo local read-only, pré-voo contextual, manifesto verificável e consulta OpenSpec; aceite: sem mutação GitHub, segredos redigidos e cadeia de auditoria validada.
- Propor `asf-hermes-opencode-dispatch`: homologação fixada e adaptador Hermes/OpenCode, envelope, retorno, cancelamento, timeout e retomada; aceite: somente capacidades documentadas e testadas são usadas.
- Propor `asf-worktree-isolation-and-recovery`: locks, cardinalidade issue/change, branch/worktree/sessão isolados, conflito e recuperação; aceite: concorrência e interrupção preservam recursos e rastreabilidade.
- Propor `asf-github-governance`: leitura de issues/checks, labels reconciliáveis, autorizações e operações mutáveis de GitHub; aceite: escrita exige autorização válida e não promove estado técnico sem OpenSpec.
- Propor `asf-pr-integration-and-archive`: criação autorizada de PR, confirmação de merge na `main`, evidências e archive OpenSpec; aceite: `completed` ocorre somente após integração, archive e auditoria íntegra.
- Propor uma change de release somente se uma migração formal for aprovada; até então `release.yml`, versionamento e publicação atuais permanecem inalterados.

## Workflow follow-up

- [ ] Revisar completamente esta change contra o estado atual da `main` (OpenSpec, skills, comandos OPSX, CI, release, governança de PR/contribuições e specs vigentes) antes de qualquer aplicação; enquanto a revisão não for concluída, esta change está bloqueada para aplicação e não pode ser aplicada.
- Validar esta change com `openspec validate agentic-software-factory-foundation` e aguardar aprovação humana antes de propor qualquer change de implementação.
