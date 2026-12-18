# Spec Delta

## MODIFIED Requirements

### Requirement: Sub-aba Rede de Correlação na Análise Geral

O sistema DEVE adicionar a sub-aba "Rede de Correlação" ao sub-notebook da aba "Análise Geral", posicionada após a sub-aba "Dominância do Pregão", exibindo um grafo dos tickers ativos da watchlist após o filtro global de Fundamentos. A sub-aba DEVE ser atualizada ao ser selecionada.

#### Scenario: Sub-aba presente na Análise Geral

- **WHEN** o usuário navega para a aba "Análise Geral"
- **THEN** o sistema DEVE exibir a sub-aba "Rede de Correlação" no sub-notebook

#### Scenario: Seleção da sub-aba renderiza o grafo

- **WHEN** o usuário seleciona a sub-aba "Rede de Correlação" com tickers ativos e dados já carregados
- **THEN** o sistema DEVE exibir o grafo de correlação/cointegração para os tickers ativos

### Requirement: Uso dos seletores globais de período e amostragem

O painel NÃO DEVE ter seletor de janela próprio. Ele DEVE calcular a rede a partir dos dados já carregados pela análise corrente, conforme os combos globais de período e amostragem, restringindo-se aos tickers ativos da watchlist após o filtro global de Fundamentos. Quando período ou amostragem mudarem com a sub-aba ativa, a rede DEVE ser recalculada.

#### Scenario: Rede usa os dados dos combos globais

- **WHEN** o usuário carrega dados com um determinado período e amostragem e abre a sub-aba "Rede de Correlação"
- **THEN** a rede DEVE ser calculada sobre os dados dessa carga, sem nova leitura de cache nem download

#### Scenario: Mudança de combo recalcula a rede

- **WHEN** a sub-aba "Rede de Correlação" está ativa e o usuário altera o período ou a amostragem
- **THEN** o sistema DEVE recarregar os dados e recalcular a rede automaticamente

#### Scenario: Filtro global restringe a rede

- **WHEN** o filtro global deixa apenas 5 de 20 tickers ativos e a sub-aba "Rede de Correlação" é exibida
- **THEN** a rede DEVE ser calculada somente sobre esses 5 tickers ativos

### Requirement: Gate de densidade por número de observações

O sistema DEVE calcular a correlação apenas quando houver ao menos 30 observações alinhadas entre os tickers e a cointegração apenas quando houver ao menos 40 observações alinhadas. Quando o número de observações for inferior a 30, o painel DEVE exibir o estado vazio. Quando estiver entre 30 e 39, o painel DEVE exibir apenas as arestas de correlação e uma mensagem informando que a cointegração requer no mínimo 40 observações.

#### Scenario: Densidade suficiente para correlação e cointegração

- **WHEN** os tickers ativos têm 40 ou mais observações alinhadas
- **THEN** o sistema DEVE calcular e exibir as arestas de correlação e de cointegração

#### Scenario: Densidade suficiente apenas para correlação

- **WHEN** os tickers têm entre 30 e 39 observações alinhadas
- **THEN** o sistema DEVE exibir apenas as arestas de correlação e uma mensagem informando que a cointegração requer no mínimo 40 observações

#### Scenario: Densidade insuficiente para correlação

- **WHEN** os tickers têm menos de 30 observações alinhadas
- **THEN** o painel DEVE exibir o estado vazio, sem grafo

### Requirement: Reprodutibilidade do layout

O layout do grafo DEVE ser determinístico: o mesmo conjunto de tickers ativos e a mesma grade de observações DEVEM produzir a mesma disposição de nós em execuções repetidas.

#### Scenario: Mesma entrada produz mesmo layout

- **WHEN** o grafo é gerado duas vezes para o mesmo conjunto de tickers ativos e a mesma grade de observações
- **THEN** as posições dos nós DEVEM ser idênticas nas duas execuções

### Requirement: Estado vazio e ausência de dados

Quando não houver tickers ativos, não houver dados carregados para os tickers ativos, ou as observações alinhadas forem insuficientes, o painel DEVE exibir uma mensagem de estado vazio em vez de um grafo vazio ou incorreto.

#### Scenario: Sem tickers selecionados

- **WHEN** a sub-aba é aberta sem tickers ativos (watchlist vazia ou filtro global sem resultados)
- **THEN** o painel DEVE exibir a mensagem de estado vazio

#### Scenario: Sem dados carregados

- **WHEN** os tickers ativos não têm dados na carga corrente
- **THEN** o painel DEVE exibir a mensagem de estado vazio
