# persistencia-mercado-ativos Specification

## Purpose

Persistir localmente a identidade de instrumentos, cotações normalizadas,
proveniência dos arquivos da B3, snapshots de carteiras e listagens, séries de
índices, short interest e proventos, com importação legada idempotente,
cutover explícito e preservação dos arquivos originais.

## Requirements

### Requirement: Registro de instrumentos com chave substituta

O sistema DEVE manter um registro de instrumentos com chave substituta estável,
categoria e mercado, permitindo que um mesmo instrumento seja referenciado por
aliases sem depender do formato do ticker.

#### Scenario: Instrumento identificado por chave substituta
- **WHEN** um instrumento é persistido a partir de uma cotação, identidade ou listagem da B3
- **THEN** ele DEVE receber uma chave substituta estável, distinta do ticker

#### Scenario: Ticker tratado como alias
- **WHEN** o mesmo instrumento é consultado por seu ticker
- **THEN** o sistema DEVE resolver o instrumento pelo alias de ticker, não por chave primária textual

#### Scenario: Categoria e mercado persistidos
- **WHEN** a fonte informa categoria ou mercado do instrumento
- **THEN** esses atributos DEVEM ser persistidos e distinguidos de aliases

### Requirement: Aliases de instrumento com proveniência

O sistema DEVE persistir aliases de instrumento (ticker, idFNET, CNPJ, ISIN,
codeCVM e tipo BDR) com tipo, valor, fonte e instante de observação ou vigência,
sem inventar aliases ausentes no legado.

#### Scenario: Aliases de fundo importados
- **WHEN** o legado contém ticker, idFNET e CNPJ de um fundo
- **THEN** os três aliases DEVEM ser persistidos com a fonte e o instante observado

#### Scenario: Alias ausente no legado
- **WHEN** o registro legado não possui ISIN ou codeCVM
- **THEN** esses aliases DEVEM permanecer desconhecidos, sem inferência

#### Scenario: Alias enriquecido pela nova aquisição
- **WHEN** a nova aquisição de short interest trouxer ISIN e empresa para um ticker
- **THEN** o ISIN DEVE ser registrado como alias com a fonte B3

#### Scenario: Mudança de ticker preserva histórico
- **WHEN** um instrumento passa a ser negociado por outro ticker
- **THEN** o alias anterior DEVE permanecer consultável com sua vigência ou observação

### Requirement: Cotações diárias normalizadas

O sistema DEVE persistir cotações diárias por instrumento, data de negociação e
segmento com mínimo, máximo, médio, último, quantidade de negócios, volume
financeiro e quantidade de instrumentos, sem criar campo de abertura inexistente
na fonte.

#### Scenario: CSV consolidado normalizado
- **WHEN** um arquivo consolidado da B3 é importado
- **THEN** cada linha elegível DEVE gerar uma cotação com os campos reais da fonte

#### Scenario: Filtro de segmento preservado
- **WHEN** o arquivo contém linhas de segmentos diferentes de `CASH`
- **THEN** apenas as linhas `CASH` DEVEM virar cotações normalizadas, preservando o CSV bruto com todas as linhas

#### Scenario: Chave natural idempotente
- **WHEN** a mesma cotação (instrumento, data e segmento) é reprocessada
- **THEN** o sistema NÃO DEVE duplicar o registro nem sobrescrever valores idênticos

### Requirement: Proveniência do arquivo consolidado da B3

O sistema DEVE registrar cada arquivo consolidado utilizado com data de
negociação, caminho relativo à raiz lógica do acervo, hash do conteúdo, execução
de importação e instante de processamento, mantendo o CSV bruto inalterado no
local.

#### Scenario: Arquivo registrado com caminho relativo
- **WHEN** um CSV diário é importado
- **THEN** sua proveniência DEVE guardar caminho relativo à raiz lógica, sem mover nem renomear o arquivo

#### Scenario: Conteúdo alterado detectado
- **WHEN** o CSV de uma data já registrada possui hash diferente
- **THEN** o sistema DEVE registrar a divergência e importar como nova proveniência sem apagar o arquivo original

### Requirement: Semântica das datas de mercado

O sistema DEVE distinguir data de negociação, data de referência, data de
publicação e data de processamento; quando o legado não fornecer a data
semântica, o campo correspondente DEVE ficar desconhecido, sem inferência.

#### Scenario: Data de negociação da cotação
- **WHEN** uma linha do CSV consolidado possui `RptDt`
- **THEN** essa data DEVE ser persistida como data de negociação

#### Scenario: Snapshot legado sem data de referência
- **WHEN** uma carteira legada possui apenas `cached_at`
- **THEN** o instante observado DEVE vir de `cached_at` e a data de referência DEVE ficar desconhecida

#### Scenario: Data de processamento da importação
- **WHEN** uma execução de importação termina
- **THEN** o instante de processamento DEVE ser registrado na execução, distinto das datas do dado

### Requirement: Séries históricas de índice de referência

O sistema DEVE persistir fechamentos de índice por índice e data, permitindo
atualização do ano corrente e tratando anos anteriores como imutáveis; mudança de
versão de schema DEVE invalidar séries geradas por versão anterior.

#### Scenario: Fechamento persistido por índice e data
- **WHEN** uma série anual de índice é importada ou adquirida
- **THEN** cada fechamento DEVE ser persistido pela chave (índice, data)

#### Scenario: Ano corrente atualizado
- **WHEN** a série do ano corrente é revalidada e traz fechamentos novos ou corrigidos
- **THEN** o sistema DEVE completar ou atualizar os fechamentos do ano corrente

#### Scenario: Ano anterior imutável
- **WHEN** um ano anterior já possui fechamentos persistidos
- **THEN** o sistema NÃO DEVE sobrescrevê-los com valores diferentes

### Requirement: Short interest por instrumento e data

O sistema DEVE persistir saldos de ações alugadas por instrumento e data de
referência, preservando a quantidade inteira e aceitando campos opcionais de
ISIN, empresa, tipo e mercado quando a fonte os fornecer.

#### Scenario: Saldo diário persistido
- **WHEN** um mapa diário de ações alugadas é importado ou adquirido
- **THEN** cada ticker presente DEVE virar um saldo por instrumento e data de referência

#### Scenario: Legado sem campos enriquecidos
- **WHEN** o cache legado contém apenas ticker para saldo
- **THEN** ISIN, empresa, tipo e mercado DEVEM permanecer nulos

#### Scenario: Nova aquisição enriquece identidade
- **WHEN** a nova aquisição da tabela BDI recebe ISIN, empresa, tipo e mercado
- **THEN** esses campos DEVEM ser persistidos junto ao saldo e usados para enriquecer aliases do instrumento

### Requirement: Snapshot observado de carteira de índice

O sistema DEVE persistir snapshots observados da carteira de índice com índice,
instrumentos, instante de observação e data de referência quando conhecida; a
carteira corrente DEVE ser o snapshot válido mais recente e um novo snapshot só
é gravado quando o conteúdo muda.

#### Scenario: Snapshot legado importado uma vez
- **WHEN** um cache `portfolio_<ÍNDICE>.json` é importado
- **THEN** o sistema DEVE criar um snapshot com os instrumentos e o instante observado derivado de `cached_at`

#### Scenario: Carteira corrente é o snapshot mais recente
- **WHEN** existem vários snapshots de um índice
- **THEN** a consulta de carteira corrente DEVE retornar os instrumentos do snapshot mais recente

#### Scenario: Conteúdo idêntico não cria snapshot novo
- **WHEN** uma nova observação traz a mesma composição do snapshot anterior
- **THEN** o sistema NÃO DEVE duplicar o snapshot

### Requirement: Snapshot de listagem de fundos

O sistema DEVE persistir snapshots de listagem de fundos com tipo, total de
registros, completude e instante de observação; uma listagem completa válida DEVE
prevalecer e uma listagem incompleta NÃO DEVE substituir a última completa.

#### Scenario: Listagem completa prevalece
- **WHEN** uma coleta de fundos atinge o total de registros esperado
- **THEN** o sistema DEVE persistir o snapshot como completo e usá-lo na resolução de identidade

#### Scenario: Listagem incompleta não substitui
- **WHEN** uma coleta termina com menos registros que o total esperado
- **THEN** a última listagem completa persistida DEVE permanecer vigente

### Requirement: Proventos estruturados com proveniência documental

O sistema DEVE persistir proventos com instrumento, tipo, datas de base,
pagamento e informação, valor por unidade, período de referência, isenção e
proveniência documental; eventos de dividendo de BDR são proventos e eventos
societários sem fonte disponível ficam fora desta etapa.

#### Scenario: Provento B3 estruturado
- **WHEN** um documento estruturado da B3 produz um provento
- **THEN** todos os campos extraíveis e a referência relativa ao documento DEVEM ser persistidos

#### Scenario: Provento de BDR
- **WHEN** um aviso BDR produz um evento de dividendo
- **THEN** ele DEVE ser persistido como provento com referência ao PDF original

#### Scenario: Evento societário sem fonte
- **WHEN** não existe fonte para split, grupamento ou bonificação
- **THEN** o sistema NÃO DEVE criar registro desses eventos

### Requirement: Deduplicação e prioridade de proventos

O sistema DEVE deduplicar proventos pela chave natural (instrumento, tipo, datas
e valor) e preservar a fonte de origem sem recalcular valores; quando mais de
uma fonte descrever o mesmo provento, a prioridade configurada DEVE ser
registrada.

#### Scenario: Mesmo provento em fontes diferentes
- **WHEN** B3 e Fundamentus descrevem o mesmo provento
- **THEN** o sistema NÃO DEVE duplicar o registro e DEVE preservar a prioridade da fonte B3

#### Scenario: Valor legado não recalculado
- **WHEN** um provento legado possui valor com cinco casas decimais
- **THEN** o valor DEVE ser preservado exatamente como importado

### Requirement: Importação legada idempotente e retomável

O sistema DEVE importar os stores legados de mercado em lotes transacionais, com
chaves naturais ou hashes, sem modificar os arquivos de origem, registrando
execução, contagens e checkpoint e permitindo retomada após falha; campos
ausentes no legado ficam nulos ou desconhecidos.

#### Scenario: Reprocessamento sem duplicação
- **WHEN** a mesma fonte legada é importada novamente
- **THEN** os registros já confirmados NÃO DEVEM ser duplicados

#### Scenario: Falha de lote sem resíduo parcial
- **WHEN** um lote falha durante a importação
- **THEN** o lote DEVE ser revertido, a execução registrada como falha e o checkpoint anterior mantido

#### Scenario: Arquivos legados intactos
- **WHEN** uma importação termina com sucesso ou falha
- **THEN** os arquivos CSV, JSON, HTML e PDF de origem DEVEM permanecer inalterados

### Requirement: Migração e cutover explícitos por domínio

O sistema DEVE controlar a fonte ativa do domínio de mercado em `cutover_state`: antes do cutover consome o legado; após importação, validação de equivalência e backup verificado, ativa SQLite automaticamente ou por operação manual, e os consumidores leem apenas os repositórios; o cutover é one-way e restauração de backup mantém SQLite, sem retorno ao tratamento legado.

#### Scenario: Validação de equivalência bloqueia cutover
- **WHEN** a validação de equivalência não é aprovada
- **THEN** o cutover DEVE ser bloqueado e a fonte legada preservada

#### Scenario: Cutover gera backup obrigatório
- **WHEN** o cutover é aprovado
- **THEN** um backup verificado DEVE ser gerado antes da ativação de SQLite

#### Scenario: Pós-cutover lê somente SQLite
- **WHEN** a fonte ativa do domínio é SQLite
- **THEN** os consumidores NÃO DEVEM ler os stores JSON/CSV legados como fonte de dados

#### Scenario: Rollback devolve o legado
- **WHEN** o operador solicita restauração de backup ou rollback após o cutover
- **THEN** a operação NÃO DEVE reativar a fonte legada; dados DEVEM ser recuperados no SQLite e a fonte ativa DEVE permanecer SQLite

### Requirement: Operação de migração explícita e fora do arranque

A migração e o cutover do domínio de mercado DEVEM ocorrer automaticamente quando o domínio ainda está em `legacy`, sob exclusividade de escrita e com retomada após falha, e também DEVEM poder ser disparados por operação explícita idempotente.

#### Scenario: Automação migra o domínio no uso da aplicação
- **WHEN** a aplicação inicia ou executa uma operação e o domínio de mercado está em `legacy` com legado íntegro
- **THEN** a automação DEVE importar, validar, gerar backup e ativar SQLite sem comando manual

#### Scenario: Arranque não migra nem altera cutover
- **WHEN** a aplicação inicia com o domínio de mercado já em SQLite ou sem legado elegível
- **THEN** o arranque NÃO DEVE importar dados de mercado nem mudar a fonte ativa desse domínio

#### Scenario: Operação manual continua disponível
- **WHEN** o usuário executa a operação explícita de migração do mercado
- **THEN** ela DEVE executar a mesma sequência de forma idempotente e reportar o estado atual

#### Scenario: Repetição após sucesso
- **WHEN** a operação de migração é executada novamente após cutover concluído
- **THEN** ela DEVE reportar o estado atual sem duplicar dados nem repetir a ativação

#### Scenario: Falha mantém o legado
- **WHEN** a importação ou a validação falha durante a automação ou a operação manual
- **THEN** a fonte ativa DEVE permanecer `legacy` e a falha DEVE ser registrada para retomada

### Requirement: Matriz decimal e conversão central de mercado

Campos decimais de mercado DEVEM seguir a matriz de `docs/misc/persistence.md` e
o componente central de decimais: preços, volume financeiro e fechamentos de
índice em INTEGER escalado; quantidades em inteiro; valores de provento em TEXT
canônico enquanto a precisão variável não for medida; `float` é proibido.

#### Scenario: Preço convertido sem perda
- **WHEN** um preço com duas casas é persistido e recuperado
- **THEN** o valor recuperado DEVE ser numericamente igual ao original

#### Scenario: Volume financeiro de grande magnitude
- **WHEN** um volume financeiro de bilhões é escalado
- **THEN** ele DEVE caber em INTEGER de 64 bits sem overflow, e overflow futuro DEVE falhar explicitamente

#### Scenario: Provento com precisão variável
- **WHEN** um provento com cinco casas é persistido
- **THEN** todas as casas DEVEM ser preservadas em TEXT canônico

### Requirement: Equivalência dos consumidores após cutover

Após o cutover, os consumidores DEVEM receber os mesmos modelos e valores de
antes (`TradeDay`, `IndexClose`, carteiras, identidades, saldos e proventos), sem
alterar cálculos, telas ou resultados.

#### Scenario: TradeDay reconstruído equivalente
- **WHEN** uma cotação persistida é convertida para o modelo de domínio
- **THEN** todos os campos DEVEM ser equivalentes ao resultado do parser sobre o CSV original

#### Scenario: Série de índice equivalente
- **WHEN** a série persistida é consultada em um intervalo
- **THEN** os fechamentos DEVEM coincidir com a série obtida anteriormente do cache

#### Scenario: Carteira e identidade equivalentes
- **WHEN** a listagem de uma carteira ou a identidade de um fundo é consultada
- **THEN** os tickers e atributos DEVEM preservar o comportamento e os valores anteriores

### Requirement: Fronteira com documentos e fundamentos

O sistema NÃO DEVE persistir nesta etapa o catálogo de documentos, HTML de
informe mensal ou textos; PDFs e HTML permanecem arquivos originais e proventos
apenas referenciam o documento de origem.

#### Scenario: Informe mensal fora do domínio de mercado
- **WHEN** a importação legada de mercado encontra HTML de informe mensal
- **THEN** ele NÃO DEVE ser importado como dado de mercado

#### Scenario: Aviso BDR como origem de provento
- **WHEN** um provento de BDR é persistido
- **THEN** seu documento PDF DEVE ser referenciado por caminho relativo, sem catálogo documental nesta etapa
