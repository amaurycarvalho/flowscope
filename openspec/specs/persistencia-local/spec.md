# persistencia-local Specification

## Purpose

Define a fundação local de persistência estruturada em SQLite: localização do banco, conexão e transações, repositórios, migrações de schema, backup/restauração e integridade.

## Requirements

### Requirement: Banco em diretório persistente dedicado

O banco SQLite DEVE residir em um diretório persistente de dados da aplicação, separado de código-fonte, instalação, cache temporário, configuração e arquivos originais. A resolução do caminho DEVE ser centralizada e injetável para testes; funcionalidades não DEVEM conhecer a localização física do banco. A configuração operacional permanece em `config.json`.

#### Scenario: Resolução padrão do banco
- **WHEN** a aplicação inicia sem override de caminho
- **THEN** o banco DEVE ser aberto no diretório persistente de dados da aplicação, fora do diretório de cache e do repositório

#### Scenario: Isolamento em testes
- **WHEN** serviços de persistência são compostos com um diretório temporário
- **THEN** todas as conexões, migrações e backups DEVEM usar apenas esse diretório, sem tocar no banco real do usuário

### Requirement: Conexão centralizada com parâmetros operacionais

Toda conexão DEVE ser criada por um componente central de persistência, com `journal_mode=WAL`, `foreign_keys=ON`, `busy_timeout`, `synchronous=NORMAL` e transações explícitas. Cada thread ou unidade de trabalho DEVE usar a própria conexão; conexões não DEVEM ser compartilhadas indiscriminadamente entre threads.

#### Scenario: Parâmetros aplicados em toda conexão
- **WHEN** qualquer componente solicita uma conexão ao gerenciador
- **THEN** a conexão DEVE ter os parâmetros operacionais aplicados antes de qualquer leitura ou escrita

#### Scenario: Conexão independente por thread
- **WHEN** jobs concorrentes executam leituras e escritas em threads diferentes
- **THEN** cada thread DEVE usar sua própria conexão, sem compartilhar o mesmo objeto de conexão

### Requirement: Transações explícitas e atômicas

Operações de escrita DEVEM ocorrer em transações explícitas com escopo reduzido. Falhas DEVEM desfazer a transação sem deixar escrita parcial; operações compostas DEVEM confirmar ou desfazer todas as alterações juntas.

#### Scenario: Rollback em falha
- **WHEN** uma operação de escrita falha no meio de uma transação
- **THEN** nenhuma alteração parcial daquela transação DEVE permanecer no banco

#### Scenario: Commit de operação composta
- **WHEN** uma operação composta termina com sucesso
- **THEN** todas as alterações DEVEM ser confirmadas juntas e visíveis às leituras seguintes

### Requirement: Repositórios e unidade de trabalho

O acesso ao banco DEVE ocorrer por repositórios orientados ao domínio, atrás de portas da aplicação, e por unidade de trabalho para transações compostas. Nenhuma funcionalidade fora da camada de persistência DEVE executar SQL diretamente; o domínio NÃO DEVE depender de SQLite.

#### Scenario: Acesso somente pela persistência
- **WHEN** o código da aplicação, apresentação ou domínio é analisado
- **THEN** ele NÃO DEVE conter chamadas SQLite diretas nem conhecer detalhes do banco

#### Scenario: Operação de domínio via repositório
- **WHEN** um caso de uso precisa persistir ou consultar dados
- **THEN** ele DEVE usar uma porta de repositório ou unidade de trabalho, não SQL

### Requirement: Migrações de schema versionadas

Migrações de schema DEVEM ter identificador único e ordem determinística, executar em transação quando suportado, ser registradas após sucesso e preservar dados existentes. Migrações aplicadas NÃO DEVEM ser alteradas silenciosamente.

#### Scenario: Banco vazio
- **WHEN** o banco é inicializado em um arquivo inexistente
- **THEN** todas as migrações pendentes DEVEM ser aplicadas em ordem e registradas na tabela de controle

#### Scenario: Reexecução idempotente
- **WHEN** a aplicação inicia com o schema já atualizado
- **THEN** nenhuma migração já registrada DEVE ser reaplicada

#### Scenario: Falha de migração interrompe inicialização
- **WHEN** uma migração falha durante a execução
- **THEN** a transação DEVE ser revertida, a inicialização DEVE ser interrompida com diagnóstico e o schema NÃO DEVE ficar parcialmente atualizado

#### Scenario: Atualização de versão anterior
- **WHEN** um banco de versão anterior é aberto por uma versão mais nova da aplicação
- **THEN** somente as migrações pendentes DEVEM ser aplicadas, preservando os dados existentes

### Requirement: Versionamento independente

A versão do schema do banco DEVE ser distinta de versões de parser, motor analítico e perfil de cálculo. Uma mudança de algoritmo que não altere a estrutura DEVE ser possível sem migração de schema.

#### Scenario: Mudança de algoritmo sem mudança estrutural
- **WHEN** apenas a versão de um algoritmo ou perfil é atualizada
- **THEN** nenhuma migração de schema DEVE ser exigida

### Requirement: Backup consistente e verificável

O backup DEVE usar a API de backup do SQLite, não cópia direta do arquivo em uso, gerar arquivo em local temporário e verificar integridade e versão de schema antes de promover o destino. Backups DEVEM ter política de retenção por quantidade e/ou idade e ser gerados antes de migrações de schema ou cutovers.

#### Scenario: Backup com aplicação em uso
- **WHEN** um backup é solicitado com o banco em uso e transações confirmadas
- **THEN** o arquivo de destino DEVE representar um estado consistente do banco

#### Scenario: Backup inválido é rejeitado
- **WHEN** a verificação de integridade ou de versão falha no arquivo gerado
- **THEN** o backup NÃO DEVE ser promovido como válido e a falha DEVE ser diagnosticada

#### Scenario: Retenção aplicada
- **WHEN** backups excedem o limite de quantidade ou idade configurado
- **THEN** os backups mais antigos excedentes DEVEM ser removidos

### Requirement: Restauração segura

A restauração DEVE ocorrer sob exclusividade de escrita, validar integridade e compatibilidade de schema do backup, tratar arquivos auxiliares do WAL e substituir o banco de forma atômica. Restauração inválida NÃO DEVE danificar o banco atual.

#### Scenario: Restauração válida
- **WHEN** um backup íntegro e compatível é restaurado sem outras conexões ativas
- **THEN** o banco restaurado DEVE ficar disponível com os dados do backup

#### Scenario: Backup corrompido ou incompatível
- **WHEN** a restauração recebe um arquivo corrompido ou de schema incompatível
- **THEN** a restauração DEVE ser recusada com diagnóstico e o banco atual DEVE permanecer intacto

#### Scenario: Restauração com escrita concorrente
- **WHEN** outra operação de escrita está em andamento
- **THEN** a restauração NÃO DEVE substituir o banco até obter exclusividade

### Requirement: Verificação de integridade

O sistema DEVE oferecer verificação de integridade do banco e das restrições relacionais, reportando resultado e falhas de forma compreensível.

#### Scenario: Banco íntegro
- **WHEN** a verificação é executada em um banco válido
- **THEN** o resultado DEVE indicar integridade sem erros

#### Scenario: Corrupção detectada
- **WHEN** o arquivo do banco está corrompido
- **THEN** a verificação DEVE reportar corrupção e a aplicação NÃO DEVE tratá-lo como íntegro
