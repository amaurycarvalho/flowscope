# Spec Delta

## ADDED Requirements

### Requirement: Diagnóstico de persistência na aba "Sobre"

A aba "Sobre" DEVE exibir uma seção somente leitura com diagnóstico da persistência local: versões do SQLite, do schema e da aplicação, caminho do banco, tamanhos do banco e arquivos auxiliares, quantidade e último backup, último resultado conhecido de integridade e domínios ativos. A seção NÃO DEVE expor operações destrutivas, SQL livre nem bloquear a interface.

#### Scenario: Resumo exibido na aba

- **WHEN** o usuário seleciona a aba "Sobre"
- **THEN** o sistema DEVE exibir o resumo de diagnóstico da persistência com versões, caminhos, tamanhos, backups, integridade e domínios

#### Scenario: Ausência de backup ou integridade

- **WHEN** ainda não existe backup nem verificação de integridade registrada
- **THEN** a seção DEVE informar a ausência sem falhar

#### Scenario: Sem operações destrutivas na GUI

- **WHEN** o usuário observa a seção de persistência
- **THEN** NÃO DEVE haver controles para restauração, `VACUUM`, retenção ou execução de SQL

### Requirement: Ações seguras de persistência na aba "Sobre"

A aba "Sobre" DEVE oferecer botão para abrir a pasta de backups no aplicativo padrão, informando indisponibilidade na barra de status quando não for possível, e ação de verificação de integridade executada em segundo plano sem bloquear a interface, atualizando a barra de status com o resultado.

#### Scenario: Abrir pasta de backups

- **WHEN** o usuário aciona o botão de abrir a pasta de backups
- **THEN** o sistema DEVE abrir a pasta no aplicativo padrão ou informar a falha na barra de status

#### Scenario: Verificação de integridade em segundo plano

- **WHEN** o usuário solicita a verificação de integridade na aba "Sobre"
- **THEN** a verificação DEVE rodar em segundo plano sem bloquear a interface e o resultado DEVE atualizar a barra de status

#### Scenario: Falha na verificação de integridade

- **WHEN** a verificação de integridade em segundo plano detecta problemas
- **THEN** o sistema DEVE informar a falha na barra de status
