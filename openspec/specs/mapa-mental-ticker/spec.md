# mapa-mental-ticker Specification

## Purpose

Define a geração investigativa, o armazenamento incremental em cache e a apresentação do mapa mental de conhecimento financeiro de um ticker, com rastreabilidade das evidências e atualização disparada por ações explícitas do usuário.

## Requirements

### Requirement: Sub-aba Mapa Mental com toolbar própria

O sistema DEVE oferecer a sub-aba "Mapa Mental" na aba "Análise do Ticker", posicionada imediatamente após "Documentos". A sub-aba DEVE conter uma treeview única com o ticker como raiz, rolagem horizontal, largura automática e um painel lateral somente-leitura com o conteúdo em Markdown do nó selecionado e de todos os descendentes, além de uma toolbar com `Atualizar mapa`, `Copiar mapa` e o seletor/configuração de IA reutilizados de Documentos.

#### Scenario: Sub-aba exibida após Documentos
- **WHEN** o usuário seleciona a aba "Análise do Ticker"
- **THEN** a sub-aba "Mapa Mental" DEVE existir imediatamente após "Documentos"

#### Scenario: Treeview única enraizada no ticker
- **WHEN** o usuário seleciona a sub-aba "Mapa Mental" com um ticker selecionado
- **THEN** o sistema DEVE exibir os nós do mapa sob uma raiz identificada pelo ticker

#### Scenario: Toolbar reutiliza seletor de IA
- **WHEN** o usuário interage com o seletor de modelo ou a configuração de IA na sub-aba "Mapa Mental"
- **THEN** o seletor e o diálogo de configuração DEVEM ser os mesmos utilizados em Documentos

#### Scenario: Detalhes da subárvore em Markdown
- **WHEN** o usuário seleciona um elemento, grupo ou o ticker na treeview
- **THEN** o painel lateral DEVE exibir em Markdown o conteúdo do nó selecionado e de todos os nós e folhas abaixo dele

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

### Requirement: Atualização do mapa por ações explícitas

O mapa DEVE ser gerado ou atualizado pelo botão `Atualizar mapa` e, ao final do botão `Atualizar todos os documentos` da watchlist, para os tickers do lote, somente quando a IA estiver configurada. O botão `Resumir pendentes` e a árvore de Documentos NÃO DEVEM gerar, atualizar ou exibir item de mapa mental.

#### Scenario: Clique em Atualizar mapa com IA ativa
- **WHEN** o usuário clica em `Atualizar mapa` com IA configurada e há fontes elegíveis
- **THEN** o sistema DEVE gerar ou atualizar o mapa em background com indicação de progresso

#### Scenario: Progresso numérico durante a geração
- **WHEN** o usuário acompanha a barra de progresso durante a geração ou atualização de um mapa
- **THEN** o progresso numérico DEVE avançar ao longo das fases, lotes de investigação e consolidação, chegando a 100% ao concluir

#### Scenario: Final de Atualizar todos os documentos com IA ativa
- **WHEN** o lote de `Atualizar todos os documentos` da watchlist termina com IA configurada
- **THEN** o sistema DEVE gerar ou atualizar incrementalmente o mapa mental de cada ticker do lote com fontes elegíveis, reportando progresso e desfecho

#### Scenario: Lote da watchlist sem IA
- **WHEN** `Atualizar todos os documentos` é executado sem IA configurada
- **THEN** a fase de mapas mentais NÃO DEVE ser executada e os caches existentes DEVEM permanecer inalterados

#### Scenario: Falha isolada em ticker do lote
- **WHEN** a atualização do mapa mental falha para um ticker da watchlist
- **THEN** o mapa anterior desse ticker DEVE ser preservado e os demais tickers DEVEM continuar sendo processados

#### Scenario: Cancelamento ou cota esgotada no lote
- **WHEN** o lote é cancelado ou a cota da IA se esgota durante a fase de mapas mentais
- **THEN** a fase DEVE ser interrompida sem sobrescrever os mapas anteriores

#### Scenario: Botão desabilitado sem IA
- **WHEN** a IA não está configurada
- **THEN** o botão `Atualizar mapa` DEVE permanecer desabilitado e o mapa em cache DEVE continuar visível

#### Scenario: Sem vínculo com Resumir pendentes
- **WHEN** o usuário executa `Resumir pendentes` ou navega na árvore de Documentos
- **THEN** nenhum mapa mental DEVE ser gerado ou atualizado e nenhum item "Mapa mental" DEVE ser inserido na árvore de Documentos

#### Scenario: Mudança de IA não altera o cache
- **WHEN** o usuário altera o provedor, modelo ou prompt de IA
- **THEN** o mapa mental em cache NÃO DEVE ser modificado, invalidado ou regenerado automaticamente

### Requirement: Atualização incremental e preservação em falha

A atualização DEVE processar apenas fontes novas ou alteradas quando modelo e versão de prompt forem os mesmos, preservando o conhecimento consolidado anterior. Em caso de falha, cancelamento da execução ou troca de ticker, o mapa em cache anterior DEVE permanecer intacto e resultados obsoletos DEVEM ser descartados.

#### Scenario: Nenhuma fonte alterada
- **WHEN** o usuário clica em `Atualizar mapa` sem fontes novas ou alteradas e com mesmo modelo e prompt
- **THEN** o sistema DEVE informar que o mapa já está atualizado, sem chamar a IA

#### Scenario: Fonte nova é incorporada
- **WHEN** documento ou notícia relevante nova ou alterada é detectada
- **THEN** a atualização DEVE processar apenas as fontes pendentes e consolidá-las com o mapa anterior

#### Scenario: Prompt ou modelo diferente em atualização explícita
- **WHEN** o usuário atualiza explicitamente um mapa cujo `prompt_version` ou modelo difere do cache
- **THEN** todas as fontes elegíveis DEVEM ser reprocessadas com a versão/modelo atuais, sem alteração automática do cache por mudança de configuração

#### Scenario: Falha preserva mapa anterior
- **WHEN** a geração falha após existir um mapa em cache
- **THEN** o mapa anterior DEVE permanecer disponível para navegação e cópia

#### Scenario: Troca de ticker durante execução
- **WHEN** o ticker selecionado muda durante uma atualização em andamento
- **THEN** o resultado da execução do ticker anterior NÃO DEVE sobrescrever o mapa exibido do novo ticker

### Requirement: Cache JSON rastreável do mapa mental

O mapa DEVE ser persistido de forma rastreável com versão de schema, versão de prompt, modelo utilizado, datas de geração/atualização, hashes das fontes processadas, mapa consolidado, relações e evidências. Antes do cutover do domínio `mapa_mental`, a persistência DEVE ser o arquivo `~/.cache/flowscope/mind-maps/<TICKER>.json` gravado de forma atômica; após o cutover, somente o repositório SQLite. A leitura DEVE tolerar ausência ou registro corrompido sem derrubar a aplicação.

#### Scenario: Persistência por ticker
- **WHEN** o mapa é gerado para PETR4 com a fonte ativa `legacy`
- **THEN** o arquivo `~/.cache/flowscope/mind-maps/PETR4.json` DEVE ser gravado de forma atômica

#### Scenario: Persistência por ticker após o cutover
- **WHEN** o mapa é gerado para PETR4 com a fonte ativa `sqlite`
- **THEN** o mapa DEVE ser gravado apenas no repositório SQLite, sem escrever o arquivo JSON legado

#### Scenario: Cache corrompido
- **WHEN** o arquivo de mapa do ticker contém JSON inválido na fonte legada
- **THEN** o sistema DEVE tratar o ticker como sem mapa gerado, registrar aviso e exibir a orientação de geração

#### Scenario: Registro persistido corrompido
- **WHEN** o payload persistido do mapa de um ticker é inválido na fonte SQLite
- **THEN** o sistema DEVE tratar o ticker como sem mapa gerado, registrar aviso e exibir a orientação de geração

### Requirement: Coleta de fontes do ticker

A geração DEVE considerar documentos em cache do ticker e notícias relacionadas ao ticker. Notícias candidatas DEVEM passar por pré-filtro determinístico pelo ticker — usando o índice lexical persistido quando a fonte persistida estiver ativa e a varredura legada como fallback — e por triagem de relevância com IA, cacheada por hash do item; apenas fontes relevantes DEVEM alimentar os analistas. O pré-filtro DEVE preservar a ordem determinística, os tetos atuais de candidatas e a validação exata da menção ao ticker, carregando texto apenas para os candidatos.

#### Scenario: Notícia sem relação com o ticker
- **WHEN** uma notícia em cache não menciona o ticker e a triagem a classifica como irrelevante
- **THEN** ela NÃO DEVE ser incluída no mapa mental do ticker

#### Scenario: Triagem de notícia reutilizada
- **WHEN** uma notícia candidata já foi triada e seu conteúdo não mudou
- **THEN** a triagem anterior DEVE ser reutilizada sem nova chamada de IA

#### Scenario: Sem fontes elegíveis
- **WHEN** o ticker não possui documentos nem notícias relevantes em cache
- **THEN** o sistema DEVE informar a ausência de fontes e não gerar mapa vazio

#### Scenario: Pré-filtro lexical preserva candidatos
- **WHEN** o mapa mental coleta notícias com a fonte persistida e o índice lexical ativos
- **THEN** os candidatos obtidos pelo índice DEVEM manter a ordem do catálogo, respeitar o teto atual e passar pela validação exata de menção ao ticker

#### Scenario: Fallback legado sem índice
- **WHEN** o índice lexical está indisponível ou a fonte ativa é o legado
- **THEN** a coleta DEVE usar a varredura legada pelo ticker sem interromper a geração do mapa mental

### Requirement: Pipeline dos três analistas financeiros

A geração DEVE operar em ciclo investigativo: fontes novas são analisadas pelo Questionador em lotes (perguntas), seguidas pelo Respondedor em lotes de perguntas (respostas fundamentadas em evidências, incluindo investigação cruzada entre fontes) e consolidadas incrementalmente pelo Consolidador. O ciclo DEVE ser limitado por tetos de fontes, perguntas e rodadas para evitar repetição e custo descontrolado. O Consolidador DEVE receber descobertas compactadas e ter orçamento de saída limitado para evitar truncamento; JSON truncado com objetos completos DEVE permitir recuperação parcial antes de uma falha segura.

#### Scenario: Perguntas formuladas por fonte
- **WHEN** uma fonte nova é processada
- **THEN** o Questionador DEVE produzir perguntas específicas e estruturadas sobre fatos, impacto, oportunidades, riscos, relações, contexto, perspectivas e materialidade

#### Scenario: Respostas com evidências e lacunas
- **WHEN** o Respondedor recebe as perguntas
- **THEN** cada resposta DEVE indicar classificação, evidências de origem, grau de confiança e eventuais lacunas ou novas perguntas

#### Scenario: Consolidação incremental
- **WHEN** novas descobertas são incorporadas a um mapa existente
- **THEN** o Consolidador DEVE preservar a evolução do conhecimento, identificar redundâncias, contradições e relações com o conteúdo anterior

#### Scenario: Limite de rodadas
- **WHEN** o ciclo investigativo atinge o teto configurado de rodadas ou perguntas
- **THEN** o sistema DEVE encerrar a investigação e consolidar o conhecimento obtido

#### Scenario: Lote de respostas inválido
- **WHEN** o Respondedor devolve resposta inválida para um lote com mais de uma fonte
- **THEN** o lote DEVE ser dividido recursivamente antes de registrar lacuna

#### Scenario: Consolidação extensa ou truncada
- **WHEN** o Consolidador recebe muitas descobertas e sua resposta é cortada durante uma lista JSON
- **THEN** o sistema DEVE recuperar os objetos completos já emitidos e, se a consolidação continuar inválida, falhar preservando o mapa anterior

#### Scenario: Separação entre fato e inferência
- **WHEN** uma conclusão resulta da combinação de evidências sem estar explícita em uma fonte isolada
- **THEN** ela DEVE ser classificada como inferência analítica, com evidências, raciocínio, premissas, confiança e condições de invalidação

### Requirement: Técnicas causais e estrutura A3 na consolidação

O processo DEVE aplicar RCA, 5 Whys e Ishikawa apenas quando pertinentes a problemas ou acontecimentos, representando causas e consequências como relações explícitas e distinguindo causa comprovada, provável e hipotética. As dimensões do A3 DEVEM orientar contexto, situação atual, desvios, causas, objetivos, iniciativas, acompanhamento e aprendizado sem exigir ramo próprio.

#### Scenario: Investigação causal de deterioração
- **WHEN** uma descoberta indica deterioração de margem, endividamento ou resultado inesperado
- **THEN** o processo DEVE investigar sintomas, causas imediatas, contribuintes e fundamentais, registrando evidências e incertezas

#### Scenario: Causalidade não presumida
- **WHEN** houver correlação ou sequência temporal sem evidência suficiente de causalidade
- **THEN** a relação NÃO DEVE ser tratada como causa confirmada

#### Scenario: A3 integrado ao mapa
- **WHEN** o Consolidador organizar objetivos, iniciativas, resultados e indicadores acompanháveis
- **THEN** essas informações DEVEM integrar os agrupamentos e relações do mapa, sem criar ramo A3 obrigatório

### Requirement: Estrutura e rastreabilidade do mapa mental

O mapa DEVE conter um nó raiz no ticker e os agrupamentos Empresa e contexto, Fatos relevantes, Fatos acessórios, Oportunidades, Riscos e ameaças, Relações com entidades, Questões em aberto, Perspectivas futuras e Análise SWOT. Cada elemento relevante DEVE preservar classificação epistemológica, materialidade, dimensão temporal, evidências e relações transversais quando existirem.

#### Scenario: Agrupamentos padronizados
- **WHEN** o mapa consolidado é exibido
- **THEN** os agrupamentos previstos DEVEM estar disponíveis sob o ticker, ainda que algum deles esteja vazio

#### Scenario: Relação transversal entre agrupamentos
- **WHEN** um mesmo fato se relaciona com risco, entidade reguladora e questão em aberto
- **THEN** o mapa DEVE expressar essas conexões com origem, destino, natureza, sentido, evidências e grau de certeza

#### Scenario: Elemento sem evidência rastreável
- **WHEN** um elemento relevante do mapa não possui fonte ou inferência rastreável
- **THEN** ele DEVE ser descartado ou marcado explicitamente como hipótese sem confirmação

#### Scenario: Distinção visual e navegação
- **WHEN** o mapa é exibido na treeview
- **THEN** fatos, interpretações, hipóteses, riscos e oportunidades DEVEM ser distinguíveis e os agrupamentos DEVEM poder ser expandidos e recolhidos

### Requirement: Folhas e conteúdo Markdown dos detalhes

Na treeview, `Descrição`, `Premissas`, `Evidências` e `Conexões` NÃO DEVEM ser nós ou folhas separados; eles DEVEM compor o conteúdo Markdown da folha do elemento associado. Elementos DEVEM ser folhas sob seu agrupamento.

#### Scenario: Elemento como folha
- **WHEN** o mapa é exibido na treeview
- **THEN** cada elemento DEVE aparecer como folha do seu agrupamento, sem filhos `Descrição`, `Premissas`, `Evidências` ou `Conexões`

#### Scenario: Conteúdo do elemento em Markdown
- **WHEN** o usuário seleciona a folha de um elemento
- **THEN** o painel de detalhes DEVE exibir o Markdown desse elemento com Descrição, Premissas, Evidências e Conexões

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
- **THEN** o Markdown copiado DEVE conter o mapa e a seção `## Análise fundamentalista` com seus dois núcleos

#### Scenario: Cópia apenas da avaliação fundamentalista
- **WHEN** o ticker possui avaliação fundamentalista, mas não possui mapa mental de IA
- **THEN** o botão `Copiar mapa` DEVE ficar habilitado e copiar a seção determinística de avaliação fundamentalista

#### Scenario: Cópia determinística sem IA
- **WHEN** o usuário copia o mapa com avaliação fundamentalista e a IA não está configurada
- **THEN** a seção determinística DEVE ser copiada integralmente, sem chamada de IA

### Requirement: Seção determinística de avaliação fundamentalista no Mapa Mental

O Mapa Mental DEVE exibir a seção `## Análise fundamentalista` com dois núcleos independentes, um para Graham e outro para Buffett. A seção DEVE ser derivada do resultado versionado do perfil configurado internamente em `config.json` — com a modalidade simplificada como padrão —, sem participação de IA na pontuação ou na recomendação, e NÃO DEVE alterar o esquema ou o cache do mapa mental gerado por IA. A seção NÃO DEVE exibir identificador ou seletor de perfil ao usuário final e NÃO DEVE misturar resultados ou evolução histórica de perfis diferentes.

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
- **WHEN** o ticker possui avaliação fundamentalista e não possui mapa mental de IA persistido
- **THEN** a seção DEVE ser exibida sem criar elementos de IA nem alterar o registro persistido do mapa

#### Scenario: Cache do mapa de IA preservado
- **WHEN** a seção determinística é atualizada
- **THEN** o registro persistido do mapa mental de IA na fonte ativa DEVE permanecer inalterado

### Requirement: Conteúdo de cada núcleo da avaliação fundamentalista

Cada núcleo DEVE apresentar descrição permanente da filosofia, recomendação atual com confiança/motivo curto, pontuações, classificações e coberturas de Qualidade e Preço, critérios relevantes e reprovados, evidências e fontes, bloqueios e riscos, pendências essenciais, aproximações declaradas, dados ausentes, não aplicáveis, limitações, interpretação da recomendação, data de referência e evolução histórica do perfil configurado. O núcleo DEVE distinguir `Inconclusivo` de reprovação e `N/A` de nota zero, sem exibir identificador de perfil ao usuário final.

#### Scenario: Conteúdo completo do núcleo Graham
- **WHEN** o usuário seleciona o nó `Graham`
- **THEN** o painel de detalhes DEVE exibir os campos exigidos do núcleo Graham, incluindo recomendação com confiança, dimensões com cobertura, critérios por estado, evidências, bloqueios, pendências essenciais, aproximações, limitações e histórico, sem identificador de perfil

#### Scenario: Conteúdo completo do núcleo Buffett
- **WHEN** o usuário seleciona o nó `Buffett`
- **THEN** o painel de detalhes DEVE exibir os campos exigidos do núcleo Buffett, com recomendação independente da de Graham

#### Scenario: Aproximações e pendências essenciais visíveis
- **WHEN** o núcleo usa proxy de valuation, condição corrente, NAV parcial ou possui risco essencial pendente
- **THEN** o painel DEVE destacar a aproximação/pendência e informar seu efeito na confiança e na recomendação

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

Cada núcleo DEVE apresentar a evolução histórica das recomendações, confiança e dimensões a partir do histórico append-only do perfil configurado, registrando data, recomendação anterior, nova recomendação, causa identificada da mudança e motivo de inconclusão quando aplicável, sem exibir identificador de perfil. A evolução NÃO DEVE ser inferida apenas do estado atual, NÃO DEVE sobrescrever avaliações anteriores e NÃO DEVE comparar linhas de perfis diferentes.

#### Scenario: Mudança de recomendação
- **WHEN** o histórico do perfil do ticker contém duas avaliações com recomendação diferente para Graham
- **THEN** o núcleo Graham DEVE exibir data, recomendação anterior, nova recomendação e causa registrada da mudança, mantendo o perfil identificado

#### Scenario: Histórico preservado após nova execução
- **WHEN** uma nova avaliação é executada para o ticker no mesmo perfil
- **THEN** a evolução exibida DEVE incluir as avaliações anteriores preservadas, sem substituí-las silenciosamente

#### Scenario: Históricos de perfis não se misturam
- **WHEN** o ticker possui histórico no perfil simplificado e no perfil completo
- **THEN** a evolução exibida na seção do perfil ativo NÃO DEVE incluir execuções do outro perfil

#### Scenario: Sem histórico anterior
- **WHEN** existe apenas uma avaliação para o ticker
- **THEN** o núcleo DEVE indicar que não há mudanças anteriores registradas, sem criar evolução fictícia
