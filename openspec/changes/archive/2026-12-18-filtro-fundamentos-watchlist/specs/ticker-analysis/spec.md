# Spec Delta

## MODIFIED Requirements

### Requirement: Seleção de ticker via tabela de Fundamentos

O sistema DEVE derivar o ticker analisado na aba "Análise do Ticker" da linha selecionada na tabela da sub-aba "Fundamentos" (aba "Análise Geral"). A seleção da tabela DEVE ser a única fonte do ticker para todas as sub-abas de indicadores e para a cópia CSV da "Análise do Ticker".

Quando houver dados de fundamentos, o sistema DEVE selecionar automaticamente a primeira linha visível da tabela; quando não houver dados ou o filtro global não deixar linhas visíveis, NÃO DEVE haver linha selecionada. Se o filtro global esconder a linha do ticker atual, o ticker analisado DEVE ser preservado; ao limpar o filtro, a linha DEVE ser reselecionada se o ticker continuar nos dados. Se o ticker atual deixar de existir nos dados, o sistema DEVE adotar a primeira linha visível ou ficar sem ticker analisado se não houver linha visível.

#### Scenario: Linha selecionada define o ticker analisado

- **WHEN** o usuário seleciona a linha do ticker VALE3 na tabela de Fundamentos e navega para "Análise do Ticker"
- **THEN** todas as sub-abas de indicadores DEVEM exibir dados de VALE3

#### Scenario: Seleção inicial automática

- **WHEN** a análise fundamentalista conclui com dados para PETR4, VALE3 e ITUB4 e nenhuma linha está selecionada
- **THEN** o sistema DEVE selecionar automaticamente a primeira linha visível (PETR4) e usá-la como ticker analisado

#### Scenario: Sem dados não há ticker analisado

- **WHEN** não há dados de fundamentos carregados
- **THEN** a tabela NÃO DEVE ter linha selecionada e as sub-abas da "Análise do Ticker" NÃO DEVEM exibir indicadores de nenhum ticker

#### Scenario: Seleção desvinculada da TickerList

- **WHEN** o usuário altera a seleção visual na TickerList sem alterar a linha selecionada na tabela de Fundamentos
- **THEN** o ticker analisado nas sub-abas da "Análise do Ticker" DEVE permanecer o da tabela de Fundamentos

#### Scenario: Duplo-clique seleciona e navega

- **WHEN** o usuário dá duplo-clique em uma linha visível da tabela de Fundamentos
- **THEN** o sistema DEVE selecionar o ticker da linha e navegar para "Análise do Ticker" na sub-aba "Evolução dos Fundamentos"

#### Scenario: Seleção preservada após recarga

- **WHEN** os dados de fundamentos são recarregados e o ticker antes selecionado continua presente e visível na tabela
- **THEN** a linha desse ticker DEVE permanecer selecionada e continuar sendo o ticker analisado

#### Scenario: Filtro esconde a linha do ticker atual

- **WHEN** o filtro global de Fundamentos deixa de exibir a linha do ticker atualmente selecionado
- **THEN** a linha desse ticker deixa de estar selecionada na tabela, mas o ticker DEVE continuar sendo o ticker analisado nas sub-abas da "Análise do Ticker"

#### Scenario: Limpeza do filtro restaura a seleção

- **WHEN** o filtro global é removido e o ticker analisado continua presente nos dados
- **THEN** a linha desse ticker DEVE voltar a ser selecionada na tabela de Fundamentos

#### Scenario: Filtro sem resultados preserva o ticker analisado

- **WHEN** o filtro global não deixa nenhuma linha visível na tabela de Fundamentos e existe um ticker analisado corrente
- **THEN** a tabela NÃO DEVE ter linha selecionada e o ticker analisado DEVE permanecer o mesmo nas sub-abas da "Análise do Ticker"

#### Scenario: Ticker atual ausente nos novos dados

- **WHEN** os dados de fundamentos são recarregados sem o ticker atualmente analisado
- **THEN** o sistema DEVE selecionar a primeira linha visível como novo ticker analisado, ou ficar sem ticker analisado se não houver linha visível
