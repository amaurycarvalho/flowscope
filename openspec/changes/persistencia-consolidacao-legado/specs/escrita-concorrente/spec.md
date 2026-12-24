# Spec Delta

## ADDED Requirements

### Requirement: Coordenação entre arquivos, SQLite, migração automática e housekeeping

Operações que combinem arquivos de cache, metadados de frescor no SQLite, migração automática ou housekeeping DEVEM ser serializadas pelo lock global de ação antes de abrir a transação curta de escrita, sem manter lock ou transação durante rede, download, parsing ou espera longa. Leitores SQLite e comandos somente-leitura NÃO DEVEM tomar o lock.

#### Scenario: Metadados de frescor concorrentes
- **WHEN** CLI e GUI atualizam o metadado de frescor da mesma chave ao mesmo tempo
- **THEN** as escritas DEVEM ser serializadas e o SQLite DEVE conter uma versão íntegra do metadado

#### Scenario: Migração automática concorrente com ação
- **WHEN** a migração automática está em andamento e outra ação de escrita tenta adquirir o lock
- **THEN** a segunda operação DEVE aguardar conforme a política ou falhar com erro estruturado, sem importar ou alternar fonte de verdade em paralelo

#### Scenario: Housekeeping durante leitura
- **WHEN** o housekeeping remove um arquivo legado enquanto uma leitura de cache está em andamento
- **THEN** a remoção DEVE ocorrer sob lock e o leitor DEVE observar o arquivo completo ou a ausência tratada como cache miss, nunca conteúdo parcial

#### Scenario: Falha no meio da operação combinada
- **WHEN** uma operação que atualiza metadado SQLite e payload em arquivo falha após uma das gravações
- **THEN** o estado inconsistente DEVE ser tratado como ausência de cache na próxima leitura, sem corromper o registro válido anterior
