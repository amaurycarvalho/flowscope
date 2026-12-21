# Spec Delta

## ADDED Requirements

### Requirement: Nó Análise técnica no Mapa Mental

O Mapa Mental DEVE exibir o nó `Análise técnica` imediatamente após `Análise fundamentalista`, no mesmo nível hierárquico, derivado exclusivamente do resultado técnico persistido, sem cálculo ou interpretação independente e sem alterar o cache do mapa mental gerado por IA.

#### Scenario: Nó posicionado após Análise fundamentalista
- **WHEN** o ticker possui resultado técnico persistido e o usuário abre o Mapa Mental
- **THEN** a treeview DEVE conter o nó `Análise técnica` imediatamente após `Análise fundamentalista`, no mesmo nível hierárquico

#### Scenario: Mesmo nó nos perfis fundamentalistas
- **WHEN** o perfil fundamentalista ativo é simplificado, completo ou relativo
- **THEN** o nó `Análise técnica` DEVE ser exibido com o mesmo contrato persistido, independentemente do perfil fundamentalista

#### Scenario: Folhas representam movimentos interpretados
- **WHEN** o resultado técnico possui movimento predominante e movimentos secundários relevantes
- **THEN** o nó `Análise técnica` DEVE conter uma folha para cada movimento relevante, sem criar folhas para indicadores isolados

#### Scenario: Conteúdo de cada folha
- **WHEN** o usuário seleciona a folha de um movimento técnico
- **THEN** o painel de detalhes DEVE exibir nome do movimento, descrição, racional do cálculo com evidências, sinal, significado e grau de confiança quando disponível

#### Scenario: Derivação direta do contrato persistido
- **WHEN** a árvore do nó `Análise técnica` é montada
- **THEN** ela DEVE ser derivada diretamente do resultado persistido, sem recalcular indicadores ou reinterpretar o domínio na apresentação

#### Scenario: Ordem das folhas
- **WHEN** há movimento predominante e movimentos secundários
- **THEN** a folha do movimento predominante DEVE vir primeiro, seguida das folhas dos movimentos secundários

### Requirement: Estados sem resultado no Mapa Mental

Quando não houver resultado técnico persistido ou a análise técnica estiver desabilitada, o Mapa Mental NÃO DEVE criar o nó `Análise técnica`. Quando o resultado existir com `insufficient_data`, o nó DEVE informar a ausência de dados suficientes sem inventar movimento ou sinal.

#### Scenario: Sem resultado técnico
- **WHEN** o ticker não possui resultado técnico persistido para a data de referência
- **THEN** o Mapa Mental NÃO DEVE exibir o nó `Análise técnica`

#### Scenario: Análise técnica desabilitada
- **WHEN** `technical_analysis.enabled` é falso
- **THEN** o Mapa Mental NÃO DEVE exibir o nó `Análise técnica`

#### Scenario: Dados insuficientes
- **WHEN** o resultado técnico persistido tem status `insufficient_data`
- **THEN** o nó `Análise técnica` DEVE indicar que não há dados suficientes para avaliação, sem folhas de movimento inventadas

### Requirement: Cópia Markdown inclui a análise técnica

A cópia do mapa em Markdown DEVE incluir a seção determinística `## Análise técnica` quando houver resultado técnico persistido, com a classificação consolidada, o movimento predominante, os movimentos secundários e suas evidências, de forma determinística e sem chamada de IA.

#### Scenario: Cópia inclui seção técnica
- **WHEN** o ticker possui mapa mental ou avaliação fundamentalista e também resultado técnico persistido
- **THEN** o Markdown copiado DEVE conter a seção `## Análise técnica` após a seção de análise fundamentalista

#### Scenario: Cópia apenas da análise técnica
- **WHEN** o ticker possui resultado técnico persistido, mas não possui mapa mental nem avaliação fundamentalista
- **THEN** o botão `Copiar mapa` DEVE permanecer habilitado e copiar a seção determinística de análise técnica

#### Scenario: Cópia técnica sem IA
- **WHEN** o usuário copia o mapa com resultado técnico e a IA não está configurada
- **THEN** a seção técnica DEVE ser copiada integralmente, sem chamada de IA

#### Scenario: Consistência entre as apresentações
- **WHEN** o mesmo ticker é exibido no grid, em `Evolução > Fundamentos` e no Mapa Mental
- **THEN** a classificação consolidada e os movimentos da seção técnica DEVEM corresponder ao mesmo resultado persistido
