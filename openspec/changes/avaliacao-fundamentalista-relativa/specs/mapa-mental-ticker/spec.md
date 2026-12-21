# Spec Delta

## MODIFIED Requirements

### Requirement: Seção determinística de avaliação fundamentalista no Mapa Mental

O Mapa Mental DEVE exibir a seção `## Análise fundamentalista` com dois núcleos independentes, um para Graham e outro para Buffett, quando o perfil ativo for absoluto. A seção DEVE ser derivada do resultado versionado do perfil configurado internamente em `config.json` — com a modalidade simplificada como padrão —, sem participação de IA na pontuação ou na recomendação, e NÃO DEVE alterar o esquema ou o cache do mapa mental gerado por IA. A seção NÃO DEVE exibir identificador ou seletor de perfil ao usuário final e NÃO DEVE misturar resultados ou evolução histórica de perfis diferentes. Quando `GB_RELATIVE_V1` estiver ativo, os dois núcleos DEVEM ser `Qualidade Relativa` e `Preço Relativo`, seguindo o requisito de conteúdo relativo, sem rótulos Graham/Buffett.

#### Scenario: Seção presente no mapa após Análise SWOT
- **WHEN** o ticker possui avaliação fundamentalista persistida e o usuário abre o Mapa Mental
- **THEN** a treeview DEVE conter o nó `Análise fundamentalista` com as folhas `Graham` e `Buffett` como ramos independentes, posicionado após o nó `Análise SWOT`

#### Scenario: Seção disponível na primeira carga do painel
- **WHEN** o painel do Mapa Mental é construído antes do controller e o ticker já possui avaliação fundamentalista persistida no perfil configurado
- **THEN** a seção DEVE aparecer já na primeira carga do ticker, sem depender de nova troca de ticker

#### Scenario: Atualização após novas avaliações
- **WHEN** novas avaliações fundamentalistas são persistidas para o ticker atualmente exibido no Mapa Mental
- **THEN** a seção DEVE ser recarregada/atualizada para o ticker atual sem exigir troca de ticker nem recriação da aba

#### Scenario: Perfil configurado interno sem exibição
- **WHEN** o ticker possui avaliações persistidas em mais de um perfil interno
- **THEN** a seção DEVE usar o perfil configurado internamente como padrão, sem exibir identificador/seletor de perfil e sem misturar históricos

#### Scenario: Seção não depende da IA
- **WHEN** o ticker possui avaliação fundamentalista e a IA não está configurada
- **THEN** a seção DEVE ser exibida e navegável normalmente

#### Scenario: Mapa de IA ausente
- **WHEN** o ticker possui avaliação fundamentalista e não possui mapa mental de IA em cache
- **THEN** a seção DEVE ser exibida sem criar elementos de IA nem alterar o arquivo de mapa

#### Scenario: Cache do mapa de IA preservado
- **WHEN** a seção determinística é atualizada
- **THEN** o arquivo `~/.cache/flowscope/mind-maps/<TICKER>.json` DEVE permanecer inalterado

#### Scenario: Núcleos relativos no perfil relativo
- **WHEN** o perfil ativo é `GB_RELATIVE_V1` e o ticker possui avaliação relativa persistida
- **THEN** a seção DEVE exibir os nós `Qualidade Relativa` e `Preço Relativo` no lugar de `Graham` e `Buffett`, sem exibir identificador ou seletor de perfil

## ADDED Requirements

### Requirement: Conteúdo e evolução da seção relativa no Mapa Mental
No perfil relativo, a seção DEVE exibir Qualidade e Preço Relativos, percentis, cobertura, confiança, universo, data de referência, amostra, indicadores, pesos, exclusões e limitações, com aviso de comparação relativa e sem recomendação absoluta, Graham/Buffett ou mistura de históricos.

#### Scenario: Conteúdo completo relativo
- **WHEN** o usuário seleciona o nó de qualidade ou preço relativo
- **THEN** o painel DEVE exibir classificação, percentil, cobertura, confiança, universo, data, amostra, indicadores, pesos, exclusões e limitações

#### Scenario: Comparação não é recomendação
- **WHEN** a seção relativa é exibida
- **THEN** ela DEVE informar que o resultado é posição relativa aos pares e NÃO DEVE exibir `Oportunidade`, `Evitar` ou os rótulos Graham/Buffett

#### Scenario: Evolução relativa própria
- **WHEN** o ticker possui mais de uma avaliação relativa no histórico
- **THEN** a seção DEVE apresentar a evolução das pontuações, cobertura e confiança a partir do histórico exclusivo do perfil relativo

#### Scenario: Estados sem ranking explicados
- **WHEN** a avaliação relativa está `Fora do universo` ou inconclusiva
- **THEN** a seção DEVE exibir o estado e o motivo, sem percentil, classificação de posição ou recomendação

#### Scenario: Histórico de outros perfis não se mistura
- **WHEN** o ticker possui histórico absoluto e relativo
- **THEN** a seção relativa NÃO DEVE incluir avaliações dos perfis absolutos
