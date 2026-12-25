# Spec Delta

## MODIFIED Requirements

### Requirement: Validação de equivalência, cutover e rollback independentes

Os domínios `mapa_mental` e `avaliacoes_qualitativas` DEVEM ter validação de equivalência, backup obrigatório e cutover one-way próprios em `cutover_state`, sem retorno ao tratamento legado após a ativação. A validação DEVE comparar legado e banco campo a campo; divergência DEVE bloquear o cutover. Cada domínio DEVE migrar e ativar SQLite automaticamente após importação e validação bem-sucedidas, ou por operação explícita, mantendo independência entre os dois domínios.

#### Scenario: Equivalência do mapa mental
- **WHEN** a equivalência do domínio `mapa_mental` é executada
- **THEN** ela DEVE comparar tickers, metadados, fontes, triagem, investigação, elementos, relações, evidências, questões, evolução e projeções

#### Scenario: Equivalência das avaliações qualitativas
- **WHEN** a equivalência do domínio `avaliacoes_qualitativas` é executada
- **THEN** ela DEVE comparar tickers, critérios, campos, evidências, datas e decimais exatos

#### Scenario: Validação reprovada bloqueia cutover
- **WHEN** alguma verificação de equivalência reprova
- **THEN** o cutover NÃO DEVE ser ativado e o relatório DEVE indicar a falha

#### Scenario: Cutover com backup verificado
- **WHEN** importação e validação passam e o cutover é solicitado ou executado pela automação
- **THEN** um backup obrigatório DEVE ser gerado e o domínio DEVE registrar `active_source='sqlite'`

#### Scenario: Rollback restaura o legado
- **WHEN** o operador solicita restauração de backup ou rollback de um domínio após o cutover
- **THEN** o backup DEVE ser restaurado para recuperação de dados no SQLite e a fonte ativa NÃO DEVE voltar a `legacy`

#### Scenario: Arranque não migra
- **WHEN** a aplicação inicia com os domínios de mapa mental e qualitativas já em SQLite ou sem legado elegível
- **THEN** nenhuma importação ou alteração de `cutover_state` DEVE ser executada para esses domínios

#### Scenario: Automação migra os domínios independentemente
- **WHEN** a aplicação usa os domínios de mapa mental e qualitativas com fonte ativa `legacy`
- **THEN** cada domínio DEVE ser importado, validado, ter backup gerado e ser ativado para SQLite sem comando manual, sem que falha de um altere o estado do outro
