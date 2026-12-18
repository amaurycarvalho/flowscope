# Spec Delta

## RENAMED Requirements

- FROM: `### Requirement: Duplo clique na tabela de Fundamentos ativa a evolução`
- TO: `### Requirement: Duplo clique na tabela de Fundamentos abre a Análise do Ticker`

## MODIFIED Requirements

### Requirement: Duplo clique na tabela de Fundamentos abre a Análise do Ticker

O sistema DEVE reagir ao duplo clique em uma linha da tabela da sub-aba "Fundamentos" (aba "Análise Geral") fixando o ticker da linha como ticker apresentado e mudando o foco para a aba "Análise do Ticker", preservando a sub-aba que já estava ativa nessa aba. O duplo clique NÃO DEVE forçar a seleção de "Evolução dos Fundamentos" nem de outra sub-aba específica.

#### Scenario: Duplo clique seleciona ticker e troca de sub-aba

- **WHEN** o usuário dá duplo clique em uma linha da tabela de "Fundamentos", com a sub-aba "Fluxo Financeiro" ativa na Análise do Ticker
- **THEN** o sistema DEVE fixar o ticker da linha e mudar o foco para a aba "Análise do Ticker" mantendo a sub-aba "Fluxo Financeiro" ativa

#### Scenario: Ticker do duplo clique prevalece

- **WHEN** o duplo clique é feito em uma linha cujo ticker difere do ticker selecionado na lista de tickers
- **THEN** o painel da sub-aba já ativa na Análise do Ticker DEVE ser atualizado com o ticker da linha clicada

#### Scenario: Duplo clique sem histórico

- **WHEN** a sub-aba ativa é "Evolução dos Fundamentos" e o ticker da linha clicada não possui observações no cache histórico
- **THEN** o painel de evolução DEVE exibir o estado vazio, sem erro

#### Scenario: Duplo clique preserva a sub-aba ativa da Análise do Ticker

- **WHEN** o usuário está na tabela de Fundamentos e dá duplo clique em uma linha, com a sub-aba "Documentos" ativa na Análise do Ticker
- **THEN** o sistema DEVE mudar o foco para a aba "Análise do Ticker" mantendo "Documentos" ativa

#### Scenario: Sub-aba padrão permanece quando a Análise do Ticker ainda não foi visitada

- **WHEN** o usuário dá duplo clique em uma linha antes de visitar a aba "Análise do Ticker"
- **THEN** o sistema DEVE mudar o foco para a aba "Análise do Ticker" mantendo a sub-aba padrão do notebook, sem selecionar uma sub-aba específica à força

#### Scenario: Duplo clique no título da coluna não ativa a linha

- **WHEN** o usuário dá dois cliques rápidos no título de uma coluna da tabela de Fundamentos
- **THEN** a tabela DEVE apenas aplicar a alternância de ordenação da coluna, sem abrir a aba "Análise do Ticker" nem acionar a linha selecionada
