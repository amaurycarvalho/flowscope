## Purpose

Ingerir dados de negociação da B3: download two-step dos arquivos consolidados, janela temporal amostrada, cache local, parsing do CSV e download das carteiras teóricas de índices.

## Requirements

### Requirement: Download de arquivos consolidados via API B3 two-step
O sistema DEVE baixar arquivos TradeInformationConsolidated da B3 usando o fluxo two-step: (1) GET para `api/download/requestname?fileName=...&date=...` obtendo token, (2) GET para `api/download/?token=` para download efetivo do CSV.

#### Scenario: Download bem-sucedido de um arquivo
- **WHEN** o sistema solicita o arquivo da data `2026-06-25` com nome `TradeInformationConsolidated`
- **THEN** o CSV correspondente DEVE ser baixado e salvo no diretório de cache local

#### Scenario: Data sem arquivo disponível
- **WHEN** a API B3 retorna erro para uma data solicitada (ex: feriado, fim de semana)
- **THEN** o sistema DEVE registrar o erro e continuar com as demais datas da janela, não interrompendo o processamento

### Requirement: Janela temporal com offsets de Fibonacci

O sistema DEVE calcular as datas de download usando offsets de Fibonacci a partir da data de referência, **parametrizável por período e método de amostragem configurados pelo usuário**. A configuração padrão (período=30, método=Fibonacci) mantém o comportamento atual: d-1, d-2, d-3, d-5, d-8, d-13, d-21. Outras combinações de período e método produzem diferentes conjuntos de datas conforme definido no capability `sampling-strategy`.

#### Scenario: Cálculo da janela a partir de uma data de referência (configuração padrão)
- **WHEN** a data de referência é `2026-06-26` (sexta-feira), período=30 e amostragem=Fibonacci
- **THEN** as datas calculadas DEVEM ser: 2026-06-25, 2026-06-24, 2026-06-23, 2026-06-22, 2026-06-18, 2026-06-15, 2026-06-05 (considerando apenas dias úteis)

#### Scenario: Cálculo com período=60 e Fibonacci
- **WHEN** a data de referência é `2026-06-26`, período=60 e amostragem=Fibonacci
- **THEN** as datas DEVEM incluir também d-34 e d-55 em relação à data de referência (além dos 7 offsets padrão)

#### Scenario: Data calculada cai em fim de semana
- **WHEN** um offset produz uma data que é sábado ou domingo
- **THEN** o sistema DEVE avançar para a próxima data até encontrar um dia útil (segunda a sexta), sem recalcular os demais offsets

### Requirement: Dia não útil não é requisitado

A janela de datas de amostragem DEVE conter apenas dias úteis da B3 (excluindo fins de semana e feriados nacionais). O sistema NÃO DEVE requisitar o arquivo de negociação de um dia não útil e, caso uma resposta de ausência seja retornada para um dia não útil, ela DEVE ser tratada como ausência de pregão, sem registro de erro. A definição de dia útil DEVE vir do calendário dinâmico da capability `calendario-feriados`, com fallback somente-fim-de-semana quando não houver cache nem ANBIMA.

#### Scenario: Feriado excluído da janela
- **WHEN** a data de referência atravessa um feriado nacional
- **THEN** o feriado NÃO DEVE constar da janela de datas amostradas

#### Scenario: Ausência em dia não útil não é erro
- **WHEN** um arquivo de negociação é solicitado para um dia não útil e o serviço sinaliza ausência
- **THEN** o sistema DEVE tratar como ausência de pregão, sem warning de erro de download

#### Scenario: Feriado descoberto no cache ou na ANBIMA
- **WHEN** o calendário do ano está disponível no cache ou foi obtido da ANBIMA
- **THEN** o sistema usa esse calendário para decidir se a data é dia útil
- **THEN** não consulta a B3 para um feriado ausente da lista estática antiga

#### Scenario: Calendário indisponível não bloqueia a carga
- **WHEN** não há cache do ano e a ANBIMA falha
- **THEN** o sistema trata apenas sábado e domingo como não úteis
- **THEN** a carga principal continua normalmente

### Requirement: Cache-only para períodos acima de 30 dias

O sistema DEVE, quando o período selecionado for maior que 30 dias, utilizar apenas dados disponíveis localmente (cache legado antes do cutover ou dados persistidos em SQLite após o cutover) para todas as datas, sem realizar requisições HTTP à B3.

#### Scenario: Período 60 dias sem cache não baixa dados
- **WHEN** período=60 e os dados locais não contêm dados para as datas calculadas
- **THEN** o sistema DEVE pular as datas sem dados e retornar apenas os dados disponíveis, sem fazer download

### Requirement: Ajuste de data para cache disponível

O sistema DEVE, para cada data calculada em modo cache-only (período > 30), buscar nos dados locais a data mais próxima dentro de uma margem de ±7 dias corridos. Se uma data alternativa for encontrada, deve substituir a data original. Se nenhuma data for encontrada dentro da margem, a data DEVE ser pulada.

#### Scenario: Data exata encontrada no cache
- **WHEN** a data calculada ref_date - 55 está presente nos dados locais
- **THEN** o sistema DEVE usar ref_date - 55 sem ajustes

#### Scenario: Data aproximada encontrada no cache
- **WHEN** ref_date - 55 não está nos dados locais, mas ref_date - 52 está (dentro de ±7 dias)
- **THEN** o sistema DEVE usar ref_date - 52 como substituta

#### Scenario: Nenhuma data próxima no cache
- **WHEN** ref_date - 55 não está nos dados locais e nenhuma data dentro de ±7 dias está disponível
- **THEN** o sistema DEVE pular esta data e continuar com as demais

### Requirement: Deduplicação da lista final de datas

O sistema DEVE remover datas duplicadas do conjunto final, mantendo apenas uma ocorrência de cada data na lista ordenada.

#### Scenario: Datas duplicadas removidas
- **WHEN** o ajuste ao próximo dia útil faz duas datas diferentes colapsarem para a mesma data (ex: sábado e domingo ajustam para segunda)
- **THEN** a data DEVE aparecer apenas uma vez na lista final de datas a serem consultadas

### Requirement: Substituição de datas sem trades (pós-resolução ticker-aware)

Após o download dos trades, cada data de amostragem DEVE ser verificada contra os dados reais dos tickers analisados. Se nenhum ticker analisado tiver negociado em uma data de amostragem, a data DEVE ser substituída pela data mais próxima (d±1..d±7, não repetida) onde pelo menos um ticker tenha negociado.

Somente **dias úteis da B3** são candidatos a substituição — segunda a sexta-feira, excluindo os feriados nacionais definidos pelo calendário dinâmico da capability `calendario-feriados`. Uma data candidata que seja fim de semana OU feriado nacional NÃO DEVE ser consultada nem usada como substituta. Essa definição de dia útil é a mesma usada no ajuste das datas de amostragem, de modo que as duas regras não divirjam.

A substituição DEVE ocorrer antes da execução do motor de indicadores, para que gráficos (ex: Evolução da Dominância) exibam todas as datas de amostragem com indicadores computados.

#### Scenario: Data de amostragem sem trades substituída
- **WHEN** uma data de amostragem d não possui trades de nenhum ticker analisado
- **AND** d+1 possui trades de pelo menos um ticker analisado
- **THEN** o sistema DEVE substituir d por d+1 na lista de datas de amostragem
- **AND** o motor de indicadores DEVE computar indicadores para d+1

#### Scenario: Data sem trades mantida se não houver substituta
- **WHEN** uma data de amostragem d não possui trades de nenhum ticker analisado
- **AND** nenhuma data em d±1..d±7 possui trades de nenhum ticker analisado
- **THEN** o sistema DEVE manter d na lista (como fallback, resultando em linha vazia no CSV)

#### Scenario: Candidata em feriado nacional é ignorada
- **WHEN** uma data de amostragem d não possui trades de nenhum ticker analisado
- **AND** a data adjacente mais próxima (ex.: d-1) é um feriado nacional da B3 obtido do calendário dinâmico
- **THEN** o sistema NÃO DEVE consultar nem usar essa data como substituta
- **AND** o sistema DEVE continuar a busca pela próxima data candidata que seja dia útil da B3

#### Scenario: Calendário indisponível usa apenas fim de semana
- **WHEN** não há cache do ano e a ANBIMA falha durante a busca de substituta
- **THEN** o sistema considera não úteis apenas sábado e domingo
- **THEN** a busca continua sem bloquear a carga principal

### Requirement: Cache local de CSVs

O sistema DEVE manter o CSV bruto baixado no diretório de cache da plataforma, nomeado `YYYY-MM-DD.csv`, como origem/proveniência enquanto retido pelo housekeeping, e DEVE persistir as cotações normalizadas. Após o cutover, a disponibilidade local é decidida pelos dados persistidos e o CSV bruto PODE ser removido após o TTL com importação, equivalência, backup e hash validados.

#### Scenario: Cache hit — arquivo já existe
- **WHEN** o sistema precisa das cotações de `2026-06-25` e os dados persistidos ou o CSV bruto já existem
- **THEN** o sistema DEVE usar os dados locais sem fazer nova requisição HTTP

#### Scenario: Cache miss — data de referência mudou
- **WHEN** a data de referência é alterada e arquivos de novas datas são necessários
- **THEN** o sistema DEVE baixar apenas os arquivos faltantes, mantendo os já existentes no cache e persistindo as novas cotações

#### Scenario: CSV bruto removido após o TTL
- **WHEN** o cutover de mercado está ativo, a importação foi validada, há backup verificado e o TTL venceu
- **THEN** o housekeeping PODE remover o CSV bruto sem afetar a leitura das cotações persistidas

#### Scenario: CSV bruto dentro do TTL
- **WHEN** o CSV bruto de uma data foi importado mas o TTL ainda não venceu
- **THEN** o housekeeping DEVE preservar o arquivo

### Requirement: Parsing de CSV TradeInformationConsolidated
O sistema DEVE fazer parsing dos arquivos CSV da B3 utilizando o delimitador `;`, extraindo as colunas: RptDt, TckrSymb, SgmtNm, MinPric, MaxPric, TradAvrgPric, LastPric, TradQty, NtlFinVol, FinInstrmQty.

#### Scenario: Parsing de arquivo CSV válido
- **WHEN** um CSV consolidado é lido
- **THEN** cada linha DEVE produzir uma entidade de domínio com os campos mapeados para tipos Python apropriados (data como `date`, preços como `Decimal` ou `float`, volumes como `int`)

#### Scenario: CSV com linha de cabeçalho inválida ou ausente
- **WHEN** o parser encontra um CSV sem o cabeçalho esperado ou com formato inválido
- **THEN** o sistema DEVE lançar uma exceção específica de parsing com mensagem descritiva em português

### Requirement: Download da carteira de qualquer índice via API B3 (substitui "Download da carteira do IDIV via API B3")

O sistema DEVE baixar a composição da carteira teórica de **qualquer índice da B3** usando o endpoint `GetDownloadPortfolioDay` com token base64 construído a partir de `{"index":"<INDEX>","language":"pt-br"}`. O retorno DEVE ser parseado para extrair a lista de tickers (coluna `Código`), ignorando cabeçalho, rodapé e linhas de totalização, independentemente do nome do índice.

#### Scenario: Download bem-sucedido de IBOV
- **WHEN** o sistema solicita a carteira IBOV
- **THEN** uma lista de strings com os tickers DEVE ser retornada (ex: `["VALE3", "PETR4", "ITUB4", ...]`)

#### Scenario: Download bem-sucedido de IFIX
- **WHEN** o sistema solicita a carteira IFIX
- **THEN** uma lista de strings com os tickers DEVE ser retornada (ex: `["KINP11", "HGLG11", "KNRI11", ...]`)

#### Scenario: Falha no download de índice inexistente
- **WHEN** o sistema solicita um índice que não existe na B3
- **THEN** o sistema DEVE retornar uma lista vazia sem interromper o fluxo principal

### Requirement: Cache da carteira por índice com TTL (substitui "Cache da carteira IDIV com TTL")

O sistema DEVE manter, por índice (IBOV, IDIV, IFIX, etc.), um snapshot observado da carteira persistido em SQLite e um metadado de frescor com TTL de 7 dias. Cada índice DEVE ter seu próprio timestamp de revalidação. Após o cutover, a carteira corrente DEVE ser o snapshot persistido mais recente e uma nova requisição só DEVE ocorrer quando o frescor expirar.

#### Scenario: Cache válido para IBOV
- **WHEN** a carteira IBOV foi persistida há menos de 7 dias
- **THEN** o sistema DEVE retornar os tickers do snapshot persistido sem fazer nova requisição HTTP

#### Scenario: Cache expirado para IFIX (mas IDIV ainda válido)
- **WHEN** a carteira IFIX foi atualizada há mais de 7 dias, mas IDIV há 2 dias
- **THEN** o sistema DEVE buscar IFIX novamente da API, persistir novo snapshot quando o conteúdo mudar e usar o snapshot persistido de IDIV

### Requirement: Filtro por segmento CASH no parser

O sistema DEVE filtrar as linhas do CSV TradeInformationConsolidado para manter apenas aquelas onde `SgmtNm == "CASH"`, descartando linhas de outros segmentos (BMF, FUTURE, etc.). Este filtro DEVE ser aplicado durante o parsing.

#### Scenario: Parsing com filtro CASH
- **WHEN** um CSV contém linhas com `SgmtNm` igual a "CASH", "BMF" e "FUTURE"
- **THEN** apenas as linhas com `SgmtNm == "CASH"` DEVEM ser incluídas no resultado

### Requirement: Série diária de fechamento dos índices via API B3

O sistema DEVE baixar a série diária de fechamento dos índices IBOV, IDIV e IFIX no endpoint B3 `indexStatisticsProxy/IndexCall/GetPortfolioDay`, com token base64 de `{"index":"<INDEX>","language":"pt-br","year":"<YYYY>"}`.

#### Scenario: Download da evolução diária do IBOV
- **WHEN** o sistema solicita a evolução do IBOV para 2026
- **THEN** DEVE receber os fechamentos diários do ano e convertê-los em pares `(data, fechamento)`

#### Scenario: Download da evolução diária do IFIX e do IDIV
- **WHEN** o sistema solicita a evolução do IFIX ou do IDIV para um ano
- **THEN** DEVE receber os fechamentos diários do índice correspondente

#### Scenario: Índice inexistente
- **WHEN** o endpoint retorna resultado vazio para um índice
- **THEN** o sistema DEVE tratar como ausência de série, sem interromper a carga

### Requirement: Cache da série diária por índice e ano

O sistema DEVE persistir a série diária de fechamento dos índices por (índice, data), mantendo metadado de frescor por ano: o ano corrente DEVE ser revalidado em 1 dia; anos anteriores DEVEM ser tratados como imutáveis. Uma mudança de versão de schema DEVE invalidar séries geradas por versões anteriores.

#### Scenario: Ano corrente expira em um dia
- **WHEN** a série do ano corrente foi obtida há menos de 1 dia
- **THEN** o sistema DEVE usar os fechamentos persistidos sem nova requisição

#### Scenario: Ano anterior imutável
- **WHEN** a série de um ano anterior já está persistida
- **THEN** o sistema DEVE reutilizá-la sem nova requisição

#### Scenario: Mudança de schema invalida
- **WHEN** a versão do parser ou schema muda
- **THEN** as séries geradas pela versão anterior NÃO DEVEM ser reutilizadas

### Requirement: Leitura de negociações a partir dos dados persistidos

Após o cutover do domínio de mercado, o sistema DEVE obter as negociações (`TradeDay`) e decidir a disponibilidade local das datas a partir dos dados persistidos, mantendo o CSV bruto apenas como arquivo de origem e proveniência.

#### Scenario: Negociações lidas do banco
- **WHEN** o consumidor solicita negociações de um intervalo após o cutover
- **THEN** o sistema DEVE reconstruir os modelos a partir das cotações persistidas, sem reparsear os CSVs

#### Scenario: CSV bruto ausente com dados persistidos
- **WHEN** o CSV bruto de uma data foi removido do cache, mas as cotações normalizadas estão persistidas
- **THEN** o sistema DEVE continuar servindo as negociações daquela data

#### Scenario: Antes do cutover comportamento legado preservado
- **WHEN** a fonte ativa do domínio de mercado ainda é o legado
- **THEN** o sistema DEVE manter a leitura pelos arquivos de cache existentes
