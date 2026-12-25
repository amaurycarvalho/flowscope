# Spec Delta

## MODIFIED Requirements

### Requirement: Validação de equivalência e cutover próprio

O cutover do domínio `direitos_obrigacoes` DEVE exigir validação de equivalência aprovada e backup verificado, ocorrer automaticamente após importação/validação bem-sucedidas ou por operação explícita idempotente, ser one-way e não permitir retorno ao tratamento legado.

#### Scenario: Validação compara legado e banco
- **WHEN** a validação de equivalência é executada
- **THEN** ela DEVE comparar instrumentos, versão do parser, data de referência, instante de aquisição, assinatura, cabeçalho tipado e a carteira decodificada campo a campo, incluindo contagens de títulos, agregados, ausências e fontes

#### Scenario: Validação reprovada bloqueia cutover
- **WHEN** alguma verificação de equivalência reprova
- **THEN** o cutover NÃO DEVE ativar o SQLite e a fonte legada DEVE permanecer ativa

#### Scenario: Cutover gera backup e ativa SQLite
- **WHEN** a validação é aprovada e o cutover é solicitado ou executado pela automação
- **THEN** o sistema DEVE gerar backup verificado e ativar `active_source='sqlite'` apenas para o domínio `direitos_obrigacoes`

#### Scenario: Rollback restaura o legado
- **WHEN** o operador solicita restauração de backup ou rollback após o cutover
- **THEN** o backup DEVE ser restaurado para recuperação de dados no SQLite e a fonte ativa NÃO DEVE voltar a `legacy`

#### Scenario: Arranque não migra
- **WHEN** a aplicação inicia com o domínio `direitos_obrigacoes` já em SQLite ou sem legado elegível
- **THEN** nenhuma importação ou alteração de `cutover_state` DEVE ser executada para esse domínio

#### Scenario: Automação migra o domínio
- **WHEN** a aplicação usa o domínio `direitos_obrigacoes` com fonte ativa `legacy` e o legado está íntegro
- **THEN** importação, validação, backup e ativação de SQLite DEVEM ocorrer sem comando manual, respeitando o lock de migração

#### Scenario: Falha mantém o legado
- **WHEN** importação ou validação falha durante a automação
- **THEN** nenhuma alteração de `cutover_state` para SQLite DEVE ocorrer e a falha DEVE ser registrada
