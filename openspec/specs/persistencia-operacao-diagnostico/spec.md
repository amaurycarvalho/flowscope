# persistencia-operacao-diagnostico Specification

## Purpose

Define as superfícies e rotinas de diagnóstico, backup, restauração, retenção e manutenção controlada da persistência SQLite local, sem administração arbitrária de banco.

## Requirements

### Requirement: Diagnóstico operacional da persistência

O sistema DEVE compor um relatório de diagnóstico somente leitura com versões de aplicação, schema e SQLite, caminho do banco, segurança e limites efetivos, capacidades, tamanhos do banco e de `-wal`/`-shm`, estado dos backups (quantidade, tamanho total e último), estado dos domínios em `cutover_state` e último resultado de integridade conhecido. O diagnóstico NÃO DEVE executar `integrity_check` nem escrever no banco.

#### Scenario: Relatório completo de diagnóstico

- **WHEN** o diagnóstico operacional é solicitado
- **THEN** o relatório DEVE incluir versões, caminhos, limites e segurança efetivos, capacidades, tamanhos, estado de backup, domínios e último resultado de integridade conhecido

#### Scenario: Banco sem backups

- **WHEN** o diagnóstico é solicitado em banco recém-criado sem backups
- **THEN** o estado de backup DEVE indicar zero backups sem falhar o diagnóstico

#### Scenario: Diagnóstico não escreve no banco

- **WHEN** o diagnóstico operacional é executado
- **THEN** nenhuma escrita nem varredura de integridade DEVE ocorrer no banco

### Requirement: Estatísticas de armazenamento opcionais

O sistema DEVE reportar estatísticas por tabela quando a capacidade `dbstat` estiver disponível; quando ausente, DEVE indicar a indisponibilidade sem falhar o diagnóstico nem executar contagem custosa de todas as tabelas. Contagens baratas das tabelas operacionais PODEM ser reportadas.

#### Scenario: Estatísticas por tabela disponíveis

- **WHEN** o ambiente compilado do SQLite expõe `dbstat`
- **THEN** o diagnóstico DEVE reportar o tamanho por tabela

#### Scenario: `dbstat` indisponível

- **WHEN** a capacidade `dbstat` não está disponível
- **THEN** o diagnóstico DEVE indicar indisponibilidade e concluir com sucesso

### Requirement: Consulta de referências ausentes e artefatos órfãos

O sistema DEVE detectar referências de arquivo ausentes nas colunas de referência conhecidas, backup de cutover ausente e payload de cache ausente, reportando por classe com amostra limitada. URL, caminhos absolutos ou que escapem da raiz lógica NÃO DEVEM ser tratados como arquivo ausente; caminhos inválidos DEVEM ser reportados como inválidos sem interromper o diagnóstico.

#### Scenario: Referência de arquivo ausente

- **WHEN** uma linha referencia caminho relativo que não existe sob a raiz lógica
- **THEN** o diagnóstico DEVE reportar a referência como ausente

#### Scenario: URL ignorada na checagem de arquivo

- **WHEN** o valor da coluna de referência é uma URL `http` ou `https`
- **THEN** o valor NÃO DEVE ser reportado como arquivo ausente

#### Scenario: Caminho inválido reportado sem exceção

- **WHEN** o valor é absoluto ou contém `..` escapando da raiz lógica
- **THEN** o diagnóstico DEVE reportá-lo como inválido e continuar

#### Scenario: Backup de cutover ausente

- **WHEN** `cutover_state` aponta para arquivo de backup inexistente
- **THEN** o diagnóstico DEVE reportar backup ausente

#### Scenario: Payload de cache ausente

- **WHEN** `cache_estado` referencia payload que não existe
- **THEN** o diagnóstico DEVE contabilizar payload ausente

### Requirement: Verificação de integridade explícita

O sistema DEVE oferecer verificação explícita de integridade do banco principal e de arquivo SQLite candidato em conexão isolada somente leitura, reportando resultado, mensagens e violações de chave estrangeira, e sinalizando falha. O arquivo candidato NÃO DEVE ser modificado.

#### Scenario: Banco íntegro

- **WHEN** a verificação explícita é executada em banco íntegro
- **THEN** o resultado DEVE indicar sucesso e nenhuma violação relacional

#### Scenario: Banco corrompido

- **WHEN** a verificação encontra corrupção ou violação de chave estrangeira
- **THEN** o resultado DEVE indicar falha com mensagens compreensíveis e a operação DEVE sinalizar erro

#### Scenario: Arquivo candidato validado isoladamente

- **WHEN** a verificação recebe um arquivo SQLite candidato
- **THEN** o arquivo DEVE ser aberto em conexão isolada somente leitura e não modificado

### Requirement: Backup manual verificável com retenção configurável

O sistema DEVE gerar backup manual consistente usando a API de backup do SQLite, verificar integridade e versão de schema antes de promover o arquivo e aplicar retenção configurável por quantidade e/ou idade. Backup inválido NÃO DEVE ser promovido.

#### Scenario: Backup manual promovido

- **WHEN** o backup manual é solicitado
- **THEN** o sistema DEVE gerar arquivo verificado com metadados de tamanho, schema e hash

#### Scenario: Backup inválido rejeitado

- **WHEN** a verificação de integridade ou schema do backup gerado falha
- **THEN** o arquivo NÃO DEVE ser promovido e a operação DEVE sinalizar erro

#### Scenario: Retenção aplicada

- **WHEN** a quantidade de backups excede a retenção configurada
- **THEN** os excedentes DEVEM ser removidos após a promoção

### Requirement: Restauração guiada e protegida

O sistema DEVE restaurar backup somente após validação de integridade e compatibilidade de schema, com confirmação explícita e sob exclusividade de escrita. Candidato inválido NÃO DEVE alterar o banco atual. A restauração DEVE alertar ou bloquear quando o backup for anterior à importação e os arquivos legados já tiverem sido removidos pelo housekeeping.

#### Scenario: Backup inválido recusado

- **WHEN** o candidato à restauração falha na validação
- **THEN** a restauração DEVE ser recusada sem alterar o banco atual

#### Scenario: Restauração confirmada

- **WHEN** o candidato é válido e o usuário confirma explicitamente
- **THEN** o banco DEVE ser restaurado sob exclusividade de escrita

#### Scenario: Confirmação ausente

- **WHEN** o usuário não confirma a restauração
- **THEN** a operação NÃO DEVE restaurar o banco

#### Scenario: Backup anterior à importação com legado removido

- **WHEN** o backup é anterior à importação e os arquivos legados já foram removidos pelo housekeeping
- **THEN** o sistema DEVE alertar ou bloquear a restauração

### Requirement: Manutenção automática controlada

O sistema DEVE executar `PRAGMA optimize` e política de checkpoint/tamanho do WAL em pontos de escrita ou em segundo plano na GUI, registrando execuções e respeitando intervalo configurável; leituras puras NÃO DEVEM disparar manutenção. A política de WAL DEVE ser aplicada em toda conexão SQLite.

#### Scenario: Manutenção após intervalo

- **WHEN** uma operação de escrita ocorre após o intervalo configurado
- **THEN** a manutenção automática DEVE ser executada e registrada

#### Scenario: Intervalo vigente

- **WHEN** a manutenção é avaliada dentro do intervalo já cumprido
- **THEN** a execução DEVE ser pulada sem gerar ruído

#### Scenario: Leitura pura não dispara manutenção

- **WHEN** a aplicação executa apenas leitura
- **THEN** nenhuma manutenção automática DEVE ser disparada

#### Scenario: Política de WAL em toda conexão

- **WHEN** qualquer conexão operacional é aberta
- **THEN** a política configurada de checkpoint e tamanho do WAL DEVE ser aplicada

### Requirement: Verificação periódica de integridade

O sistema DEVE executar verificação de integridade periodicamente conforme intervalo configurável, em conexão própria e sem bloquear a interface, registrando o resultado e logando falhas. Execuções dentro do intervalo NÃO DEVEM repetir a verificação.

#### Scenario: Integridade periódica devida

- **WHEN** o intervalo configurado se completou
- **THEN** a verificação DEVE rodar em conexão própria, registrar resultado e não bloquear a interface

#### Scenario: Verificação recente

- **WHEN** já existe verificação registrada dentro do intervalo
- **THEN** a verificação periódica NÃO DEVE ser repetida

#### Scenario: Falha de integridade

- **WHEN** a verificação periódica detecta problemas
- **THEN** a falha DEVE ser registrada em log e aparecer no diagnóstico

### Requirement: VACUUM somente sob comando explícito

`VACUUM` DEVE ocorrer apenas por comando explícito, com confirmação, backup verificado prévio, checagem de espaço livre e exclusividade compatível com restauração, migração e cutover; o relatório DEVE informar espaço antes e depois. Falha NÃO DEVE corromper o banco.

#### Scenario: VACUUM explícito concluído

- **WHEN** o comando explícito de `VACUUM` é confirmado e há espaço livre
- **THEN** um backup verificado DEVE ser gerado antes e o relatório DEVE informar o espaço recuperado

#### Scenario: Espaço insuficiente

- **WHEN** não há espaço livre suficiente para `VACUUM`
- **THEN** a operação DEVE ser recusada sem executar `VACUUM`

#### Scenario: Confirmação ausente no VACUUM

- **WHEN** o comando de `VACUUM` é invocado sem confirmação explícita
- **THEN** a operação NÃO DEVE executar `VACUUM`

#### Scenario: Exclusividade na manutenção

- **WHEN** há restauração ou operação exclusiva concorrente
- **THEN** `VACUUM` e checkpoint truncado DEVEM respeitar a exclusividade ou falhar com segurança

### Requirement: Retenção de dados transitórios e derivados por allowlist

O sistema DEVE aplicar retenção somente a alvos em allowlist: execuções de importação concluídas antigas, cache de Performance obsoleto, metadados de cache vencidos ou órfãos e execuções `dry_run` antigas do housekeeping. `import_items`, o journal real do housekeeping e dados históricos de domínio NÃO DEVEM ser removidos; a última execução de importação por chave e execuções `running` DEVEM ser preservadas. Deve haver simulação sem apagar.

#### Scenario: Execuções de importação antigas

- **WHEN** a retenção é aplicada com execuções `completed` antigas de importação
- **THEN** as antigas DEVEM ser removidas, preservando a última por `(domain, dataset, source)` e qualquer execução `running`

#### Scenario: Ledger de importação preservado

- **WHEN** a retenção é aplicada
- **THEN** `import_items` NÃO DEVE ter registros removidos

#### Scenario: Cache de Performance obsoleto

- **WHEN** há entradas obsoletas no cache de Performance
- **THEN** essas entradas DEVEM ser removidas

#### Scenario: Dados históricos protegidos

- **WHEN** a retenção é aplicada
- **THEN** dados de domínio como `fundamento_observacao`, resultados analíticos append-only e demais históricos protegidos NÃO DEVEM ser removidos

#### Scenario: Simulação de retenção

- **WHEN** a retenção é executada em modo de simulação
- **THEN** o relatório DEVE listar as contagens por alvo sem remover registros

#### Scenario: Journal real do housekeeping preservado

- **WHEN** a retenção é aplicada
- **THEN** execuções reais do housekeeping DEVEM ser preservadas, admitindo-se apenas a remoção de execuções `dry_run` antigas

### Requirement: Journal de manutenção e configuração validada

O sistema DEVE registrar operações de manutenção em journal persistente, criado por migração de schema própria, com tipo, instantes, status e detalhes, e ler parâmetros do bloco `persistence` de `config.json` com padrões e mínimos seguros, caindo no padrão quando ausente ou inválido. O diagnóstico DEVE expor o último resultado conhecido de cada operação.

#### Scenario: Operação de manutenção registrada

- **WHEN** uma operação de manutenção é executada, automática ou explicitamente
- **THEN** uma entrada DEVE ser registrada no journal com tipo, instantes, status e detalhes

#### Scenario: Configuração inválida

- **WHEN** um parâmetro do bloco `persistence` está ausente ou inválido
- **THEN** o sistema DEVE usar o padrão seguro

#### Scenario: Último resultado no diagnóstico

- **WHEN** o diagnóstico é solicitado
- **THEN** o último resultado conhecido de cada operação de manutenção DEVE ser exposto

### Requirement: Operação sem administração arbitrária de banco

As superfícies de diagnóstico e operação de persistência NÃO DEVEM expor execução de SQL livre, carregamento de extensões nem edição arbitrária do banco; todas as operações DEVEM ser ações nomeadas e parametrizadas.

#### Scenario: SQL livre rejeitado

- **WHEN** uma invocação tenta fornecer SQL arbitrário a uma operação de persistência
- **THEN** a operação DEVE ser rejeitada sem executar o comando

#### Scenario: Carregamento de extensões indisponível

- **WHEN** uma superfície de operação de persistência é consultada
- **THEN** NÃO DEVE existir ação para carregar extensões ou bibliotecas
