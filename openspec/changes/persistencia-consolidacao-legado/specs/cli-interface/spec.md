# Spec Delta

## MODIFIED Requirements

### Requirement: Subcomando de migração do domínio de mercado

O sistema DEVE aceitar `flowscope persistencia migrar-mercado` para disparar manualmente a importação do legado de mercado, a validação de equivalência, o backup e o cutover do domínio, imprimindo um relatório estruturado em JSON ao final. A existência da automação de migração no uso normal da aplicação NÃO DEVE impedir a operação manual; o comando DEVE ser idempotente e DEVE retornar erro sem ativar SQLite quando a importação ou a validação não forem aprovadas.

#### Scenario: Migração e cutover concluídos
- **WHEN** o usuário executa `flowscope persistencia migrar-mercado` com legado presente e validação aprovada
- **THEN** o comando DEVE importar os dados, gerar backup, ativar `active_source='sqlite'` e imprimir o relatório com as contagens e o estado final

#### Scenario: Validação reprovada mantém o legado
- **WHEN** a validação de equivalência do domínio é reprovada
- **THEN** o comando DEVE retornar erro, imprimir o relatório de inconsistências e manter `active_source='legacy'`

#### Scenario: Reexecução após cutover
- **WHEN** o usuário executa o comando novamente após o cutover concluído
- **THEN** o comando DEVE reportar o estado atual sem duplicar dados nem repetir a ativação

#### Scenario: Falha de importação não ativa SQLite
- **WHEN** um lote de importação falha durante a execução do comando
- **THEN** o comando DEVE retornar erro com a execução registrada como falha e a fonte ativa DEVE permanecer `legacy`

#### Scenario: Comando após automação
- **WHEN** o domínio já foi ativado para SQLite pela automação
- **THEN** o comando manual DEVE reportar o estado atual sem duplicar dados nem repetir a ativação

#### Scenario: Rollback legado indisponível
- **WHEN** o usuário solicita retorno de um domínio já em SQLite ao tratamento legado
- **THEN** o comando NÃO DEVE permitir a reativação do legado; a restauração de backup, se disponível, DEVE manter o SQLite como fonte ativa
