# Spec Delta

## MODIFIED Requirements

### Requirement: Validação de equivalência e cutover explícito

O domínio `documentos_noticias` DEVE possuir validação de equivalência, backup obrigatório e cutover one-way em `cutover_state`, sem retorno ao tratamento legado após a ativação. A operação `flowscope persistencia migrar-documentos-noticias` DEVE continuar disponível para executar importar, validar, backup e cutover com relatório JSON estruturado, e a automação DEVE executar a mesma sequência sem intervenção manual quando o domínio estiver em `legacy`.

#### Scenario: Validação compara legado e banco
- **WHEN** a equivalência do domínio é executada
- **THEN** ela DEVE comparar contagens, chaves, metadados, resumos, textos, hashes, URLs, guidance, inferências e a distinção entre ausência e vazio

#### Scenario: Validação reprovada bloqueia cutover
- **WHEN** a equivalência encontra divergência entre legado e banco
- **THEN** o cutover NÃO DEVE ser ativado e o relatório DEVE indicar a falha

#### Scenario: Cutover bem-sucedido
- **WHEN** a importação e a validação passam e há backup verificado
- **THEN** o domínio DEVE registrar `active_source='sqlite'` e o caminho do backup, seja pela automação ou pela operação manual

#### Scenario: Rollback restaura o legado
- **WHEN** o operador solicita restauração de backup ou rollback após o cutover
- **THEN** o backup DEVE ser restaurado para recuperação de dados no SQLite e a fonte ativa NÃO DEVE voltar a `legacy`

#### Scenario: Reexecução após cutover
- **WHEN** a operação de migração é executada novamente após o cutover
- **THEN** ela DEVE reportar o estado atual sem duplicar dados nem repetir a ativação

#### Scenario: Arranque não migra
- **WHEN** a aplicação inicia com o domínio `documentos_noticias` já em SQLite ou sem legado elegível
- **THEN** nenhuma importação ou alteração de `cutover_state` DEVE ser executada para esse domínio

#### Scenario: Automação migra o domínio
- **WHEN** a aplicação usa o domínio `documentos_noticias` com fonte ativa `legacy` e o legado está íntegro
- **THEN** importação, validação, reconstrução/validação do índice, backup e ativação de SQLite DEVEM ocorrer sem comando manual, respeitando o lock de migração

#### Scenario: Falha mantém o legado
- **WHEN** importação ou validação falha durante a automação
- **THEN** o domínio NÃO DEVE ativar SQLite e a falha DEVE ser registrada para retomada
