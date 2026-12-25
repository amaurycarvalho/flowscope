# persistencia-motores-analiticos Specification

## Purpose

Persistir de forma histórica e versionada os resultados dos motores analíticos determinísticos, com identidade lógica, perfil/parâmetros, versão de algoritmo, fingerprint das entradas, status, payload versionado, snapshots de insumos compartilhados, mapeamento decimal por uso, importação legada sem recálculo e cutover explícito.

## Requirements

### Requirement: Escopo determinístico da capability

A capability DEVE persistir somente resultados de motores determinísticos: Graham/Buffett completo, perfil `GB_SIMPLE_V1`, análise técnica e avaliação fundamentalista relativa. Avaliações por documento ou de IA, como `guidance`, inferências de direitos/obrigações e avaliação qualitativa, NÃO DEVEM ser migradas nem gravadas por esta capability nesta etapa.

#### Scenario: Resultado determinístico é persistido
- **WHEN** um motor determinístico conclui uma avaliação completa, simplificada, técnica ou relativa
- **THEN** o resultado DEVE ser gravado pelo repositório de motores analíticos com sua identidade e payload versionado

#### Scenario: Avaliação por documento ou IA não é alvo
- **WHEN** a importação de motores analíticos é executada
- **THEN** os arquivos de `guidance`, de inferências de direitos/obrigações e de avaliação qualitativa DEVEM permanecer inalterados e fora do banco desta capability

### Requirement: Identidade lógica do resultado analítico

Cada resultado DEVE registrar instrumento resolvido pela identidade de ativo, ticker observado, tipo de análise, perfil, versão do algoritmo, data de referência quando aplicável, fingerprint das entradas quando disponível, status e versão de schema do payload, além do payload versionado completo.

#### Scenario: Motores e perfis distintos não se confundem
- **WHEN** o mesmo instrumento possui resultado Graham/Buffett completo e resultado `GB_SIMPLE_V1` para a mesma data
- **THEN** eles DEVEM ser recuperáveis separadamente por tipo de análise e perfil, sem misturar históricos

#### Scenario: Versões distintas preservadas
- **WHEN** uma avaliação é produzida com nova versão de algoritmo, critérios ou perfil
- **THEN** o resultado e a execução anteriores DEVEM permanecer recuperáveis com suas versões originais

### Requirement: Histórico append-only de execuções

Cada resultado concluído DEVE ser anexado ao histórico sem sobrescrever silenciosamente uma execução anterior; o histórico e a evolução DEVEM expor todas as execuções preservadas e a leitura corrente DEVE selecionar o resultado mais recente compatível com a identidade solicitada.

#### Scenario: Nova execução preserva anterior
- **WHEN** uma nova avaliação é gravada para o mesmo instrumento e tipo de análise
- **THEN** a execução anterior DEVE permanecer recuperável com seu payload, versões e recomendações

#### Scenario: Leitura corrente escolhe resultado compatível
- **WHEN** existem execuções de perfis ou versões diferentes para o mesmo instrumento
- **THEN** a leitura corrente DEVE retornar somente a mais recente compatível com o tipo, perfil e versão solicitados

### Requirement: Fingerprint e invalidação de cache

A leitura de cache DEVE retornar um resultado persistido somente quando tipo de análise, perfil, versão do algoritmo e fingerprint das entradas correntes coincidirem. Divergência de dados, algoritmo ou perfil DEVE invalidar o acerto de cache sem apagar o histórico, e o novo cálculo DEVE ocorrer em background, nunca na renderização.

#### Scenario: Fingerprint compatível evita recálculo
- **WHEN** o job de atualização encontra resultado persistido com perfil, versão e fingerprint das entradas iguais aos correntes
- **THEN** o resultado DEVE ser reutilizado sem executar novamente o motor

#### Scenario: Dado alterado invalida o acerto
- **WHEN** uma entrada usada pelo motor muda e o fingerprint corrente diverge do persistido
- **THEN** o resultado antigo NÃO DEVE ser servido como acerto de cache, DEVE permanecer no histórico e um novo resultado DEVE ser calculado e anexado em background

#### Scenario: Algoritmo ou perfil alterado invalida o acerto
- **WHEN** a versão do algoritmo ou o perfil configurado muda
- **THEN** resultados de versão ou perfil anteriores NÃO DEVEM ser servidos como acerto de cache, preservando-os no histórico

#### Scenario: Renderização não calcula
- **WHEN** a grade, a evolução ou o mapa mental são exibidos
- **THEN** eles DEVEM apenas ler o resultado persistido, sem validar fingerprint nem executar o motor

### Requirement: Status e falha sem resultado

Cada resultado DEVE registrar status explícito, incluindo `available` e `insufficient_data` quando o motor produz uma avaliação válida com dados insuficientes. Falha total do motor NÃO DEVE ser gravada como resultado analítico.

#### Scenario: Insuficiência é resultado válido
- **WHEN** o motor conclui com dados insuficientes e status `insufficient_data`
- **THEN** o resultado DEVE ser persistido e recuperável com esse status, distinto de ausência de avaliação

#### Scenario: Falha total não é registrada
- **WHEN** o motor termina com erro sem produzir resultado
- **THEN** nenhuma linha de resultado DEVE ser gravada para a execução

### Requirement: Payload versionado e reconstrução fiel

Cada resultado DEVE armazenar payload JSON versionado, decodificável pelo codec do respectivo tipo de análise, permitindo reconstruir o resultado estruturado completo com os mesmos valores, números, datas, enums e classificações, sem reprocessar as fontes e sem alterar critérios ou fórmulas.

#### Scenario: Ida e volta fiel
- **WHEN** um resultado de qualquer motor determinístico é gravado e lido novamente
- **THEN** o objeto reconstruído DEVE ser equivalente ao original, preservando números, datas, enums, fontes, limitações e recomendações

#### Scenario: Versão antiga permanece legível
- **WHEN** um resultado histórico de versão de schema anterior é lido dentro da política de leitura
- **THEN** o sistema DEVE decodificá-lo preservando os campos disponíveis e identificando sua versão

### Requirement: Snapshot analítico imutável

Insumos compartilhados por resultados, como a composição de universo da avaliação relativa, DEVEM ser persistidos como snapshot analítico imutável endereçado por hash, com tipo, versão e payload versionado. Resultados DEVEM poder referenciar o hash do snapshot sem duplicá-lo.

#### Scenario: Snapshot recuperado por hash
- **WHEN** um resultado referencia um snapshot de universo pelo hash
- **THEN** o snapshot correspondente DEVE ser recuperável com sua composição, filtros e data de captura

#### Scenario: Mesmo snapshot é idempotente
- **WHEN** um snapshot de mesmo hash é gravado novamente
- **THEN** ele NÃO DEVE ser duplicado nem alterado

#### Scenario: Conteúdo diferente gera novo snapshot
- **WHEN** a composição ou os filtros do universo mudam
- **THEN** um novo snapshot com novo hash DEVE ser persistido sem sobrescrever o anterior

### Requirement: Representação decimal classificada por uso

A matriz decimal DEVE classificar cada campo analítico por uso a jusante: campo usado em cálculo, comparação, ordenação ou agregação DEVE ir para coluna `INTEGER` escalada com unidade, escala e limites documentados; campo apenas de apresentação ou metadado DEVE ficar no payload/TEXT canônico. Exceção de precisão variável sem escala segura DEVE permanecer como TEXT canônico exato documentado, sem arredondamento silencioso, usando a conversão central e rejeitando `float`.

#### Scenario: Campo usado em cálculo é escalado
- **WHEN** um campo analítico é relido para comparação, cálculo, ordenação ou agregação
- **THEN** ele DEVE ser promovido para coluna escalada com escala e unidade registradas na matriz, com ida e volta exata

#### Scenario: Campo apenas de apresentação fica no payload
- **WHEN** um campo analítico serve apenas para apresentação ou metadado
- **THEN** ele DEVE permanecer no payload versionado sem coluna decimal dedicada

#### Scenario: Exceção de precisão variável
- **WHEN** um campo usado em cálculo tem precisão variável sem escala e regra de arredondamento de negócio documentáveis
- **THEN** ele DEVE permanecer como TEXT decimal canônico exato, com a exceção registrada na matriz

#### Scenario: Campo sem classificação bloqueia schema
- **WHEN** um campo decimal analítico é proposto sem classificação de uso e estratégia na matriz
- **THEN** o schema correspondente NÃO DEVE ser aprovado

#### Scenario: Valor float é rejeitado
- **WHEN** um valor `float` tenta ser persistido como campo decimal analítico
- **THEN** a gravação DEVE falhar explicitamente

### Requirement: Importação legada idempotente e sem recálculo

O sistema DEVE importar `fundamental-ratings/*.jsonl` e `fundamental-ratings-simple/*.jsonl` pelo framework de importação, preservando versão de schema, perfil, versões de algoritmo/critérios/parâmetros, fingerprint existente, `execution_id`, `created_at`, valores e histórico, sem recalcular e sem alterar os arquivos de origem.

#### Scenario: Preservação sem recálculo
- **WHEN** uma linha legada é importada
- **THEN** o sistema DEVE preservar seus campos de versão, perfil, fingerprint existente, data, valores e recomendações sem executar o motor

#### Scenario: Reexecução idempotente
- **WHEN** a importação é reexecutada para o mesmo legado
- **THEN** o sistema NÃO DEVE duplicar resultados nem alterar resultados já confirmados com o mesmo conteúdo

#### Scenario: Retomada após falha
- **WHEN** um lote falha durante a importação
- **THEN** os dados e o progresso do lote DEVEM ser revertidos, a falha registrada e a retomada DEVE prosseguir do último checkpoint consistente

#### Scenario: Fonte somente leitura
- **WHEN** a importação termina com sucesso ou falha
- **THEN** os arquivos legados DEVEM permanecer inalterados no local

#### Scenario: Identidade de ticker legado
- **WHEN** um ticker legado é importado
- **THEN** ele DEVE ser resolvido pela identidade de ativo vigente e, sem instrumento correspondente, criar instrumento mínimo com o alias observado, sem inventar outros aliases

### Requirement: Resultado legado sem fingerprint

Resultado importado sem fingerprint DEVE permanecer recuperável como histórico e último resultado conhecido para exibição e evolução, mas NÃO DEVE satisfazer o acerto de cache baseado em fingerprint. O job de atualização PODE calcular novo resultado compatível e anexá-lo ao histórico.

#### Scenario: Exibição mantém último conhecido
- **WHEN** existe resultado legado sem fingerprint para o ticker e perfil configurados
- **THEN** a exibição DEVE poder mostrar o último resultado conhecido sem recalcular

#### Scenario: Cache hit exige fingerprint
- **WHEN** a validação de cache encontra apenas resultado importado sem fingerprint
- **THEN** ele NÃO DEVE ser tratado como acerto de cache e o cálculo em background DEVE ser permitido

#### Scenario: Novo resultado compatível assume a leitura corrente
- **WHEN** o job calcula e grava resultado com fingerprint corrente
- **THEN** ele DEVE passar a ser a leitura corrente para a identidade e data solicitadas, preservando o importado no histórico

### Requirement: Equivalência, cutover explícito e rollback

O domínio `motores_analiticos` DEVE selecionar legado ou SQLite por fonte ativa, sem dual-write. O cutover DEVE exigir validação de equivalência aprovada e backup verificado, ocorrer automaticamente após importação/validação bem-sucedidas ou por operação explícita idempotente, ser one-way e não permitir retorno ao tratamento legado; os arquivos legados permanecem no local até a consolidação com TTL.

#### Scenario: Validação compara legado e banco
- **WHEN** a validação de equivalência é executada
- **THEN** ela DEVE comparar contagens, históricos por instrumento/ticker, perfis, versões, fingerprints existentes, payload decodificado e distinção entre ausência e zero

#### Scenario: Validação reprovada bloqueia cutover
- **WHEN** alguma verificação de equivalência reprova
- **THEN** o cutover NÃO DEVE ativar o SQLite e a fonte legada DEVE permanecer ativa

#### Scenario: Cutover gera backup e ativa SQLite
- **WHEN** a validação é aprovada e o cutover é solicitado ou executado pela automação
- **THEN** o sistema DEVE gerar backup verificado e ativar `active_source='sqlite'` apenas para `motores_analiticos`

#### Scenario: Rollback restaura o legado
- **WHEN** o operador solicita restauração de backup ou rollback após o cutover
- **THEN** o backup DEVE ser restaurado para recuperação de dados no SQLite e a fonte ativa NÃO DEVE voltar a `legacy`

#### Scenario: Arranque não migra
- **WHEN** a aplicação inicia com o domínio `motores_analiticos` já em SQLite ou sem legado elegível
- **THEN** nenhuma importação ou alteração de `cutover_state` DEVE ser executada para esse domínio

#### Scenario: Automação migra o domínio
- **WHEN** a aplicação usa o domínio `motores_analiticos` com fonte ativa `legacy` e o legado está íntegro
- **THEN** importação, validação, backup e ativação de SQLite DEVEM ocorrer sem comando manual, respeitando o lock de migração

#### Scenario: Falha mantém o legado
- **WHEN** importação ou validação falha durante a automação
- **THEN** nenhuma alteração de `cutover_state` para SQLite DEVE ocorrer e a falha DEVE ser registrada

### Requirement: Operação explícita de migração de motores analíticos

O sistema DEVE oferecer `flowscope persistencia migrar-motores-analiticos` para executar importar, validar, gerar backup e ativar SQLite, retornando relatório estruturado e impedindo a ativação se importação ou validação falhar.

#### Scenario: Operação completa com sucesso
- **WHEN** o comando é executado com legado válido
- **THEN** ele DEVE importar, validar, gerar backup e ativar SQLite, imprimindo relatório JSON estruturado

#### Scenario: Falha impede ativação
- **WHEN** a importação ou a validação falha durante o comando
- **THEN** o comando DEVE retornar erro sem ativar SQLite e informar o motivo no relatório

#### Scenario: Reexecução após cutover não duplica
- **WHEN** o comando é reexecutado após o cutover
- **THEN** ele DEVE informar o estado atual sem duplicar resultados

### Requirement: Consumidores preservados pela fonte ativa

Os consumidores existentes das avaliações completa e simplificada, incluindo grade, evolução, mapa mental e serviços de leitura, DEVEM manter os mesmos dados, cálculos e contratos antes e depois do cutover, selecionando legado ou SQLite pela fonte ativa do domínio.

#### Scenario: Antes do cutover
- **WHEN** a fonte ativa de `motores_analiticos` é `legacy`
- **THEN** os consumidores DEVEM continuar usando os stores legados com o mesmo comportamento anterior

#### Scenario: Depois do cutover
- **WHEN** a fonte ativa de `motores_analiticos` é `sqlite`
- **THEN** leituras e gravações DEVEM usar somente o repositório SQLite, sem dual-write nem leitura do JSONL como fonte de verdade

#### Scenario: Mesmos resultados
- **WHEN** a mesma avaliação é lida antes e depois do cutover
- **THEN** os consumidores DEVEM receber os mesmos valores e produzir os mesmos cálculos e apresentações

### Requirement: Contrato único para motores futuros

As changes `analise-tecnica-ativos` e `avaliacao-fundamentalista-relativa` DEVEM persistir resultados pelo mesmo repositório de motores analíticos, usando tipo de análise, perfil, versão, data e fingerprint, e snapshots de universo quando aplicável, em vez de arquivos JSON/JSONL próprios. Critérios, interpretações e fórmulas dessas análises permanecem inalterados.

#### Scenario: Análise técnica usa o repositório comum
- **WHEN** a análise técnica persiste um resultado para um ticker
- **THEN** ela DEVE gravar identidade, perfil, versão, data de referência e fingerprint no repositório de motores analíticos, sem arquivo JSONL próprio

#### Scenario: Avaliação relativa referencia snapshot
- **WHEN** a avaliação relativa persiste um resultado de ticker
- **THEN** ela DEVE referenciar o hash do snapshot de universo persistido, sem duplicar a composição no resultado

#### Scenario: Regras de negócio preservadas
- **WHEN** as changes ativas são adaptadas à persistência SQLite
- **THEN** seus critérios, interpretações, fórmulas e saídas DEVEM permanecer inalterados
