# Spec Delta

## MODIFIED Requirements

### Requirement: Ramo `/mapa-mental` na árvore de conhecimento

O sistema DEVE expor um ramo `/mapa-mental` somente-leitura na árvore de conhecimento, montado exclusivamente a partir dos mapas mentais da fonte ativa (cache JSON legado antes do cutover; repositório SQLite depois). O ramo DEVE conter um nó por ticker com mapa válido, com `meta`, `indice`, agrupamentos, elementos, relações e evidências navegáveis por caminho canônico.

#### Scenario: Ticker com mapa em cache
- **WHEN** a árvore é montada com a fonte ativa `legacy` e existe mapa mental em cache para PETR4
- **THEN** `/mapa-mental/PETR4` DEVE existir com `meta`, `indice` e os agrupamentos do mapa

#### Scenario: Ticker com mapa após o cutover
- **WHEN** a árvore é montada com a fonte ativa `sqlite` e existe mapa mental persistido para PETR4
- **THEN** `/mapa-mental/PETR4` DEVE existir com `meta`, `indice` e os agrupamentos do mapa

#### Scenario: Ticker sem mapa em cache
- **WHEN** não existe mapa mental persistido para um ticker na fonte ativa
- **THEN** esse ticker NÃO DEVE ser exposto no ramo `/mapa-mental`

#### Scenario: Cache corrompido omitido
- **WHEN** o registro de mapa de um ticker está corrompido na fonte ativa
- **THEN** o ramo desse ticker DEVE ser omitido sem interromper a montagem dos demais ramos da árvore

#### Scenario: Navegação sem efeitos colaterais
- **WHEN** o chat navega em `/mapa-mental`
- **THEN** nenhum mapa DEVE ser gerado, atualizado ou consultado fora da fonte local persistida

### Requirement: Assinatura de estado considera o cache do mapa mental

A assinatura de estado usada pelo Chat AI DEVE incluir tokens determinísticos de estado dos mapas mentais da fonte ativa (caminho e mtime no legado; ticker e hash de conteúdo no SQLite), para que a criação ou atualização de um mapa invalide a navegação acumulada e recompute o manifesto.

#### Scenario: Mapa atualizado invalida navegação
- **WHEN** o arquivo de mapa mental de um ticker é criado ou atualizado entre dois turnos com a fonte ativa `legacy`
- **THEN** a assinatura de estado DEVE mudar e a navegação acumulada DEVE ser descartada

#### Scenario: Mapa atualizado invalida navegação no SQLite
- **WHEN** o mapa mental de um ticker é criado ou atualizado no repositório entre dois turnos com a fonte ativa `sqlite`
- **THEN** a assinatura de estado DEVE mudar e a navegação acumulada DEVE ser descartada

#### Scenario: Manifesto estável sem mudança
- **WHEN** duas perguntas consecutivas são feitas sem alteração nos mapas da fonte ativa
- **THEN** o manifesto DEVE permanecer byte-a-byte idêntico
