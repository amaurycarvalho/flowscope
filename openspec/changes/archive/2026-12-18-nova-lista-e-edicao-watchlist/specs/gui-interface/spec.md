# Spec Delta

## ADDED Requirements

### Requirement: Botão Novo na barra da watchlist

O sistema DEVE exibir um botão "Novo" com o ícone `document-new.png` na toolbox da watchlist, posicionado imediatamente antes do botão "Abrir", com tooltip descrevendo a ação de criar uma nova lista de tickers. O botão DEVE fazer parte do conjunto de botões da watchlist desabilitados e restaurados durante operações de carga.

#### Scenario: Posição e aparência do botão Novo

- **WHEN** o usuário observa a toolbox da watchlist
- **THEN** o botão "Novo" DEVE aparecer antes de "Abrir", usando o ícone `document-new.png` e exibindo tooltip ao passar o mouse

#### Scenario: Botão Novo acompanha o loading state

- **WHEN** uma operação de carga desabilita os botões da watchlist
- **THEN** o botão "Novo" DEVE ser desabilitado junto com os demais e restaurado ao estado anterior ao final

### Requirement: Criação de nova lista na watchlist

Ao acionar o botão "Novo", o sistema DEVE verificar se a lista atual possui alterações não salvas. Quando não houver alterações pendentes, o sistema DEVE limpar a lista e o editor, ativar o modo de edição, posicionar o foco e o cursor no campo de texto, zerar o snapshot da lista e registrar `Nova lista.txt` como nome da lista atual, sem criar arquivo em disco. Quando houver alterações não salvas, o sistema DEVE solicitar confirmação antes de descartá-las.

#### Scenario: Nova lista sem alterações pendentes

- **WHEN** o usuário clica em "Novo" com a lista atual sem alterações não salvas
- **THEN** a lista e o editor DEVEM ficar vazios, o modo de edição DEVE ser ativado com o foco no campo de texto e o nome atual DEVE passar a ser `Nova lista.txt`

#### Scenario: Nova lista com alterações não salvas confirmada

- **WHEN** o usuário clica em "Novo" com alterações não salvas e confirma o diálogo
- **THEN** as alterações DEVEM ser descartadas e a nova lista vazia DEVE ser iniciada em modo de edição, com foco no campo de texto e nome `Nova lista.txt`

#### Scenario: Nova lista com alterações não salvas cancelada

- **WHEN** o usuário clica em "Novo" com alterações não salvas e recusa o diálogo
- **THEN** a lista, o editor, o modo atual, o foco e o nome da lista NÃO DEVEM ser alterados

#### Scenario: Edição em andamento conta como alteração não salva

- **WHEN** o usuário está no modo de edição com texto diferente do snapshot atual e clica em "Novo"
- **THEN** o sistema DEVE apresentar o diálogo de confirmação antes de descartar o texto editado

#### Scenario: Novo não cria arquivo em disco

- **WHEN** o usuário confirma a criação de uma nova lista
- **THEN** nenhum arquivo DEVE ser criado até que o usuário use a ação de salvar

### Requirement: Sugestão do nome atual ao salvar watchlist

Ao abrir o diálogo de salvamento da watchlist, o sistema DEVE sugerir como nome do arquivo o nome da lista atual, derivado da mesma regra exibida no título da janela: nome-base do arquivo carregado ou salvo, `<ÍNDICE>.txt` após preenchimento por botão de índice ou `Nova lista.txt` quando não houver arquivo associado. O diálogo DEVE preservar o diretório inicial e a extensão padrão `.txt`.

#### Scenario: Sugestão para arquivo carregado ou salvo

- **WHEN** a lista atual está associada ao arquivo `/home/user/dados/petr4.txt` e o usuário clica em "Salvar"
- **THEN** o diálogo DEVE sugerir `petr4.txt`, mantendo `initialdir` configurado e extensão `.txt`

#### Scenario: Sugestão após botão de índice

- **WHEN** a lista atual foi preenchida pelo botão "IBOV" e o usuário clica em "Salvar"
- **THEN** o diálogo DEVE sugerir `IBOV.txt`

#### Scenario: Sugestão para lista nova ou sem arquivo

- **WHEN** a lista atual é nova ou não possui arquivo associado e o usuário clica em "Salvar"
- **THEN** o diálogo DEVE sugerir `Nova lista.txt`

### Requirement: Bloqueio de controles no modo de edição da watchlist

Ao entrar no modo de edição da watchlist — pelo botão "Editar" ou pelo botão "Novo" —, o sistema DEVE desabilitar todos os demais botões da toolbox da watchlist e os botões "Hoje" e "Carregar", mantendo apenas o controle de edição habilitado para permitir a saída do modo. Ao sair do modo de edição, o sistema DEVE restaurar os estados anteriores dos controles, preservando controles que já estavam desabilitados ou ocultos e sem reabilitar controles sob bloqueio de carregamento.

#### Scenario: Editar desabilita os demais controles

- **WHEN** o usuário aciona o botão "Editar" para entrar no modo de edição
- **THEN** Novo, Abrir, Salvar, Filtrar Fundamentos, botões de índice, botões de ação da watchlist, "Hoje" e "Carregar" DEVEM ficar desabilitados, enquanto o próprio botão de edição DEVE permanecer habilitado

#### Scenario: Novo aplica o mesmo bloqueio do modo de edição

- **WHEN** o botão "Novo" ativa o modo de edição
- **THEN** os demais botões da watchlist, "Hoje" e "Carregar" DEVEM ser desabilitados e o botão de edição DEVE permanecer habilitado

#### Scenario: Sair do modo de edição restaura os estados anteriores

- **WHEN** o usuário sai do modo de edição
- **THEN** cada controle DEVE voltar ao estado que tinha antes da entrada no modo, sem reabilitar um controle que já estava desabilitado ou oculto

#### Scenario: Bloqueio de edição preservado durante loading state

- **WHEN** a restauração de controles de uma operação de carga ocorre enquanto a trava do modo de edição está ativa
- **THEN** os controles bloqueados pela edição NÃO DEVEM ser reabilitados

### Requirement: Caminhos de carga bloqueados durante edição

Enquanto o modo de edição da watchlist estiver ativo, o sistema NÃO DEVE iniciar carga de dados por `F5`, por `Enter` no campo DateEntry nem por mudança nos combos de período ou amostragem. Ao sair do modo de edição, esses caminhos DEVEM voltar a funcionar conforme o comportamento normal.

#### Scenario: F5 não carrega durante edição

- **WHEN** o usuário pressiona `F5` com o modo de edição da watchlist ativo
- **THEN** nenhuma carga de dados DEVE ser iniciada

#### Scenario: Enter no DateEntry não carrega durante edição

- **WHEN** o usuário pressiona `Enter` no campo DateEntry com o modo de edição ativo
- **THEN** nenhuma carga de dados DEVE ser iniciada

#### Scenario: Mudança de período ou amostragem não recarrega durante edição

- **WHEN** o período ou a amostragem é alterado com o modo de edição ativo
- **THEN** nenhuma recarga automática DEVE ser iniciada
