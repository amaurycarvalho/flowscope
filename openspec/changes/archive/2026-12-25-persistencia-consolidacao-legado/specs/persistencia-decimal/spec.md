# Spec Delta

## MODIFIED Requirements

### Requirement: Conversão centralizada sem float

A conversão entre entrada externa, `Decimal`, INTEGER escalado, TEXT e REAL DEVE ser centralizada em um único componente de persistência, usado pelos repositórios e importadores. Valores financeiros exatos NÃO DEVEM passar por `float`; campos explicitamente classificados na matriz como aproximados PODEM usar `REAL` com justificativa documentada. Conversões que arredondem exigem regra de negócio explícita e documentada. O domínio e os cálculos continuam usando `Decimal` onde exatidão é exigida.

#### Scenario: Valor financeiro sem float
- **WHEN** um valor vem como string ou número de uma fonte externa e é preparado para persistência exata
- **THEN** a conversão DEVE evitar `float` e preservar a precisão disponível na origem

#### Scenario: Arredondamento explícito
- **WHEN** uma regra de negócio exigir arredondamento
- **THEN** o modo de arredondamento e a escala resultante DEVEM estar declarados e testados

#### Scenario: Escrita fora da persistência
- **WHEN** um repositório ou importador grava um campo decimal
- **THEN** ele DEVE usar o componente central de conversão, não lógica própria

#### Scenario: Campo aproximado admitido em REAL
- **WHEN** um campo classificado como aproximado na matriz é persistido como `REAL`
- **THEN** a conversão DEVE registrar e aplicar a estratégia `REAL` justificada, sem converter o valor para `TEXT` ou string

## ADDED Requirements

### Requirement: Estratégia REAL justificada na matriz

Campos cujo uso admite aproximação — como retornos, excessos e escores de Performance — PODEM usar a estratégia `REAL` desde que a matriz/inventário registre unidade, fonte, magnitude observada, justificativa de aproximação e política de arredondamento; a matriz DEVE reprovar `REAL` sem justificativa.

#### Scenario: Campo de Performance em REAL
- **WHEN** um retorno, excesso ou observação de Performance é proposto no schema
- **THEN** a matriz DEVE registrá-lo como `REAL` com justificativa de aproximação e unidade documentadas

#### Scenario: REAL sem justificativa
- **WHEN** um campo é proposto como `REAL` sem justificativa na matriz
- **THEN** o schema correspondente NÃO DEVE ser aprovado
