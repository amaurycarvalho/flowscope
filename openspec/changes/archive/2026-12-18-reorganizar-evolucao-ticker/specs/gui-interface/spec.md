# Spec Delta

## RENAMED Requirements

- FROM: `### Requirement: Sub-aba Evolução dos Fundamentos`
- TO: `### Requirement: Sub-aba Fundamentos em Evolução`

- FROM: `### Requirement: OrientationPanel da sub-aba Evolução dos Fundamentos`
- TO: `### Requirement: OrientationPanel da sub-aba Fundamentos em Evolução`

## MODIFIED Requirements

### Requirement: Navegação por notebook de abas

O sistema DEVE substituir o seletor de visualização por RadioButtons por um ttk.Notebook principal com duas abas: "Análise Geral" e "Análise do Ticker". A aba "Análise Geral" DEVE conter um sub-notebook com as abas implementadas, iniciando por "Fundamentos" e "VWAP". A aba "Análise do Ticker" DEVE conter um sub-notebook com a sub-aba "Evolução" como primeira opção, seguida de "Documentos" e "Mapa Mental"; "Evolução" DEVE conter um sub-notebook próprio com "Fundamentos", "Dominância", "Amplitude de Preço" e "Fluxo Financeiro".

#### Scenario: Navegação entre abas principais
- **WHEN** o usuário clica na aba "Análise Geral"
- **THEN** o sistema DEVE exibir o sub-notebook com a sub-aba "Fundamentos" como primeira opção

#### Scenario: Navegação para análise de ticker
- **WHEN** o usuário clica na aba "Análise do Ticker"
- **THEN** o sistema DEVE exibir o sub-notebook com "Evolução" como primeira sub-aba, seguida de "Documentos" e "Mapa Mental"

### Requirement: OrientationPanel para conteúdo explicativo

O sistema DEVE exibir um OrientationPanel na barra lateral direita contendo título e texto explicativo fixo associado à sub-aba ativa. Cada sub-aba DEVE ter seu próprio conteúdo explicativo composto por (objetivo, pergunta respondida, indicadores envolvidos, como interpretá-lo), nesta ordem. O texto explicativo DEVE suportar formatação rica nativa: cabeçalhos de seção (Objetivo, Responde a pergunta, Indicadores envolvidos, Como interpretar) em **negrito** e perguntas em itálico. O método `set_content(title, body)` DEVE aceitar `body` como uma lista de tuplas `(str, str)` onde o segundo elemento é o nome da tag de formatação.

#### Scenario: OrientationPanel atualizado ao trocar sub-aba
- **WHEN** o usuário seleciona a sub-aba "VWAP"
- **THEN** o OrientationPanel DEVE exibir o título "VWAP — Volume Weighted Average Price" e o texto explicativo correspondente, contendo os campos Objetivo, Responde a pergunta, Indicadores envolvidos e Como interpretar, nesta ordem

#### Scenario: OrientationPanel da sub-aba VWAP contém a pergunta
- **WHEN** o usuário seleciona a sub-aba "VWAP"
- **THEN** o texto do OrientationPanel DEVE conter "Responde a pergunta: _Quem está acima do preço justo e quem está abaixo?_"

#### Scenario: OrientationPanel da sub-aba Quadrantes contém a pergunta
- **WHEN** o usuário seleciona a sub-aba "Quadrantes"
- **THEN** o texto do OrientationPanel DEVE conter "Responde a pergunta: _Quem dominou o fechamento?_"

#### Scenario: OrientationPanel da sub-aba Dominância do Pregão contém a pergunta
- **WHEN** o usuário seleciona a sub-aba "Dominância do Pregão"
- **THEN** o texto do OrientationPanel DEVE conter "Responde a pergunta: _Quem venceu a disputa diária pelo preço?_"

#### Scenario: OrientationPanel da sub-aba Evolução da Dominância contém a pergunta
- **WHEN** o usuário seleciona a sub-aba "Dominância" dentro de "Evolução"
- **THEN** o texto do OrientationPanel DEVE conter "Responde a pergunta: _Quem venceu a disputa diária pelo preço?_"

#### Scenario: OrientationPanel da sub-aba Amplitude de Preço contém a pergunta
- **WHEN** o usuário seleciona a sub-aba "Amplitude de Preço" dentro de "Evolução"
- **THEN** o texto do OrientationPanel DEVE conter "Responde a pergunta" seguido da pergunta sobre movimento direcional e evolução do fechamento

#### Scenario: OrientationPanel da sub-aba Fluxo Financeiro contém a pergunta atualizada
- **WHEN** o usuário seleciona a sub-aba "Fluxo Financeiro" dentro de "Evolução"
- **THEN** o texto do OrientationPanel DEVE conter "Responde a pergunta: _O movimento de hoje foi sustentado por fluxo financeiro?_"

#### Scenario: OrientationPanel da sub-aba Fluxo Financeiro contém indicadores atualizados
- **WHEN** o usuário seleciona a sub-aba "Fluxo Financeiro" dentro de "Evolução"
- **THEN** o texto do OrientationPanel DEVE conter "Daily Money Flow (DMF)" e "Money Flow Volume acumulado"

#### Scenario: OrientationPanel da sub-aba Participação Institucional contém a pergunta
- **WHEN** o usuário seleciona a sub-aba "Participação Institucional"
- **THEN** o texto do OrientationPanel DEVE conter "Responde a pergunta: _Quem parece estar negociando? Grandes participantes ou varejo?_"

#### Scenario: OrientationPanel da sub-aba Eficiência do Movimento contém a pergunta
- **WHEN** o usuário seleciona a sub-aba "Eficiência do Movimento"
- **THEN** o texto do OrientationPanel DEVE conter "Responde a pergunta: _O mercado caminhou com convicção ou apenas oscilou?_"

#### Scenario: OrientationPanel da sub-aba Resumo Geral contém a pergunta
- **WHEN** o usuário seleciona a sub-aba "Resumo Geral"
- **THEN** o texto do OrientationPanel DEVE conter "Responde a pergunta: _O que realmente aconteceu neste ativo?_"

#### Scenario: OrientationPanel exibe texto com formatação
- **WHEN** o usuário seleciona a sub-aba "VWAP"
- **THEN** o OrientationPanel DEVE exibir "Objetivo:" em **negrito**, a pergunta em itálico, e os demais textos sem formatação especial

#### Scenario: set_content aceita lista de tuplas
- **WHEN** o sistema chama `set_content("Título", [("Objetivo: ", "bold"), ("texto plano", "")])`
- **THEN** o OrientationPanel DEVE exibir "Objetivo:" em negrito e "texto plano" sem formatação

### Requirement: Sub-aba Fundamentos em Evolução

A sub-aba "Fundamentos", contida na sub-aba "Evolução" da aba "Análise do Ticker", DEVE ser ativa e selecionável, exibindo o painel de evolução dos fundamentos do ticker selecionado no lugar de um placeholder de texto.

#### Scenario: Sub-aba disponível na Análise do Ticker

- **WHEN** o usuário navega para "Análise do Ticker" e abre "Evolução"
- **THEN** a sub-aba "Fundamentos" DEVE estar ativa e selecionável

#### Scenario: Painel exibido na sub-aba

- **WHEN** o usuário seleciona a sub-aba "Fundamentos" em "Evolução"
- **THEN** o sistema DEVE exibir o painel de evolução dos fundamentos, e não um placeholder de texto

### Requirement: Duplo clique na tabela de Fundamentos abre a Análise do Ticker

O sistema DEVE reagir ao duplo clique em uma linha da tabela da sub-aba "Fundamentos" (aba "Análise Geral") fixando o ticker da linha como ticker apresentado e mudando o foco para a aba "Análise do Ticker", preservando a sub-aba que já estava ativa nessa aba. O duplo clique NÃO DEVE forçar a seleção de "Evolução → Fundamentos" nem de outra sub-aba específica.

#### Scenario: Duplo clique seleciona ticker e troca de sub-aba

- **WHEN** o usuário dá duplo clique em uma linha da tabela de "Fundamentos", com a sub-aba "Fluxo Financeiro" ativa dentro de "Evolução" na Análise do Ticker
- **THEN** o sistema DEVE fixar o ticker da linha e mudar o foco para a aba "Análise do Ticker" mantendo "Evolução → Fluxo Financeiro" ativa

#### Scenario: Ticker do duplo clique prevalece

- **WHEN** o duplo clique é feito em uma linha cujo ticker difere do ticker selecionado na lista de tickers
- **THEN** o painel da sub-aba já ativa na Análise do Ticker DEVE ser atualizado com o ticker da linha clicada

#### Scenario: Duplo clique sem histórico

- **WHEN** a sub-aba ativa é "Evolução → Fundamentos" e o ticker da linha clicada não possui observações no cache histórico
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

### Requirement: Preenchimento preguiçoso e independente da carga B3

A sub-aba "Fundamentos" de "Evolução" DEVE ser preenchida somente quando selecionada e DEVE funcionar apenas com o cache histórico, mesmo quando não houver dados da B3 carregados na sessão corrente.

#### Scenario: Preenchimento ao selecionar a sub-aba

- **WHEN** o usuário seleciona a sub-aba "Fundamentos" em "Evolução"
- **THEN** o sistema DEVE montar e exibir a evolução naquele momento

#### Scenario: Sem dados B3 carregados

- **WHEN** não há dados da B3 carregados e o ticker possui observações no cache histórico
- **THEN** o sistema DEVE exibir a evolução normalmente, sem depender de dados da B3

#### Scenario: Sem preenchimento fora da sub-aba

- **WHEN** a sub-aba ativa não é "Evolução → Fundamentos"
- **THEN** o sistema NÃO DEVE montar o painel de evolução

### Requirement: OrientationPanel da sub-aba Fundamentos em Evolução

O OrientationPanel DEVE exibir conteúdo explicativo da sub-aba "Fundamentos" em "Evolução", composto por objetivo, pergunta respondida, indicadores envolvidos e como interpretar, no mesmo padrão das demais sub-abas. O campo **Indicadores envolvidos** DEVE descrever os oito campos exibidos, incluindo `Shorts%`, e o campo **Como interpretar** DEVE mencionar que o painel mostra oito mini-gráficos (small multiples) e que o `Shorts%` representa a magnitude relativa da aposta baixista.

#### Scenario: Conteúdo explicativo ao selecionar a sub-aba

- **WHEN** o usuário seleciona a sub-aba "Fundamentos" em "Evolução"
- **THEN** o OrientationPanel DEVE exibir o título e o texto explicativo da sub-aba, com as seções no padrão existente

#### Scenario: Indicadores envolvidos descrevem os oito campos

- **WHEN** o OrientationPanel da sub-aba "Fundamentos" em "Evolução" é exibido
- **THEN** o campo "Indicadores envolvidos" DEVE mencionar Cotação, VP (VP/Cota), P/VP, Dividend Yield, Último dividendo, Nº de cotistas, Nº de cotas e `Shorts%`

#### Scenario: Como interpretar menciona os oito mini-gráficos

- **WHEN** o OrientationPanel da sub-aba "Fundamentos" em "Evolução" é exibido
- **THEN** o campo "Como interpretar" DEVE mencionar que o painel exibe oito mini-gráficos e DEVE explicar o `Shorts%` como a magnitude relativa da aposta baixista

### Requirement: Sub-aba Fluxo Financeiro ativa com painel visual

O sistema DEVE ativar a sub-aba "Fluxo Financeiro" dentro de "Evolução" (removendo-a do conjunto de abas desabilitadas) e exibir o `FinancialFlowPanel` no lugar do placeholder `tk.Text`.

#### Scenario: Fluxo Financeiro selecionável
- **WHEN** o usuário navega para a aba "Análise do Ticker" e abre "Evolução"
- **THEN** a sub-aba "Fluxo Financeiro" DEVE estar ativa e selecionável

#### Scenario: FinancialFlowPanel exibido na sub-aba
- **WHEN** o usuário seleciona a sub-aba "Fluxo Financeiro" em "Evolução"
- **THEN** o sistema DEVE exibir o `FinancialFlowPanel` com gauge, barra empilhada e classificação

## ADDED Requirements

### Requirement: Sub-aba Evolução e ordem das sub-abas da Análise do Ticker

A aba "Análise do Ticker" DEVE exibir um sub-notebook de primeiro nível com as sub-abas, nesta ordem: "Evolução", "Documentos" e "Mapa Mental". A sub-aba "Evolução" DEVE conter um sub-notebook interno com as sub-abas, nesta ordem: "Fundamentos", "Dominância", "Amplitude de Preço" e "Fluxo Financeiro". Somente sub-abas com painel implementado DEVEM ser renderizadas.

#### Scenario: Evolução é a primeira sub-aba
- **WHEN** a aba "Análise do Ticker" é construída
- **THEN** "Evolução" DEVE ser a primeira sub-aba do sub-notebook de primeiro nível

#### Scenario: Documentos e Mapa Mental permanecem no primeiro nível
- **WHEN** a aba "Análise do Ticker" é construída
- **THEN** "Documentos" e "Mapa Mental" DEVEM aparecer após "Evolução", nesta ordem

#### Scenario: Ordem das sub-abas internas de Evolução
- **WHEN** a sub-aba "Evolução" é selecionada
- **THEN** as sub-abas internas DEVEM aparecer na ordem "Fundamentos", "Dominância", "Amplitude de Preço" e "Fluxo Financeiro"

#### Scenario: Sub-abas sem painel não são exibidas
- **WHEN** o usuário navega para "Análise do Ticker"
- **THEN** as sub-abas "Participação Institucional", "Eficiência do Movimento" e "Resumo Geral" NÃO DEVEM estar presentes em nenhum nível do notebook

### Requirement: Resolução da sub-aba interna ativa em Evolução

Quando a sub-aba "Evolução" estiver selecionada, o sistema DEVE tratar a sub-aba interna selecionada como a aba ativa para painel, orientação, atualização, troca de ticker e estado do botão de cópia. Selecionar "Evolução" ou trocar sua sub-aba interna DEVE atualizar o conteúdo ativo como uma troca de sub-aba.

#### Scenario: Seleção de Evolução usa a sub-aba interna ativa
- **WHEN** o usuário seleciona "Evolução" e a sub-aba interna ativa é "Dominância"
- **THEN** o sistema DEVE atualizar e exibir o painel de dominância e o OrientationPanel correspondente

#### Scenario: Troca interna atualiza orientação e painel
- **WHEN** o usuário está em "Evolução → Fundamentos" e seleciona "Fluxo Financeiro"
- **THEN** o sistema DEVE atualizar o painel e o OrientationPanel para "Fluxo Financeiro", mantendo "Evolução" como sub-aba de primeiro nível

#### Scenario: Atualização de dados na aba interna ativa
- **WHEN** dados são carregados ou período/amostragem mudam com "Fluxo Financeiro" ativo em "Evolução"
- **THEN** o painel correspondente DEVE ser atualizado, sem atualizar painéis de outras sub-abas internas

#### Scenario: Cópia pela aba interna ativa
- **WHEN** o usuário aciona a cópia global com "Evolução → Fluxo Financeiro" ativa
- **THEN** o sistema DEVE copiar os dados do ticker conforme o painel interno ativo e sincronizar o botão de cópia com o estado dessa sub-aba

#### Scenario: Estado do botão de cópia em abas com tratamento próprio
- **WHEN** o usuário aciona a cópia global em "Análise do Ticker → Documentos" ou "Análise do Ticker → Mapa Mental"
- **THEN** o tratamento específico existente para essas sub-abas DEVE ser preservado

### Requirement: Restauração e compatibilidade das preferências de sub-aba

O sistema DEVE persistir a sub-aba ativa e restaurá-la ao reabrir a aplicação, considerando a hierarquia de três níveis de "Análise do Ticker". Valores antigos persistidos DEVEM ser mapeados para a nova hierarquia: "Evolução dos Fundamentos" para "Evolução → Fundamentos", "Evolução da Dominância" para "Evolução → Dominância", "Amplitude de Preço" para "Evolução → Amplitude de Preço" e "Fluxo Financeiro" para "Evolução → Fluxo Financeiro".

#### Scenario: Restauração de aba interna em Evolução
- **WHEN** o usuário fecha a aplicação com "Evolução → Fluxo Financeiro" ativa e a reabre
- **THEN** o sistema DEVE restaurar "Análise do Ticker", "Evolução" e "Fluxo Financeiro" como abas ativas

#### Scenario: Restauração de sub-aba de primeiro nível
- **WHEN** o usuário fecha a aplicação com "Análise do Ticker → Documentos" ativa e a reabre
- **THEN** o sistema DEVE restaurar "Análise do Ticker" e "Documentos" como abas ativas

#### Scenario: Compatibilidade com nomes antigos
- **WHEN** as preferências persistidas contêm "Evolução dos Fundamentos" ou "Evolução da Dominância"
- **THEN** o sistema DEVE restaurar, respectivamente, "Evolução → Fundamentos" ou "Evolução → Dominância"

#### Scenario: Compatibilidade com sub-abas movidas
- **WHEN** as preferências persistidas contêm "Amplitude de Preço" ou "Fluxo Financeiro" como sub-aba da Análise do Ticker
- **THEN** o sistema DEVE restaurar "Evolução" com a sub-aba interna correspondente

#### Scenario: Preferência antiga inexistente não gera erro
- **WHEN** a preferência persistida aponta para uma sub-aba que não existe mais
- **THEN** o sistema DEVE manter a restauração das abas existentes sem lançar erro na interface
