# Spec Delta

## MODIFIED Requirements

### Requirement: Regras sobre colunas exibidas de Fundamentos

Cada regra DEVE selecionar uma coluna exibida na tabela de Fundamentos, incluindo `Análise técnica`, um operador e um valor textual. A avaliação DEVE comparar o valor com o texto completo exibido na célula — incluindo ` · confiança <nível>` ou ` · dados essenciais ausentes`/`dados insuficientes` nas colunas `Graham` e `Buffett` —, com interpretação numérica quando aplicável, e NÃO DEVE alterar os valores armazenados nem os cálculos.

#### Scenario: Regra compara o texto exibido na célula
- **WHEN** a regra é `Dividend Yield` `>=` `8`
- **THEN** a avaliação DEVE usar o texto exibido na coluna `Dividend Yield`, com interpretação numérica do valor formatado

#### Scenario: Coluna textual composta é comparada pelo texto exibido
- **WHEN** a regra usa a coluna `Informações adicionais` com `Contém Texto` `Guidance`
- **THEN** a avaliação DEVE buscar `Guidance` no texto composto exibido na célula

#### Scenario: Filtro pela coluna Análise técnica
- **WHEN** o usuário cria uma regra na coluna `Análise técnica` com `=` `Favorável`
- **THEN** a linha DEVE casar somente quando a célula exibida tiver exatamente esse texto, seguindo a mesma comparação textual das demais colunas

#### Scenario: Filtro por ausência de análise técnica
- **WHEN** a regra é `Análise técnica` `=` `N/A`
- **THEN** as linhas cuja célula `Análise técnica` exibir `N/A` DEVEM casar pela comparação textual

#### Scenario: N/A não satisfaz comparação numérica
- **WHEN** a célula exibe `N/A` e a regra usa um operador numérico de igualdade, ordem ou desigualdade
- **THEN** a linha NÃO DEVE satisfazer a regra

#### Scenario: Aplicar filtro não recalcula indicadores
- **WHEN** o usuário aplica ou altera o filtro
- **THEN** o sistema NÃO DEVE alterar os dados fundamentalistas, nem recalcular indicadores técnicos ou fundamentalistas

#### Scenario: Filtro pelas colunas Graham e Buffett
- **WHEN** o usuário cria uma regra na coluna `Graham` ou `Buffett` com o operador `=` e o valor `Oportunidade · confiança média`
- **THEN** a linha DEVE casar quando a célula exibida tiver exatamente esse texto e NÃO DEVE casar quando exibir `Inconclusivo · dados insuficientes` ou `N/A`

#### Scenario: Filtro por recomendação com confiança diferente
- **WHEN** a regra é `Graham` `=` `Oportunidade` e a célula exibe `Oportunidade · confiança média`
- **THEN** a linha NÃO DEVE casar por igualdade, pois a comparação usa o texto completo exibido

#### Scenario: Filtro por texto das recomendações
- **WHEN** a regra é `Buffett` `Contém Texto` `Aguardar preço` e a célula exibe `Aguardar preço · confiança baixa`
- **THEN** a linha DEVE casar usando o texto completo exibido na célula, e NÃO DEVE casar quando a célula exibir `Oportunidade · confiança média`

#### Scenario: Filtro por confiança ou motivo
- **WHEN** a regra usa `Graham` `Contém Texto` `dados essenciais ausentes` ou `Buffett` `Contém Texto` `confiança alta`
- **THEN** a linha DEVE casar quando esse trecho constar do texto completo exibido na célula, independentemente do perfil interno que gerou o texto

#### Scenario: Filtro por N/A nas recomendações
- **WHEN** a regra é `Graham` `=` `N/A`
- **THEN** as linhas cuja célula `Graham` exibir `N/A` DEVEM casar pela comparação textual, sem alterar as demais colunas
