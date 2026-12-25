# Spec Delta

## MODIFIED Requirements

### Requirement: Migração e cutover explícitos por domínio

O sistema DEVE controlar a fonte ativa do domínio de mercado em `cutover_state`: antes do cutover consome o legado; após importação, validação de equivalência e backup verificado, ativa SQLite automaticamente ou por operação manual, e os consumidores leem apenas os repositórios; o cutover é one-way e restauração de backup mantém SQLite, sem retorno ao tratamento legado.

#### Scenario: Validação de equivalência bloqueia cutover
- **WHEN** a validação de equivalência não é aprovada
- **THEN** o cutover DEVE ser bloqueado e a fonte legada preservada

#### Scenario: Cutover gera backup obrigatório
- **WHEN** o cutover é aprovado
- **THEN** um backup verificado DEVE ser gerado antes da ativação de SQLite

#### Scenario: Pós-cutover lê somente SQLite
- **WHEN** a fonte ativa do domínio é SQLite
- **THEN** os consumidores NÃO DEVEM ler os stores JSON/CSV legados como fonte de dados

#### Scenario: Rollback devolve o legado
- **WHEN** o operador solicita restauração de backup ou rollback após o cutover
- **THEN** a operação NÃO DEVE reativar a fonte legada; dados DEVEM ser recuperados no SQLite e a fonte ativa DEVE permanecer SQLite

### Requirement: Operação de migração explícita e fora do arranque

A migração e o cutover do domínio de mercado DEVEM ocorrer automaticamente quando o domínio ainda está em `legacy`, sob exclusividade de escrita e com retomada após falha, e também DEVEM poder ser disparados por operação explícita idempotente.

#### Scenario: Automação migra o domínio no uso da aplicação
- **WHEN** a aplicação inicia ou executa uma operação e o domínio de mercado está em `legacy` com legado íntegro
- **THEN** a automação DEVE importar, validar, gerar backup e ativar SQLite sem comando manual

#### Scenario: Arranque não migra nem altera cutover
- **WHEN** a aplicação inicia com o domínio de mercado já em SQLite ou sem legado elegível
- **THEN** o arranque NÃO DEVE importar dados de mercado nem mudar a fonte ativa desse domínio

#### Scenario: Operação manual continua disponível
- **WHEN** o usuário executa a operação explícita de migração do mercado
- **THEN** ela DEVE executar a mesma sequência de forma idempotente e reportar o estado atual

#### Scenario: Repetição após sucesso
- **WHEN** a operação de migração é executada novamente após cutover concluído
- **THEN** ela DEVE reportar o estado atual sem duplicar dados nem repetir a ativação

#### Scenario: Falha mantém o legado
- **WHEN** a importação ou a validação falha durante a automação ou a operação manual
- **THEN** a fonte ativa DEVE permanecer `legacy` e a falha DEVE ser registrada para retomada
