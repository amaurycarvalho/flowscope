# migracao-persistencia-legada Specification

## Purpose

Define o framework de migração não destrutiva de dados legados para SQLite, com inventário, importação idempotente e retomável, controle de execução, validação de equivalência e cutover por domínio sem mover arquivos de lugar.

## Requirements

### Requirement: Inventário legado classificado por etapa

A fundação DEVE manter um inventário somente leitura dos stores e formatos legados existentes, classificando cada um como dado estruturado persistente, configuração, arquivo original, cache revalidável ou cache transitório, e indicando a etapa responsável pela migração. O inventário DEVE ser atualizado a cada domínio migrado e documentado em `docs/misc/persistence.md`.

#### Scenario: Cobertura do inventário
- **WHEN** o inventário legado é revisado
- **THEN** cada store conhecido em `~/.cache/flowscope` ou configuração DEVE estar classificado e associado a uma etapa ou exclusão justificada

#### Scenario: Store sem classificação
- **WHEN** um novo mecanismo de persistência é encontrado sem classificação no inventário
- **THEN** o cutover do domínio correspondente NÃO DEVE ser considerado concluído até a classificação

### Requirement: Arquivos legados permanecem em seu local

A migração NÃO DEVE mover nem renomear os arquivos legados existentes. O banco DEVE armazenar referências relativas à raiz lógica do acervo, resolvidas pelo componente central de caminhos, preservando a possibilidade de leitura dos arquivos atuais durante e após a migração.

#### Scenario: Referência relativa preservada
- **WHEN** um documento ou arquivo legado é registrado no banco
- **THEN** seu caminho DEVE ser armazenado relativo à raiz lógica do acervo, sem alterar o arquivo no filesystem

#### Scenario: Migração de metadados sem mover arquivos
- **WHEN** um store JSON ou JSONL de metadados é importado
- **THEN** o arquivo legado original DEVE permanecer no local até a validação e o backup do domínio

### Requirement: Importação idempotente e não destrutiva

A importação DEVE ler os dados legados sem alterá-los, usar identificadores naturais ou hashes, executar em lotes transacionais e ser idempotente. Reprocessar o mesmo arquivo ou período NÃO DEVE duplicar registros nem sobrescrever resultados históricos com valores diferentes.

#### Scenario: Reprocessamento sem duplicação
- **WHEN** a mesma fonte legada é importada novamente
- **THEN** os registros já importados NÃO DEVEM ser duplicados

#### Scenario: Falha parcial em lote
- **WHEN** um lote de importação falha antes da conclusão
- **THEN** o banco NÃO DEVE conter registros parciais daquele lote e o controle de execução DEVE registrar a falha

#### Scenario: Fonte legada intacta
- **WHEN** uma importação termina com sucesso ou falha
- **THEN** os arquivos legados de origem DEVEM permanecer inalterados

### Requirement: Retomada e controle de execução

Cada execução de importação DEVE ser registrada em controle próprio com fonte, tipo de dado, período, quantidade de registros lidos, inseridos, atualizados, ignorados e inconsistentes, data/hora e status. A importação DEVE permitir retomada após falha a partir de ponto consistente.

#### Scenario: Registro de execução bem-sucedida
- **WHEN** uma importação é concluída
- **THEN** o controle DEVE registrar origem, período, contagens e status final

#### Scenario: Retomada após falha
- **WHEN** uma importação falha e é executada novamente
- **THEN** ela DEVE retomar do ponto consistente sem repetir registros já confirmados

#### Scenario: Relatório de inconsistências
- **WHEN** a fonte contém registros inválidos ou corrompidos
- **THEN** a execução DEVE registrar as inconsistências e continuar ou interromper conforme a política documentada, preservando os dados originais

### Requirement: Fidelidade e proveniência legada

A importação DEVE preservar valores decimais, datas, estados e versões de schema legados por meio dos codecs existentes, sem recalcular resultados. Metadados de proveniência ausentes no legado DEVEM ser marcados como desconhecidos, nunca inventados; conversões DEVEM usar o componente decimal central e evitar `float`.

#### Scenario: Versão legada preservada
- **WHEN** um registro legado possui `schema_version` ou versão de parser
- **THEN** essa informação DEVE ser preservada no registro importado ou em metadado de proveniência

#### Scenario: Proveniência ausente
- **WHEN** um registro legado não possui versão de algoritmo, perfil ou fingerprint das entradas
- **THEN** esses campos DEVEM ser marcados como desconhecidos ou ausentes, sem inferência artificial

#### Scenario: Resultado legado não recalculado
- **WHEN** um resultado analítico é importado
- **THEN** seus valores DEVEM ser preservados como estavam no legado, sem novo cálculo

### Requirement: Validação de equivalência antes do cutover

Para cada domínio migrado, a importação DEVE comparar quantidade de registros, ativos, intervalos de datas, valores de referência, campos ausentes, duplicidades e consultas representativas entre legado e banco. O domínio NÃO DEVE mudar de fonte de verdade sem validação aprovada e backup recuperável.

#### Scenario: Validação aprovada
- **WHEN** as comparações de equivalência do domínio passam
- **THEN** o domínio PODE ser marcado como validado para cutover

#### Scenario: Validação reprovada
- **WHEN** uma divergência relevante é encontrada
- **THEN** o cutover DEVE ser bloqueado e a divergência reportada antes da troca de consumidores

#### Scenario: Backup antes do cutover
- **WHEN** um domínio é marcado para cutover
- **THEN** um backup verificável DEVE existir antes da troca

### Requirement: Cutover sem duas fontes de verdade

O cutover de um domínio DEVE trocar leituras e escritas para os novos repositórios de forma explícita e sob exclusividade de escrita, encerrando o uso do store legado como fonte de verdade. O mecanismo antigo só DEVE ser removido após validação, backup e regressão aprovados; deve existir caminho de rollback para o backup e os arquivos legados.

#### Scenario: Troca de fonte de verdade
- **WHEN** o cutover de um domínio é concluído
- **THEN** novas leituras e escritas DEVEM usar apenas os repositórios SQLite e o store legado NÃO DEVE ser consultado nem escrito

#### Scenario: Rollback
- **WHEN** uma falha é detectada após o cutover
- **THEN** o backup e os arquivos legados DEVEM permitir restaurar o estado anterior do domínio

#### Scenario: Remoção do mecanismo antigo
- **WHEN** o domínio migrado é validado e o desligamento do legado é aprovado
- **THEN** os consumidores e a persistência antiga DEVEM ser removidos sem manter duas fontes de verdade
