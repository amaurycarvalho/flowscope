# performance-index-panel Specification

## Purpose

Sub-aba da "Análise Geral" que compara o retorno acumulado de cada ticker com o do seu índice de referência, exibindo o excesso de retorno em pontos percentuais e sinalizando quando um evento societário suspeito pode distorcer a comparação.

## Requirements

### Requirement: Sub-aba Performance na Análise Geral

O sistema DEVE adicionar a sub-aba "Performance" ao sub-notebook da aba "Análise Geral", posicionada entre "Dominância do Pregão" e "Rede de Correlação". A sub-aba DEVE ser atualizada ao ser selecionada e DEVE usar os tickers ativos definidos pelo filtro global da watchlist.

#### Scenario: Sub-aba presente na Análise Geral
- **WHEN** o usuário navega para a aba "Análise Geral"
- **THEN** o sistema DEVE exibir a sub-aba "Performance" entre "Dominância do Pregão" e "Rede de Correlação"

#### Scenario: Seleção da sub-aba renderiza o gráfico
- **WHEN** o usuário seleciona a sub-aba "Performance" com tickers ativos e dados já carregados
- **THEN** o sistema DEVE exibir o gráfico de excesso de retorno para os tickers elegíveis dentre os tickers ativos

### Requirement: Gráfico de barras de excesso de retorno

O sistema DEVE exibir uma barra por ticker elegível, com o eixo Y em pontos percentuais do excesso de retorno (`retorno do ticker − retorno do índice`). O zero DEVE representar o índice; barras positivas indicam desempenho acima do índice e negativas, abaixo.

#### Scenario: Ticker acima do índice
- **WHEN** o retorno do ticker supera o retorno do índice no período
- **THEN** a barra correspondente DEVE ser positiva, acima da linha do zero

#### Scenario: Ticker abaixo do índice
- **WHEN** o retorno do ticker fica abaixo do retorno do índice no período
- **THEN** a barra correspondente DEVE ser negativa, abaixo da linha do zero

#### Scenario: Hover com os retornos
- **WHEN** o usuário posiciona o mouse sobre a barra de um ticker
- **THEN** o painel DEVE exibir o retorno do ticker, o retorno do índice e o excesso em pontos percentuais

### Requirement: Filtro de exibição acima/abaixo da linha na Performance

A sub-aba Performance DEVE exibir um combobox read-only de exibição com `Todos`, `Acima da linha` e `Abaixo da linha` (default `Todos`). O filtro local DEVE ser aplicado após o filtro global da watchlist e após a elegibilidade do benchmark selecionado, classificando pelo sinal do excesso de retorno (`excess_pp`): acima quando > 0, abaixo quando < 0; em 0 aparece apenas em `Todos`. O filtro NÃO DEVE alterar o cálculo, o benchmark, o filtro global da watchlist nem outras sub-abas.

#### Scenario: Filtro Acima da linha exibe apenas tickers acima do índice
- **WHEN** há um ticker com excesso positivo e outro com excesso negativo e o usuário seleciona `Acima da linha`
- **THEN** o gráfico DEVE exibir apenas o ticker com excesso positivo

#### Scenario: Filtro Abaixo da linha exibe apenas tickers abaixo do índice
- **WHEN** há um ticker com excesso positivo e outro com excesso negativo e o usuário seleciona `Abaixo da linha`
- **THEN** o gráfico DEVE exibir apenas o ticker com excesso negativo

#### Scenario: Ticker com excesso zero aparece apenas em Todos
- **WHEN** o excesso de retorno de um ticker é exatamente 0 p.p.
- **THEN** esse ticker DEVE aparecer apenas com o filtro `Todos`, e NÃO DEVE aparecer em `Acima da linha` nem em `Abaixo da linha`

#### Scenario: Filtro aplicado após a elegibilidade do benchmark
- **WHEN** o filtro `Acima da linha` está selecionado e existem tickers não elegíveis ao benchmark (ETF, BDR ou tipo desconhecido)
- **THEN** os tickers não elegíveis NÃO DEVEM aparecer, mesmo que tenham excesso positivo na fonte

#### Scenario: Troca de benchmark mantém o filtro de exibição
- **WHEN** o usuário está com um filtro de exibição selecionado e troca o benchmark
- **THEN** o filtro de exibição DEVE ser mantido e reaplicado aos tickers elegíveis do novo benchmark

#### Scenario: Filtro é independente das demais sub-abas e do Listbox
- **WHEN** o usuário altera o filtro de exibição da sub-aba Performance
- **THEN** o benchmark selecionado, o filtro global da watchlist, a seleção visual do Listbox e o filtro da sub-aba VWAP NÃO DEVEM ser alterados

#### Scenario: Seleção do filtro preservada em atualizações
- **WHEN** os dados são recalculados ou a sub-aba é atualizada com um filtro selecionado
- **THEN** o filtro selecionado DEVE ser mantido e reaplicado aos novos resultados, com default `Todos` na primeira exibição

### Requirement: Estado vazio do filtro de exibição da Performance

Quando o filtro de exibição da Performance não deixar nenhum ticker, o painel DEVE manter o combobox ativo e exibir a mensagem específica da direção: `Nenhum ticker acima da linha.` ou `Nenhum ticker abaixo da linha.`, distinta das mensagens de ausência de dados e de benchmark indisponível.

#### Scenario: Sem tickers acima da linha
- **WHEN** o filtro `Acima da linha` está selecionado e nenhum ticker elegível tem excesso positivo
- **THEN** o painel DEVE exibir `Nenhum ticker acima da linha.` e manter o combobox ativo

#### Scenario: Sem tickers abaixo da linha
- **WHEN** o filtro `Abaixo da linha` está selecionado e nenhum ticker elegível tem excesso negativo
- **THEN** o painel DEVE exibir `Nenhum ticker abaixo da linha.` e manter o combobox ativo

### Requirement: Seleção do benchmark e elegibilidade por tipo de ativo

O combobox de benchmark DEVE oferecer IFIX quando houver ao menos um FII entre os tickers ativos e IBOV e IDIV quando houver ao menos uma ação. O default DEVE ser IFIX para o primeiro ticker ativo FII e IBOV para o primeiro ticker ativo ação. As opções e o default DEVEM ser derivados dos tickers ativos após o filtro global e recalculados quando o filtro mudar.

#### Scenario: Watchlist só com FIIs
- **WHEN** os tickers ativos são todos FIIs
- **THEN** o combobox DEVE oferecer apenas IFIX

#### Scenario: Watchlist só com ações
- **WHEN** os tickers ativos são todos ações
- **THEN** o combobox DEVE oferecer IBOV e IDIV, sem IFIX

#### Scenario: Default pelo primeiro ticker
- **WHEN** o primeiro ticker ativo é um FII
- **THEN** o benchmark inicial DEVE ser IFIX

#### Scenario: Default para ação
- **WHEN** o primeiro ticker ativo é uma ação
- **THEN** o benchmark inicial DEVE ser IBOV

#### Scenario: Filtro global restringe benchmarks disponíveis
- **WHEN** o filtro global deixa apenas FIIs ativos
- **THEN** o combobox de benchmark DEVE oferecer apenas IFIX e usar IFIX como default

#### Scenario: Filtro global sem tickers elegíveis
- **WHEN** o filtro global não deixa nenhum ticker FII ou ação ativo
- **THEN** o combobox de benchmark DEVE ficar desabilitado e o painel DEVE exibir estado vazio sem barras

### Requirement: Elegibilidade dos tickers por benchmark

Apenas tickers do tipo correspondente ao benchmark DEVEM entrar no gráfico: FII no IFIX; ação no IBOV ou IDIV. ETF, BDR e tickers de tipo desconhecido NÃO DEVEM entrar no gráfico.

#### Scenario: IFIX exibe apenas FIIs
- **WHEN** o benchmark selecionado é IFIX
- **THEN** apenas tickers ativos do tipo FII DEVEM ser exibidos

#### Scenario: IBOV e IDIV exibem apenas ações
- **WHEN** o benchmark selecionado é IBOV ou IDIV
- **THEN** apenas tickers ativos do tipo ação DEVEM ser exibidos

#### Scenario: Tipos não elegíveis ficam fora
- **WHEN** os tickers ativos contêm ETF, BDR ou ticker de tipo desconhecido
- **THEN** esses tickers NÃO DEVEM aparecer no gráfico

### Requirement: Base de retorno por benchmark

O retorno do ticker DEVE usar a mesma base do benchmark: preço para IBOV; total para IFIX e IDIV. O retorno do índice DEVE ser calculado pela variação de fechamento no mesmo intervalo. O ticker e o índice DEVEM ser comparados nas mesmas datas.

#### Scenario: IBOV compara retorno de preço
- **WHEN** o benchmark selecionado é IBOV
- **THEN** o retorno do ticker DEVE ser calculado apenas pela variação de preço, sem proventos

#### Scenario: IFIX compara retorno total
- **WHEN** o benchmark selecionado é IFIX
- **THEN** o retorno do ticker DEVE incluir rendimentos reinvestidos

#### Scenario: IDIV compara retorno total
- **WHEN** o benchmark selecionado é IDIV
- **THEN** o retorno do ticker DEVE incluir dividendos e JCP reinvestidos

#### Scenario: Datas alinhadas
- **WHEN** o ticker e o índice têm observações em datas diferentes
- **THEN** o cálculo DEVE usar apenas as datas comuns, com o mesmo início e fim para os dois

### Requirement: Proventos no retorno total

No retorno total, o provento DEVE ser incorporado no primeiro pregão amostrado igual ou posterior à data ex, reinvestido ao fechamento desse pregão. A data ex DEVE ser derivada do próximo dia útil após a data-com informada pela fonte. A convenção e a aproximação DEVEM ser documentadas.

#### Scenario: Provento dentro do período
- **WHEN** há um provento com data ex dentro do período do retorno total
- **THEN** o valor DEVE ser incorporado ao retorno do ticker na primeira observação igual ou posterior à data ex

#### Scenario: Período sem provento
- **WHEN** não há provento no período
- **THEN** o retorno total DEVE coincidir com o retorno de preço, salvo eventos societários

### Requirement: Respeito aos combos globais de período e amostragem

O painel NÃO DEVE ter seletor de período ou amostragem próprio. O cálculo DEVE usar a carga corrente, conforme os combos globais. Ao alterar período ou amostragem com a sub-aba ativa, o gráfico DEVE ser recalculado.

#### Scenario: Período e amostragem da carga
- **WHEN** o usuário carrega dados com um período e uma amostragem e abre a sub-aba
- **THEN** o gráfico DEVE refletir essa janela e essa amostragem

#### Scenario: Mudança de combo recalcula
- **WHEN** a sub-aba está ativa e o usuário altera o período ou a amostragem
- **THEN** o sistema DEVE recarregar os dados e recalcular o gráfico

### Requirement: Cache pré-calculado dos resultados

O sistema DEVE manter um cache pré-calculado dos resultados, identificado por versão de schema, índice, data de referência, período, amostragem, conjunto ordenado de tickers e base de retorno. Resultados com a mesma chave DEVEM ser reutilizados sem recálculo.

#### Scenario: Mesma entrada reutiliza o cache
- **WHEN** o usuário reabre a sub-aba com os mesmos parâmetros da última execução
- **THEN** o sistema DEVE reutilizar o resultado em cache, sem recalcular

#### Scenario: Mudança de parâmetro invalida
- **WHEN** o período, a amostragem, o índice ou o conjunto de tickers muda
- **THEN** o sistema DEVE recalcular e atualizar o cache

### Requirement: Limitação de eventos societários e aviso

O sistema NÃO DEVE ajustar preços para split, grupamento, desdobramento ou bonificação. A limitação DEVE ser documentada na orientação da sub-aba. Quando o sistema detectar um evento suspeito, DEVE avisar que o retorno pode estar distorcido, sem alterar o valor calculado.

#### Scenario: Evento suspeito sinalizado
- **WHEN** a variação de um ticker num intervalo é compatível com split, grupamento ou bonificação
- **THEN** o painel DEVE sinalizar o ticker com aviso de possível distorção

#### Scenario: Limitação documentada
- **WHEN** o usuário abre a sub-aba
- **THEN** a orientação DEVE informar que eventos societários não são ajustados

#### Scenario: Aviso não corrige o retorno
- **WHEN** um evento suspeito é sinalizado
- **THEN** o valor exibido DEVE permanecer o retorno calculado, sem correção automática

### Requirement: Estado vazio e ausência de dados

Quando não houver tickers elegíveis, dados carregados ou ao menos duas observações alinhadas, o painel DEVE exibir uma mensagem de estado vazio. Quando a série do índice não estiver disponível, o painel DEVE informar que o benchmark está indisponível.

#### Scenario: Sem tickers elegíveis
- **WHEN** a sub-aba é aberta sem tickers do tipo do benchmark
- **THEN** o painel DEVE exibir a mensagem de estado vazio

#### Scenario: Observações insuficientes
- **WHEN** um ticker tem menos de duas observações alinhadas com o índice
- **THEN** o ticker NÃO DEVE ser exibido no gráfico

#### Scenario: Série do índice indisponível
- **WHEN** a série do benchmark não pôde ser obtida
- **THEN** o painel DEVE informar que o benchmark está indisponível, sem exibir barras inválidas

### Requirement: Barra de ferramentas padrão (paridade com o VWAP)

O painel DEVE usar a mesma barra de ferramentas da sub-aba VWAP (`ToolbarBR`), com Início, Voltar, Avançar, Mover, Ampliar, Salvar e "Copiar Gráfico". O botão "Copiar Gráfico" DEVE copiar a figura para a área de transferência como imagem.

#### Scenario: Controles disponíveis
- **WHEN** o painel é exibido
- **THEN** a barra de ferramentas DEVE oferecer os mesmos controles da sub-aba VWAP

#### Scenario: Copiar a figura
- **WHEN** o usuário aciona "Copiar Gráfico"
- **THEN** a figura DEVE ser copiada para a área de transferência como imagem

### Requirement: Orientação da sub-aba

O OrientationPanel DEVE exibir o conteúdo da sub-aba "Performance" com objetivo, pergunta respondida, indicadores envolvidos, como interpretar, a limitação de eventos societários, a menção ao filtro global da watchlist e a menção ao filtro de exibição acima/abaixo da linha baseado no excesso de retorno em relação ao índice.

#### Scenario: Conteúdo da orientação
- **WHEN** o usuário seleciona a sub-aba "Performance"
- **THEN** o OrientationPanel DEVE exibir o título e o texto explicativo da sub-aba

#### Scenario: Orientação descreve o filtro de exibição
- **WHEN** o usuário seleciona a sub-aba "Performance"
- **THEN** o OrientationPanel DEVE mencionar o combobox `Todos`/`Acima da linha`/`Abaixo da linha` e explicar que o critério é o sinal do excesso de retorno em relação ao benchmark

#### Scenario: Orientação descreve o filtro global
- **WHEN** o usuário seleciona a sub-aba "Performance"
- **THEN** o OrientationPanel DEVE mencionar que os tickers ativos vêm do filtro global da watchlist e que os benchmarks são derivados desses tickers

### Requirement: Snapshot estável dos resultados de Performance

O sistema DEVE persistir, após cada cálculo de Performance, um snapshot auto-descritivo com versão de schema, origem, data de referência, período, amostragem, base de retorno, instante e payload por benchmark. Antes do cutover reside em `~/.cache/flowscope/performance/latest.json`; após o cutover, somente no SQLite, sem dual-write; escrita atômica e leitura tolerante a ausência, corrupção e schema divergente.

#### Scenario: Snapshot gravado após cálculo da GUI

- **WHEN** o job de Performance da GUI conclui o cálculo de um benchmark
- **THEN** o snapshot DEVE ser gravado com o contexto da carga e o payload calculado na fonte ativa

#### Scenario: Snapshot gravado após atualização headless

- **WHEN** `flowscope atualizar performance` conclui o cálculo
- **THEN** o snapshot DEVE ser gravado com a watchlist, a data resolvida, o período e a amostragem usados na fonte ativa

#### Scenario: Snapshot expõe o contexto do cálculo

- **WHEN** o snapshot é lido por chat, CLI ou MCP
- **THEN** ele DEVE conter `ref_date`, `period_days`, `sampling_method`, `cached_at` e a base de retorno, para que o consumidor descreva corretamente o período e a convenção

#### Scenario: Snapshot corrompido é tratado como ausência

- **WHEN** o snapshot não é válido ou não contém um objeto de resultado
- **THEN** o sistema DEVE tratar o snapshot como ausente, registrar o problema e não falhar a navegação

#### Scenario: Schema divergente é tratado como ausência

- **WHEN** o snapshot tem versão de schema diferente da suportada
- **THEN** o sistema DEVE ignorá-lo, registrar o problema e não misturar resultados de schemas distintos

#### Scenario: Snapshot SQLite substitui o arquivo após o cutover

- **WHEN** o domínio `performance` está com a fonte ativa SQLite e um cálculo é concluído
- **THEN** o snapshot DEVE ser gravado apenas no repositório SQLite e `latest.json` NÃO DEVE ser lido nem escrito como fonte de verdade

### Requirement: Cálculo headless da Performance

O sistema DEVE calcular a Performance sem interface gráfica a partir da watchlist persistida e da data de referência resolvida, usando a configuração headless padrão (30 dias, Fibonacci). O cálculo DEVE reutilizar dados de mercado e a classificação fundamentalista em cache, gravar o cache por chave e o snapshot, e isolar a falha de um benchmark sem derrubar os demais.

#### Scenario: Cálculo sem abrir a GUI

- **WHEN** a watchlist está persistida e a data de referência pode ser resolvida
- **THEN** o cálculo DEVE produzir os resultados dos benchmarks elegíveis sem exigir interface gráfica

#### Scenario: Classificação usa fundamentação e fallback

- **WHEN** a classificação fundamentalista resolve FII ou ação
- **THEN** os tickers DEVEM ser elegíveis ao benchmark correspondente; sem classificação confiável, DEVEM ficar fora com registro em log

#### Scenario: Nenhum benchmark elegível

- **WHEN** nenhum ticker da watchlist é FII ou ação
- **THEN** o cálculo DEVE concluir sem benchmarks, gravar o snapshot com a configuração e registrar o motivo

#### Scenario: Índice indisponível

- **WHEN** a série do índice de um benchmark não está disponível
- **THEN** o resultado daquele benchmark DEVE registrar `index_available` falso, sem impedir os demais benchmarks

#### Scenario: Falha de um benchmark é isolada

- **WHEN** o cálculo de um benchmark levanta uma exceção inesperada
- **THEN** os demais benchmarks DEVEM continuar e o benchmark com falha DEVE ser registrado como indisponível

### Requirement: Consistência entre GUI e headless

O sistema DEVE produzir o payload e o snapshot da Performance pela mesma regra de montagem na GUI e no headless, de modo que uma mesma configuração gere o mesmo resultado observável e o snapshot reflita o cálculo mais recente, independentemente da superfície.

#### Scenario: Mesma configuração, mesmo resultado

- **WHEN** GUI e headless calculam a Performance com a mesma data, período, amostragem, tickers e base
- **THEN** os resultados observáveis DEVEM ser equivalentes

#### Scenario: Snapshot reflete o cálculo mais recente

- **WHEN** a GUI ou o headless conclui um novo cálculo
- **THEN** o snapshot DEVE ser substituído de forma atômica pelo resultado mais recente

### Requirement: Cache pré-calculado de Performance em SQLite

O cache pré-calculado identificado por versão de schema, índice, data de referência, período, amostragem, conjunto ordenado de tickers e base de retorno DEVE ser persistido em SQLite após o cutover, indexado pela identidade lógica versionada, reutilizado sem recálculo e rejeitado quando a chave ou o schema divergirem.

#### Scenario: Reutilização pela chave lógica
- **WHEN** o cálculo de um benchmark é solicitado com parâmetros já persistidos e schema compatível
- **THEN** o resultado DEVE ser obtido do SQLite sem recalcular

#### Scenario: Mudança de parâmetro invalida o cache
- **WHEN** período, amostragem, índice, tickers ou base de retorno mudam
- **THEN** a chave lógica DEVE ser diferente e o resultado DEVE ser recalculado

#### Scenario: Registro corrompido ou ausente
- **WHEN** o registro do cache de Performance está ausente ou inválido
- **THEN** ele DEVE ser tratado como ausência de cache, registrado em log e recalculado

### Requirement: Valores aproximados de Performance em REAL

Retornos, excessos, pontuações e observações de Performance DEVEM ser persistidos em colunas numéricas (`REAL` para valores aproximados admitidos pela matriz decimal), sem conversão para `TEXT` ou string, preservando sem recálculo os valores calculados.

#### Scenario: Retorno e excesso persistidos como número
- **WHEN** um resultado de Performance com retorno, retorno do índice e excesso é persistido e lido
- **THEN** os valores DEVEM ser recuperados como números equivalentes aos calculados, sem perda de conversão para texto

#### Scenario: Classificação decimal obrigatória
- **WHEN** um campo numérico de Performance é adicionado ao schema
- **THEN** ele DEVE constar da matriz decimal com estratégia `REAL` justificada e unidade documentadas

### Requirement: Gate de fonte ativa e equivalência de Performance

A Performance DEVE selecionar o cache/snapshot legado ou o repositório SQLite pela fonte ativa do domínio `performance`, com importação idempotente, validação de equivalência e cutover próprios, sem dual-write; todos os consumidores (GUI, headless, chat, CLI, exportação e MCP) DEVEM usar a fonte ativa.

#### Scenario: Consumidores após o cutover
- **WHEN** a fonte ativa de `performance` é SQLite e GUI, CLI, chat, exportação ou MCP lêem o snapshot ou o cache
- **THEN** todos DEVEM usar o repositório gateado, sem instanciar o store JSON legado

#### Scenario: Validação reprovada bloqueia cutover
- **WHEN** a equivalência entre performance legada e SQLite reprova
- **THEN** o cutover NÃO DEVE ser ativado e a fonte legada DEVE permanecer ativa

#### Scenario: Equivalência compara snapshot e cache
- **WHEN** a equivalência do domínio é executada
- **THEN** ela DEVE comparar chaves, contexto do snapshot, benchmarks, tickers, retornos, excessos, observações, flags de indisponibilidade e eventos suspeitos entre legado e banco
