# Spec Delta

## ADDED Requirements

### Requirement: Subcomandos operacionais de persistência

Além dos subcomandos de migração e housekeeping existentes, o sistema DEVE aceitar `flowscope persistencia diagnostico`, `integridade [--arquivo <BACKUP>]`, `backup [--rotulo <LABEL>]`, `restaurar <ARQUIVO> --confirmar`, `manutencao otimizar|checkpoint|vacuum` e `retencao [--dry-run]`. As operações NÃO DEVEM expor execução de SQL livre.

#### Scenario: Diagnóstico pela CLI

- **WHEN** o usuário executa `flowscope persistencia diagnostico`
- **THEN** o sistema DEVE imprimir o relatório operacional de persistência

#### Scenario: Integridade pela CLI

- **WHEN** o usuário executa `flowscope persistencia integridade`
- **THEN** o sistema DEVE verificar o banco principal e devolver o resultado

#### Scenario: Integridade de arquivo candidato

- **WHEN** o usuário executa `flowscope persistencia integridade --arquivo backup.db`
- **THEN** o sistema DEVE validar o arquivo em conexão isolada somente leitura

#### Scenario: Backup manual pela CLI

- **WHEN** o usuário executa `flowscope persistencia backup`
- **THEN** o sistema DEVE gerar o backup verificado e imprimir seus metadados

#### Scenario: Manutenção pela CLI

- **WHEN** o usuário executa `flowscope persistencia manutencao otimizar` ou `checkpoint`
- **THEN** o sistema DEVE executar a manutenção correspondente e imprimir o relatório

#### Scenario: Retenção pela CLI

- **WHEN** o usuário executa `flowscope persistencia retencao --dry-run`
- **THEN** o sistema DEVE imprimir as contagens por alvo sem remover registros

### Requirement: Saída e confirmação dos comandos de persistência

Os comandos de operação da persistência DEVEM imprimir JSON estruturado em `stdout`, aceitar `--pretty` para leitura humana, enviar erros/diagnóstico para `stderr` e retornar código de saída não zero em falha. Operações destrutivas (`restaurar`, `vacuum`) DEVEM exigir confirmação explícita e NÃO DEVEM executar sem ela.

#### Scenario: Saída JSON e `--pretty`

- **WHEN** um comando de operação da persistência é executado com `--pretty`
- **THEN** a saída JSON em `stdout` DEVE ser indentada para leitura humana

#### Scenario: Falha retorna código não zero

- **WHEN** uma operação de persistência falha
- **THEN** o relatório DEVE indicar falha, a mensagem de erro DEVE ir para `stderr` e o código de saída NÃO DEVE ser zero

#### Scenario: Restauração sem confirmação

- **WHEN** o usuário executa `flowscope persistencia restaurar backup.db` sem `--confirmar` e sem confirmação interativa
- **THEN** a restauração NÃO DEVE ser executada

#### Scenario: VACUUM sem confirmação

- **WHEN** o usuário executa `flowscope persistencia manutencao vacuum` sem confirmação explícita
- **THEN** o `VACUUM` NÃO DEVE ser executado
