# persistencia-documentos-noticias Specification

## Purpose

Persistir de forma canônica documentos, notícias, textos, resumos, versões de conteúdo, hashes, URLs e avaliações por documento no SQLite central, com importação legada idempotente, equivalência e cutover explícitos.

## Requirements

### Requirement: Identidade lógica de documento e versão de conteúdo

O documento DEVE ser identificado por um escopo e uma chave estável relativa à raiz lógica do acervo, enquanto o conteúdo DEVE ser versionado por hash SHA-256. A substituição do arquivo no mesmo caminho DEVE criar uma nova versão de conteúdo sem invalidar o texto ou o resumo já persistidos do documento. PDFs e HTML permanecem no filesystem e caminhos persistidos são relativos e confinados à raiz lógica.

#### Scenario: Documento com identidade estável
- **WHEN** o mesmo documento é lido em execuções diferentes
- **THEN** ele DEVE resolver para o mesmo escopo e a mesma chave estável

#### Scenario: Substituição do arquivo no mesmo caminho
- **WHEN** o arquivo de um documento é substituído por outro conteúdo no mesmo caminho
- **THEN** uma nova versão de conteúdo DEVE ser registrada e o texto e o resumo existentes DEVEM ser preservados

#### Scenario: Caminho fora da raiz lógica
- **WHEN** um caminho persistido tenta escapar da raiz lógica por caminho absoluto ou segmento de traversal
- **THEN** o sistema DEVE rejeitá-lo sem acessar o arquivo

### Requirement: Metadados de documentos e notícias

O sistema DEVE persistir os metadados de cada documento (escopo, ticker, fonte, categoria, ano, mês, tipo e caminho relativo) e de cada notícia (seção, título, data de publicação, categoria, URL e caminho relativo do HTML), consultáveis por escopo, ticker, período e vínculo com o ativo. Metadados cujo arquivo correspondente não exista no disco NÃO DEVEM aparecer no catálogo.

#### Scenario: Documento indexado no catálogo
- **WHEN** um documento em cache está persistido com metadados completos
- **THEN** o catálogo DEVE recuperar seus metadados por ticker, ano, mês e categoria

#### Scenario: Notícia indexada sem rede
- **WHEN** uma notícia está persistida com metadados e o HTML existe no cache
- **THEN** ela DEVE ser recuperável localmente sem consultar a B3

#### Scenario: Metadado sem arquivo
- **WHEN** um registro persistido referencia um arquivo que não existe mais no disco
- **THEN** o registro NÃO DEVE ser exposto no catálogo

### Requirement: Resumos e textos extraídos persistidos

O sistema DEVE persistir por documento o resumo curto, o resumo longo, o texto original extraído e o marcador de ausência de texto, preservando as regras de `documento-texto-cache` e `documentos-catalogo`. A gravação DEVE ser atômica/transacional e preservar os demais documentos; a leitura DEVE tolerar ausência e registro corrompido.

#### Scenario: Texto recuperado sem reconversão
- **WHEN** o texto extraído de um documento está persistido e o documento é lido novamente
- **THEN** o texto DEVE ser reutilizado sem nova conversão do arquivo

#### Scenario: Gravação preserva os demais documentos
- **WHEN** o texto ou o resumo de um documento é gravado
- **THEN** os textos e resumos dos demais documentos DEVEM permanecer inalterados

#### Scenario: Registro corrompido é tolerado
- **WHEN** um registro de texto ou resumo persistido é inválido
- **THEN** a leitura DEVE resultar em ausência de conteúdo para aquele documento, sem erro

### Requirement: Registro de hashes de conteúdo e URL

O sistema DEVE persistir, por escopo, o mapa de hash SHA-256 para caminho relativo canônico e o mapa de URL normalizada para caminho relativo canônico, preservando a regra do primeiro hash registrado e a guarda de conteúdo. Os dois registros são independentes entre si e a poda de um arquivo DEVE remover seus derivados e as URLs que apontam para ele.

#### Scenario: Duplicata exata é descartada
- **WHEN** um conteúdo baixado tem o mesmo hash de um conteúdo já registrado no escopo
- **THEN** o novo arquivo NÃO DEVE ser persistido e a URL DEVE apontar para o caminho canônico existente

#### Scenario: URL já baixada evita nova requisição
- **WHEN** a URL normalizada já está registrada com arquivo canônico existente
- **THEN** o arquivo canônico DEVE ser reutilizado sem nova requisição

#### Scenario: Poda remove derivados e URL
- **WHEN** um arquivo é removido por deduplicação ou housekeeping
- **THEN** seus derivados DEVEM ser removidos e as URLs que apontam para ele DEVEM deixar de bloquear novo download

#### Scenario: Conteúdo vazio não é hashado
- **WHEN** o conteúdo bruto está vazio, só tem espaços ou fica abaixo do piso mínimo
- **THEN** ele NÃO DEVE ser registrado no mapa de hashes

### Requirement: Ledger de guidance por documento

O sistema DEVE persistir as avaliações de `guidance` por documento, registrando método, data do relatório, caminho do PDF, resultado ou ausência, proveniência e a identidade canônica do Relatório Gerencial, preservando a leitura do formato v1 como `deterministico` e a derivação do guidance corrente. A persistência do ledger DEVE seguir a fonte ativa do domínio `documentos_noticias`.

#### Scenario: Avaliação recuperada entre execuções
- **WHEN** uma avaliação de guidance é gravada e lida novamente
- **THEN** método, data do relatório, caminho do PDF, resultado e proveniência DEVEM ser recuperados

#### Scenario: Formato v1 preservado
- **WHEN** o ledger legado de um ticker está no formato v1 sem hash nem origem
- **THEN** a leitura DEVE tratá-lo como uma entrada `deterministico` preservando o guidance exposto

#### Scenario: Ausência não apaga guidance anterior
- **WHEN** a entrada mais recente registra ausência de guidance e outra entrada anterior registra valor
- **THEN** o guidance corrente DEVE continuar sendo o da entrada com valor

#### Scenario: Identidade do RG reconciliada
- **WHEN** o ledger referencia um RG por hash ou caminho relativo
- **THEN** a entrada DEVE ser associada ao documento canônico correspondente quando existir

### Requirement: Inferências de direitos e obrigações por documento

O sistema DEVE persistir as inferências de direitos e obrigações por ticker e documento de origem, com `parser_version`/versão do prompt, fonte, momento de aquisição, trecho, confiança, data de referência e identidade canônica do documento. A inferência DEVE ser reutilizada quando o hash do documento e a versão do prompt não mudarem, e substituída atomicamente quando mudarem; o dado oficial NUNCA DEVE ser alterado.

#### Scenario: Inferência recuperada com proveniência
- **WHEN** uma inferência persiste itens válidos para um ticker
- **THEN** documento, trecho, confiança, data de referência e proveniência DEVEM ser recuperados

#### Scenario: Repetição sem mudança reutiliza
- **WHEN** o documento e a versão do prompt não mudaram desde a última inferência
- **THEN** a inferência DEVE ser reutilizada sem nova chamada à LLM

#### Scenario: Documento alterado invalida
- **WHEN** o hash do resumo ou do conteúdo do documento de origem muda
- **THEN** a inferência daquele documento DEVE ser refeita e substituída

#### Scenario: Dado oficial preservado
- **WHEN** uma inferência conflita com um título oficial
- **THEN** o dado oficial DEVE permanecer inalterado e o inferido NÃO DEVE sobrescrevê-lo

### Requirement: Vínculos com ativos, eventos e evidências

O sistema DEVE registrar os vínculos do documento com o ativo/ticker quando resolvível, a fonte e o evento/categoria do documento, e reconciliar evidências persistidas que referenciam caminho relativo de documento (como evidências de proventos) para a identidade canônica correspondente. O vínculo NÃO DEVE inventar ativo ou evento ausente.

#### Scenario: Documento vinculado ao ativo resolvido
- **WHEN** um documento pertence a um ticker com identidade resolvível
- **THEN** o vínculo com o instrumento DEVE ser registrado e consultável

#### Scenario: Evidência existente reconciliada
- **WHEN** uma evidência de provento referencia um caminho relativo de documento persistido
- **THEN** o vínculo DEVE resolver para a identidade canônica do documento

#### Scenario: Ativo não resolvido
- **WHEN** o ticker de um documento não possui identidade resolvível
- **THEN** o documento DEVE ser persistido sem inventar vínculo com instrumento

### Requirement: Importação legada idempotente e proveniência

O sistema DEVE importar pelo framework de importação existente `document-summaries`, `document-texts` (incluindo shards e `NOTICIAS.json`), `noticias/index.json`, `document-hashes`, `url-downloads`, `guidance` e `direitos-obrigacoes/inferencias`, em lotes transacionais com chave natural/hash, checkpoint, retomada e idempotência. Os arquivos legados DEVEM permanecer intactos e as inconsistências DEVEM ser contabilizadas e reportadas sem interromper o restante.

#### Scenario: Reexecução idempotente
- **WHEN** a importação é executada novamente sem mudança no legado
- **THEN** nenhum dado DEVE ser duplicado e os registros já confirmados DEVEM ser ignorados

#### Scenario: Retomada após falha
- **WHEN** uma execução falha em um lote e é retomada
- **THEN** ela DEVE prosseguir do último checkpoint consistente sem repetir lotes confirmados

#### Scenario: Fonte legada intacta
- **WHEN** a importação termina com sucesso ou falha
- **THEN** os arquivos legados DEVEM permanecer inalterados no local

#### Scenario: Registro inconsistente
- **WHEN** um arquivo ou registro legado está corrompido ou sem chave natural
- **THEN** ele DEVE ser contabilizado como inconsistente e os demais DEVEM ser importados

### Requirement: Validação de equivalência e cutover explícito

O domínio `documentos_noticias` DEVE possuir validação de equivalência, backup obrigatório e cutover one-way em `cutover_state`, sem retorno ao tratamento legado após a ativação. A operação `flowscope persistencia migrar-documentos-noticias` DEVE continuar disponível para executar importar, validar, backup e cutover com relatório JSON estruturado, e a automação DEVE executar a mesma sequência sem intervenção manual quando o domínio estiver em `legacy`.

#### Scenario: Validação compara legado e banco
- **WHEN** a equivalência do domínio é executada
- **THEN** ela DEVE comparar contagens, chaves, metadados, resumos, textos, hashes, URLs, guidance, inferências e a distinção entre ausência e vazio

#### Scenario: Validação reprovada bloqueia cutover
- **WHEN** a equivalência encontra divergência entre legado e banco
- **THEN** o cutover NÃO DEVE ser ativado e o relatório DEVE indicar a falha

#### Scenario: Cutover bem-sucedido
- **WHEN** a importação e a validação passam e há backup verificado
- **THEN** o domínio DEVE registrar `active_source='sqlite'` e o caminho do backup, seja pela automação ou pela operação manual

#### Scenario: Rollback restaura o legado
- **WHEN** o operador solicita restauração de backup ou rollback após o cutover
- **THEN** o backup DEVE ser restaurado para recuperação de dados no SQLite e a fonte ativa NÃO DEVE voltar a `legacy`

#### Scenario: Reexecução após cutover
- **WHEN** a operação de migração é executada novamente após o cutover
- **THEN** ela DEVE reportar o estado atual sem duplicar dados nem repetir a ativação

#### Scenario: Arranque não migra
- **WHEN** a aplicação inicia com o domínio `documentos_noticias` já em SQLite ou sem legado elegível
- **THEN** nenhuma importação ou alteração de `cutover_state` DEVE ser executada para esse domínio

#### Scenario: Automação migra o domínio
- **WHEN** a aplicação usa o domínio `documentos_noticias` com fonte ativa `legacy` e o legado está íntegro
- **THEN** importação, validação, reconstrução/validação do índice, backup e ativação de SQLite DEVEM ocorrer sem comando manual, respeitando o lock de migração

#### Scenario: Falha mantém o legado
- **WHEN** importação ou validação falha durante a automação
- **THEN** o domínio NÃO DEVE ativar SQLite e a falha DEVE ser registrada para retomada

### Requirement: Gate de fonte ativa e escrita única

Catálogos, stores de texto e resumo, índice de notícias, registros de hash/URL, ledger de guidance, inferências, aquisição e deduplicação DEVEM selecionar o legado ou o SQLite pela fonte ativa do domínio `documentos_noticias`. Antes do cutover o comportamento anterior DEVE ser preservado; após o cutover o SQLite é a única fonte de verdade, sem dual-write, e os arquivos legados permanecem no local até a consolidação posterior.

#### Scenario: Comportamento legado antes do cutover
- **WHEN** a fonte ativa é `legacy`
- **THEN** os consumidores DEVEM ler e gravar nos stores legados como antes

#### Scenario: Leitura e escrita somente SQLite após cutover
- **WHEN** a fonte ativa é `sqlite`
- **THEN** os consumidores NÃO DEVEM ler nem gravar os stores legados como fonte de verdade

#### Scenario: Sem dual-write
- **WHEN** um texto, resumo, hash, URL, guidance ou inferência é gravado após o cutover
- **THEN** apenas o repositório SQLite DEVE ser escrito

### Requirement: Matriz decimal dos campos persistidos

Todo campo decimal financeiro do domínio, incluindo os valores mínimo e máximo de guidance, DEVE ser classificado na matriz/inventário decimal e convertido pelo componente central, sem `float` e sem arredondamento silencioso. Escores aproximados da LLM PODEM usar representação aproximada somente com justificativa explícita na matriz; campo decimal sem classificação NÃO DEVE ser aprovado no schema.

#### Scenario: Guidance com ida e volta exata
- **WHEN** um valor mínimo ou máximo de guidance é persistido e recuperado
- **THEN** o valor recuperado DEVE ser numericamente igual ao `Decimal` original

#### Scenario: `float` rejeitado em valor financeiro
- **WHEN** um valor financeiro do domínio chega como `float` para persistência
- **THEN** a conversão DEVE rejeitá-lo explicitamente

#### Scenario: Campo decimal sem classificação
- **WHEN** um campo decimal novo é proposto sem estratégia e unidade na matriz
- **THEN** o schema correspondente NÃO DEVE ser aprovado

### Requirement: Portas orientadas ao domínio sem SQLite na aplicação

A persistência de documentos e notícias DEVE ser acessada por portas orientadas ao domínio na camada de aplicação e implementada por repositórios SQLite na infraestrutura. `domain` e `application` NÃO DEVEM importar `sqlite3`; operações compostas DEVEM confirmar ou desfazer na mesma unidade de trabalho.

#### Scenario: Fronteira arquitetural respeitada
- **WHEN** o código de `domain` ou `application` é inspecionado
- **THEN** ele NÃO DEVE importar `sqlite3` nem abrir conexão SQLite

#### Scenario: Operação composta atômica
- **WHEN** uma gravação composta falha no meio
- **THEN** dados, derivados e índice DEVEM ser revertidos sem escrita parcial
