# Spec Delta

## ADDED Requirements

### Requirement: Registro de eventos e falhas da persistência

O sistema DEVE registrar falhas de backup, restauração, integridade, retenção e manutenção de persistência em `WARNING` ou `ERROR`, e operações concluídas e manutenção automática executada em `INFO`, usando o formato e a rotação do log da aplicação. Execuções puladas por intervalo vigente ou sem efeito DEVEM ficar em `DEBUG`. Os registros NÃO DEVEM expor dados sensíveis nem poluir a saída JSON da CLI em `stdout`.

#### Scenario: Falha de persistência registrada

- **WHEN** um backup, restauração, verificação de integridade, retenção ou manutenção falha
- **THEN** o sistema DEVE registrar um evento em `WARNING` ou `ERROR` com contexto da operação e sem dados sensíveis

#### Scenario: Manutenção automática registrada

- **WHEN** a manutenção automática é executada com sucesso
- **THEN** o sistema DEVE registrar um evento em `INFO` com resumo da operação

#### Scenario: Execução pulada sem ruído

- **WHEN** a manutenção é pulada por intervalo vigente ou não há nada a fazer
- **THEN** o registro DEVE ficar em `DEBUG`

#### Scenario: Log não polui a saída JSON

- **WHEN** um comando de operação da persistência é executado pela CLI
- **THEN** os registros de log NÃO DEVEM ser escritos em `stdout` junto do JSON
