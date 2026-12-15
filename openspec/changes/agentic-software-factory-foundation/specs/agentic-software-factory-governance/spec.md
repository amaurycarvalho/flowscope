# Spec Delta

## Purpose

Definir a governança local, humana e auditável para executar mudanças do FlowScope por agentes sem deslocar a fonte de verdade técnica do OpenSpec.

## ADDED Requirements

### Requirement: Separação de autoridades da ASF
A ASF DEVE atribuir ao Hermes somente a supervisão e orquestração local, ao OpenCode a execução das tarefas de engenharia, ao OpenSpec a verdade sobre artefatos e estado técnico, e ao GitHub a governança de issues, pull requests e labels.

#### Scenario: Estado técnico diverge de um label
- **WHEN** o label de uma issue indicar uma fase incompatível com os artefatos ou tarefas retornados pelo OpenSpec
- **THEN** a ASF DEVE preservar o estado retornado pelo OpenSpec como autoridade técnica
- **AND** DEVE bloquear a transição e registrar a divergência para revisão humana

### Requirement: Pré-voo de ferramentas e credenciais
A ASF DEVE executar pré-voo contextual à operação solicitada. Operações locais verificam somente repositório, Git e OpenSpec; planejamento com LLM verifica Hermes, OpenCode e provider/modelo; implementação verifica worktree, sessão e verificações locais; leitura/escrita GitHub, CI e archive verificam somente seus acessos, estado e autorizações necessários.

#### Scenario: Pré-voo local não consulta GitHub
- **WHEN** a operação solicitada for uma inspeção local de uma change OpenSpec
- **THEN** a ASF DEVE verificar somente as dependências locais necessárias
- **AND** NÃO DEVE exigir autenticação GitHub, Hermes ou credencial DeepSeek

#### Scenario: Pré-requisito contextual indisponível
- **WHEN** uma dependência necessária para a operação solicitada não estiver disponível, autenticada ou compatível
- **THEN** a ASF NÃO DEVE criar worktree, sessão ou alteração remota
- **AND** DEVE produzir um diagnóstico acionável com a verificação que falhou

### Requirement: Provider DeepSeek verificável
DeepSeek DEVE ser tratado como provider/modelo LLM, configurado com credencial verificável somente nas operações que o utilizam, e nunca como executável local. O pré-voo NÃO DEVE expor ou persistir o valor da credencial.

#### Scenario: Planejamento com DeepSeek
- **WHEN** uma operação de planejamento selecionar DeepSeek
- **THEN** a ASF DEVE verificar provider, modelo e disponibilidade da credencial sem imprimir seu valor
- **AND** DEVE bloquear o planejamento se essa verificação falhar

### Requirement: Contrato com skills e comandos existentes
A ASF DEVE invocar as skills OpenSpec e os comandos OPSX existentes como contratos de execução, preservando seus nomes, instruções, validações e limites de planejamento, aplicação, sincronização e archive. A ASF NÃO DEVE presumir que skills de `.agents/skills/` e `.opencode/skills/` possuem a mesma versão, conteúdo ou comportamento; o ambiente de execução selecionado DEVE ser homologado separadamente.

#### Scenario: Despacho de mudança OpenSpec
- **WHEN** uma issue autorizada referenciar uma change OpenSpec válida
- **THEN** a ASF DEVE selecionar a operação compatível com o estado real retornado pelo OpenSpec
- **AND** NÃO DEVE duplicar ou substituir a lógica da skill nem editar uma skill existente

### Requirement: Homologação do adaptador Hermes e OpenCode
Antes de habilitar despacho por Hermes, a ASF DEVE homologar a versão fixada do Hermes, o mecanismo documentado de acionar o OpenCode, o formato de entrada e retorno, a identificação de sessão, cancelamento, timeout, retomada e propagação de erros. O despacho DEVE registrar issue, change, `run_id`, worktree, fase, operação OPSX/skill, modelo/provider autorizado, limites, autorização aplicável e correlação de sessão.

#### Scenario: Mecanismo Hermes não comprovado
- **WHEN** o mecanismo proposto de integração Hermes/OpenCode não estiver documentado e testado na versão homologada
- **THEN** a ASF NÃO DEVE habilitar o adaptador
- **AND** DEVE registrar a homologação pendente sem inventar comandos ou capacidades

### Requirement: Isolamento e cardinalidade de issue e change
Cada execução em andamento DEVE possuir uma branch dedicada, um worktree dedicado e uma sessão OpenCode identificável, associados ao número da issue, à change OpenSpec e a um identificador de execução. Uma issue com mais de uma change DEVE permanecer em intake até a seleção humana explícita de uma única change para a execução. Duas issues que apontem para a mesma change NÃO DEVEM executar essa change concorrentemente; a segunda DEVE ficar bloqueada com referência à execução detentora.

#### Scenario: Duas issues autorizadas concorrem
- **WHEN** duas issues distintas forem despachadas
- **THEN** a ASF DEVE impedir que compartilhem worktree ou sessão de execução
- **AND** DEVE registrar as associações para permitir inspeção e retomada independente

#### Scenario: Duas issues apontam para a mesma change
- **WHEN** uma segunda issue solicitar uma change já reservada ou ativa
- **THEN** a ASF DEVE bloquear a nova execução antes de alocar recursos
- **AND** DEVE registrar o `run_id` que detém a change e solicitar decisão humana

### Requirement: Ciclo de vida recuperável de worktree e sessão
A ASF DEVE criar, inspecionar, encerrar e limpar worktrees e sessões somente por transições registradas, mantendo informações suficientes para retomada após interrupção e para limpeza manual segura. Locks e alocações de branch, worktree e sessão DEVEM ser exclusivos; conflito ou recurso pré-existente incompatível DEVE bloquear a execução sem reutilização implícita.

#### Scenario: Execução interrompida
- **WHEN** uma sessão terminar de forma inesperada ou o processo orquestrador for reiniciado
- **THEN** a ASF DEVE marcar a execução como interrompida sem remover automaticamente seu worktree
- **AND** DEVE oferecer inspeção, retomada ou limpeza autorizada com base no registro de auditoria

### Requirement: Máquina de estados validada pelo OpenSpec
A ASF DEVE usar os estados explícitos `intake`, `preflight`, `planning`, `awaiting_review`, `implementing`, `validating`, `ready_for_pr`, `awaiting_integration`, `archiving`, `completed`, `blocked` e `failed`. Toda transição DEVE possuir origem, destino, guarda verificável e efeitos permitidos registrados. O OpenSpec DEVE ser a autoridade das guardas técnicas; labels do GitHub NÃO DEVEM promover estado técnico.

#### Scenario: Planejamento concluído
- **WHEN** todos os artefatos exigidos transitivamente pelo schema estiverem concluídos e a validação OpenSpec for satisfatória
- **THEN** a ASF DEVE mover a execução para aguardando revisão
- **AND** NÃO DEVE iniciar a implementação sem autorização humana explícita

#### Scenario: Pull request, integração e archive
- **WHEN** uma execução estiver em `ready_for_pr`
- **THEN** a criação do pull request DEVE exigir autorização humana específica para o repositório, branch e alvo
- **AND** somente após criação autorizada ela DEVE transitar para `awaiting_integration`
- **AND** somente após confirmação verificável de merge na `main` e autorização de archive ela DEVE transitar para `archiving`
- **AND** somente após archive OpenSpec bem-sucedido e registro das evidências ela DEVE transitar para `completed`

### Requirement: Sincronização governada com GitHub
A ASF DEVE mapear estados internos a labels configuráveis do GitHub somente após validar a transição local e DEVE tratar a atualização remota como efeito auditável e reconciliável, não como fonte de estado técnico.

#### Scenario: Atualização de label falha
- **WHEN** uma transição local válida não conseguir atualizar o label no GitHub
- **THEN** a ASF DEVE manter o estado técnico local e registrar a pendência de reconciliação
- **AND** NÃO DEVE repetir efeitos de engenharia já concluídos apenas para atualizar o label

### Requirement: Autorização humana para ações sensíveis
A ASF DEVE exigir autorização humana explícita e registrada para ações sensíveis. Uma autorização DEVE conter escopo, ação, alvo, `run_id`, solicitante, justificativa, instante, expiração e decisão; ausência, expiração ou mudança de escopo, ação ou alvo a invalida. Push, criação de PR, merge, governança remota, archive, limpeza com alterações, release e operação acima do limite de custo exigem autorização específica.

#### Scenario: Ação sensível sem autorização
- **WHEN** uma execução solicitar uma ação classificada como sensível sem autorização válida para seu escopo
- **THEN** a ASF DEVE parar antes da ação
- **AND** DEVE registrar a autorização requerida e o contexto para decisão humana

### Requirement: Uso e administração de credenciais
O uso normal de credencial previamente autorizada para a operação NÃO DEVE exigir nova autorização. Exposição, persistência, rotação, alteração, concessão ou ampliação de privilégio de credenciais DEVE exigir autorização específica para a ação e o alvo.

#### Scenario: Administração de credencial sem autorização
- **WHEN** uma execução solicitar alteração, rotação ou ampliação de privilégio de uma credencial
- **THEN** a ASF DEVE bloquear a ação sem autorização específica
- **AND** DEVE manter o valor da credencial fora do manifesto e da saída da execução

### Requirement: Auditoria sem segredos
Para cada execução, a ASF DEVE registrar identificador, issue, change, branch, worktree, sessão, comandos de alto nível, transições, aprovações, resultados e referências a evidências. O manifesto NÃO DEVE persistir tokens, chaves ou prompts que contenham segredos.

#### Scenario: Revisão de uma execução concluída
- **WHEN** um revisor consultar o registro de uma execução
- **THEN** DEVE conseguir reconstruir as transições, autorizações, evidências e efeitos remotos relevantes
- **AND** NÃO DEVE receber credenciais em texto claro

### Requirement: Integridade verificável do manifesto
O manifesto DEVE ser append-only por convenção de integridade verificável. Cada evento DEVE incluir sequência, timestamp, hash do conteúdo canônico e hash do evento anterior. A verificação DEVE detectar truncamento, reordenação ou alteração; essa convenção NÃO DEVE ser apresentada como armazenamento imutável garantido.

#### Scenario: Verificação da cadeia de auditoria
- **WHEN** a ASF verificar um manifesto de execução
- **THEN** DEVE validar sequência e cadeia de hashes de todos os eventos
- **AND** DEVE marcar a execução como bloqueada se detectar quebra de integridade

### Requirement: Integração aditiva com CI e release
A ASF DEVE integrar-se de forma incremental aos resultados do GitHub Actions e aos quality gates existentes, preservando `ci.yml`, `release.yml` e o processo de release até que uma migração separada seja especificada e aprovada.

#### Scenario: Implementação da fundação
- **WHEN** a ASF passar a observar ou publicar status de integração
- **THEN** DEVE consumir os resultados dos workflows existentes sem os modificar nesta change
- **AND** NÃO DEVE disparar, criar ou publicar release automaticamente
