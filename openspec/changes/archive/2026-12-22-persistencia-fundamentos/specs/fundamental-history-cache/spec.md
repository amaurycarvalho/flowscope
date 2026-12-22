# Spec Delta

## MODIFIED Requirements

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

### Requirement: Persistência atômica e tolerância a corrupção

O sistema DEVE gravar as observações de forma atômica na fonte ativa e DEVE tratar armazenamento ausente ou corrompido como ausência de observação, refazendo a análise.

#### Scenario: Escrita atômica

- **WHEN** uma observação é gravada
- **THEN** o sistema DEVE confirmar a observação completa sem deixar escrita parcial, por arquivo temporário renomeado ou transação no SQLite conforme a fonte ativa

#### Scenario: Armazenamento corrompido

- **WHEN** o armazenamento de um ticker não puder ser interpretado
- **THEN** o sistema DEVE tratá-lo como ausência de observações e recomputar a análise
