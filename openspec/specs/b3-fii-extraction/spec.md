# b3-fii-extraction Specification

## Purpose
Aquisição determinística de identidade e documentos de FII na B3 (`fundsListedProxy` e FundosNet), provendo o identificador FNET, o nome do fundo e os proventos estruturados de rendimentos/amortizações com paginação, retry, rate-limit, cache e preservação de metadados.

## Requirements

### Requirement: Resolução de ticker para múltiplos tipos de fundo

O sistema DEVE resolver a identidade de um ticker de fundo na B3 consultando `GetListFunds` para mais de um tipo de fundo, tentando `FII`, `FIAGRO`, `FIP` e `FIDC` até encontrar o registro cujo `acronym` corresponde à raiz do ticker. Cada tipo DEVE ser consultado uma única vez por período de validade, com cache próprio por tipo. Encontrado o registro primário, o sistema DEVE resolver o `idFNET` final via `GetListClassFund` para aquele tipo, preferindo o registro com `idMain` não nulo. Ticker sem correspondência em nenhum tipo DEVE resultar em ausência de fundo, sem lançar exceção.

#### Scenario: FIAGRO resolvido fora do tipo FII
- **WHEN** `GetListFunds(typeFund="FII")` não retorna `BBGO`, mas `GetListFunds(typeFund="FIAGRO")` retorna `acronym=BBGO, id=6919`
- **THEN** o sistema DEVE resolver o fundo e obter o `idFNET` derivado via `GetListClassFund` com `typeFund="FIAGRO"`

#### Scenario: Cache por tipo de fundo
- **WHEN** a listagem do tipo `FIAGRO` já foi obtida dentro do período de validade
- **THEN** o sistema DEVE reutilizá-la sem nova requisição HTTP ao consultar outro ticker FIAGRO

#### Scenario: Ticker não encontrado em nenhum tipo
- **WHEN** nenhum tipo de fundo contém o `acronym` do ticker
- **THEN** o sistema DEVE indicar ausência de fundo sem erro

#### Scenario: Ordem de tentativa preservada
- **WHEN** o ticker corresponde a um FII clássico
- **THEN** o sistema DEVE resolvê-lo na tentativa do tipo `FII`, sem consultar os tipos seguintes

### Requirement: Listagem paginada de documentos de rendimentos

O sistema DEVE listar os documentos estruturados de rendimentos e amortizações (`GetStructuredReports`, `type=41`) de um fundo em um período, tratando o bloco `page` como contrato e continuando as requisições até `pageNumber` exceder `totalPages`. A ausência de documentos DEVE resultar em lista vazia, distinta de falha de aquisição.

#### Scenario: Múltiplas páginas
- **WHEN** a primeira página informa `totalPages=3`
- **THEN** o sistema DEVE requisitar as páginas 2 e 3 e consolidar todos os `results` em uma única lista

#### Scenario: Período sem documentos
- **WHEN** a resposta informa `totalRecords=0`
- **THEN** o sistema DEVE retornar lista vazia sem erro

### Requirement: Download e extração de documento FundosNet

O sistema DEVE, para cada documento listado, obter o identificador a partir de `urlViewerFundosNet`, baixar o documento e extrair os campos estruturados do provento (entidade e provento), reutilizando as estratégias de parsing tolerantes a HTML malformado. No layout real do documento, em que `Rendimento` e `Amortização` são colunas e cada linha de atributo traz o valor na coluna aplicável, o sistema DEVE identificar o tipo do provento pela coluna que contém o valor (não pela presença de um marcador `X`) e DEVE extrair a `Data-base` mesmo quando o rótulo vier acompanhado de texto parentético (ex.: `Data-base (último dia de negociação "com" direito ao provento)`).

#### Scenario: Documento com identificador na URL
- **WHEN** a URL do documento contém `?id=<N>`
- **THEN** o sistema DEVE usar `<N>` como identificador e retornar o provento extraído

#### Scenario: Documento sem provento extraível
- **WHEN** o documento não contém um código ISIN reconhecível
- **THEN** o sistema DEVE registrar a falha daquele documento sem interromper os demais

#### Scenario: Rendimento no layout de duas colunas
- **WHEN** o documento traz as colunas `Rendimento` e `Amortização` e a linha `Data-base`/`Valor do provento` tem o valor na coluna `Rendimento`
- **THEN** o provento extraído DEVE ter tipo `Rendimento`, com `data_base` preenchida pela data da linha `Data-base`

#### Scenario: Amortização no layout de duas colunas
- **WHEN** o documento traz as colunas `Rendimento` e `Amortização` e o valor está na coluna `Amortização`
- **THEN** o provento extraído DEVE ter tipo `Amortização`

#### Scenario: Data-base com rótulo parentético
- **WHEN** o rótulo da data-base contém texto adicional entre parênteses
- **THEN** a data-base DEVE ser extraída do valor associado ao rótulo

### Requirement: Teste de contrato do documento FundosNet real

O sistema DEVE manter uma fixture estática de um documento FundosNet real de rendimentos e amortizações e um teste de contrato que garanta a extração de `tipo` e `data_base`, de modo que uma mudança de layout da B3 seja detectada explicitamente.

#### Scenario: Fixture real valida a extração
- **WHEN** o parser é executado sobre a fixture do documento real
- **THEN** o provento DEVE ser classificado como `Rendimento` e conter `data_base` não nula

#### Scenario: Mudança de layout detectada
- **WHEN** a fixture perde a coluna de valor ou o rótulo de data-base
- **THEN** o teste de contrato DEVE falhar explicitamente

### Requirement: Retry e rate-limit na aquisição

O sistema DEVE repetir requisições que falharem por erro transitório usando a política central de status HTTP (`politica-erros-http`) — `THROTTLE`, `TRANSITORIO` e `GATEWAY` são repetidos com espera crescente; `PERMANENTE` não é repetido — e NÃO DEVE repetir automaticamente erros permanentes (HTTP 403 e demais `4xx`, além dos `5xx` permanentes). As requisições DEVEM ser serializadas por host, no máximo uma por vez, com o retry ocorrendo dentro da serialização do host.

#### Scenario: Erro transitório é repetido
- **WHEN** uma requisição falha por erro de conexão e uma tentativa seguinte tem sucesso
- **THEN** o sistema DEVE retornar a resposta bem-sucedida sem propagar a falha

#### Scenario: Erro permanente não é repetido
- **WHEN** uma requisição retorna HTTP 404
- **THEN** o sistema NÃO DEVE repetir a requisição

#### Scenario: Recurso proibido não é repetido
- **WHEN** uma requisição retorna HTTP 403
- **THEN** o sistema NÃO DEVE repetir a requisição

#### Scenario: Excesso de requisições respeita Retry-After
- **WHEN** uma requisição retorna HTTP 429 com o cabeçalho `Retry-After`
- **THEN** o sistema DEVE aguardar o tempo indicado (limitado ao teto) antes de repetir

#### Scenario: Serialização por host é preservada
- **WHEN** duas requisições ao mesmo host são acionadas
- **THEN** elas DEVEM ser executadas uma por vez, com o retry contido na serialização

### Requirement: Resultado de aquisição com metadados e distinção de falha

O sistema DEVE produzir um resultado de aquisição que preserva os dados brutos e os metadados (endpoint, payload, data de obtenção, status HTTP, versão do parser), e que distingue explicitamente lista vazia de falha de aquisição, registrando avisos e erros em vez de retornar um conjunto parcialmente válido como se estivesse completo.

#### Scenario: Falha em um conjunto
- **WHEN** a listagem de rendimentos falha por indisponibilidade da B3
- **THEN** o resultado DEVE registrar a falha em `errors` e sinalizar o conjunto como indisponível, não como lista vazia

#### Scenario: Resposta bruta preservada
- **WHEN** uma resposta JSON é obtida com sucesso
- **THEN** o sistema DEVE preservar a resposta bruta e os metadados da requisição para reprocessamento e auditoria

### Requirement: Validações de entrada da aquisição

O sistema DEVE validar o ticker (não vazio, sem espaços internos, convertido para maiúsculas), o identificador FNET (numérico) e o intervalo de datas (`dataInicial` não posterior a `dataFinal`) antes de consultar as fontes.

#### Scenario: Intervalo de datas inválido
- **WHEN** a data inicial é posterior à data final
- **THEN** o sistema DEVE rejeitar a consulta com erro de validação sem realizar requisição

### Requirement: Listagem e extração do Informe Mensal Estruturado

O sistema DEVE listar os documentos do Informe Mensal Estruturado (`GetStructuredReports`, `type=40`) de um fundo e, para o documento ativo mais recente cuja referência não seja posterior à data de referência, baixar o HTML do FundosNet e extrair, por rótulo, o número de cotistas, o patrimônio líquido, a quantidade de cotas emitidas, o valor patrimonial por cota e a classificação autorregulação do fundo (Classificação, Subclassificação, Gestão e Segmento de Atuação). A ausência de informes DEVE resultar em ausência de dados, distinta de falha de aquisição.

#### Scenario: Informe mensal extraído
- **WHEN** o informe ativo mais recente contém os rótulos `Número de cotistas`, `Patrimônio Líquido`, `Número de Cotas Emitidas` e `Valor Patrimonial das Cotas`
- **THEN** o sistema DEVE expor o número de cotistas, o patrimônio líquido, as cotas emitidas e o VP/Cota, com a data de referência do informe

#### Scenario: Classificação autorregulação extraída
- **WHEN** o informe ativo contém o rótulo `Classificação autorregulação` com Classificação, Subclassificação, Gestão e Segmento de Atuação
- **THEN** o sistema DEVE expor esses quatro campos no informe normalizado, tolerando rótulos ausentes

#### Scenario: Sem informes no período
- **WHEN** a listagem `type=40` retorna lista vazia
- **THEN** o sistema DEVE indicar ausência de dados sem erro

#### Scenario: Falha ao baixar o documento
- **WHEN** o download do documento do FundosNet falha
- **THEN** o sistema DEVE registrar a falha como indisponibilidade, não como ausência de dados

### Requirement: Cache do HTML do documento FundosNet

O sistema DEVE persistir o HTML bruto de cada documento do FundosNet obtido por `buscar_html_documento`, indexado pelo identificador do documento, de modo que solicitações subsequentes do mesmo documento sejam servidas do cache sem nova requisição HTTP. O cache DEVE ser compartilhado entre os documentos de proventos (`type=41`) e os do informe mensal (`type=40`), que usam o mesmo endpoint. Quando o download falhar e existir HTML armazenado, o sistema DEVE servir o conteúdo em cache; sem conteúdo armazenado, DEVE sinalizar a indisponibilidade.

#### Scenario: Documento servido do cache
- **WHEN** o HTML de um documento já foi baixado e é solicitado novamente dentro do período de retenção
- **THEN** o sistema DEVE devolver o HTML armazenado sem realizar nova requisição HTTP

#### Scenario: Documento novo é armazenado
- **WHEN** um documento ainda não está em cache
- **THEN** o sistema DEVE baixar o HTML e armazená-lo indexado pelo identificador do documento

#### Scenario: Proventos e informe mensal compartilham o cache
- **WHEN** o mesmo identificador de documento é lido pela extração de proventos e pela extração do informe mensal
- **THEN** o HTML DEVE ser baixado uma única vez e reutilizado pelas duas leituras

#### Scenario: Falha de rede com cache disponível
- **WHEN** o download do documento falha por indisponibilidade e existe HTML armazenado para o identificador
- **THEN** o sistema DEVE servir o conteúdo em cache

#### Scenario: Falha de rede sem cache
- **WHEN** o download do documento falha e não existe HTML armazenado para o identificador
- **THEN** o sistema DEVE sinalizar a indisponibilidade, sem retornar conteúdo vazio como se fosse válido

### Requirement: Cache da identidade do fundo

O sistema DEVE usar a resposta de `GetListClassFund` para persistir a identidade do fundo no registro de instrumentos em SQLite (aliases idFNET, CNPJ, nome e tipo) e manter um metadado de frescor indexado pelo `id` primário, de modo que `find_by_ticker` não consulte a B3 novamente dentro do período de validade. A ausência de correspondência NÃO DEVE ser armazenada.

#### Scenario: Identidade servida do cache
- **WHEN** a identidade de um fundo já foi resolvida e é solicitada novamente dentro do período de validade
- **THEN** o sistema DEVE devolver os atributos persistidos no registro de instrumentos sem nova requisição HTTP

#### Scenario: Validade vencida reconsulta a fonte
- **WHEN** o período de validade do metadado de frescor vence
- **THEN** o sistema DEVE consultar a B3 novamente e atualizar a identidade persistida

#### Scenario: Ticker sem correspondência não é cacheado
- **WHEN** a resolução de um ticker não encontra correspondência na B3
- **THEN** o resultado vazio NÃO DEVE ser armazenado, permitindo nova tentativa em execução futura

### Requirement: Chaves de cache versionadas e políticas centralizadas

O sistema DEVE versionar as chaves de cache de documentos e os metadados de frescor da aquisição de identidade com a versão do parser/aquisição da B3 e DEVE centralizar os prazos de validade e os nomes de chave em constantes do cliente, para que uma mudança de parser invalide os registros de revalidação anteriores. Os dados de identidade persistidos em SQLite permanecem no registro de instrumentos e são atualizados pela fonte.

#### Scenario: Mudança de versão do parser invalida registros
- **WHEN** a versão do parser/aquisição difere da versão registrada no metadado de frescor
- **THEN** os metadados de documento e de frescor de identidade anteriores DEVEM ser tratados como expirados e a fonte DEVE ser consultada novamente

#### Scenario: Política de cache em um único ponto
- **WHEN** um prazo de validade ou nome de chave da aquisição B3 precisa mudar
- **THEN** a alteração DEVE ocorrer nas constantes do cliente, sem duplicar valores literais nos métodos de aquisição

### Requirement: Extração da identidade fiscal do Informe Mensal Estruturado

O sistema DEVE extrair, por rótulo, o CNPJ do fundo, o administrador (nome e CNPJ) e o gestor (nome e CNPJ) do HTML do Informe Mensal Estruturado do FundosNet, tolerando rótulos ausentes sem invalidar os demais campos do informe. O CNPJ DEVE ser reconhecido tanto no rótulo `CNPJ do Fundo/Classe` quanto na variante `CNPJ do Fundo`.

#### Scenario: CNPJ do fundo extraído
- **WHEN** o informe ativo contém o rótulo `CNPJ do Fundo/Classe`
- **THEN** o sistema DEVE expor o CNPJ do fundo normalizado

#### Scenario: CNPJ do fundo extraído na variante FIAGRO
- **WHEN** o informe ativo contém o rótulo `CNPJ do Fundo` (sem `/Classe`)
- **THEN** o sistema DEVE expor o CNPJ do fundo normalizado, sem impedir a extração dos demais campos

#### Scenario: Administrador e CNPJ extraídos
- **WHEN** o informe ativo contém os rótulos `Nome do Administrador` e `CNPJ do Administrador`
- **THEN** o sistema DEVE expor o nome e o CNPJ do administrador

#### Scenario: Gestor e CNPJ extraídos
- **WHEN** o informe ativo contém os rótulos `Nome do Gestor` e `CNPJ do Gestor`
- **THEN** o sistema DEVE expor o nome e o CNPJ do gestor

#### Scenario: Rótulo ausente
- **WHEN** um dos rótulos de identidade fiscal está ausente
- **THEN** o campo correspondente DEVE ser ausência de valor, sem impedir a extração dos demais

### Requirement: Uso da identidade persistida de idFNET e CNPJ como fallback fiscal

O sistema DEVE reutilizar a identidade persistida do instrumento (`idFNET` e CNPJ no registro de instrumentos em SQLite) na leitura do Informe Mensal e como fallback do CNPJ fiscal, sem criar um segundo cadastro de identidade. O CNPJ do informe DEVE prevalecer quando disponível.

#### Scenario: idFNET persistido usado na leitura do informe
- **WHEN** a listagem de fundos da B3 está incompleta ou indisponível e existe identidade persistida com `idFNET` para o ticker
- **THEN** o sistema DEVE usar o `idFNET` persistido para listar e extrair o Informe Mensal

#### Scenario: CNPJ fiscal a partir da identidade persistida
- **WHEN** o informe não fornece o CNPJ e a identidade persistida do ticker possui CNPJ
- **THEN** o sistema DEVE expor o CNPJ persistido como CNPJ fiscal, registrando a origem B3

#### Scenario: Informe prevalece sobre a identidade persistida
- **WHEN** o informe fornece um CNPJ e a identidade persistida possui outro valor
- **THEN** o sistema DEVE usar o CNPJ do informe, sem sobrescrever o valor persistido com ausência

#### Scenario: Sem identidade persistida
- **WHEN** a B3 está indisponível e não existe identidade persistida para o ticker
- **THEN** o CNPJ DEVE permanecer ausente, sem erro e sem gravação de resultado negativo

### Requirement: Listagem de documentos resistente a respostas vazias intermitentes

O sistema DEVE tratar uma primeira página vazia do `GetStructuredReports` como suspeita, repetindo a consulta uma vez e descartando a chave de cache antes da repetição. Um vazio que persista após a repetição NÃO DEVE ser mantido no cache. A chave de cache da listagem DEVE ser versionada pela versão de aquisição.

#### Scenario: Vazio intermitente repetido
- **WHEN** a primeira consulta da listagem de documentos retorna lista vazia e a repetição retorna documentos
- **THEN** o sistema DEVE usar os documentos da repetição e manter o resultado em cache

#### Scenario: Vazio persistente não é cacheado
- **WHEN** a listagem permanece vazia após a repetição
- **THEN** o sistema DEVE descartar a chave de cache, permitindo nova consulta em execução futura

#### Scenario: Chave versionada descarta cache envenenado
- **WHEN** existir uma listagem vazia gravada por versão anterior da aquisição
- **THEN** o sistema DEVE ignorá-la e consultar a fonte novamente

### Requirement: Listagem de fundos completa e resiliente a páginas vazias

O sistema DEVE obter a listagem completa de fundos de um tipo usando o maior `pageSize` aceito pela API (120), repetir com backoff páginas vazias retornadas antes de `totalPages` e só considerar a listagem válida quando a quantidade coletada corresponder a `totalRecords`.

#### Scenario: Página vazia intermitente é repetida
- **WHEN** a página 2 retorna `results: []` e `totalPages: 5`, embora `totalPages` anterior indicasse 5 páginas
- **THEN** o sistema DEVE repetir a página 2 após espera e continuar a coleta até a página 5

#### Scenario: Lista completa é cacheada
- **WHEN** a coleta atinge `len(results) == totalRecords`
- **THEN** o sistema DEVE persistir o snapshot completo da listagem por tipo de fundo

#### Scenario: Lista parcial não substitui cache completo
- **WHEN** a coleta termina com menos registros que `totalRecords` após esgotar as repetições
- **THEN** o sistema NÃO DEVE persistir a lista parcial e DEVE preservar a última listagem completa válida

#### Scenario: Chave de cache versionada descarta lista parcial antiga
- **WHEN** existir uma listagem gravada por versão anterior da aquisição
- **THEN** o sistema DEVE ignorá-la e recoletar a listagem com a versão atual

### Requirement: Repetição de resposta vazia do GetListClassFund

O sistema DEVE tratar corpo de resposta vazio do `GetListClassFund` como conteúdo inválido transitório, repetindo a requisição conforme a política central de retry, sem interpretá-lo como ausência de fundo.

#### Scenario: Corpo vazio seguido de resposta válida
- **WHEN** a primeira tentativa do `GetListClassFund` retorna HTTP 200 com corpo vazio e a tentativa seguinte retorna os registros de classe
- **THEN** o sistema DEVE usar a resposta válida sem propagar falha

#### Scenario: Corpo vazio persistente após as tentativas
- **WHEN** todas as tentativas do `GetListClassFund` retornam corpo vazio
- **THEN** o sistema DEVE registrar a falha e tratar o resultado como indisponível, sem cachear ausência de identidade

### Requirement: Persistência da identidade do fundo por ticker

O sistema DEVE persistir, a cada resolução bem-sucedida, a identidade do instrumento no registro geral em SQLite contendo a chave substituta, o alias de ticker, `idFNET`, CNPJ do fundo, nome e tipo de fundo, com proveniência e observação, preservando a consulta tolerante quando a identidade está ausente ou incompleta.

#### Scenario: Identidade gravada após resolução
- **WHEN** um ticker é resolvido com sucesso na B3 e possui CNPJ
- **THEN** o sistema DEVE gravar `idFNET`, CNPJ, nome e tipo de fundo no registro do instrumento associado ao alias de ticker

#### Scenario: Registro corrompido ou de versão antiga é ignorado
- **WHEN** o registro persistido de um instrumento não puder ser lido, estiver incompleto ou pertencer a versão de schema anterior
- **THEN** o sistema DEVE tratá-lo como ausente e consultar a B3 novamente

#### Scenario: Resultado negativo não é persistido
- **WHEN** um ticker não é encontrado em uma listagem completa da B3
- **THEN** o sistema NÃO DEVE gravar nem manter um registro negativo de identidade para esse ticker
