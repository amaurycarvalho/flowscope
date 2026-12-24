# Spec Delta

## MODIFIED Requirements

### Requirement: Ledger de avaliação de guidance por RG

O sistema DEVE persistir, por FII, um ledger de avaliações de Relatório Gerencial. Enquanto a fonte ativa do domínio `documentos_noticias` for o legado, o ledger DEVE permanecer em `~/.cache/flowscope/guidance/<TICKER>.json`; após o cutover, DEVE residir no repositório persistente central, deixando o arquivo legado de ser fonte de verdade. Cada entrada DEVE ser identificada pela chave de conteúdo do RG (hash SHA-256, ou caminho relativo como identidade substituta) reconciliada com a identidade canônica do documento quando persistida, e registrar o método (`ia` ou `deterministico`), a data do relatório, o caminho do PDF, o resultado (guidance com valor mínimo, valor máximo e período, ou ausência) e a proveniência (`avaliado_em`, versão do prompt e, quando disponível, modelo). A escrita DEVE ser atômica/transacional e a leitura tolerar ausência, corrupção, ausência de campos de proveniência ou formato v1 (guidance único, sem hash nem origem), tratando o v1 como entrada `deterministico`. Entrada sem `prompt_version` DEVE ser considerada desatualizada para reavaliação. Documento sem hash disponível DEVE usar o caminho relativo como identidade substituta.

#### Scenario: FII sem guidance conhecido
- **WHEN** um FII nunca teve nenhuma entrada de guidance avaliada
- **THEN** a leitura DEVE resultar em ledger vazio, sem erro

#### Scenario: Guidance recuperado entre execuções
- **WHEN** uma avaliação é gravada no ledger e lida novamente
- **THEN** o método, a data do relatório, o caminho do PDF e o resultado DEVEM ser recuperados da entrada do RG

#### Scenario: Proveniência da avaliação recuperada
- **WHEN** uma avaliação por IA é gravada e lida novamente
- **THEN** o momento da avaliação, a versão do prompt e o modelo utilizado DEVEM ser recuperados da entrada

#### Scenario: Cache corrompido
- **WHEN** o armazenamento do ledger do ticker contém dado inválido
- **THEN** a leitura DEVE ser tolerada como ledger vazio, sem erro

#### Scenario: Migração do formato v1
- **WHEN** o arquivo do ticker está no formato v1, com um guidance único sem hash nem origem
- **THEN** o sistema DEVE lê-lo como uma entrada `deterministico`, preservando o guidance exposto até a próxima avaliação

#### Scenario: Entrada antiga sem proveniência
- **WHEN** uma entrada do ledger não possui versão de prompt ou momento de avaliação
- **THEN** a leitura DEVE preservar o resultado existente e tratá-la como desatualizada para reavaliação

#### Scenario: Documento sem hash
- **WHEN** o documento avaliado ainda não possui hash de conteúdo registrado
- **THEN** o sistema DEVE usar o caminho relativo do arquivo como identidade da entrada

#### Scenario: Persistência segue a fonte ativa
- **WHEN** o domínio está com fonte ativa `sqlite`
- **THEN** o ledger DEVE ser lido e gravado no repositório persistido, associado à identidade canônica do documento, sem usar o arquivo legado como fonte de verdade
