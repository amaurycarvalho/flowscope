# atualizacao-documentos-watchlist Specification

## Purpose

Atualizar em uma única ação os documentos de todos os tickers da watchlist, com progresso e cancelamento, e resumir automaticamente os documentos que permanecerem pendentes quando houver IA configurada.

## Requirements

### Requirement: Atualização em lote dos documentos da watchlist

Ao acionar o botão "Atualizar todos os documentos", o sistema DEVE percorrer, na ordem da watchlist completa e ignorando o filtro global e a seleção visual, todos os seus tickers, executando para cada um o mesmo fluxo do botão "Atualizar" da sub-aba "Documentos": aquisição de documentos para a data de referência, housekeeping de deduplicação e, quando habilitada, aquisição de títulos de renda fixa.

#### Scenario: Todos os tickers da watchlist são processados

- **WHEN** a watchlist contém `PETR4`, `VALE3` e `ITUB4`, há um filtro global ativo e o usuário aciona "Atualizar todos os documentos"
- **THEN** o sistema DEVE processar `PETR4`, `VALE3` e `ITUB4` na ordem da watchlist, sem se limitar ao subconjunto filtrado nem à seleção visual

#### Scenario: Mesmo fluxo do Atualizar por ticker

- **WHEN** o lote processa um ticker com as fontes de documentos e títulos disponíveis
- **THEN** para esse ticker o sistema DEVE executar a aquisição de documentos, a aquisição de títulos quando habilitada e a deduplicação por conteúdo, como no botão "Atualizar" da sub-aba "Documentos"

#### Scenario: Data de referência do lote

- **WHEN** a data de referência selecionada é `2026-12-18` e o usuário aciona "Atualizar todos os documentos"
- **THEN** todas as aquisições do lote DEVEM usar a data de referência resolvida correspondente a `2026-12-18`

#### Scenario: Watchlist vazia

- **WHEN** a watchlist está vazia e o usuário aciona "Atualizar todos os documentos"
- **THEN** nenhuma aquisição DEVE ser iniciada

### Requirement: Isolamento de falhas no lote de documentos

A falha de aquisição de um ticker NÃO DEVE interromper o processamento dos demais. O desfecho do lote DEVE distinguir tickers com itens adquiridos, tickers sem novidades e tickers com falha, sem apresentar falha como ausência de novidades nem como atualização bem-sucedida.

#### Scenario: Falha de um ticker não aborta o lote

- **WHEN** o lote processa três tickers e a aquisição de um deles falha
- **THEN** os outros dois tickers DEVEM ser processados e o desfecho final DEVE sinalizar a existência de falha

#### Scenario: Ticker sem novidades não é reportado como atualizado

- **WHEN** a aquisição de um ticker conclui sem documentos nem títulos novos ou atualizados
- **THEN** o desfecho DEVE tratá-lo como sem novidades, e não como atualizado

### Requirement: Progresso, bloqueio global e cancelamento do lote

Durante a atualização em lote, o sistema DEVE executar o trabalho fora da thread da interface, manter os controles da aplicação desabilitados e o cursor de espera conforme o estado ocupado global, exibir na barra de status e na barra de progresso o ticker e a etapa em andamento e oferecer cancelamento. Ao término, DEVE restaurar os controles e limpar o progresso.

#### Scenario: Progresso identifica ticker e etapa

- **WHEN** o lote está processando documentos ou títulos de um ticker
- **THEN** a barra de status e a barra de progresso DEVEM identificar o ticker e a etapa correntes

#### Scenario: Controles não são reabilitados entre tickers

- **WHEN** o lote conclui a aquisição de um ticker e inicia o próximo
- **THEN** os botões, comboboxes, entrada de data e lista de tickers DEVEM permanecer desabilitados até o término de todo o lote

#### Scenario: Cancelamento durante a atualização

- **WHEN** o usuário solicita cancelamento durante a aquisição de um ticker
- **THEN** o lote DEVE interromper o trabalho corrente, não processar os tickers restantes, preservar o que já foi adquirido e não iniciar a fase de resumo automático

### Requirement: Resumo automático dos pendentes ao término da atualização

Ao término normal da atualização em lote, se uma IA estiver configurada, o sistema DEVE executar o mesmo processamento do botão "Resumir pendentes" para os tickers da watchlist que tiverem documentos pendentes, considerando resumo ausente ou truncado, Relatório Gerencial com guidance acionável e inferência pendente quando aplicável. Sem IA configurada ou sem pendências, essa fase NÃO DEVE ser executada.

#### Scenario: Resumo automático com IA configurada

- **WHEN** a atualização termina, a IA está configurada e dois tickers da watchlist possuem documentos pendentes
- **THEN** o sistema DEVE executar o resumo em lote apenas para os pendentes desses tickers, persistindo cada resumo imediatamente após sua geração

#### Scenario: Sem IA configurada

- **WHEN** a atualização termina sem IA configurada
- **THEN** o sistema NÃO DEVE executar resumo automático nem reportar erro por essa ausência

#### Scenario: Sem documentos pendentes

- **WHEN** a atualização termina com IA configurada e nenhum ticker da watchlist possui documentos pendentes
- **THEN** o sistema NÃO DEVE iniciar a fase de resumo

#### Scenario: Cancelamento durante o resumo automático

- **WHEN** o usuário solicita cancelamento durante a fase de resumo automático
- **THEN** o sistema DEVE interromper o processamento dos itens restantes, preservar os resumos já gerados e reportar o desfecho correspondente

#### Scenario: Falha ou cota da IA durante o resumo automático

- **WHEN** a LLM falha ou esgota a cota durante o resumo automático
- **THEN** o sistema DEVE preservar a atualização já concluída e os resumos já gerados, interromper ou reportar a falha conforme o comportamento do lote de resumo e não tratar a atualização como falha fatal

### Requirement: Progresso e desfecho do resumo automático

Quando a fase de resumo automático for executada, o sistema DEVE exibir seu andamento na barra de status e na barra de progresso, mantendo os controles globalmente bloqueados e o cancelamento disponível. O desfecho final DEVE distinguir o resultado da atualização do resultado do resumo, sem exibir diálogo de finalização para extrações não conclusivas; itens não conclusivos DEVEM permanecer pendentes e ser contabilizados no desfecho.

#### Scenario: Progresso do resumo automático

- **WHEN** a fase de resumo automático está processando documentos de um ticker
- **THEN** a barra de status e a barra de progresso DEVEM indicar a fase de resumo e o andamento corrente

#### Scenario: Extração não conclusiva permanece pendente

- **WHEN** o resumo automático encontra um documento com extração parcial, falha ou protegida
- **THEN** o sistema NÃO DEVE exibir diálogo de finalização, DEVE manter o documento pendente e DEVE reportar a contagem de itens não conclusivos

#### Scenario: Controles permanecem bloqueados durante o resumo

- **WHEN** a fase de resumo automático está em andamento
- **THEN** os controles DEVEM permanecer desabilitados até o término de toda a operação

### Requirement: Atualização do painel e dos controles ao término do lote

Ao término de toda a operação, o sistema DEVE remontar o painel de documentos do ticker apresentado a partir do cache atualizado, reavaliar o estado do botão "Resumir pendentes" e apresentar o desfecho agregado. Durante a atualização em lote e o resumo automático, o botão "Resumir pendentes" DEVE permanecer desabilitado.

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
- **THEN** a barra de status DEVE informar o desfecho da atualização e, quando executada, do resumo automático, distinguindo sucesso, ausência de novidades e falhas
