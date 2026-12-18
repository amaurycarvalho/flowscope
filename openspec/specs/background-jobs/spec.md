# background-jobs Specification

## Purpose

Oferecer um ponto único para submeter, agendar, cancelar e observar processamentos assíncronos da interface, eliminando a orquestração duplicada de thread, fila, watchdog e drenagem hoje espalhada pelos jobs da camada de apresentação.

## Requirements

### Requirement: Submissão de trabalho assíncrono

O sistema DEVE oferecer um componente único que aceite um trabalho (uma chamada executável) e o execute fora da thread do Tk, devolvendo um identificador de job que permita acompanhar progresso, resultado, erro e término. O trabalho submetido NÃO DEVE executar na thread do Tk.

#### Scenario: Trabalho não bloqueia a interface

- **WHEN** um trabalho é submetido ao componente
- **THEN** a thread do Tk DEVE permanecer livre para processar eventos enquanto o trabalho executa

#### Scenario: Identificação do job

- **WHEN** um trabalho é submetido
- **THEN** o componente DEVE devolver um identificador que distinga aquele job dos demais ativos

### Requirement: Políticas de agendamento para requisições concorrentes

O componente DEVE permitir associar cada trabalho a uma política de agendamento que determine o comportamento quando outra requisição do mesmo grupo já estiver ativa: substituir a anterior (`latest_wins`), enfileirar serializando a execução (`serialize`) ou executar de forma independente (`parallel`).

#### Scenario: Substituição da requisição anterior

- **WHEN** um trabalho com política `latest_wins` é submetido enquanto outro do mesmo grupo está ativo
- **THEN** o job anterior DEVE ser cancelado e seu resultado descartado, e o novo job DEVE executar

#### Scenario: Requisição idêntica é descartada

- **WHEN** um trabalho `latest_wins` com uma `key` igual à de um job ativo do mesmo grupo é submetido
- **THEN** a nova requisição DEVE ser ignorada, sem cancelar nem reiniciar o job ativo

#### Scenario: Serialização de requisições

- **WHEN** um trabalho com política `serialize` é submetido enquanto outro do mesmo grupo está ativo
- **THEN** a nova requisição NÃO DEVE executar em paralelo com a ativa

#### Scenario: Execução independente

- **WHEN** um trabalho com política `parallel` é submetido enquanto outro do mesmo grupo está ativo
- **THEN** ambos os jobs DEVEM executar de forma independente, sem cancelar um ao outro

### Requirement: Cancelamento por job

Cada job DEVE observar o próprio token de cancelamento, independente dos demais jobs. Uma solicitação de cancelamento de um job NÃO DEVE afetar jobs não relacionados, e um job iniciado após uma substituição NÃO DEVE herdar a solicitação de cancelamento do job substituído.

#### Scenario: Cancelamento isolado por job

- **WHEN** o cancelamento de um job é solicitado
- **THEN** apenas esse job DEVE encerrar, preservando os demais jobs ativos

#### Scenario: Job substituto não herda cancelamento

- **WHEN** um job é substituído por outro da mesma política `latest_wins`
- **THEN** o novo job DEVE iniciar com token de cancelamento limpo

#### Scenario: Cancelamento cooperativo no laço de trabalho

- **WHEN** o cancelamento de um job em laço é solicitado
- **THEN** o laço DEVE verificar o token no início de cada unidade e encerrar sem processar as seguintes

### Requirement: Drenagem única de eventos na thread do Tk

O componente DEVE publicar os eventos de progresso, resultado, erro e término por meio de uma fila e drená-los em um único ponto agendado na thread do Tk, entregando cada evento ao callback registrado. As mensagens de um job substituído DEVEM ser descartadas.

#### Scenario: Eventos entregues na thread do Tk

- **WHEN** um worker publica um evento
- **THEN** o callback correspondente DEVE ser invocado na thread do Tk

#### Scenario: Drenagem independe de job ativo

- **WHEN** o último job é cancelado antes de sua fila ser drenada
- **THEN** os eventos terminais DEVEM ser consumidos e o estado da interface DEVE ser restaurado sem aguardar a thread de trabalho encerrar

#### Scenario: Evento de job obsoleto é descartado

- **WHEN** um job substituído publica um evento depois de perder a vez
- **THEN** o evento NÃO DEVE alterar o estado apresentado

### Requirement: Isolamento de thread entre worker e widgets

O worker NÃO DEVE acessar widgets do Tk nem estruturas exclusivas da thread do Tk; toda atualização de interface DEVE ocorrer a partir dos callbacks executados na thread do Tk.

#### Scenario: Worker não toca em widget

- **WHEN** um trabalho é executado pelo componente
- **THEN** ele DEVE comunicar resultados apenas por eventos, sem manipular widgets diretamente

### Requirement: Descrição da atividade corrente do job

O contexto entregue ao worker DEVE permitir descrever a atividade ou o item em processamento no momento. A descrição DEVE ficar disponível ao componente enquanto o job estiver ativo, para ser usada quando o job for encerrado involuntariamente. Atualizar a descrição NÃO DEVE contar como progresso para o watchdog, de modo que um item travado continue sendo detectado pela inatividade.

#### Scenario: Worker descreve o item corrente

- **WHEN** o worker descreve a atividade ou o item que está processando
- **THEN** a descrição DEVE ficar associada ao job ativo

#### Scenario: Descrever não impede o watchdog

- **WHEN** o worker atualiza a descrição mas permanece sem progresso além do limite de inatividade
- **THEN** o job DEVE continuar sendo encerrado por inatividade

### Requirement: Watchdog de inatividade e liveness centralizado

O componente DEVE detectar jobs que morreram sem publicar término e jobs sem progresso por tempo excessivo, encerrando-os com o desfecho `ABORTADO` e publicando o término para que a interface seja restaurada e informada do encerramento involuntário. O comportamento DEVE ser uniforme para todos os jobs gerenciados. Ao encerrar um job por inatividade ou por thread morta sem término, o componente DEVE registrar no log o identificador, o grupo e a descrição da atividade corrente informada pelo job, quando houver, de modo que o item em processamento no momento do encerramento seja identificável.

#### Scenario: Job morto sem término

- **WHEN** a thread de trabalho encerra sem publicar o término e a fila está vazia
- **THEN** o componente DEVE publicar o término do job com desfecho `ABORTADO`

#### Scenario: Job sem progresso por tempo excessivo

- **WHEN** um job permanece sem progresso além do limite de inatividade
- **THEN** o componente DEVE encerrá-lo com desfecho `ABORTADO` e publicar o término

#### Scenario: Encerramento involuntário nomeia a atividade corrente

- **WHEN** um job que descreveu a atividade corrente é encerrado por inatividade ou por thread morta sem término
- **THEN** o registro do encerramento DEVE incluir a descrição da atividade corrente

#### Scenario: Encerramento sem descrição permanece legível

- **WHEN** um job sem descrição de atividade é encerrado involuntariamente
- **THEN** o registro DEVE incluir o identificador e o grupo, sem exigir a descrição

### Requirement: Ciclo de vida refletido no estado ocupado

O componente DEVE publicar eventos de início e fim de cada job para que a autoridade de estado ocupado contabilize operações ativas, o botão de interromper e o cursor, mantendo a contagem equilibrada mesmo em substituição, cancelamento ou falha.

#### Scenario: Início e fim equilibrados

- **WHEN** um job é submetido e depois termina por sucesso, erro ou cancelamento
- **THEN** a contagem de operações ativas DEVE retornar ao valor anterior

#### Scenario: Substituição mantém o equilíbrio

- **WHEN** um job é substituído por outro antes de concluir
- **THEN** o término do job substituído DEVE ser contabilizado e a interface DEVE permanecer no estado ocupado pelo job novo

### Requirement: Desfecho terminal do job

O componente DEVE registrar e publicar, no término de cada job, um desfecho terminal entre `SUCESSO`, `FALHA`, `CANCELADO` e `ABORTADO`. O desfecho DEVE ser declarado pelo trabalho quando este recupera ou declara uma falha, e DEVE ser derivado automaticamente quando o trabalho retorna normalmente (`SUCESSO`), quando uma exceção não tratada escapa (`FALHA`) ou quando o cancelamento do job é solicitado (`CANCELADO`). O término NÃO DEVE classificar o job como `FALHA` a partir da mera presença de eventos de erro, para que falhas de item recuperadas pelo trabalho não sejam confundidas com falha do job.

#### Scenario: Retorno normal resulta em sucesso

- **WHEN** o trabalho retorna sem declarar falha
- **THEN** o desfecho do job DEVE ser `SUCESSO`

#### Scenario: Exceção não tratada resulta em falha

- **WHEN** o trabalho lança uma exceção que não trata
- **THEN** o desfecho do job DEVE ser `FALHA`

#### Scenario: Falha de item recuperada não classifica o job como falha

- **WHEN** o trabalho publica o erro de um item e prossegue, concluindo os demais
- **THEN** o desfecho do job NÃO DEVE ser `FALHA` por causa desse item

#### Scenario: Cancelamento resulta em cancelado

- **WHEN** o cancelamento do job é solicitado e o trabalho encerra
- **THEN** o desfecho do job DEVE ser `CANCELADO`

#### Scenario: Desfecho acompanha o término

- **WHEN** um job termina por qualquer desfecho
- **THEN** o evento de término entregue à interface DEVE carregar o desfecho do job

### Requirement: Limite de inatividade específico por job

O gerenciador de jobs DEVE aceitar um limite de inatividade opcional por job. Quando informado, o watchdog DEVE usar esse limite para aquele job; quando omitido, DEVE usar o limite global vigente, preservando o comportamento atual dos demais jobs.

#### Scenario: Job com limite próprio

- **WHEN** um job é submetido com limite de inatividade de 600 segundos
- **THEN** o watchdog DEVE considerar 600 segundos sem progresso como inatividade apenas para esse job

#### Scenario: Job sem limite próprio usa o global

- **WHEN** um job é submetido sem limite de inatividade específico
- **THEN** o watchdog DEVE aplicar o limite global vigente

#### Scenario: Limite por job não altera os demais

- **WHEN** um job com limite próprio de 600 segundos está ativo enquanto outro job sem limite próprio também está ativo
- **THEN** o segundo job DEVE continuar sujeito ao limite global de 120 segundos

#### Scenario: Progresso renova a atividade do job com limite próprio

- **WHEN** o job com limite próprio publica progresso
- **THEN** o marcador de atividade desse job DEVE ser renovado como nos demais jobs
