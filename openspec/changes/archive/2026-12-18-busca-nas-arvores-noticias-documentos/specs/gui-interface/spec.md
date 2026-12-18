# Spec Delta

## ADDED Requirements

### Requirement: Controles de busca nas árvores de Notícias e Documentos

As sub-abas "Notícias" e "Documentos" DEVEM exibir, na barra de controles e alinhado à direita após "Resumir pendentes", um campo de texto, um checkbox `Regex` com default falso e um botão de busca com o ícone `edit-find.png`; NÃO DEVE haver botão de limpeza. A busca DEVE ser acionada somente pelo botão; digitar ou alterar o checkbox NÃO DEVE filtrar, exceto esvaziar o campo por completo, que DEVE limpar o filtro e restaurar a árvore. O botão de busca DEVE ficar desabilitado com o campo vazio.

#### Scenario: Posição e composição dos controles
- **WHEN** o usuário observa a barra de controles das sub-abas "Notícias" ou "Documentos"
- **THEN** o cluster de busca DEVE aparecer alinhado à direita, após "Resumir pendentes", com campo de texto, checkbox `Regex` desmarcado e botão com o ícone `edit-find.png`, sem botão de limpeza

#### Scenario: Busca apenas pelo botão
- **WHEN** o usuário digita texto não vazio no campo ou altera o checkbox `Regex` sem pressionar o botão de busca
- **THEN** a árvore NÃO DEVE ser filtrada nem recarregada

#### Scenario: Campo vazio bloqueia a busca
- **WHEN** o campo de busca está vazio
- **THEN** o botão de busca DEVE permanecer desabilitado e nenhuma busca DEVE ser iniciada, com ou sem regex

#### Scenario: Esvaziar o campo limpa o filtro
- **WHEN** há um filtro aplicado e o usuário apaga todo o conteúdo do campo de busca
- **THEN** a árvore completa DEVE ser restaurada e o botão de busca DEVE ficar desabilitado

### Requirement: Validação da consulta de busca

Sem regex, a consulta DEVE ter no mínimo 3 caracteres contando espaços, NÃO DEVE aplicar `strip` e DEVE ser case-insensitive. Com regex, a expressão DEVE ser sintaticamente válida e executada com proteção contra padrões catastróficos e timeout, preservando o case salvo modificador explícito. Consulta não-regex curta, regex inválida ou busca que exceda o tempo limite NÃO DEVEM alterar a árvore nem a seleção atuais e DEVEM informar o motivo na barra de status.

#### Scenario: Mínimo de caracteres sem regex
- **WHEN** o checkbox `Regex` está desmarcado e a consulta tem menos de 3 caracteres, incluindo espaços
- **THEN** a busca NÃO DEVE ser executada e o sistema DEVE informar que são necessários ao menos 3 caracteres

#### Scenario: Espaços contam como caracteres
- **WHEN** o checkbox `Regex` está desmarcado e a consulta contém 3 caracteres, inclusive se forem espaços
- **THEN** a busca DEVE ser executada

#### Scenario: Busca sem regex é case-insensitive
- **WHEN** o checkbox `Regex` está desmarcado e a consulta difere apenas em maiúsculas/minúsculas do texto pesquisado
- **THEN** o item DEVE ser encontrado

#### Scenario: Regex válida
- **WHEN** o checkbox `Regex` está marcado e a consulta é uma expressão regular sintaticamente válida
- **THEN** a busca DEVE ser executada com a expressão informada, sem forçar case-insensitive

#### Scenario: Regex inválida ou insegura
- **WHEN** o checkbox `Regex` está marcado e a consulta não compila ou é bloqueada pela proteção contra padrões catastróficos
- **THEN** a busca NÃO DEVE ser executada, a árvore NÃO DEVE ser alterada e o motivo DEVE ser informado na barra de status

#### Scenario: Timeout da busca
- **WHEN** a execução de uma regex válida excede o tempo limite
- **THEN** a busca DEVE ser abortada sem bloquear a interface, a árvore NÃO DEVE ser alterada e o sistema DEVE informar o timeout

### Requirement: Orientação das sub-abas Notícias e Documentos menciona a busca

Os textos de orientação das sub-abas "Notícias" e "Documentos" DEVEM mencionar o campo de busca, o checkbox `Regex`, o botão de busca com ícone `edit-find.png`, que a busca só ocorre após pressionar o botão e que esvaziar completamente o campo restaura a árvore completa. A orientação DEVE esclarecer que a busca considera o conteúdo já em cache, sem baixar nem extrair documentos.

#### Scenario: Orientação da sub-aba Notícias
- **WHEN** o usuário seleciona a sub-aba "Notícias"
- **THEN** o OrientationPanel DEVE mencionar os controles de busca, o acionamento pelo botão, o modo regex e a restauração ao esvaziar o campo

#### Scenario: Orientação da sub-aba Documentos
- **WHEN** o usuário seleciona a sub-aba "Documentos"
- **THEN** o OrientationPanel DEVE mencionar os controles de busca, o acionamento pelo botão, o modo regex, a busca apenas no cache e a restauração ao esvaziar o campo
