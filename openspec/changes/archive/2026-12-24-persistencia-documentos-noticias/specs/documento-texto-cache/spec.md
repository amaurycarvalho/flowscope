# Spec Delta

## MODIFIED Requirements

### Requirement: Cache persistente do texto extraído por documento

O sistema DEVE persistir, por documento, o texto original extraído. Enquanto a fonte ativa do domínio `documentos_noticias` for o legado, o cache DEVE permanecer em `~/.cache/flowscope/document-texts/<TICKER>.json`, um arquivo por ticker indexado pela chave estável do documento (o caminho relativo à raiz de cache); para as notícias, particionado por ano e mês em `~/.cache/flowscope/document-texts/NOTICIAS-<ANO>-<MES>.json`, derivado da chave estável. Após o cutover para o repositório persistente, o texto DEVE residir no banco central indexado pela identidade canônica do documento (escopo e chave estável), deixando o arquivo legado de ser fonte de verdade. Em ambos os casos, a gravação DEVE ser atômica/transacional, preservando o texto dos demais documentos, e a leitura DEVE tolerar ausência ou corrupção. O conteúdo DEVE ser exclusivamente o texto original do documento (ou o marcador de ausência de texto), sem resumo, análise ou metadados de processamento. O texto em cache NÃO DEVE ser invalidado quando o arquivo for substituído no mesmo caminho.

#### Scenario: Documento nunca convertido
- **WHEN** um documento nunca teve o texto convertido
- **THEN** a leitura DEVE resultar em ausência de texto em cache, sem erro

#### Scenario: Texto recuperado entre execuções
- **WHEN** o texto de um documento é gravado no cache e lido novamente
- **THEN** o texto DEVE ser recuperado do armazenamento ativo (legado ou persistido)

#### Scenario: Cache corrompido
- **WHEN** o armazenamento ativo de um documento está corrompido
- **THEN** a leitura DEVE ser tolerada como ausência de texto, sem erro

#### Scenario: Gravação preserva os demais documentos
- **WHEN** o texto de um documento é gravado no cache
- **THEN** os textos dos demais documentos do mesmo escopo DEVEM permanecer

#### Scenario: Arquivo substituído no mesmo caminho
- **WHEN** o arquivo do documento é substituído no mesmo caminho
- **THEN** o texto em cache DEVE ser reutilizado, sem invalidação

#### Scenario: Notícias particionadas por ano e mês
- **WHEN** o texto de uma notícia é gravado no cache com a fonte legada ativa
- **THEN** apenas o arquivo `NOTICIAS-<ANO>-<MES>.json` do ano e mês daquela notícia DEVE ser reescrito; no repositório persistido, apenas o registro daquela notícia e sua indexação DEVEM ser alterados

#### Scenario: Custo de notícia limitado ao shard
- **WHEN** uma notícia é gravada ou lida em um escopo com muitos itens
- **THEN** a operação DEVE tocar apenas o shard do ano e mês daquela notícia no legado ou apenas o registro/índice daquela notícia no armazenamento persistido

#### Scenario: Leitura usa a fonte ativa sem dual-read
- **WHEN** o domínio está com fonte ativa `sqlite`
- **THEN** o texto DEVE ser lido do repositório persistido, sem consultar o arquivo legado como fonte de verdade
