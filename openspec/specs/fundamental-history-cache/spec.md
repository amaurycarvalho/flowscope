# fundamental-history-cache Specification

## Purpose
Cache estruturado e histórico do resultado da análise fundamentalista por `(ticker, data)`, servindo recargas rápidas da sub-aba "Fundamentos" e habilitando consultas futuras da evolução do ticker.

## Requirements

### Requirement: Chave de cache por ticker e data

O sistema DEVE identificar cada observação pela combinação `(ticker, data)` em que a data é a data de referência solicitada na carga, e DEVE armazenar a `data_referencia` observada dentro da própria observação, sem usá-la como chave.

#### Scenario: Mesma data solicitada

- **WHEN** a análise de um ticker é executada para a data `D`
- **THEN** a observação DEVE ser registrada sob a chave `(ticker, D)`, preservando a `data_referencia` da fonte no conteúdo do registro

#### Scenario: Datas distintas do mesmo ticker

- **WHEN** o mesmo ticker é analisado para as datas `D1` e `D2`
- **THEN** o sistema DEVE manter duas observações independentes, uma por data

### Requirement: Observação estruturada versionada

O sistema DEVE persistir o resultado da análise como dado estruturado, não como valores já formatados, e DEVE registrar em cada observação a versão do schema que a produziu.

#### Scenario: Resultado persistido estruturado

- **WHEN** uma observação é gravada
- **THEN** o conteúdo DEVE conter os campos estruturados da análise (números, datas e classificação) e a versão do schema, permitindo reconstruir a linha da tabela sem reprocessar as fontes

#### Scenario: Versão gravada por observação

- **WHEN** duas observações do mesmo ticker foram produzidas por versões de schema diferentes
- **THEN** cada observação DEVE manter a sua própria versão registrada

### Requirement: Leitura read-through no pipeline de análise

O sistema DEVE consultar o cache antes de executar a aquisição de um ticker. Para data anterior a hoje, DEVE servir a observação completa da versão atual sem executar o pipeline; para a data de hoje, DEVE exigir que a observação esteja dentro do TTL de segurança de 24h da política do Fundamentus. Sem acerto aplicável, DEVE executar o pipeline e registrar o resultado quando aplicável.

#### Scenario: Acerto evita aquisição
- **WHEN** existe observação completa na versão atual para `(ticker, data)` aplicável (data anterior a hoje ou hoje dentro do TTL de 24h)
- **THEN** o sistema DEVE servir a observação sem consultar Fundamentus, B3, CVM, FFO ou preço

#### Scenario: Acerto de hoje dentro do TTL evita aquisição
- **WHEN** existe observação completa na versão atual para `(ticker, hoje)` com idade dentro do TTL de segurança de 24h
- **THEN** o sistema DEVE servir a observação sem executar a aquisição

#### Scenario: Observação de hoje após o TTL não é acerto
- **WHEN** a observação completa para `(ticker, hoje)` tem idade superior ao TTL de segurança de 24h
- **THEN** o sistema NÃO DEVE servi-la como acerto e DEVE executar o pipeline de aquisição

#### Scenario: Ausência executa e registra
- **WHEN** não existe observação aplicável para `(ticker, data)`
- **THEN** o sistema DEVE executar a análise normalmente e registrar a observação resultante

### Requirement: Retenção de 365 dias

O sistema DEVE manter a leitura read-through e as consultas históricas existentes restritas à janela de 365 dias, ignorando observações expiradas na leitura, e DEVE preservar no SQLite as observações fora dessa janela sem descartá-las automaticamente.

#### Scenario: Observação dentro do limite

- **WHEN** uma observação tem data dentro dos últimos 365 dias
- **THEN** ela DEVE permanecer recuperável

#### Scenario: Observação expirada

- **WHEN** uma observação tem data anterior ao limite de 365 dias
- **THEN** o sistema NÃO DEVE servi-la nas leituras nem nas consultas históricas existentes

#### Scenario: Observação expirada preservada no arquivo

- **WHEN** uma observação tem data anterior ao limite de 365 dias e está persistida no SQLite
- **THEN** ela DEVE permanecer arquivada no banco, sem expurgo automático nesta etapa

### Requirement: Política de falhas e dados parciais

O sistema NÃO DEVE registrar observações que representem falha total da análise. Observações parciais (sem a identidade do Fundamentus) DEVEM poder ser substituídas por uma computação melhor no mesmo dia, enquanto observações completas DEVEM permanecer imutáveis dentro do mesmo dia.

#### Scenario: Falha total não é registrada

- **WHEN** a análise de um ticker termina com erro
- **THEN** nenhuma observação DEVE ser gravada para aquela `(ticker, data)`

#### Scenario: Parcial sobrescrita no mesmo dia

- **WHEN** já existe uma observação parcial para `(ticker, data)` e uma nova computação produz uma observação com a identidade do Fundamentus
- **THEN** a observação parcial DEVE ser substituída pela nova

#### Scenario: Completa imutável no mesmo dia

- **WHEN** já existe uma observação completa para `(ticker, data)`
- **THEN** o sistema NÃO DEVE substituí-la, exceto por bypass explícito

### Requirement: Versionamento com histórico tolerante

O sistema DEVE exigir a versão de schema atual para servir um acerto do dia e DEVE servir observações de versões anteriores em consultas de histórico de forma tolerante, identificando a versão de cada observação.

#### Scenario: Acerto do dia exige versão atual

- **WHEN** existe observação para `(ticker, data)` produzida por versão de schema anterior à atual
- **THEN** o sistema NÃO DEVE tratá-la como acerto do dia e DEVE recomputar a análise

#### Scenario: Histórico tolerante a versões antigas

- **WHEN** uma consulta de histórico abrange observações de versões de schema anteriores
- **THEN** o sistema DEVE devolvê-las, preservando os campos disponíveis e identificando a versão de cada uma

### Requirement: Recuperação histórica

O sistema DEVE expor a recuperação das observações de forma que consumidores possam obter uma data específica, listar as datas disponíveis de um ticker e recuperar um intervalo de datas, sem reprocessar as fontes.

#### Scenario: Obter uma data específica

- **WHEN** o consumidor solicita `(ticker, data)` existente
- **THEN** o sistema DEVE devolver a observação correspondente

#### Scenario: Listar datas disponíveis

- **WHEN** o consumidor solicita as datas de um ticker
- **THEN** o sistema DEVE devolver as datas com observação retida, em ordem

#### Scenario: Recuperar intervalo

- **WHEN** o consumidor solicita um intervalo de datas de um ticker
- **THEN** o sistema DEVE devolver as observações contidas no intervalo, sem consultar as fontes

### Requirement: Persistência atômica e tolerância a corrupção

O sistema DEVE gravar as observações de forma atômica na fonte ativa e DEVE tratar armazenamento ausente ou corrompido como ausência de observação, refazendo a análise.

#### Scenario: Escrita atômica

- **WHEN** uma observação é gravada
- **THEN** o sistema DEVE confirmar a observação completa sem deixar escrita parcial, por arquivo temporário renomeado ou transação no SQLite conforme a fonte ativa

#### Scenario: Armazenamento corrompido

- **WHEN** o armazenamento de um ticker não puder ser interpretado
- **THEN** o sistema DEVE tratá-lo como ausência de observações e recomputar a análise

### Requirement: Bypass explícito do cache

O sistema DEVE oferecer um caminho explícito para ignorar o cache e forçar a recomputação, sobrescrevendo a observação do mesmo dia mesmo quando ela for completa.

#### Scenario: Forçar recomputação no mesmo dia

- **WHEN** o usuário solicita o bypass do cache para `(ticker, data)`
- **THEN** o sistema DEVE executar a análise e substituir a observação existente daquele dia

### Requirement: Critério de cache válido de fundamentos

O sistema DEVE considerar cache válido de fundamentos somente a observação completa (com identidade do Fundamentus), na versão de schema atual, dentro da janela de retenção de 365 dias e com data de referência igual ou anterior a hoje.

#### Scenario: Observação válida
- **WHEN** a observação é completa, está no schema atual, dentro de 365 dias e não é futura
- **THEN** ela DEVE ser considerada cache válido para exibição e sugestão

#### Scenario: Observação parcial ou de schema antigo não é válida
- **WHEN** a observação não possui identidade do Fundamentus ou foi produzida por schema anterior
- **THEN** ela NÃO DEVE ser considerada cache válido

#### Scenario: Observação expirada ou futura não é válida
- **WHEN** a observação está fora da janela de 365 dias ou tem data posterior a hoje
- **THEN** ela NÃO DEVE ser considerada cache válido

### Requirement: Sugestão de data em indisponibilidade total

O sistema DEVE disparar a sugestão de data alternativa somente quando a fonte primária e todos os fallbacks falharem por conexão ou indisponibilidade e nenhuma fonte entregar contribuição utilizável. A data sugerida DEVE ter cache válido para todos os tickers carregados e ser exibida para seleção manual, sem troca automática de data.

#### Scenario: Falha de conexão em data passada sem cache
- **WHEN** uma data anterior a hoje não tem cache válido e a fonte primária e todos os fallbacks falham por conexão
- **THEN** o sistema DEVE sugerir a data com cache válido mais próxima da data pedida (distância absoluta, desempate para a mais antiga), nunca posterior a hoje

#### Scenario: Falha de conexão em hoje após o TTL sem cache
- **WHEN** a data de hoje não tem cache válido, o pipeline falha por conexão e nenhuma fonte contribui
- **THEN** o sistema DEVE sugerir a data com cache válido mais recente anterior a hoje

#### Scenario: Sem data com cache para sugerir
- **WHEN** não existe data com cache válido para todos os tickers carregados que atenda ao critério de proximidade
- **THEN** o sistema DEVE exibir apenas a mensagem de erro de conexão, sem sugestão

#### Scenario: Fallback contribui com dados parciais
- **WHEN** a fonte primária falha, mas ao menos um fallback entrega contribuição utilizável
- **THEN** o sistema NÃO DEVE disparar sugestão e DEVE manter a exibição parcial atual

#### Scenario: Falha que não é de conexão
- **WHEN** a falha total ocorre por ticker inexistente ou mudança de layout, sem indisponibilidade de conexão
- **THEN** o sistema DEVE exibir o erro específico e NÃO DEVE sugerir data com cache

#### Scenario: Sugestão exige cache para todos os tickers
- **WHEN** existe uma data próxima com cache válido apenas para parte dos tickers carregados
- **THEN** essa data NÃO DEVE ser sugerida como alternativa

### Requirement: Cache existente de hoje após o TTL em falha de conexão

Quando a data de hoje estiver após o TTL de segurança de 24h e a atualização falhar por conexão ou indisponibilidade, o sistema DEVE exibir a mensagem de erro de conexão, avisar que o cache existente está sendo exibido e exibir a observação armazenada no lugar de descartá-la.

#### Scenario: Hoje após o TTL com cache em falha de conexão
- **WHEN** a data de hoje tem observação armazenada após o TTL e o pipeline falha por conexão
- **THEN** o sistema DEVE exibir o cache existente e informar erro de conexão com aviso de exibição do cache

#### Scenario: Hoje após o TTL com cache e fonte disponível
- **WHEN** a data de hoje tem observação armazenada após o TTL e a aquisição tem sucesso
- **THEN** o sistema DEVE exibir e registrar a observação atualizada, substituindo a anterior

#### Scenario: Hoje após o TTL sem cache em falha de conexão
- **WHEN** a data de hoje não tem observação armazenada e o pipeline falha por conexão
- **THEN** o sistema DEVE seguir a regra de sugestão de data válida mais recente

