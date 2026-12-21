# Spec Delta

## ADDED Requirements

### Requirement: Coexistência com o perfil relativo
O perfil `GB_SIMPLE_V1` DEVE permanecer o padrão quando `fundamental_profile` estiver ausente ou vazio e NÃO DEVE ter critérios, resultados, exibição padrão ou histórico alterados pela existência de `GB_RELATIVE_V1`. A seleção do perfil relativo DEVE ocorrer apenas por configuração, sem seletor na interface.

#### Scenario: Perfil simplificado continua padrão
- **WHEN** a aplicação é iniciada sem `fundamental_profile` ou com valor vazio
- **THEN** a avaliação simplificada DEVE continuar sendo o perfil ativo e as colunas Graham/Buffett DEVEM manter o comportamento anterior

#### Scenario: Resultado simplificado preservado
- **WHEN** o perfil relativo está disponível na instalação, mas não está selecionado
- **THEN** critérios, recomendações, histórico e exibição do perfil simplificado DEVEM permanecer idênticos

#### Scenario: Sem seletor de perfil
- **WHEN** a interface é usada com qualquer perfil selecionado
- **THEN** NÃO DEVE ser exibido seletor nem identificador interno de perfil ao usuário final
