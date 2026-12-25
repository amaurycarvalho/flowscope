# persistencia-fundamentos Specification

## Purpose

Persistir no SQLite as observações estruturadas da análise fundamentalista por instrumento e data, com projeção tipada, payload versionado, importação legada sem recálculo, cutover explícito e preservação do histórico.

## Requirements

### Requirement: Observação fundamental por instrumento e data

O sistema DEVE identificar cada observação pela combinação `(instrumento_id, data)`, em que `data` é a data solicitada na carga, e DEVE armazenar `data_referencia` separadamente, sem usá-la como chave.

#### Scenario: Mesma data solicitada
- **WHEN** a análise de um instrumento é registrada para a data `D`
- **THEN** a observação DEVE ser identificada por `(instrumento_id, D)`, preservando a `data_referencia` da fonte no conteúdo

#### Scenario: Datas distintas do mesmo instrumento
- **WHEN** o mesmo instrumento é analisado para as datas `D1` e `D2`
- **THEN** o sistema DEVE manter duas observações independentes, uma por data

### Requirement: Projeção tipada com payload versionado

Cada observação DEVE ser persistida com colunas tipadas para chaves, metadados e indicadores promovidos e com um payload JSON versionado contendo a análise completa, registrando `schema_version`, completude, `parser_version` quando aplicável e `fetched_at`.

#### Scenario: Colunas e payload coerentes
- **WHEN** uma observação é gravada
- **THEN** as colunas tipadas e o payload DEVEM ser produzidos a partir do mesmo resultado, permitindo reconstruir a análise completa sem reprocessar as fontes

#### Scenario: Reconstrução fiel
- **WHEN** uma observação é lida do banco
- **THEN** o sistema DEVE reconstruir o resultado estruturado com os mesmos valores da observação gravada, preservando números, datas, enums e classificação

### Requirement: Classes heterogêneas sem modelo artificial

O sistema DEVE persistir observações de ações, FIIs, FIAGROs, ETFs, BDRs e demais classes suportadas sem criar tabelas ou entidades artificiais por classe, mantendo a classificação tipada e as particularidades de cada classe no payload versionado.

#### Scenario: Particularidade de classe preservada
- **WHEN** uma observação de FII contém campos específicos como taxa de capitalização, vacância ou índice de cotistas e uma observação de BDR contém dados do depositário e país de origem
- **THEN** as particularidades DEVEM ser recuperáveis da observação sem exigir a mesma combinação de colunas para todas as classes

#### Scenario: Classificação preservada
- **WHEN** uma observação de qualquer classe é gravada
- **THEN** o tipo, o subtipo e a fonte de classificação DEVEM ser recuperáveis da projeção tipada

### Requirement: Ausência distinta de zero

O sistema DEVE preservar a diferença entre ausência de dado e valor zero em todas as representações persistidas, usando ausência relacional e nulo no payload quando o dado não existir, sem substituir por zero.

#### Scenario: Valor ausente permanece ausente
- **WHEN** um indicador da análise não foi informado pela fonte
- **THEN** a coluna correspondente DEVE permanecer nula e o payload DEVE conter ausência, não zero

#### Scenario: Zero explícito permanece zero
- **WHEN** a análise registra um indicador com valor zero
- **THEN** o sistema DEVE persistir zero na coluna e no payload, distinto de ausência

### Requirement: Janela de leitura e arquivo preservado

O sistema DEVE manter a leitura read-through restrita à versão de schema atual e à janela de 365 dias, DEVE manter as consultas históricas existentes restritas à mesma janela e DEVE preservar no banco as observações fora da janela sem expurgá-las automaticamente nesta etapa.

#### Scenario: Leitura corrente só com versão atual
- **WHEN** existe observação na janela de 365 dias produzida por versão de schema anterior à atual
- **THEN** o sistema NÃO DEVE servi-la como acerto do dia e DEVE recomputar a análise

#### Scenario: Observação expirada não é servida
- **WHEN** uma observação tem data anterior ao limite de 365 dias
- **THEN** as leituras e consultas históricas existentes NÃO DEVEM devolvê-la

#### Scenario: Arquivo não é descartado
- **WHEN** uma observação expira pela janela de leitura
- **THEN** o registro correspondente DEVE permanecer arquivado no banco, sem expurgo automático implícito

#### Scenario: Histórico tolerante a versões antigas
- **WHEN** uma consulta histórica dentro da janela abrange observações de versões de schema anteriores
- **THEN** o sistema DEVE devolvê-las, preservando os campos disponíveis e identificando a versão de cada observação

### Requirement: Política de falhas, parcialidade e imutabilidade

O sistema NÃO DEVE registrar observações de falha total da análise. Observações parciais DEVEM poder ser substituídas no mesmo dia por uma computação melhor, observações completas DEVEM permanecer imutáveis no mesmo dia e um bypass explícito DEVE permitir sobrescrever uma observação completa.

#### Scenario: Falha total não é registrada
- **WHEN** a análise termina com erro
- **THEN** nenhuma observação DEVE ser gravada para a data

#### Scenario: Parcial substituída no mesmo dia
- **WHEN** existe observação parcial para a data e uma nova computação produz uma observação com identidade da fonte
- **THEN** a observação parcial DEVE ser substituída pela nova

#### Scenario: Completa imutável no mesmo dia
- **WHEN** já existe observação completa para a data
- **THEN** o sistema NÃO DEVE substituí-la, exceto por bypass explícito

### Requirement: Persistência atômica e tolerância a falhas

O sistema DEVE gravar cada observação de forma atômica e transacional, sem escrita parcial, e DEVE tratar ausência ou conteúdo inválido como ausência de observação na leitura.

#### Scenario: Gravação atômica
- **WHEN** uma observação é gravada
- **THEN** ou a observação completa é confirmada, ou nenhuma alteração parcial permanece no armazenamento

#### Scenario: Registro inválido na leitura
- **WHEN** o conteúdo persistido de uma observação não puder ser interpretado
- **THEN** o sistema DEVE tratá-lo como ausência e permitir a recomputação

### Requirement: Importação legada idempotente e sem recálculo

O sistema DEVE importar as observações de fundamentos dos arquivos legados por ticker pelo framework de importação, preservando versão de schema, completude, versão de parser, `fetched_at`, valores e histórico, sem recalcular a análise e sem alterar os arquivos de origem.

#### Scenario: Preservação sem recálculo
- **WHEN** uma observação legada é importada
- **THEN** o sistema DEVE preservar `schema_version`, completude, `parser_version`, `fetched_at` e o conteúdo estruturado sem executar o pipeline de análise

#### Scenario: Reexecução idempotente
- **WHEN** a importação é reexecutada para o mesmo legado
- **THEN** o sistema NÃO DEVE duplicar observações nem alterar observações já confirmadas com o mesmo conteúdo

#### Scenario: Retomada após falha
- **WHEN** um lote falha durante a importação
- **THEN** os dados e o progresso do lote DEVEM ser revertidos, a falha registrada e a retomada DEVE prosseguir do último checkpoint consistente

#### Scenario: Fonte somente leitura
- **WHEN** a importação termina com sucesso ou falha
- **THEN** os arquivos legados DEVEM permanecer inalterados no local

### Requirement: Identidade por ticker na importação

Ao importar uma observação, o sistema DEVE resolver o instrumento pelo alias de ticker ativo e, na ausência dele, por alias histórico; se não houver instrumento correspondente, DEVE criar um instrumento mínimo com o alias de ticker observado, sem inventar outros aliases.

#### Scenario: Ticker já registrado
- **WHEN** o ticker legado corresponde a um alias ativo de instrumento
- **THEN** a observação DEVE ser vinculada ao `instrumento_id` existente

#### Scenario: Ticker histórico
- **WHEN** o ticker legado corresponde apenas a um alias histórico
- **THEN** a observação DEVE ser vinculada ao instrumento correspondente, sem reativar ou duplicar o alias

#### Scenario: Ticker desconhecido
- **WHEN** o ticker legado não corresponde a nenhum alias
- **THEN** o sistema DEVE criar um instrumento mínimo com alias de ticker e vinculá-lo à observação, registrando a criação no relatório de importação

### Requirement: Representação decimal centralizada

Toda conversão decimal da persistência fundamentalista DEVE usar o componente central de decimais, rejeitar `float` e respeitar a matriz/inventário documentados antes de fixar escalas, preservando a representação exata.

#### Scenario: Derivados preservados com precisão variável
- **WHEN** um indicador derivado de precisão variável é persistido e lido
- **THEN** o valor decimal DEVEM ser reconstruído exatamente, sem arredondamento silencioso

#### Scenario: Escala fixa somente após medição
- **WHEN** um campo é promovido para coluna escalada
- **THEN** a matriz/inventário DEVE registrar sua estratégia, escala, precisão e política antes do uso, e o valor fora dos limites DEVE falhar explicitamente

#### Scenario: Valor float rejeitado
- **WHEN** um valor `float` tenta ser persistido como decimal fundamentalista
- **THEN** a gravação DEVE falhar explicitamente

### Requirement: Validação de equivalência e cutover explícito

O cutover do domínio `fundamentos` DEVE exigir validação de equivalência aprovada e backup verificado, ocorrer automaticamente após importação/validação bem-sucedidas ou por operação explícita idempotente, ser one-way e não permitir retorno ao tratamento legado.

#### Scenario: Validação compara legado e banco
- **WHEN** a validação de equivalência é executada
- **THEN** ela DEVE comparar contagens, instrumentos, datas, versão de schema, completude, `parser_version`, `fetched_at`, conteúdo decodificado do payload, coerência da projeção tipada e distinção entre ausência e zero

#### Scenario: Validação reprovada bloqueia cutover
- **WHEN** alguma verificação de equivalência reprova
- **THEN** o cutover NÃO DEVE ativar o SQLite e a fonte legada DEVE permanecer ativa

#### Scenario: Cutover gera backup e ativa SQLite
- **WHEN** a validação é aprovada e o cutover é solicitado ou executado pela automação
- **THEN** o sistema DEVE gerar backup verificado e ativar `active_source='sqlite'` apenas para o domínio `fundamentos`

#### Scenario: Rollback restaura o legado
- **WHEN** o operador solicita restauração de backup ou rollback após o cutover
- **THEN** o backup DEVE ser restaurado para recuperação de dados no SQLite e a fonte ativa NÃO DEVE voltar a `legacy`

#### Scenario: Arranque não migra
- **WHEN** a aplicação inicia com o domínio `fundamentos` já em SQLite ou sem legado elegível
- **THEN** nenhuma importação ou alteração de `cutover_state` DEVE ser executada para esse domínio

#### Scenario: Automação migra o domínio
- **WHEN** a aplicação usa o domínio `fundamentos` com fonte ativa `legacy` e o legado está íntegro
- **THEN** importação, validação, backup e ativação de SQLite DEVEM ocorrer sem comando manual, respeitando o lock de migração

#### Scenario: Falha mantém o legado
- **WHEN** importação ou validação falha durante a automação
- **THEN** nenhuma alteração de `cutover_state` para SQLite DEVE ocorrer e a falha DEVE ser registrada

### Requirement: Consumidores preservados pela fonte ativa

Os consumidores existentes de fundamentos DEVEM manter os mesmos dados, cálculos, contratos de leitura e escrita e comportamento visível antes e depois do cutover, selecionando legado ou SQLite pela fonte ativa do domínio.

#### Scenario: Antes do cutover
- **WHEN** a fonte ativa de `fundamentos` é `legacy`
- **THEN** os consumidores DEVEM continuar usando o store legado com o mesmo comportamento anterior

#### Scenario: Depois do cutover
- **WHEN** a fonte ativa de `fundamentos` é `sqlite`
- **THEN** leituras e gravações DEVEM usar somente o repositório SQLite, sem dual-write e sem ler o JSON legado como fonte de verdade

#### Scenario: Mesmos resultados
- **WHEN** a mesma observação é lida antes e depois do cutover
- **THEN** os consumidores DEVEM receber os mesmos valores e produzir os mesmos cálculos e apresentações

### Requirement: Operação explícita de migração de fundamentos

O sistema DEVE oferecer uma operação explícita `flowscope persistencia migrar-fundamentos` que executa importar, validar, gerar backup e ativar SQLite, retornando relatório estruturado e impedindo a ativação se importação ou validação falhar.

#### Scenario: Migração bem-sucedida
- **WHEN** a operação é executada com o legado íntegro
- **THEN** o relatório DEVE indicar sucesso, o estado ativo e o backup gerado

#### Scenario: Reexecução após cutover
- **WHEN** a operação é executada novamente após o cutover
- **THEN** o relatório DEVE informar o estado atual sem duplicar dados nem repetir a ativação
