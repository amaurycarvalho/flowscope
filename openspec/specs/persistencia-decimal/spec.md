# persistencia-decimal Specification

## Purpose

Define a representação exata de valores decimais na persistência SQLite, com inventário e matriz por campo, conversão centralizada e preservação da precisão usada pelo domínio.

## Requirements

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

### Requirement: Persistência exata em INTEGER escalado

Campos com estratégia INTEGER escalado DEVEM ser convertidos por multiplicação por potência de dez e recuperados como `Decimal` equivalente, sem perda de precisão. Valores que excedam a escala ou o limite de inteiro de 64 bits DEVEM ser rejeitados explicitamente, nunca arredondados ou truncados.

#### Scenario: Ida e volta exata
- **WHEN** um `Decimal` representável na escala definida é gravado e recuperado
- **THEN** o valor recuperado DEVE ser numericamente igual ao original

#### Scenario: Precisão acima da escala
- **WHEN** um valor possui casas decimais além da escala configurada
- **THEN** a conversão DEVE falhar explicitamente, sem arredondamento silencioso

#### Scenario: Overflow de 64 bits
- **WHEN** o valor escalado excede o limite do inteiro de 64 bits do SQLite
- **THEN** a conversão DEVE falhar com overflow em vez de perder precisão

#### Scenario: Comparação e ordenação numérica
- **WHEN** valores do mesmo campo escalado são comparados ou ordenados em SQL
- **THEN** a ordem e a comparação DEVEM corresponder à ordem numérica decimal

### Requirement: Persistência exata em TEXT decimal

Campos com estratégia TEXT DEVEM usar representação decimal canônica, preservando exatamente o valor numérico e admitindo recuperação como `Decimal`. Quando a representação literal da fonte precisar ser preservada, ela DEVE ser distinta do texto canônico e documentada no inventário. `NaN`, infinitos e notação não definida DEVEM ser rejeitados.

#### Scenario: Ida e volta em TEXT
- **WHEN** um valor `Decimal` é gravado como TEXT canônico e recuperado
- **THEN** o valor recuperado DEVE ser numericamente igual ao original

#### Scenario: Representação literal preservada
- **WHEN** o campo exige preservar a grafia original da fonte
- **THEN** a representação literal DEVE permanecer disponível separadamente do valor canônico

#### Scenario: Texto decimal inválido
- **WHEN** o texto não representa um decimal finito válido
- **THEN** a conversão DEVE rejeitá-lo com erro explícito

### Requirement: Escala, unidade e limites documentados

Cada coluna com estratégia decimal DEVE ter escala e unidade de medida documentadas e verificáveis, quando aplicável. Escala e unidade NÃO DEVEM ser confundidas; limites efetivos DEVEM considerar a magnitude real observada nos dados legados antes da definição do schema.

#### Scenario: Registro de escala e unidade
- **WHEN** uma coluna escalada é adicionada ao schema
- **THEN** ela DEVE constar do registro de campos com escala e unidade declaradas

#### Scenario: Mesma unidade em comparações
- **WHEN** duas colunas ou valores são comparados numericamente em SQL
- **THEN** eles DEVEM compartilhar a mesma unidade e escala, ou a conversão explícita DEVE ser documentada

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

### Requirement: Representação híbrida consistente

A estratégia híbrida INTEGER mais TEXT DEVE ser aplicada somente a campos cuja preservação simultânea da representação operacional e original seja justificada no inventário. As duas representações DEVEM ser mantidas consistentes pelo componente central de conversão.

#### Scenario: Consistência do valor híbrido
- **WHEN** um registro é gravado com representação operacional e original
- **THEN** as duas representações DEVEM corresponder ao mesmo valor de domínio

#### Scenario: Inconsistência detectada
- **WHEN** uma verificação encontra divergência entre as duas representações
- **THEN** o registro DEVE ser reportado como inconsistente, sem corrigir silenciosamente os dados

### Requirement: Estratégia REAL justificada na matriz

Campos cujo uso admite aproximação — como retornos, excessos e escores de Performance — PODEM usar a estratégia `REAL` desde que a matriz/inventário registre unidade, fonte, magnitude observada, justificativa de aproximação e política de arredondamento; a matriz DEVE reprovar `REAL` sem justificativa.

#### Scenario: Campo de Performance em REAL
- **WHEN** um retorno, excesso ou observação de Performance é proposto no schema
- **THEN** a matriz DEVE registrá-lo como `REAL` com justificativa de aproximação e unidade documentadas

#### Scenario: REAL sem justificativa
- **WHEN** um campo é proposto como `REAL` sem justificativa na matriz
- **THEN** o schema correspondente NÃO DEVE ser aprovado
