# Spec Delta

## MODIFIED Requirements

### Requirement: Origem exclusiva do cache histórico

O sistema DEVE construir a evolução do ticker apenas a partir das observações retidas no cache histórico de fundamentos, sem executar qualquer aquisição de rede ao abrir ou atualizar a sub-aba.

#### Scenario: Abertura sem aquisição

- **WHEN** o usuário seleciona a sub-aba "Fundamentos" dentro de "Evolução" com o ticker selecionado
- **THEN** o sistema DEVE montar as séries apenas com as observações do cache histórico, sem consultar Fundamentus, B3, CVM ou qualquer fonte remota

#### Scenario: Apenas observações retidas

- **WHEN** o cache do ticker possui observações dentro da janela de retenção
- **THEN** o sistema DEVE usar somente essas observações, ignorando as expiradas

### Requirement: Leitura do cache histórico fora da thread da interface

O sistema DEVE ler as observações do cache histórico e montar as séries da sub-aba "Fundamentos" dentro de "Evolução" fora da thread da interface, aplicando o resultado por evento na thread do Tk, com estado de carregamento durante a leitura. A origem continua sendo exclusivamente o cache histórico, sem aquisição de rede.

#### Scenario: Seleção com estado de carregamento
- **WHEN** o usuário seleciona a sub-aba "Fundamentos" dentro de "Evolução" com um ticker selecionado
- **THEN** a leitura do cache histórico DEVE ocorrer fora da thread da interface e as séries DEVEM ser aplicadas por evento ao concluir

#### Scenario: Interface responsiva durante a leitura
- **WHEN** a leitura do cache histórico está em andamento
- **THEN** a thread do Tk DEVE continuar processando eventos

#### Scenario: Sem aquisição de rede
- **WHEN** as séries são montadas
- **THEN** nenhuma consulta a Fundamentus, B3, CVM ou outra fonte remota DEVE ser feita

#### Scenario: Leitura obsoleta descartada
- **WHEN** o ticker apresentado muda antes de uma leitura em andamento concluir
- **THEN** o resultado da leitura anterior NÃO DEVE ser aplicado ao novo ticker

### Requirement: Janela de período da amostra

O sistema DEVE restringir as observações exibidas na sub-aba "Fundamentos" dentro de "Evolução" à janela do período selecionado no combobox (30, 60 ou 90 dias corridos), ancorada na data de referência. Quando a janela não contiver nenhuma observação, o sistema DEVE ancorar na observação mais recente disponível no cache, mantendo a mesma largura de período. A origem continua sendo exclusivamente o cache histórico, sem aquisição de rede.

#### Scenario: Período delimita as datas exibidas

- **WHEN** a data de referência é `D`, o período selecionado é "Últimos 30 dias" e o cache do ticker possui observações antes e depois de `D - 30`
- **THEN** o sistema DEVE exibir apenas as observações no intervalo `[D - 30, D]`

#### Scenario: Janela vazia ancora na observação mais recente

- **WHEN** a janela ancorada na data de referência não contém nenhuma observação do ticker, mas o cache possui observações mais antigas
- **THEN** o sistema DEVE ancorar a janela na observação mais recente disponível, preservando a largura do período selecionado

#### Scenario: Sem observações no cache

- **WHEN** o ticker não possui nenhuma observação retida no cache
- **THEN** o sistema DEVE exibir o estado vazio, sem lançar erro e sem acionar aquisição

#### Scenario: Sem aquisição de rede pela janela

- **WHEN** as séries são montadas para qualquer combinação de período e método
- **THEN** nenhuma consulta a Fundamentus, B3, CVM ou outra fonte remota DEVE ser feita

### Requirement: Atualização ao mudar os filtros

O sistema DEVE remontar as séries da sub-aba "Fundamentos" dentro de "Evolução" quando o período ou o método de amostragem mudar, mesmo que não haja dados da B3 carregados, aplicando o resultado na thread da interface e descartando resultados produzidos por uma configuração anterior.

#### Scenario: Mudança de período re-renderiza

- **WHEN** a sub-aba está visível e o usuário altera o combobox de período
- **THEN** o sistema DEVE remontar e redesenhar as séries com a nova janela

#### Scenario: Mudança de método re-renderiza

- **WHEN** a sub-aba está visível e o usuário altera o combobox de amostragem
- **THEN** o sistema DEVE remontar e redesenhar as séries com o novo método

#### Scenario: Mudança sem dados B3 carregados

- **WHEN** não há dados da B3 carregados e o usuário altera período ou método
- **THEN** o painel DEVE ser remontado a partir do cache, sem depender de carga corrente

#### Scenario: Resultado obsoleto descartado

- **WHEN** uma leitura em andamento termina após o período ou o método terem mudado
- **THEN** o resultado da configuração anterior NÃO DEVE ser aplicado ao painel
