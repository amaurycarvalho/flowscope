# Spec Delta

## MODIFIED Requirements

### Requirement: Orçamento total por item no download

O download de um item DEVE respeitar um orçamento total que cobre conexão, tentativas e esperas entre tentativas, independentemente do número de tentativas. Ao esgotar o orçamento, o sistema DEVE interromper a aquisição daquele item, sinalizar a falha sem criar arquivo e NÃO DEVE propagar a falha para os demais itens. O orçamento DEVE observar o pedido de cancelamento da operação.

#### Scenario: Conclusão dentro do orçamento
- **WHEN** o download conclui dentro do orçamento total do item
- **THEN** o conteúdo DEVE ser entregue normalmente

#### Scenario: Orçamento esgotado mantém o item ausente
- **WHEN** o host fica indisponível até o orçamento total se esgotar
- **THEN** o item DEVE ficar ausente, a falha DEVE ser sinalizada e os demais itens DEVEM prosseguir

#### Scenario: Cancelamento interrompe o orçamento
- **WHEN** há um pedido de cancelamento durante o download de um item, inclusive com uma requisição em curso
- **THEN** a aquisição daquele item DEVE ser interrompida e o cancelamento NÃO DEVE ser registrado como falha nem como orçamento esgotado

## ADDED Requirements

### Requirement: Prazo rígido com timeouts de conexão e leitura separados

O orçamento do download DEVE ser um prazo rígido em tempo real, com timeout de conexão curto separado do timeout de leitura; cada requisição DEVE ser limitada pelo tempo restante do orçamento, sem prolongar o item além do prazo total.

#### Scenario: Host sem conexão falha pelo prazo do item
- **WHEN** o host não aceita conexão TCP durante as tentativas do item
- **THEN** as tentativas de conexão DEVEM usar o timeout de conexão curto e o item DEVE falhar dentro do orçamento, sem aguardar o timeout de leitura em cada tentativa

#### Scenario: Orçamento não ultrapassa o prazo total
- **WHEN** uma requisição de conexão ou leitura demora mais que o tempo restante do orçamento do item
- **THEN** o item DEVE ser encerrado como falha ao esgotar o prazo total, sem prolongar o download pelo timeout nominal da requisição

### Requirement: Circuito temporário por host externo

Quando falhas de conexão com o mesmo host externo se repetirem dentro de uma aquisição, o sistema DEVE abrir um circuito temporário para esse host, fazendo os documentos seguintes daquele host falharem imediatamente, sem novas tentativas de rede dispendiosas, até um período de espera. A tentativa final de documentos pode sondar o host; se a sondagem falhar, o circuito permanece aberto, e se suceder, o circuito DEVE ser fechado.

#### Scenario: Falhas de conexão repetidas abrem o circuito
- **WHEN** o mesmo host externo falha na conexão um número configurado de vezes consecutivas durante a aquisição
- **THEN** o circuito daquele host DEVE ser aberto e o documento seguinte DEVE falhar rapidamente sem repetir o orçamento completo de download

#### Scenario: Outro host não é afetado
- **WHEN** o circuito de um host está aberto e há documento disponível em outro host
- **THEN** o documento do outro host DEVE ser baixado normalmente

#### Scenario: Sondagem na tentativa final reabre o host
- **WHEN** há um circuito aberto e uma tentativa final do documento é autorizada como sondagem de conexão
- **THEN** o sistema DEVE realizar uma tentativa limitada; em caso de sucesso o circuito DEVE ser fechado e em caso de falha de conexão o circuito DEVE permanecer aberto

#### Scenario: Falha de conteúdo ou HTTP permanente não abre o circuito
- **WHEN** o host responde HTTP permanente ou conteúdo inválido, sem falha de conexão
- **THEN** o circuito por indisponibilidade de conexão NÃO DEVE ser aberto por esse motivo

### Requirement: Diagnóstico da causa de falha de download

O sistema DEVE distinguir e registrar a causa observável da falha de download: indisponibilidade de conexão com o host, orçamento total esgotado ou falha de conteúdo/HTTP. O cancelamento solicitado pelo usuário NÃO DEVE ser registrado como falha de download nem como orçamento esgotado.

#### Scenario: Timeout de conexão é identificado no log
- **WHEN** o download falha porque a conexão com o host expirou
- **THEN** o registro da falha DEVE identificar a falha de conexão, e não apenas o orçamento esgotado

#### Scenario: Orçamento esgotado é identificado no log
- **WHEN** o download falha porque o orçamento total se esgotou após tentativas sem sucesso
- **THEN** o registro DEVE identificar o esgotamento do orçamento e preservar a última causa de falha observada

#### Scenario: Cancelamento não gera aviso de falha
- **WHEN** o usuário cancela durante um download em curso
- **THEN** NÃO DEVE ser registrado aviso de falha do documento nem de orçamento esgotado
