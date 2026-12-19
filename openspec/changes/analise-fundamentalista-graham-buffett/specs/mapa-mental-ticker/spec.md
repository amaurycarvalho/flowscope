## MODIFIED Requirements

### Requirement: Estado vazio com orientação de geração

Quando não houver mapa mental em cache para o ticker, a treeview DEVE exibir uma orientação textual informando como gerar o mapa pelo botão `Atualizar mapa` quando a IA estiver ativa. Quando houver avaliação fundamentalista determinística para o ticker, a seção de avaliação fundamentalista DEVE ser exibida mesmo sem mapa em cache, coexistindo com a orientação de geração do mapa.

#### Scenario: Ticker sem mapa em cache
- **WHEN** o usuário seleciona a sub-aba "Mapa Mental" para um ticker sem arquivo de mapa em cache e sem avaliação fundamentalista
- **THEN** a treeview DEVE exibir instrução de como gerar o mapa

#### Scenario: Troca de ticker recarrega apenas o cache
- **WHEN** o ticker selecionado muda na sub-aba "Mapa Mental"
- **THEN** o sistema DEVE descartar a visualização anterior e carregar o mapa em cache do novo ticker sem gerar conteúdo

#### Scenario: Avaliação fundamentalista disponível sem mapa de IA
- **WHEN** o ticker não possui mapa mental de IA em cache, mas possui avaliação fundamentalista determinística
- **THEN** a sub-aba DEVE exibir a seção de avaliação fundamentalista e a orientação de geração do mapa sem exigir IA

#### Scenario: Sem mapa e sem avaliação
- **WHEN** o ticker não possui mapa mental nem avaliação fundamentalista em cache
- **THEN** a sub-aba DEVE exibir apenas a orientação de geração do mapa, sem criar seção vazia de avaliação

### Requirement: Cópia do mapa em Markdown

O botão `Copiar mapa` DEVE copiar a representação Markdown hierárquica do mapa em cache, incluindo agrupamentos, elementos, classificações, relações e referências de evidência, e DEVE incluir a seção determinística de avaliação fundamentalista quando existir. A cópia DEVE ser determinística, sem chamada de IA, e permanecer desabilitada somente quando não houver mapa nem avaliação fundamentalista.

#### Scenario: Cópia com mapa em cache
- **WHEN** o usuário clica em `Copiar mapa` com mapa disponível
- **THEN** o conteúdo Markdown do mapa DEVE ser colocado na área de transferência

#### Scenario: Cópia sem mapa
- **WHEN** o ticker não possui mapa em cache nem avaliação fundamentalista
- **THEN** o botão `Copiar mapa` DEVE permanecer desabilitado

#### Scenario: Cópia inclui avaliação fundamentalista
- **WHEN** o ticker possui mapa mental e avaliação fundamentalista
- **THEN** o Markdown copiado DEVE conter o mapa e a seção `## Avaliação fundamentalista — Graham & Buffett` com seus dois núcleos

#### Scenario: Cópia apenas da avaliação fundamentalista
- **WHEN** o ticker possui avaliação fundamentalista, mas não possui mapa mental de IA
- **THEN** o botão `Copiar mapa` DEVE ficar habilitado e copiar a seção determinística de avaliação fundamentalista

#### Scenario: Cópia determinística sem IA
- **WHEN** o usuário copia o mapa com avaliação fundamentalista e a IA não está configurada
- **THEN** a seção determinística DEVE ser copiada integralmente, sem chamada de IA

## ADDED Requirements

### Requirement: Seção determinística de avaliação fundamentalista no Mapa Mental

O Mapa Mental DEVE exibir a seção `## Avaliação fundamentalista — Graham & Buffett` com dois núcleos independentes, um para Graham e outro para Buffett. A seção DEVE ser derivada do resultado versionado da análise fundamentalista, sem participação de IA na pontuação ou na recomendação, e NÃO DEVE alterar o esquema ou o cache do mapa mental gerado por IA.

#### Scenario: Seção presente no topo do mapa
- **WHEN** o ticker possui avaliação fundamentalista e o usuário abre o Mapa Mental
- **THEN** a treeview DEVE conter a seção `Avaliação fundamentalista — Graham & Buffett` com os núcleos `Graham` e `Buffett` como ramos independentes

#### Scenario: Seção não depende da IA
- **WHEN** o ticker possui avaliação fundamentalista e a IA não está configurada
- **THEN** a seção DEVE ser exibida e navegável normalmente

#### Scenario: Mapa de IA ausente
- **WHEN** o ticker possui avaliação fundamentalista e não possui mapa mental de IA em cache
- **THEN** a seção DEVE ser exibida sem criar elementos de IA nem alterar o arquivo de mapa

#### Scenario: Cache do mapa de IA preservado
- **WHEN** a seção determinística é atualizada
- **THEN** o arquivo `~/.cache/flowscope/mind-maps/<TICKER>.json` DEVE permanecer inalterado

### Requirement: Conteúdo de cada núcleo da avaliação fundamentalista

Cada núcleo DEVE apresentar descrição permanente da filosofia, recomendação atual, pontuações e classificações de Qualidade e Preço, critérios relevantes, evidências e fontes, bloqueios e riscos, cobertura dos critérios, dados ausentes, limitações, interpretação da recomendação e evolução histórica. O núcleo DEVE distinguir `Inconclusivo` de reprovação e `N/A` de nota zero.

#### Scenario: Conteúdo completo do núcleo Graham
- **WHEN** o usuário seleciona o nó `Graham`
- **THEN** o painel de detalhes DEVE exibir os campos exigidos do núcleo Graham, incluindo recomendação, dimensões, critérios, evidências, bloqueios, cobertura, limitações e histórico

#### Scenario: Conteúdo completo do núcleo Buffett
- **WHEN** o usuário seleciona o nó `Buffett`
- **THEN** o painel de detalhes DEVE exibir os campos exigidos do núcleo Buffett, com recomendação independente da de Graham

#### Scenario: Recomendação inconclusiva explicada
- **WHEN** a recomendação de um núcleo é `Inconclusivo`
- **THEN** o painel DEVE explicar quais dados ou critérios impediram a conclusão e listar as limitações e os dados ausentes

#### Scenario: Critérios não aplicáveis e sem dados diferenciados
- **WHEN** um núcleo possui critérios não aplicáveis e critérios sem dados
- **THEN** o painel DEVE apresentá-los em grupos distintos, sem apresentar critério sem dados como reprovado

#### Scenario: Bloqueios destacados
- **WHEN** existe bloqueio que afeta a recomendação de um núcleo
- **THEN** o painel DEVE exibir o bloqueio, sua evidência e seu efeito na recomendação, sem ocultá-lo pela pontuação alta

### Requirement: Relações da avaliação fundamentalista com os nós do Mapa Mental

Quando houver relação fundamentada, os núcleos da avaliação fundamentalista DEVEM conectar-se aos demais nós do Mapa Mental, incluindo resultados financeiros, dividendos e distribuições, endividamento, valuation, notícias, fatos relevantes, riscos, gestão e ativos ou participações. As conexões DEVEM preservar origem, evidência e rastreabilidade, sem transformar hipótese ou inferência em fato comprovado.

#### Scenario: Relação com evidência do mapa
- **WHEN** um critério da avaliação usa uma evidência associada a um elemento do mapa mental
- **THEN** o núcleo DEVE exibir a conexão com o elemento de origem e a referência da evidência

#### Scenario: Avaliação sem mapa de IA
- **WHEN** o ticker não possui mapa mental de IA e a avaliação fundamentalista existe
- **THEN** as conexões DEVEM limitar-se às evidências e fontes disponíveis na própria avaliação, sem criar nós inexistentes

#### Scenario: Natureza epistemológica preservada
- **WHEN** uma conexão aponta para elemento classificado como inferência ou hipótese
- **THEN** a apresentação DEVE manter essa classificação e NÃO DEVE descrevê-la como fato comprovado

#### Scenario: Evidência contraditória
- **WHEN** a avaliação e um elemento do mapa apresentam evidências contraditórias
- **THEN** a seção DEVE registrar a contradição e seu efeito na cobertura ou no bloqueio, sem escolher silenciosamente uma das versões

### Requirement: Evolução histórica na seção de avaliação fundamentalista

Cada núcleo DEVE apresentar a evolução histórica das recomendações e dimensões a partir do histórico append-only, registrando data, recomendação anterior, nova recomendação e causa identificada da mudança. A evolução NÃO DEVE ser inferida apenas do estado atual nem sobrescrever avaliações anteriores.

#### Scenario: Mudança de recomendação
- **WHEN** o histórico do ticker contém duas avaliações com recomendação diferente para Graham
- **THEN** o núcleo Graham DEVE exibir data, recomendação anterior, nova recomendação e causa registrada da mudança

#### Scenario: Histórico preservado após nova execução
- **WHEN** uma nova avaliação é executada para o ticker
- **THEN** a evolução exibida DEVE incluir as avaliações anteriores preservadas, sem substituí-las silenciosamente

#### Scenario: Sem histórico anterior
- **WHEN** existe apenas uma avaliação para o ticker
- **THEN** o núcleo DEVE indicar que não há mudanças anteriores registradas, sem criar evolução fictícia
