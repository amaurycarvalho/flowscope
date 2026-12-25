# Spec Delta

## MODIFIED Requirements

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
