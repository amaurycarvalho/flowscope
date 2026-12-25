# Spec Delta

## MODIFIED Requirements

### Requirement: Snapshot estável dos resultados de Performance

O sistema DEVE persistir, após cada cálculo de Performance, um snapshot auto-descritivo com versão de schema, origem, data de referência, período, amostragem, base de retorno, instante e payload por benchmark. Antes do cutover reside em `~/.cache/flowscope/performance/latest.json`; após o cutover, somente no SQLite, sem dual-write; escrita atômica e leitura tolerante a ausência, corrupção e schema divergente.

#### Scenario: Snapshot gravado após cálculo da GUI

- **WHEN** o job de Performance da GUI conclui o cálculo de um benchmark
- **THEN** o snapshot DEVE ser gravado com o contexto da carga e o payload calculado na fonte ativa

#### Scenario: Snapshot gravado após atualização headless

- **WHEN** `flowscope atualizar performance` conclui o cálculo
- **THEN** o snapshot DEVE ser gravado com a watchlist, a data resolvida, o período e a amostragem usados na fonte ativa

#### Scenario: Snapshot expõe o contexto do cálculo

- **WHEN** o snapshot é lido por chat, CLI ou MCP
- **THEN** ele DEVE conter `ref_date`, `period_days`, `sampling_method`, `cached_at` e a base de retorno, para que o consumidor descreva corretamente o período e a convenção

#### Scenario: Snapshot corrompido é tratado como ausência

- **WHEN** o snapshot não é válido ou não contém um objeto de resultado
- **THEN** o sistema DEVE tratar o snapshot como ausente, registrar o problema e não falhar a navegação

#### Scenario: Schema divergente é tratado como ausência

- **WHEN** o snapshot tem versão de schema diferente da suportada
- **THEN** o sistema DEVE ignorá-lo, registrar o problema e não misturar resultados de schemas distintos

#### Scenario: Snapshot SQLite substitui o arquivo após o cutover

- **WHEN** o domínio `performance` está com a fonte ativa SQLite e um cálculo é concluído
- **THEN** o snapshot DEVE ser gravado apenas no repositório SQLite e `latest.json` NÃO DEVE ser lido nem escrito como fonte de verdade

## ADDED Requirements

### Requirement: Cache pré-calculado de Performance em SQLite

O cache pré-calculado identificado por versão de schema, índice, data de referência, período, amostragem, conjunto ordenado de tickers e base de retorno DEVE ser persistido em SQLite após o cutover, indexado pela identidade lógica versionada, reutilizado sem recálculo e rejeitado quando a chave ou o schema divergirem.

#### Scenario: Reutilização pela chave lógica
- **WHEN** o cálculo de um benchmark é solicitado com parâmetros já persistidos e schema compatível
- **THEN** o resultado DEVE ser obtido do SQLite sem recalcular

#### Scenario: Mudança de parâmetro invalida o cache
- **WHEN** período, amostragem, índice, tickers ou base de retorno mudam
- **THEN** a chave lógica DEVE ser diferente e o resultado DEVE ser recalculado

#### Scenario: Registro corrompido ou ausente
- **WHEN** o registro do cache de Performance está ausente ou inválido
- **THEN** ele DEVE ser tratado como ausência de cache, registrado em log e recalculado

### Requirement: Valores aproximados de Performance em REAL

Retornos, excessos, pontuações e observações de Performance DEVEM ser persistidos em colunas numéricas (`REAL` para valores aproximados admitidos pela matriz decimal), sem conversão para `TEXT` ou string, preservando sem recálculo os valores calculados.

#### Scenario: Retorno e excesso persistidos como número
- **WHEN** um resultado de Performance com retorno, retorno do índice e excesso é persistido e lido
- **THEN** os valores DEVEM ser recuperados como números equivalentes aos calculados, sem perda de conversão para texto

#### Scenario: Classificação decimal obrigatória
- **WHEN** um campo numérico de Performance é adicionado ao schema
- **THEN** ele DEVE constar da matriz decimal com estratégia `REAL` justificada e unidade documentadas

### Requirement: Gate de fonte ativa e equivalência de Performance

A Performance DEVE selecionar o cache/snapshot legado ou o repositório SQLite pela fonte ativa do domínio `performance`, com importação idempotente, validação de equivalência e cutover próprios, sem dual-write; todos os consumidores (GUI, headless, chat, CLI, exportação e MCP) DEVEM usar a fonte ativa.

#### Scenario: Consumidores após o cutover
- **WHEN** a fonte ativa de `performance` é SQLite e GUI, CLI, chat, exportação ou MCP lêem o snapshot ou o cache
- **THEN** todos DEVEM usar o repositório gateado, sem instanciar o store JSON legado

#### Scenario: Validação reprovada bloqueia cutover
- **WHEN** a equivalência entre performance legada e SQLite reprova
- **THEN** o cutover NÃO DEVE ser ativado e a fonte legada DEVE permanecer ativa

#### Scenario: Equivalência compara snapshot e cache
- **WHEN** a equivalência do domínio é executada
- **THEN** ela DEVE comparar chaves, contexto do snapshot, benchmarks, tickers, retornos, excessos, observações, flags de indisponibilidade e eventos suspeitos entre legado e banco
