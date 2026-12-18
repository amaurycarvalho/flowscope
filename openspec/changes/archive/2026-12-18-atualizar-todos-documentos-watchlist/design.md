# Design

## Context

Ver `proposal.md` para motivação e `specs/atualizar-todos-documentos-watchlist/spec.md` para os requisitos. O estado atual relevante:

- `TickerList` adiciona botões de ação ao grupo da watchlist por `add_action_button`, sempre antes do separador `_sep` que precede os índices; o botão "Atualizar fundamentos" é criado em `app_wiring.py` com `edit-redo.png` e tem visibilidade controlada por `app_tab_actions.py` (apenas Fundamentos).
- A atualização de um ticker em `app_documentos_actions.py` usa `documentos_job.executar_documentos`/`executar_atualizacao`, com aquisição de documentos, deduplicação e títulos de renda fixa quando habilitados, sob o grupo `documentos`.
- O resumo em lote da GUI (`app_resumos_actions.py`) depende do `DocumentTreePanel` do ticker apresentado e do grupo `resumos`; o lote headless equivalente já existe em `presentation/cli_resumos.py`, com detecção de pendências e fachada sem Tk, mas está acoplado à CLI.
- O `BackgroundManager` concentra estado ocupado, progresso, cancelamento e watchdog; `StatusMixin` restaura controles somente ao fim de todas as operações ativas.

## Goals / Non-Goals

**Goals:**

- Reutilizar o fluxo existente de aquisição por ticker e o núcleo de resumo em lote, sem duplicar regras de pendência, persistência ou desfecho.
- Manter a operação completa (atualização e resumo automático) sob um único ciclo de estado ocupado, cancelável, com progresso na barra de status.
- Permitir o reuso da fachada headless de resumo pela CLI e pela GUI sem alterar o contrato dos subcomandos.

**Non-Goals:**

- Alterar o contrato ou a saída dos subcomandos CLI e do MCP.
- Criar ícones, dependências ou formato de cache/configuração novo.
- Mudar o fluxo manual "Atualizar" por ticker ou o diálogo de finalização de "Resumir pendentes" manual.
- Processar notícias ou atualizar fundamentos em lote.

## Decisions

### 1. Barra de ações da watchlist

Criar em `TickerList` um separador de ações posicionado após o grupo de edição/filtro e antes do separador dos índices. `add_action_button` continua empacotando antes de `_sep`, o que coloca os botões de ação depois do novo separador e preserva a ordem de criação; os botões de ação já entram em `all_buttons()`, portanto continuam cobertos pelo bloqueio de edição e pelo bloqueio global de carregamento.

`app_wiring.py` troca o ícone de "Atualizar fundamentos" para `view-refresh-plus.png` e adiciona "Atualizar todos os documentos" com `insert-object.png`. O novo botão fica sempre visível; a visibilidade de "Atualizar fundamentos" permanece restrita a Fundamentos. Quando o botão de fundamentos está oculto, o botão de documentos ocupa a posição inicial do grupo, após o separador.

**Alternativa descartada:** ocultar o separador junto com "Atualizar fundamentos". Isso criaria um grupo vazio ou saltos visuais, já que o botão de documentos permanece disponível em todas as abas.

### 2. Um único job cancelável para atualização e resumo

Submeter um único job ao `BackgroundManager`, em grupo próprio (por exemplo `documentos-watchlist`) com política `LATEST_WINS` e `cancelavel=True`. O worker percorre os tickers da watchlist completa na ordem recebida e chama o mesmo executor por ticker já usado pelo botão "Atualizar", incluindo títulos quando a flag estiver ativa e deduplicação. Em seguida, ainda no mesmo worker, executa a fase de resumo se aplicável.

**Razão:** um único job garante uma única transição de estado ocupado, evita reabilitar controles entre tickers/fases, mantém o botão de interromper disponível e simplifica o cancelamento cooperativo. A alternativa de encadear dois jobs perderia essa atomicidade visual e abriria janela para cliques concorrentes.

**Alternativa descartada:** reutilizar o grupo `documentos` ou `resumos`. O grupo atual é usado por fluxos de ticker único e pelo lote manual; um grupo dedicado deixa o ciclo de vida e a exclusão explícitos, sem misturar políticas.

### 3. Núcleo headless compartilhado de pendências e resumo

Extrair de `presentation/cli_resumos.py` para um módulo neutro compartilhado (por exemplo `presentation/documentos_lote.py`) a detecção de documentos pendentes de um ticker e a fachada headless do lote. A detecção mantém os critérios atuais: resumo ausente ou truncado, Relatório Gerencial com guidance acionável, exclusão de ausência definitiva de texto e verificação de inferência pendente via `precisa_inferencia`. O processamento reutiliza `executar_resumos`, com persistência por item no worker.

`cli_resumos.py` passa a reexportar/usar esse módulo, mantendo os contratos atuais da CLI. O job da GUI usa o mesmo módulo e o mesmo objeto de inferência do núcleo. Não há dependência de widgets Tk no caminho automático.

**Alternativa descartada:** acionar o método manual `_resumir_documentos_pendentes`. Ele é acoplado ao painel do ticker apresentado, a diálogos de finalização e ao estado de UI de um único escopo, incompatível com uma varredura de vários tickers em background.

### 4. Critério e ciclo do resumo automático

Ao término bem-sucedido da fase de aquisição, o worker verifica se a IA está configurada usando o mesmo critério de disponibilidade de `DocumentSummaryService`/`llm_available`. Se estiver:

1. percorre os tickers da watchlist ainda no worker e resolve os pendentes de cada um;
2. ignora tickers sem pendências;
3. para cada ticker com pendências, executa o mesmo lote de resumo, com progresso e token de cancelamento;
4. preserva resumos já persistidos mesmo em erro, cancelamento ou cota esgotada;
5. não abre diálogo de finalização: contabiliza `nao_conclusivos` e deixa esses itens pendentes.

Falha isolada de um ticker é registrada e não impede os demais; erro de cota/limite da LLM encerra a fase de resumo conforme o comportamento existente, sem desfazer a atualização já concluída. Sem IA configurada ou sem pendências, a fase é pulada sem mensagem de erro.

### 5. Progresso, bloqueio e cancelamento

O worker publica progresso pelo `JobContext`/`ProgressReporter` já existente. Na fase de atualização, o total é o número de tickers e o detalhe identifica o ticker e a etapa (documentos ou títulos); na fase de resumo, identifica que é resumo e o andamento por ticker/documento. Os controles permanecem desabilitados durante todo o job pelo mecanismo global do apresentador; o botão de interromper cancela o token, que é propagado à aquisição e ao lote de resumo.

O predicado de atividade usado pelo botão "Resumir pendentes" (`_resumos_em_andamento`) e as guardas de submissão de documentos devem considerar também o grupo do lote da watchlist, para que uma reavaliação do painel durante o job não reabilite o botão nem permita nova submissão concorrente.

### 6. Pós-processamento e desfecho

Em `ao_termino`, na thread do Tk, agendar com `after(0)` a recarga do catálogo do ticker apresentado usando o fluxo de leitura existente (que já protege contra troca de ticker e preserva seleção) e a reavaliação do botão "Resumir pendentes". O desfecho agregado é montado a partir dos resultados por ticker e do resultado do resumo: distingue atualizados, sem novidades, falhas por ticker, resumos gerados e itens não conclusivos. Falhas toleradas não transformam o job em falha fatal; cancelamento e falha fatal seguem o tratamento padrão do apresentador.

## Risks / Trade-offs

- **Lote longo com muitos tickers** → é uma operação única, mas mantém progresso visível e cancelamento; a persistência por ticker/item preserva o trabalho parcial em caso de interrupção.
- **Custo e latência do resumo automático** → só roda com IA configurada e pendências reais, respeitando os mesmos critérios do botão manual; cota/erro encerra a fase sem desfazer a atualização.
- **Extração do código da CLI** → pode alterar comportamento se a fachada divergir; mitigado mantendo o módulo compartilhado sem regras novas e cobrindo os subcomandos existentes com testes de regressão.
- **Botão "Resumir pendentes" reabilitado no meio do job** → o predicado de atividade precisa considerar o novo grupo e a reavaliação do painel; testes de estado durante o lote cobrem esse risco.
- **Interação do separador com botões ocultos** → o posicionamento depende da ordem de `pack`; testes verificam a ordem dos widgets antes/depois de ocultar "Atualizar fundamentos".
- **Recarga do painel após o término** → agendada na thread do Tk após o job, reutilizando o guarda de ticker apresentado para evitar aplicar catálogo obsoleto se o usuário trocar de ticker.

## Migration Plan

Não há migração de dados nem de configuração. A mudança é retrocompatível e pode ser revertida com os arquivos de código e testes correspondentes; os caches e resumos gerados pelo fluxo normal continuam válidos.
