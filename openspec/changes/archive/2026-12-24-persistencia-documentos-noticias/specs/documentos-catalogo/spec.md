# Spec Delta

## MODIFIED Requirements

### Requirement: Persistência de resumos por ticker

O sistema DEVE persistir os resumos por ticker. Enquanto a fonte ativa do domínio `documentos_noticias` for o legado, os resumos DEVEM permanecer em `~/.cache/flowscope/document-summaries/<TICKER>.json`, um arquivo por ticker, com escrita atômica e tolerância a arquivo ausente ou corrompido. Após o cutover, os resumos DEVEM residir no repositório persistente central, tornando o arquivo legado não fonte de verdade e mantendo a escrita atômica/transacional e a tolerância a ausência ou registro corrompido. Cada resumo DEVE ser associado à identidade canônica do documento derivada do caminho do arquivo relativo à raiz de cache (por exemplo, `bdr/ALZR11/2026/02/10.pdf`), de modo que o mesmo documento recupere seu resumo em execuções futuras.

#### Scenario: Resumo recuperado entre execuções
- **WHEN** um resumo é gravado e o catálogo é consultado novamente
- **THEN** o resumo DEVE ser recuperado do armazenamento ativo do ticker

#### Scenario: Arquivo de resumos ausente
- **WHEN** o armazenamento de resumos do ticker não existe ou não tem registros
- **THEN** a leitura DEVE retornar sem resumos, sem erro

#### Scenario: Arquivo de resumos corrompido
- **WHEN** o armazenamento de resumos do ticker contém dado inválido
- **THEN** a leitura DEVE ser tolerada sem erro, tratando o ticker como sem resumos

#### Scenario: Fonte ativa única
- **WHEN** o domínio está com fonte ativa `sqlite`
- **THEN** o catálogo DEVE preencher os resumos pelo repositório persistido, sem ler o arquivo legado como fonte de verdade
