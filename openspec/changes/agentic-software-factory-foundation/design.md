# Design

## Context

Veja `proposal.md` para a motivação e `specs/agentic-software-factory-governance/spec.md` para o contrato. O repositório usa OpenSpec `spec-driven`, possui skills OpenSpec espelhadas em `.agents/skills/` e `.opencode/skills/`, comandos OPSX em `.opencode/commands/`, e mantém CI e release em workflows separados. `ci.yml` roda lint, testes e quality gate; `release.yml` chama CI e publica apenas por tag `v*` ou disparo manual.

Na estação inspecionada, OpenSpec 1.15.0, OpenCode 1.19.4, Git 2.43.0 e GitHub CLI 2.45.0 estão disponíveis; Hermes não está instalado e `gh auth status` falha por token inválido. DeepSeek não é um executável: é o provider/modelo LLM cuja configuração e credencial devem ser verificadas somente nas operações que o utilizem. A documentação oficial do Hermes declara provider DeepSeek por `DEEPSEEK_API_KEY` e documenta uma integração/skill para OpenCode, mas nenhum mecanismo, comando ou capacidade concreta será assumido até homologação contra uma versão fixada.

## Goals / Non-Goals

**Goals:**

- Definir contratos e decisões para um controlador local futuro que coordene, mas não substitua, Hermes, OpenCode, OpenSpec, Git e GitHub.
- Tornar cada execução associável a uma issue, change, branch, worktree, sessão, evidências e aprovações.
- Fazer da saída atual do OpenSpec a condição de transição técnica; labels são projeções reconciliáveis.
- Conservar os workflows e quality gates existentes como fonte de resultados de CI e release.

**Non-Goals:**

- Implementar nesta change o controlador, arquivos de configuração, conectores, labels, workflow, credenciais, automação remota ou changes futuras.
- Alterar skills, comandos OPSX, `ci.yml`, `release.yml`, branch protection ou processo de release.
- Permitir execução autônoma sem intervenção humana para push, PR, merge, archive ou release.
- Presumir sintaxe, versão ou capacidade do Hermes sem pré-voo documentado.

## Decisions

### 1. Arquitetura de adaptadores com autoridade separada

O futuro controlador local será invocado e supervisionado pelo Hermes. Ele terá adaptadores finos para: inventário/estado OpenSpec, execução OpenCode, Git/worktree, GitHub, CI e armazenamento de auditoria. Hermes recebe intenção, status e pedidos de autorização; o adaptador OpenCode é o único caminho para trabalho de engenharia.

O controlador nunca interpreta arquivos de artefato como atalho para o estado: ele consulta `openspec status`, `openspec instructions`, `openspec validate` e o fluxo OPSX apropriado. Alternativa rejeitada: implementar uma máquina de estados apenas por labels ou por parsing próprio dos arquivos, pois duplicaria o contrato OpenSpec e aceitaria divergências silenciosas.

### 2. Contrato de skills preservado e independente por ambiente

As skills existentes continuam proprietárias da semântica de `propose`, `apply`, `update`, `sync` e `archive`; os comandos OPSX são a interface de trabalho do OpenCode. As skills de `.agents/skills/` e `.opencode/skills/` são inventários independentes: a ASF só pode usar a skill presente no ambiente escolhido e deve registrar versão, hash e instruções efetivamente homologadas, sem assumir paridade entre elas.

O futuro envelope de despacho terá, no mínimo: `run_id`, issue, change, estado/fase, diretório do worktree, branch/base, operação OPSX/skill, modelo/provider, limites, autorização e correlação de sessão. O retorno normalizado deverá conter identificador de sessão, estado terminal, resumo, evidências, alteração Git, resultado OpenSpec, erros redigidos e indicação de cancelamento/timeout. Cancelamento, timeout e retomada são contratos a homologar antes de uso; em incerteza, o estado será `interrupted` preservando recursos, nunca um sucesso inferido.

Não haverá cópia das skills para uma pasta ASF. Só será criado um adaptador ou skill complementar se uma lacuna não puder ser expressa pelo contrato existente e a decisão for revisada. Alternativa rejeitada: reimplementar OpenSpec no Hermes, que deslocaria a fonte de verdade e criaria deriva operacional.

### 3. Pré-voo contextual e compatibilidade fixada

O pré-voo não é global. Inspeção local consulta root/schema/change por `openspec context --json`, `openspec status --change <nome> --json` e, quando necessário, `openspec instructions <artefato|apply|archive> --change <nome> --json`; validação usa `openspec validate <nome>` sem `--strict`, conforme a convenção do repositório. Planejamento com LLM acrescenta Hermes, OpenCode e o provider/modelo DeepSeek. Implementação acrescenta worktree, sessão, Make e as verificações aplicáveis. Leitura GitHub requer apenas autenticação/escopo de leitura; escrita GitHub, criação de PR e labels requerem autorização e escopo mutável; observação de CI requer acesso aos checks; archive requer OpenSpec, merge confirmado e autorização.

O adaptador Hermes será desenvolvido contra documentação oficial e uma versão fixada. A homologação deve demonstrar: descoberta de versão; início de despacho; passagem do envelope; captura da correlação e retorno; cancelamento; timeout; retomada; e falhas de processo/modelo. A implementação só poderá usar comandos que esses smoke tests comprovem. Alternativa rejeitada: assumir comandos com base em exemplos comunitários ou esconder pré-requisitos falhos em fallback implícito.

### 4. Identidade, cardinalidade e isolamento de execução

Uma execução terá `run_id` imutável e uma chave lógica `{issue, change}`. A cardinalidade ativa é um-para-um: uma issue deve selecionar uma change antes do despacho, e uma change pode ser detida por somente uma issue/execução ativa. Um pedido ambíguo (uma issue com várias changes) ou conflitante (duas issues para a mesma change) fica bloqueado até decisão humana. Branch, worktree e sessão terão nomes derivados e configuráveis, com o `run_id` no manifesto. O worktree é criado a partir da base declarada após verificar árvore limpa, disponibilidade da branch e inexistência de lock ou associação incompatível. Locks locais exclusivos protegem issue/change e cada recurso.

Estados de recursos: `reservado → criado → ativo → preservado | pronto-para-limpeza → limpo`. Falhas preservam worktree, branch e sessão para diagnóstico. Limpeza só é elegível após confirmação de ausência de alterações ou autorização humana explícita. Alternativa rejeitada: executar todas as issues no worktree principal, que mistura alterações e impede retomada confiável.

### 5. Máquina de estados completa e projeção de labels

Estados canônicos propostos: `intake`, `preflight`, `planning`, `awaiting_review`, `implementing`, `validating`, `ready_for_pr`, `awaiting_integration`, `archiving`, `completed`, `blocked` e `failed`. Cada mudança tem guardas explícitas:

| Transição | Guarda objetiva | Efeito externo permitido |
| --- | --- | --- |
| intake → preflight | issue/change resolvidas e autorização de início | nenhum |
| preflight → planning | pré-voo aprovado | criar recursos locais |
| planning → awaiting_review | artefatos exigidos pelo OpenSpec e validação satisfatória | projetar label configurado |
| awaiting_review → implementing | autorização humana de aplicar | iniciar sessão OpenCode |
| implementing → validating | tarefas OpenSpec completas | executar verificações autorizadas |
| validating → ready_for_pr | evidências locais e CI requerida aprovadas | registrar prontidão e solicitar autorização de PR |
| ready_for_pr → awaiting_integration | autorização humana válida para criar PR e PR criado contra `main` | criar PR e projetar label configurado |
| awaiting_integration → archiving | merge na `main` confirmado por fonte GitHub homologada e autorização humana de archive | solicitar/iniciar archive OpenSpec |
| archiving → completed | archive OpenSpec bem-sucedido, evidências de merge/archive registradas e cadeia de auditoria válida | projetar label configurado |

`blocked` e `failed` são alcançáveis de qualquer estado e não eliminam evidência. A tabela de labels é configuração versionada e bidirecional apenas para reconciliação: label externo inesperado gera divergência, nunca uma transição técnica. Alternativa rejeitada: labels como máquina de estado primária.

### 6. Política de autorização explícita

Operações são classificadas em: leitura/diagnóstico (permitidas); criação local reversível (autorizada pela abertura da execução); execução de engenharia e testes mínimos (autorizada por fase); e sensíveis (aprovação humana pontual). A aprovação sensível é vinculada a `run_id`, escopo, ação, alvo, solicitante, justificativa, instante e expiração. Uso normal de credencial previamente autorizada é parte do pré-voo contextual; exposição, gravação, rotação, concessão, alteração ou ampliação de privilégio exige aprovação própria. Push, criação de PR, merge, archive, limpeza com alterações, alteração de labels de governança, execução acima do orçamento e qualquer ação de release são sensíveis.

O registro de autorização contém solicitante, instante, alvo, justificativa, expiração e decisão. Ausência, expiração ou mudança de alvo invalida a autorização. Alternativa rejeitada: modo automático global, pois não oferece consentimento proporcional ao impacto.

### 7. Auditoria redigida com integridade verificável e recuperação por manifesto

Cada `run_id` gerará um manifesto local estruturado, append-only por convenção verificável, contendo metadados não secretos, transições, hashes/referências de evidência, comandos de alto nível, sessões, aprovações e efeitos remotos. Cada evento recebe número sequencial, timestamp, hash canônico do conteúdo e hash do evento anterior. Isso torna adulteração, reordenação e truncamento detectáveis, mas não transforma o armazenamento local em imutável. Segredos são passados por ambiente/gerenciador de credenciais e mascarados antes de persistência ou exibição.

Na inicialização, a ASF verifica manifestos não terminais, reconcilia Git/worktrees, sessão OpenCode, estado OpenSpec, CI e GitHub; então propõe retomar, marcar bloqueada ou iniciar limpeza autorizada. Alternativa rejeitada: limpeza automática após timeout, que pode apagar evidência ou trabalho não publicado.

### 8. CI, PR e release por observação primeiro

A primeira integração lê o resultado dos checks e associa URLs/SHAs às evidências. Regras existentes de governança de PR e atribuição de contribuições são entradas a preservar e a formalizar na change apropriada; esta Foundation não as altera. A ASF não altera workflows, não cria tags e não publica releases. Qualquer automação de integração, archive remoto ou release será uma change posterior, com migration plan e aprovação formal.

## Risks / Trade-offs

- [Hermes ausente ou incompatível] → Fixar versão, instalar somente após aprovação e executar smoke tests do adaptador antes de liberar despacho.
- [Token do GitHub inválido ou permissões insuficientes] → Pré-voo bloqueante e instrução de reautenticação; não criar recursos antes da correção.
- [DeepSeek indisponível, quota ou configuração divergente] → Validar provider/modelo sem expor chave, registrar falha e exigir decisão humana para fallback.
- [Labels e OpenSpec divergirem] → OpenSpec vence tecnicamente; registrar pendência e reconciliação explícita.
- [Worktree órfão ou sessão perdida] → Manifesto durável, preservação por padrão e comandos de inspeção/limpeza autorizada.
- [Automação ampliar privilégios] → Menor privilégio, escopo de autorização por ação e nenhuma aprovação automática para efeitos remotos.
- [Custo/latência de LLM] → Limites de sessão e orçamento configuráveis, com bloqueio/solicitação humana ao excedê-los.
- [Mudança nos workflows existentes] → Integração somente por observação nesta fase; migração de release isolada em change futura.

## Migration Plan

1. Aprovar esta Foundation sem alterar o runtime atual.
2. Propor uma change futura de núcleo local read-only: configuração, pré-voo contextual, manifesto verificável, consulta OpenSpec e inventário de worktrees, sem GitHub mutável.
3. Propor uma change futura de isolamento e despacho: worktree/sessão, homologação Hermes/OpenCode, falha, cancelamento, timeout e retomada.
4. Propor uma change futura de governança GitHub opt-in: leitura de issue/checks, depois labels e PR somente mediante autorizações verificadas e políticas vigentes formalizadas.
5. Propor uma change futura de integração/archive por pilotos; manter release fora do escopo até proposta de migração aprovada.

Rollback: desabilitar o ponto de entrada da ASF, preservar manifestos e worktrees, revogar tokens/integrações se necessário e voltar ao uso manual de OpenSpec/OpenCode. Nenhuma etapa exige mudança irreversível de CI ou release.

## Open Questions

- Qual versão/canal do Hermes será homologado e qual mecanismo oficial será usado para chamar o OpenCode instalado?
- Quais labels, regras de proteção de branch e permissões do GitHub serão aprovadas para o repositório?
- Onde devem residir manifestos de auditoria e por quanto tempo, considerando retenção, privacidade e backup?
- Qual modelo DeepSeek, limites de gasto/tokens e política de fallback são aceitáveis?
- Quem pode conceder cada classe de autorização e qual será o canal/registro de aprovação válido?
- Qual base de branch, convenção de nomes e máximo de execuções concorrentes devem ser adotados?
