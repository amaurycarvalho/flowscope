# Spec Delta

## ADDED Requirements

### Requirement: Mensagens de indisponibilidade e sugestão de cache na barra de status

Quando a análise fundamentalista terminar em indisponibilidade total de conexão, a barra de status DEVE exibir a mensagem de erro de conexão e, quando aplicável, a sugestão de data com cache válido ou o aviso de exibição do cache existente. A mensagem DEVE prevalecer sobre o desfecho genérico da carga e o usuário DEVE selecionar manualmente a data sugerida, sem troca automática.

#### Scenario: Erro com sugestão de data
- **WHEN** a análise termina em indisponibilidade total e existe data com cache válido para todos os tickers carregados
- **THEN** a barra de status DEVE exibir o erro de conexão e a data sugerida para seleção manual
- **THEN** a data exibida NÃO DEVE ser alterada automaticamente

#### Scenario: Aviso de cache existente de hoje
- **WHEN** a data de hoje está após o TTL, há cache existente e a atualização falha por conexão
- **THEN** a barra de status DEVE exibir o erro de conexão e o aviso de que o cache existente está sendo exibido

#### Scenario: Erro sem sugestão nem cache
- **WHEN** a análise termina em indisponibilidade total e não há data com cache válido nem cache de hoje
- **THEN** a barra de status DEVE exibir apenas a mensagem de erro de conexão

#### Scenario: Mensagem prevalece sobre desfecho genérico
- **WHEN** a análise termina em indisponibilidade total com sugestão ou aviso de cache
- **THEN** a barra de status DEVE exibir a mensagem de conexão e NÃO DEVE sobrescrevê-la com a mensagem genérica de mitigação de falhas

#### Scenario: Sem sugestão em sucesso parcial
- **WHEN** ao menos um fallback contribui com dados e não há indisponibilidade total
- **THEN** a barra de status NÃO DEVE exibir sugestão de data com cache
