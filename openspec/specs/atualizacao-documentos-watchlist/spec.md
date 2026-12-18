# atualizacao-documentos-watchlist Specification

## Purpose

Atualizar em uma única ação os documentos de todos os tickers da watchlist, com progresso e cancelamento, e resumir automaticamente os documentos que permanecerem pendentes quando houver IA configurada.

## Requirements

### Requirement: Atualização em lote dos documentos da watchlist

Ao acionar a ação "Atualizar tudo" com a etapa "Documentos" marcada, o sistema DEVE percorrer, na ordem da watchlist completa e ignorando o filtro global e a seleção visual, todos os seus tickers, executando para cada um o mesmo fluxo do botão "Atualizar" da sub-aba "Documentos": aquisição de documentos para a data de referência, housekeeping de deduplicação e, quando habilitada, aquisição de títulos de renda fixa.

#### Scenario: Todos os tickers da watchlist são processados

- **WHEN** a watchlist contém `PETR4`, `VALE3` e `ITUB4`, há um filtro global ativo e o usuário aciona "Atualizar tudo" com a etapa "Documentos" marcada
- **THEN** o sistema DEVE processar `PETR4`, `VALE3` e `ITUB4` na ordem da watchlist, sem se limitar ao subconjunto filtrado nem à seleção visual

#### Scenario: Mesmo fluxo do Atualizar por ticker

- **WHEN** o lote processa um ticker com as fontes de documentos e títulos disponíveis
- **THEN** para esse ticker o sistema DEVE executar a aquisição de documentos, a aquisição de títulos quando habilitada e a deduplicação por conteúdo, como no botão "Atualizar" da sub-aba "Documentos"

#### Scenario: Data de referência do lote

- **WHEN** a data de referência selecionada é `2026-12-18` e o usuário aciona "Atualizar tudo" com a etapa "Documentos" marcada
- **THEN** todas as aquisições do lote DEVEM usar a data de referência resolvida correspondente a `2026-12-18`

#### Scenario: Watchlist vazia

- **WHEN** a watchlist está vazia e o usuário aciona "Atualizar tudo"
- **THEN** nenhuma aquisição DEVE ser iniciada e nenhum diálogo DEVE ser aberto

### Requirement: Isolamento de falhas no lote de documentos

A falha de aquisição de um ticker NÃO DEVE interromper o processamento dos demais. O desfecho do lote DEVE distinguir tickers com itens adquiridos, tickers sem novidades e tickers com falha, sem apresentar falha como ausência de novidades nem como atualização bem-sucedida.

#### Scenario: Falha de um ticker não aborta o lote

- **WHEN** o lote processa três tickers e a aquisição de um deles falha
- **THEN** os outros dois tickers DEVEM ser processados e o desfecho final DEVE sinalizar a existência de falha

#### Scenario: Ticker sem novidades não é reportado como atualizado

- **WHEN** a aquisição de um ticker conclui sem documentos nem títulos novos ou atualizados
- **THEN** o desfecho DEVE tratá-lo como sem novidades, e não como atualizado

### Requirement: Progresso, bloqueio global e cancelamento do lote

Durante o lote de "Atualizar tudo", o sistema DEVE executar o trabalho fora da thread da interface, manter os controles da aplicação desabilitados e o cursor de espera conforme o estado ocupado global, exibir na barra de status e na barra de progresso a etapa selecionada e o andamento correntes e oferecer cancelamento. Ao término, DEVE restaurar os controles e limpar o progresso.

#### Scenario: Progresso identifica ticker e etapa

- **WHEN** o lote está processando documentos, notícias, resumos ou mapas mentais
- **THEN** a barra de status e a barra de progresso DEVEM identificar a etapa, o ticker (quando aplicável) e o andamento correntes

#### Scenario: Controles não são reabilitados entre tickers

- **WHEN** o lote conclui a aquisição de um ticker e inicia o próximo
- **THEN** os botões, comboboxes, entrada de data e lista de tickers DEVEM permanecer desabilitados até o término de todo o lote

#### Scenario: Cancelamento durante a atualização

- **WHEN** o usuário solicita cancelamento durante a aquisição de um ticker
- **THEN** o lote DEVE interromper o trabalho corrente, não processar os tickers restantes, preservar o que já foi adquirido e não iniciar as etapas seguintes

#### Scenario: Cancelamento entre etapas selecionadas

- **WHEN** o usuário solicita cancelamento durante uma etapa selecionada que ainda tenha etapas seguintes na ordem de exibição
- **THEN** o lote DEVE interromper a etapa corrente, não iniciar as etapas restantes e reportar o desfecho parcial do que foi concluído

### Requirement: Resumo automático dos pendentes ao término da atualização

Quando a etapa "Resumos" for selecionada e houver IA configurada, o sistema DEVE executar o resumo em lote dos documentos pendentes dos tickers da watchlist, considerando resumo ausente ou truncado, Relatório Gerencial com guidance acionável e inferência pendente quando aplicável. Sem IA configurada ou sem pendências de documentos, essa parte NÃO DEVE ser executada.

#### Scenario: Resumo automático com IA configurada

- **WHEN** a etapa "Resumos" está selecionada, a IA está configurada e dois tickers da watchlist possuem documentos pendentes
- **THEN** o sistema DEVE executar o resumo em lote apenas para os pendentes desses tickers, persistindo cada resumo imediatamente após sua geração

#### Scenario: Sem IA configurada

- **WHEN** a etapa "Resumos" está selecionada sem IA configurada
- **THEN** o sistema NÃO DEVE executar resumo automático de documentos nem reportar erro por essa ausência

#### Scenario: Sem documentos pendentes

- **WHEN** a etapa "Resumos" está selecionada com IA configurada e nenhum ticker da watchlist possui documentos pendentes
- **THEN** o sistema NÃO DEVE iniciar a fase de resumo de documentos

#### Scenario: Cancelamento durante o resumo automático

- **WHEN** o usuário solicita cancelamento durante o resumo automático de documentos
- **THEN** o sistema DEVE interromper o processamento dos itens restantes, preservar os resumos já gerados e reportar o desfecho correspondente

#### Scenario: Falha ou cota da IA durante o resumo automático

- **WHEN** a LLM falha ou esgota a cota durante o resumo automático de documentos
- **THEN** o sistema DEVE preservar a atualização já concluída e os resumos já gerados, interromper ou reportar a falha conforme o comportamento do lote de resumo e não tratar a atualização como falha fatal

### Requirement: Progresso e desfecho do resumo automático

Quando a etapa "Resumos" for executada, o sistema DEVE exibir seu andamento na barra de status e na barra de progresso, mantendo os controles globalmente bloqueados e o cancelamento disponível. O desfecho final DEVE distinguir os resultados da atualização e dos resumos de documentos e de notícias, sem exibir diálogo de finalização para extrações não conclusivas; itens não conclusivos DEVEM permanecer pendentes e ser contabilizados no desfecho.

#### Scenario: Progresso do resumo automático

- **WHEN** a etapa de resumo está processando documentos de um ticker ou notícias pendentes
- **THEN** a barra de status e a barra de progresso DEVEM indicar a fase de resumo e o andamento corrente

#### Scenario: Extração não conclusiva permanece pendente

- **WHEN** o resumo automático encontra um documento ou notícia com extração parcial, falha ou protegida
- **THEN** o sistema NÃO DEVE exibir diálogo de finalização, DEVE manter o item pendente e DEVE reportar a contagem de itens não conclusivos

#### Scenario: Controles permanecem bloqueados durante o resumo

- **WHEN** a etapa de resumo está em andamento
- **THEN** os controles DEVEM permanecer desabilitados até o término de toda a operação

### Requirement: Atualização do painel e dos controles ao término do lote

Ao término de toda a operação, o sistema DEVE remontar o painel de documentos do ticker apresentado a partir do cache atualizado, reavaliar o estado do botão "Resumir pendentes" e apresentar o desfecho agregado. Quando as etapas de notícias, resumos ou mapas mentais forem executadas, os painéis correspondentes também DEVEM refletir o cache atualizado. Durante o lote, o botão "Resumir pendentes" DEVE permanecer desabilitado.

#### Scenario: Painel do ticker apresentado é atualizado

- **WHEN** o lote termina e há um ticker apresentado na sub-aba "Documentos"
- **THEN** o sistema DEVE recarregar o catálogo e os títulos do ticker apresentado a partir do cache, preservando a seleção conforme o comportamento normal de remontagem

#### Scenario: Estado do botão Resumir pendentes é reavaliado

- **WHEN** o lote termina
- **THEN** o botão "Resumir pendentes" DEVE refletir a existência de pendências e a disponibilidade de IA no ticker apresentado

#### Scenario: Botão Resumir pendentes permanece bloqueado durante a operação

- **WHEN** o lote está na fase de atualização ou de resumo automático
- **THEN** o botão "Resumir pendentes" DEVE permanecer desabilitado, ainda que o estado do painel seja reavaliado

#### Scenario: Desfecho agregado

- **WHEN** toda a operação termina
- **THEN** a barra de status DEVE informar o desfecho das etapas efetivamente executadas, distinguindo sucesso, ausência de novidades, falhas e cancelamento

### Requirement: Diálogo de seleção de etapas de Atualizar tudo

Ao acionar o botão "Atualizar tudo" com watchlist não vazia, sem lote ativo e com a aquisição disponível, o sistema DEVE abrir um diálogo modal com botões OK e Cancelar e checkboxes na ordem: Documentos, Notícias, Resumos e Mapas mentais. Documentos e Notícias DEVEM iniciar marcados; Resumos e Mapas mentais, desmarcados. OK DEVE ficar desabilitado sem etapa marcada; Cancelar DEVE fechar sem executar.

#### Scenario: Abertura e ordem dos checkboxes

- **WHEN** o usuário aciona "Atualizar tudo" em condições válidas
- **THEN** o diálogo modal DEVE exibir as opções "Documentos", "Notícias", "Resumos" e "Mapas mentais" nessa ordem, com botões OK e Cancelar

#### Scenario: Defaults somente leves

- **WHEN** o diálogo é aberto
- **THEN** "Documentos" e "Notícias" DEVEM estar marcados e "Resumos" e "Mapas mentais" desmarcados

#### Scenario: OK sem seleção fica desabilitado

- **WHEN** todas as checkboxes são desmarcadas
- **THEN** o botão OK DEVE ficar desabilitado

#### Scenario: Cancelar não executa nada

- **WHEN** o usuário aciona Cancelar
- **THEN** o diálogo DEVE fechar sem iniciar o lote nem alterar caches

#### Scenario: Guardas antes do diálogo

- **WHEN** a watchlist está vazia, há lote ativo ou a aquisição não está disponível
- **THEN** o diálogo NÃO DEVE ser aberto nem o lote submetido

### Requirement: Disponibilidade de IA no diálogo de etapas

As checkboxes "Resumos" e "Mapas mentais" DEVEM ficar desabilitadas e desmarcadas quando a IA não estiver disponível e habilitadas quando estiver. A ausência de IA NÃO DEVE impedir a execução das etapas leves.

#### Scenario: IA indisponível desabilita etapas de IA

- **WHEN** o diálogo é aberto sem IA disponível
- **THEN** "Resumos" e "Mapas mentais" DEVEM estar desabilitados e desmarcados, enquanto "Documentos" e "Notícias" permanecem utilizáveis

#### Scenario: IA disponível habilita etapas de IA

- **WHEN** o diálogo é aberto com IA disponível
- **THEN** "Resumos" e "Mapas mentais" DEVEM estar habilitados e desmarcados por padrão

### Requirement: Execução seletiva e ordenada das etapas de Atualizar tudo

O lote DEVE executar somente as etapas marcadas no diálogo, na ordem de exibição dos checkboxes: Documentos, Notícias, Resumos e Mapas mentais. As etapas são independentes e podem usar o cache existente quando a aquisição correspondente não for selecionada.

#### Scenario: Somente etapas marcadas são executadas

- **WHEN** o usuário confirma apenas Documentos e Notícias
- **THEN** o lote DEVE executar Documentos e Notícias e NÃO DEVE executar Resumos nem Mapas mentais

#### Scenario: Ordem de execução respeita a exibição

- **WHEN** todas as etapas são marcadas
- **THEN** o lote DEVE executar Documentos, depois Notícias, depois Resumos e por último Mapas mentais

#### Scenario: Resumos sem aquisição usa o cache existente

- **WHEN** o usuário marca apenas Resumos
- **THEN** o lote DEVE resumir documentos e notícias pendentes já existentes em cache, sem adquirir novos documentos ou notícias

#### Scenario: Etapa independente não exige a anterior

- **WHEN** o usuário marca Notícias e Mapas mentais sem marcar Documentos nem Resumos
- **THEN** o lote DEVE adquirir notícias e atualizar mapas mentais, sem executar Documentos nem Resumos

### Requirement: Aquisição de notícias no lote da watchlist

Quando a etapa "Notícias" for selecionada, o sistema DEVE executar a aquisição de notícias para a data de referência e o housekeeping de deduplicação por conteúdo, reutilizando o mesmo fluxo do botão "Atualizar" da sub-aba "Notícias", com isolamento de falhas e respeitando o cancelamento.

#### Scenario: Notícias são adquiridas e deduplicadas

- **WHEN** a etapa "Notícias" é executada para a data de referência selecionada
- **THEN** o sistema DEVE adquirir as notícias do período e executar a deduplicação por conteúdo antes de concluir a etapa

#### Scenario: Falha na aquisição de notícias não aborta o lote

- **WHEN** a aquisição de notícias falha durante o lote
- **THEN** a falha DEVE ser isolada e registrada, e as demais etapas selecionadas DEVEM continuar

#### Scenario: Desfecho e recarga de notícias

- **WHEN** a etapa "Notícias" termina
- **THEN** a quantidade adquirida ou a ausência de novidades DEVE compor o desfecho agregado e a árvore de notícias DEVE ser remontada a partir do cache atualizado

### Requirement: Resumo de notícias no passo Resumos

Quando a etapa "Resumos" for selecionada e houver IA configurada, o sistema DEVE processar também as notícias pendentes em cache, reutilizando a mesma detecção de pendências, ordem de categorias/datas e persistência imediata da ação "Resumir pendentes", sem exibir confirmação de finalização automática.

#### Scenario: Notícias pendentes são resumidas

- **WHEN** a etapa "Resumos" está selecionada com IA configurada e há notícias pendentes em cache
- **THEN** o sistema DEVE gerar e persistir os resumos das notícias pendentes na mesma ordem da ação "Resumir pendentes"

#### Scenario: Resumo de notícias ocorre após documentos

- **WHEN** a etapa "Resumos" está selecionada e há documentos e notícias pendentes
- **THEN** o sistema DEVE processar os resumos de documentos e, em seguida, os de notícias

#### Scenario: Sem confirmação de finalização no lote

- **WHEN** o resumo de notícias do lote encontra itens não conclusivos
- **THEN** o sistema NÃO DEVE exibir diálogo de finalização, mantendo os itens pendentes e contabilizando-os no desfecho

#### Scenario: Cancelamento ou cota durante o resumo de notícias

- **WHEN** o usuário cancela ou a cota da IA se esgota durante o resumo de notícias
- **THEN** o processamento restante DEVE ser interrompido, os resumos já gerados DEVEM ser preservados e o desfecho DEVE reportar a interrupção

### Requirement: Timeout de inatividade do lote de Atualizar tudo

O job do lote de "Atualizar tudo" DEVE usar limite de inatividade de 600 segundos, enquanto os demais jobs mantêm o limite padrão de 120 segundos. O progresso publicado pelo lote continua renovando o marcador de atividade e o encerramento por inatividade DEVE preservar o que já foi concluído.

#### Scenario: Lote recebe limite mais generoso

- **WHEN** o lote de "Atualizar tudo" é submetido
- **THEN** seu limite de inatividade DEVE ser 600 segundos, sem alterar o limite dos demais jobs

#### Scenario: Inatividade acima de 600 segundos encerra o lote

- **WHEN** o job do lote permanece sem progresso além de 600 segundos
- **THEN** o gerenciador DEVE encerrá-lo com o desfecho ABORTADO e publicar o término para restaurar os controles

#### Scenario: Progresso renova a atividade

- **WHEN** o lote publica progresso durante uma etapa demorada
- **THEN** o contador de inatividade DEVE ser renovado, mantendo o job ativo
