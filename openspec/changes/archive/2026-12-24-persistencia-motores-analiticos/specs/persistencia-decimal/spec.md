# Spec Delta

## MODIFIED Requirements

### Requirement: Inventário e matriz decimal por campo

Antes de persistir um campo decimal, o inventário DEVE registrar tabela, campo, fonte, unidade, precisão da fonte, magnitude mínima e máxima, necessidade de cálculo/comparação/ordenação/agregação, valores negativos e necessidade de preservar a representação original. A matriz DEVE escolher a representação por campo, sem escala global única, e ser documentada em `docs/misc/persistence.md`. Para campos analíticos derivados, a matriz DEVE também classificar o uso a jusante: cálculo, comparação, ordenação ou agregação exige coluna `INTEGER` escalada; apresentação ou metadado permanece no payload/TEXT canônico.

#### Scenario: Campo com precisão e magnitude conhecidas
- **WHEN** um campo de origem possui escala fixa conhecida e será filtrado ou ordenado em SQL
- **THEN** sua estratégia DEVE ser avaliada para INTEGER escalado com escala e unidade documentadas

#### Scenario: Campo derivado ou de precisão variável
- **WHEN** um campo resulta de cálculo em `Decimal` ou possui precisão variável
- **THEN** sua estratégia DEVE ser avaliada para TEXT canônico ou payload versionado, sem arredondamento silencioso

#### Scenario: Campo sem estratégia definida
- **WHEN** uma coluna decimal é proposta sem estratégia e unidade documentadas no inventário
- **THEN** o schema correspondente NÃO DEVE ser aprovado até complementar a matriz

#### Scenario: Campo analítico usado em cálculo
- **WHEN** um campo analítico é relido para cálculo, comparação, ordenação ou agregação
- **THEN** ele DEVE ser promovido para coluna `INTEGER` escalada com escala, unidade e limites documentados

#### Scenario: Campo analítico apenas de apresentação
- **WHEN** um campo analítico serve apenas para apresentação ou metadado
- **THEN** ele DEVE permanecer no payload versionado ou em TEXT canônico, sem coluna escalada

#### Scenario: Exceção de precisão variável sem escala segura
- **WHEN** um campo analítico usado em cálculo tem precisão variável sem escala e regra de arredondamento de negócio documentáveis
- **THEN** a matriz DEVE registrá-lo como exceção em TEXT decimal canônico exato, sem arredondamento silencioso
