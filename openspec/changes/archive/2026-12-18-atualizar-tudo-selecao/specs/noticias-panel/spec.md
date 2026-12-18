# Spec Delta

## MODIFIED Requirements

### Requirement: Ordem do resumo em lote das notícias

Ao acionar "Resumir pendentes" na sub-aba "Notícias" ou ao executar a etapa "Resumos" de "Atualizar tudo", o sistema DEVE processar os itens que necessitam de resumo, agrupados pela categoria de topo na ordem "Censuras Públicas", "Condições Excepcionais", "Programas de Aquisição de Ações" e "Geral" e, dentro de cada grupo, da notícia mais recente para a mais antiga segundo a data de publicação. Um item necessita de resumo quando não tem `long_summary` íntegro, considerando desatualizado o resumo persistido que não termina em pontuação final (mesma regra de regeneração aplicada à sub-aba "Documentos"). Um item cuja ausência de texto foi conclusivamente determinada e persistida (corpo apenas em branco ou marcador de ausência de texto) NÃO DEVE ser considerado pendente; um item cujo corpo é um apontador para documento vinculado ainda não resolvido DEVE permanecer pendente para nova tentativa. Datas ausentes ou empatadas DEVEM ter desempate determinista, de modo que a ordem do lote seja estável entre execuções.

#### Scenario: Grupos processados na ordem definida
- **WHEN** há notícias pendentes em mais de uma categoria de topo
- **THEN** o lote DEVE concluir todos os pendentes de "Censuras Públicas" antes de "Condições Excepcionais", depois "Programas de Aquisição de Ações" e, por último, "Geral"

#### Scenario: Notícias mais recentes primeiro no grupo
- **WHEN** um grupo tem notícias pendentes publicadas em datas distintas
- **THEN** os resumos DEVEM ser gerados da data de publicação mais recente para a mais antiga

#### Scenario: Data ausente ou empatada tem ordem estável
- **WHEN** duas notícias do mesmo grupo têm a mesma data de publicação ou data ausente
- **THEN** a ordem entre elas DEVE ser determinista e repetível entre execuções

#### Scenario: Resumo truncado é regerado
- **WHEN** o lote processa uma notícia cujo `long_summary` persistido não termina em pontuação final
- **THEN** o resumo DEVE ser refeito e regravado, como no lote de documentos

#### Scenario: Resumo íntegro não é regerado
- **WHEN** o `long_summary` persistido termina em pontuação final
- **THEN** a notícia NÃO DEVE ser reprocessada pelo lote por esse critério

#### Scenario: Item sem texto conclusivo não é pendente
- **WHEN** o corpo indexado de uma notícia não produz texto algum (apenas espaços em branco) e não há resumo
- **THEN** a notícia NÃO DEVE integrar a lista de pendentes do lote

#### Scenario: Apontador não resolvido permanece pendente
- **WHEN** o corpo de uma notícia "Geral" é um apontador para documento vinculado ainda não resolvido e não há resumo
- **THEN** a notícia DEVE permanecer na lista de pendentes para nova tentativa

### Requirement: Confirmação de finalização ao término do lote de notícias

Ao término normal do lote de resumos das notícias acionado por "Resumir pendentes" — não cancelado, não interrompido por erro e não abortado por cota da LLM —, quando restarem itens de extração não conclusiva (`PARCIAL`, `FALHA` ou `PROTEGIDO`), o sistema DEVE exibir, na thread do Tk e após a remontagem da árvore, a confirmação descrita na capability `finalizacao-extracao-definitiva`: informar a quantidade e perguntar se o usuário quer tentar novamente e, em caso negativo, se quer marcar os itens como definitivos. Itens de notícia "Geral" cujo corpo é um apontador para documento vinculado não resolvido NÃO DEVEM integrar a lista de extração não conclusiva. Um documento vinculado protegido por senha É um item `PROTEGIDO` e segue a rota manual de senha: a pré-coleta de senha DEVE ocorrer na thread do Tk apenas quando o usuário confirma "tentar novamente", e sem senha informada o item DEVE permanecer pendente. A confirmação NÃO DEVE ser exibida quando o período apresentado tiver mudado nem quando o resumo de notícias for executado como etapa do lote "Atualizar tudo"; nesse caso, os itens não conclusivos DEVEM permanecer pendentes e ser contabilizados no desfecho do lote.

#### Scenario: Confirmação ao término com itens não conclusivos
- **WHEN** o lote de notícias termina normalmente e restam itens `PARCIAL`, `FALHA` ou `PROTEGIDO`
- **THEN** o sistema DEVE informar a quantidade e perguntar se o usuário quer tentar novamente

#### Scenario: Recusa leva à pergunta de finalização
- **WHEN** o usuário recusa tentar novamente
- **THEN** o sistema DEVE perguntar se deseja marcar os itens como definitivos

#### Scenario: Apontador não resolvido fica fora da lista
- **WHEN** uma notícia "Geral" tem o corpo como apontador para documento vinculado não resolvido
- **THEN** ela NÃO DEVE integrar a lista de extração não conclusiva da confirmação

#### Scenario: Sem confirmação em término anormal
- **WHEN** o lote de notícias é cancelado, interrompido por erro, abortado por cota da LLM, ou o período apresentado mudou
- **THEN** a confirmação NÃO DEVE ser exibida

#### Scenario: Pré-coleta de senha no reprocessamento
- **WHEN** o usuário confirma tentar novamente e a lista contém item protegido
- **THEN** o sistema DEVE solicitar a senha antes de iniciar o reprocessamento, mantendo pendente o item cuja senha não for informada

#### Scenario: Itens marcados como definitivos saem dos pendentes
- **WHEN** o usuário marca os itens como definitivos
- **THEN** eles DEVEM sair dos pendentes e não DEVEM ser reprocessados pelos lotes seguintes

#### Scenario: Sem confirmação no lote Atualizar tudo
- **WHEN** o resumo de notícias é executado como etapa do lote "Atualizar tudo" e restam itens não conclusivos
- **THEN** o sistema NÃO DEVE exibir diálogo de finalização, mantendo os itens pendentes e contabilizando-os no desfecho do lote
