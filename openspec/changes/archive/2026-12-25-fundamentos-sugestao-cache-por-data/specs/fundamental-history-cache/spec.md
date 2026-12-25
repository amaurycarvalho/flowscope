# Spec Delta

## MODIFIED Requirements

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

## ADDED Requirements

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
