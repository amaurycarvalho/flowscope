# Spec Delta

## ADDED Requirements

### Requirement: Migração e cutover automáticos por domínio

O sistema DEVE executar automaticamente, na máquina do usuário e sem intervenção manual, a sequência importar → validar equivalência → gerar backup verificado → ativar `active_source='sqlite'` para cada domínio ainda em `legacy`, sob exclusividade de escrita, registrando relatório e permitindo retomada após falha; os comandos explícitos de migração permanecem disponíveis como operação manual e relatório.

#### Scenario: Migração automática concluída
- **WHEN** o aplicativo inicia ou executa uma operação com domínios ainda em `legacy` e o legado está íntegro
- **THEN** cada domínio elegível DEVE ser importado, validado, ter backup verificado gerado e ser ativado para SQLite sem comando manual do usuário

#### Scenario: Falha em um domínio não bloqueia os demais
- **WHEN** a importação ou a validação de um domínio falha durante a automação
- **THEN** aquele domínio DEVE permanecer em `legacy`, a falha DEVE ser registrada e os demais domínios elegíveis DEVEM continuar o processamento

#### Scenario: Retomada na execução seguinte
- **WHEN** uma automação anterior falhou e é executada novamente
- **THEN** a importação DEVE retomar do checkpoint consistente sem duplicar registros e o cutover só DEVE ocorrer após validação e backup aprovados

#### Scenario: Ordem de dependência
- **WHEN** vários domínios estão pendentes na automação
- **THEN** a execução DEVE respeitar a ordem de dependência entre os domínios, começando pelo domínio de mercado

#### Scenario: Concorrência de instâncias
- **WHEN** duas instâncias da aplicação tentam iniciar a automação ao mesmo tempo
- **THEN** o lock de exclusividade DEVE permitir apenas uma execução de importação/cutover por vez e a outra NÃO DEVE alternar fonte de verdade em paralelo

#### Scenario: Comando explícito continua disponível
- **WHEN** o usuário executa um comando `flowscope persistencia migrar-*`
- **THEN** ele DEVE executar a mesma sequência de forma idempotente e imprimir o relatório estruturado, sem duplicar dados após o cutover automático

### Requirement: Acompanhamento visual da migração automática na GUI

Na interface gráfica, quando houver domínios pendentes em `legacy`, a migração automática DEVE abrir automaticamente um diálogo modal com barra de progresso determinada e log inteligível passo a passo, atualizados na thread do Tk sem bloquear a interface; a execução sem pendências NÃO DEVE abrir o diálogo.

#### Scenario: Diálogo automático com pendências
- **WHEN** a GUI inicia com um ou mais domínios ainda em `legacy`
- **THEN** o diálogo modal DEVE ser exibido automaticamente com progresso por domínio/etapa e log das ações de importação, validação, cutover e housekeeping

#### Scenario: Sem domínios pendentes
- **WHEN** todos os domínios já estão em `sqlite` ou não há legado elegível
- **THEN** o diálogo de migração NÃO DEVE ser exibido

#### Scenario: Domínio sem legado não reabre o diálogo
- **WHEN** os domínios com dados já estão em `sqlite` e os demais não possuem arquivo legado elegível
- **THEN** esses domínios NÃO DEVEM contar como pendentes e o diálogo NÃO DEVE reaparecer nas chamadas seguintes

#### Scenario: Falha ou bloqueio
- **WHEN** um domínio falha ou a migração é bloqueada pelo lock
- **THEN** o log DEVE registrar o motivo e o diálogo DEVE permanecer aberto com o resumo, mantendo o legado preservado

#### Scenario: Conclusão com sucesso
- **WHEN** todos os domínios elegíveis forem migrados sem falhas
- **THEN** o diálogo DEVE indicar a conclusão e fechar automaticamente, sem impedir o uso da aplicação

#### Scenario: Continuar em segundo plano
- **WHEN** o usuário opta por continuar em segundo plano durante a migração
- **THEN** o diálogo DEVE ser ocultado sem interromper o job em andamento

### Requirement: Backup automático e restauração sem retorno ao legado

O cutover automático DEVE gerar backup consistente e verificado do SQLite antes de cada ativação, com retenção configurável, sem exigir confirmação do usuário; a restauração de backup continua explícita apenas para recuperação de dados/integridade no SQLite, sem retorno ao tratamento legado.

#### Scenario: Backup antes da ativação automática
- **WHEN** o cutover automático de um domínio está prestes a ativar SQLite
- **THEN** um backup verificado DEVE ser gerado e seu caminho registrado no estado do domínio

#### Scenario: Falha no backup
- **WHEN** a geração ou verificação do backup falha
- **THEN** o cutover NÃO DEVE ser realizado e a fonte legada DEVE permanecer ativa

#### Scenario: Sem retorno ao legado após o cutover
- **WHEN** o domínio já está com `active_source='sqlite'`
- **THEN** nenhuma operação de runtime ou restauração de backup DEVE reativar a leitura/gravação pelos stores legados

#### Scenario: Restauração explícita
- **WHEN** o operador solicita a restauração de um backup do cutover
- **THEN** o backup verificado DEVE ser restaurado sob exclusividade de escrita para recuperação de dados, mantendo o SQLite como fonte de tratamento

#### Scenario: Backup anterior ao cutover com arquivos removidos
- **WHEN** a restauração solicita um backup anterior à importação e os arquivos legados já foram removidos pelo housekeeping
- **THEN** o sistema DEVE alertar ou bloquear a restauração por risco de perda de dados

## MODIFIED Requirements

### Requirement: Cutover sem duas fontes de verdade

O cutover de um domínio DEVE trocar leituras e escritas para os novos repositórios de forma explícita e sob exclusividade de escrita, seja por operação manual ou pela automação após validação e backup, encerrando o uso do store legado como fonte de verdade. O cutover é one-way: não há retorno ao tratamento legado; o mecanismo antigo de runtime só DEVE ser removido após validação, backup e regressão aprovados, mantendo-se importadores isolados para bootstrap.

#### Scenario: Troca de fonte de verdade
- **WHEN** o cutover de um domínio é concluído
- **THEN** novas leituras e escritas DEVEM usar apenas os repositórios SQLite e o store legado NÃO DEVE ser consultado nem escrito

#### Scenario: Rollback
- **WHEN** uma falha de dados é detectada após o cutover
- **THEN** o backup verificado DEVE permitir recuperar os dados no SQLite, sem reativar leitura/gravação pelos stores legados

#### Scenario: Remoção do mecanismo antigo
- **WHEN** o domínio migrado é validado e o desligamento do legado é aprovado
- **THEN** as rotinas legadas de runtime DEVEM ser removidas sem manter duas fontes de verdade, preservando os importadores/validadores isolados
