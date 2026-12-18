# Spec Delta

## ADDED Requirements

### Requirement: Ramo `/mapa-mental` na árvore de conhecimento

O sistema DEVE expor um ramo `/mapa-mental` somente-leitura na árvore de conhecimento, montado exclusivamente a partir dos mapas mentais em cache. O ramo DEVE conter um nó por ticker com mapa válido, com `meta`, `indice`, agrupamentos, elementos, relações e evidências navegáveis por caminho canônico.

#### Scenario: Ticker com mapa em cache
- **WHEN** a árvore é montada e existe mapa mental em cache para PETR4
- **THEN** `/mapa-mental/PETR4` DEVE existir com `meta`, `indice` e os agrupamentos do mapa

#### Scenario: Ticker sem mapa em cache
- **WHEN** não existe mapa mental em cache para um ticker
- **THEN** esse ticker NÃO DEVE ser exposto no ramo `/mapa-mental`

#### Scenario: Cache corrompido omitido
- **WHEN** o arquivo de mapa de um ticker está corrompido
- **THEN** o ramo desse ticker DEVE ser omitido sem interromper a montagem dos demais ramos da árvore

#### Scenario: Navegação sem efeitos colaterais
- **WHEN** o chat navega em `/mapa-mental`
- **THEN** nenhum mapa DEVE ser gerado, atualizado ou consultado fora do cache local

### Requirement: Conteúdo epistemológico preservado no ramo do mapa

Os nós do ramo `/mapa-mental` DEVEM preservar classificação epistemológica, grau de confiança, materialidade, dimensão temporal, evidências, premissas e relações do mapa. O conteúdo DEVE ser pesquisável pelos campos estruturados nas operações de busca da árvore.

#### Scenario: Elemento classificado e rastreável
- **WHEN** o chat obtém um elemento de `/mapa-mental/<ticker>/...`
- **THEN** o conteúdo DEVE informar classificação, confiança e evidências associadas

#### Scenario: Busca por classificação
- **WHEN** a LLM executa busca determinística em `/mapa-mental`
- **THEN** os campos de título, texto, classificação, categoria e evidências DEVEM ser pesquisáveis

#### Scenario: Orientação contra inferência como fato
- **WHEN** o manifesto ou playbook descreve o ramo `/mapa-mental`
- **THEN** ele DEVE orientar a LLM a distinguir fatos, interpretações, inferências e hipóteses ao responder

### Requirement: Manifesto e descrição anunciam o mapa mental

O manifesto e a descrição da árvore DEVEM anunciar `/mapa-mental` e seus formatos de caminho apenas quando o ramo existir, incluindo o playbook de intenção correspondente. A seção de metadados do manifesto NÃO DEVE pré-injetar metadados de todos os nós do mapa.

#### Scenario: Ramo presente no manifesto
- **WHEN** existe ao menos um mapa em cache
- **THEN** o manifesto DEVE descrever os caminhos canônicos de `/mapa-mental` e o playbook de consulta ao mapa

#### Scenario: Ramo ausente não anunciado
- **WHEN** não existe mapa mental em cache
- **THEN** o manifesto NÃO DEVE citar `/mapa-mental`

#### Scenario: Teto de manifesto preservado
- **WHEN** existe um mapa mental extenso em cache
- **THEN** o manifesto DEVE permanecer dentro do teto de tokens, sem listar todos os nós do mapa na seção de metadados

### Requirement: Assinatura de estado considera o cache do mapa mental

A assinatura de estado usada pelo Chat AI DEVE incluir os arquivos de mapa mental em cache, para que a atualização de um mapa invalide a navegação acumulada e recompute o manifesto.

#### Scenario: Mapa atualizado invalida navegação
- **WHEN** o arquivo de mapa mental de um ticker é criado ou atualizado entre dois turnos
- **THEN** a assinatura de estado DEVE mudar e a navegação acumulada DEVE ser descartada

#### Scenario: Manifesto estável sem mudança
- **WHEN** duas perguntas consecutivas são feitas sem alteração no cache de mapas
- **THEN** o manifesto DEVE permanecer byte-a-byte idêntico
