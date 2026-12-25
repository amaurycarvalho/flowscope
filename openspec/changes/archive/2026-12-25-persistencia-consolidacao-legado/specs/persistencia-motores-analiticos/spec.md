# Spec Delta

## MODIFIED Requirements

### Requirement: Equivalência, cutover explícito e rollback

O domínio `motores_analiticos` DEVE selecionar legado ou SQLite por fonte ativa, sem dual-write. O cutover DEVE exigir validação de equivalência aprovada e backup verificado, ocorrer automaticamente após importação/validação bem-sucedidas ou por operação explícita idempotente, ser one-way e não permitir retorno ao tratamento legado; os arquivos legados permanecem no local até a consolidação com TTL.

#### Scenario: Validação compara legado e banco
- **WHEN** a validação de equivalência é executada
- **THEN** ela DEVE comparar contagens, históricos por instrumento/ticker, perfis, versões, fingerprints existentes, payload decodificado e distinção entre ausência e zero

#### Scenario: Validação reprovada bloqueia cutover
- **WHEN** alguma verificação de equivalência reprova
- **THEN** o cutover NÃO DEVE ativar o SQLite e a fonte legada DEVE permanecer ativa

#### Scenario: Cutover gera backup e ativa SQLite
- **WHEN** a validação é aprovada e o cutover é solicitado ou executado pela automação
- **THEN** o sistema DEVE gerar backup verificado e ativar `active_source='sqlite'` apenas para `motores_analiticos`

#### Scenario: Rollback restaura o legado
- **WHEN** o operador solicita restauração de backup ou rollback após o cutover
- **THEN** o backup DEVE ser restaurado para recuperação de dados no SQLite e a fonte ativa NÃO DEVE voltar a `legacy`

#### Scenario: Arranque não migra
- **WHEN** a aplicação inicia com o domínio `motores_analiticos` já em SQLite ou sem legado elegível
- **THEN** nenhuma importação ou alteração de `cutover_state` DEVE ser executada para esse domínio

#### Scenario: Automação migra o domínio
- **WHEN** a aplicação usa o domínio `motores_analiticos` com fonte ativa `legacy` e o legado está íntegro
- **THEN** importação, validação, backup e ativação de SQLite DEVEM ocorrer sem comando manual, respeitando o lock de migração

#### Scenario: Falha mantém o legado
- **WHEN** importação ou validação falha durante a automação
- **THEN** nenhuma alteração de `cutover_state` para SQLite DEVE ocorrer e a falha DEVE ser registrada
