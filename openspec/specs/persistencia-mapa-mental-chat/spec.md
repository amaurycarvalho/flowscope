# persistencia-mapa-mental-chat Specification

## Purpose

Persistir mapas mentais e avaliações qualitativas em SQLite como payload versionado associado a projeções consultáveis, com importação legada idempotente, equivalência e cutover explícitos.

## Requirements

### Requirement: Escopo da persistência de mapa mental e avaliações qualitativas

A capability DEVE persistir no SQLite central o mapa mental por ticker e as avaliações qualitativas estruturadas, preservando valores, versões e proveniência sem recalcular conclusões nem executar IA. Ela NÃO DEVE persistir inferência, embeddings, banco vetorial ou qualquer item de `llm-chat-rag`.

#### Scenario: Mapa mental persistido
- **WHEN** um mapa mental é gravado após a geração ou importação
- **THEN** seus dados ficam recuperáveis no SQLite sem chamada de IA nem recálculo

#### Scenario: Avaliação qualitativa persistida
- **WHEN** uma avaliação qualitativa válida é gravada ou importada
- **THEN** ela fica recuperável com valores, versões e proveniência preservados

#### Scenario: Item fora de escopo
- **WHEN** a persistência desta capability é inspecionada
- **THEN** ela NÃO DEVE conter embeddings, índice vetorial ou dados de `llm-chat-rag`

### Requirement: Estado corrente e payload canônico do mapa mental

O mapa mental DEVE manter um estado corrente por ticker, com `schema_version`, `prompt_version`, modelo, datas de geração e atualização, hash do conteúdo e payload versionado canônico contendo fontes, triagem de notícias, investigação, elementos, relações, questões em aberto e evolução. Uma nova atualização substitui o estado corrente sem criar snapshots históricos completos.

#### Scenario: Ida e volta fiel
- **WHEN** um mapa mental com fontes, evidências, relações, investigação e evolução é gravado e lido novamente
- **THEN** o mapa reconstruído DEVE ser equivalente ao original, sem recalcular conclusões

#### Scenario: Atualização substitui o estado corrente
- **WHEN** um mapa mental existente é atualizado e salvo
- **THEN** a leitura seguinte DEVE retornar o novo estado corrente com o histórico de evolução preservado

#### Scenario: Histórico de evolução preservado
- **WHEN** uma consolidação acrescenta registros de evolução a um mapa existente
- **THEN** os registros anteriores e os novos DEVEM permanecer recuperáveis em ordem

### Requirement: Projeções consultáveis derivadas do mapa mental

O SQLite DEVE manter projeções derivadas e reconstruíveis do payload para fontes, elementos, relações, evidências, questões e evolução, gravadas na mesma transação do payload. A evidência DEVE preservar a referência bruta de origem e vincular-se a documento persistido existente quando resolvível, sem inventar vínculo.

#### Scenario: Projeções reconstruídas do payload
- **WHEN** as projeções de um mapa são removidas ou divergem do payload
- **THEN** elas DEVEM poder ser reconstruídas fielmente a partir do payload canônico

#### Scenario: Evidência vinculada a documento
- **WHEN** uma evidência referencia caminho ou chave que corresponde a um documento persistido existente
- **THEN** a projeção de evidência DEVE registrar o vínculo com o documento canônico

#### Scenario: Evidência sem correspondência
- **WHEN** uma evidência referencia uma fonte sem documento persistido correspondente
- **THEN** sua proveniência bruta DEVE ser preservada e nenhum vínculo DEVE ser inventado

#### Scenario: Gravação atômica
- **WHEN** a gravação do payload falha após atualizar projeções
- **THEN** payload e projeções DEVEM ser revertidos juntos

### Requirement: Identidade de ativo nas persistências de conhecimento

O ticker do mapa mental e o ticker das avaliações qualitativas DEVEM ser resolvidos pela identidade de ativo vigente. Sem instrumento correspondente, DEVE ser criado instrumento mínimo com o alias de ticker observado e a fonte do domínio, sem inventar outros aliases.

#### Scenario: Alias vigente resolve o instrumento
- **WHEN** o ticker persistido corresponde a um alias vigente
- **THEN** o registro DEVE ser associado ao instrumento existente

#### Scenario: Instrumento mínimo sem identidade prévia
- **WHEN** o ticker persistido não possui instrumento correspondente
- **THEN** um instrumento mínimo DEVE ser criado com o alias observado e a fonte do domínio

### Requirement: Avaliações qualitativas estruturadas persistidas

Cada avaliação qualitativa DEVE ser persistida por ticker e critério com conclusão, evidências, fontes, data de referência, premissas, confiança, limitações, modelo, `prompt_version`, `valor_rubrica`, recomendação, indicador de contradição e validade, sem revalidar nem recalcular na leitura. Evidências DEVEM ser projetadas de forma consultável.

#### Scenario: Ida e volta de avaliação qualitativa
- **WHEN** uma avaliação qualitativa completa é gravada e lida novamente
- **THEN** todos os campos, evidências, datas e valores decimais DEVEM ser reconstruídos sem mudança

#### Scenario: Valor decimal preservado
- **WHEN** confiança e `valor_rubrica` são gravados e lidos
- **THEN** os valores DEVEM permanecer numericamente iguais ao `Decimal` original, sem arredondamento

#### Scenario: Avaliação ausente ou inválida
- **WHEN** não existe avaliação do critério ou o registro persistido está corrompido
- **THEN** a leitura DEVE resultar em ausência de avaliação, sem derrubar a aplicação

### Requirement: Importação legada idempotente e sem recálculo

Os stores legados `mind-maps/*.json` e `fundamental-qualitative/*.json` DEVEM ser importados pelo framework de importação existente, em lotes transacionais com chave natural/hash, checkpoint, retomada e idempotência, preservando valores, versões e proveniência sem recalcular. Os arquivos legados DEVEM permanecer intactos e registros corrompidos DEVEM ser contabilizados como inconsistentes.

#### Scenario: Reexecução idempotente
- **WHEN** a importação é executada novamente sem mudança no legado
- **THEN** nenhum registro DEVE ser duplicado e os já confirmados DEVEM ser ignorados

#### Scenario: Retomada após falha
- **WHEN** uma execução falha em um lote e é retomada
- **THEN** ela DEVE prosseguir do último checkpoint consistente sem repetir lotes confirmados

#### Scenario: Fonte legada intacta
- **WHEN** a importação termina com sucesso ou falha
- **THEN** os arquivos legados DEVEM permanecer inalterados no local

#### Scenario: Registro inconsistente
- **WHEN** um arquivo ou registro legado está corrompido ou sem chave natural
- **THEN** ele DEVE ser contabilizado como inconsistente e os demais DEVEM ser importados

### Requirement: Validação de equivalência, cutover e rollback independentes

Os domínios `mapa_mental` e `avaliacoes_qualitativas` DEVEM ter validação de equivalência, backup obrigatório e cutover one-way próprios em `cutover_state`, sem retorno ao tratamento legado após a ativação. A validação DEVE comparar legado e banco campo a campo; divergência DEVE bloquear o cutover. Cada domínio DEVE migrar e ativar SQLite automaticamente após importação e validação bem-sucedidas, ou por operação explícita, mantendo independência entre os dois domínios.

#### Scenario: Equivalência do mapa mental
- **WHEN** a equivalência do domínio `mapa_mental` é executada
- **THEN** ela DEVE comparar tickers, metadados, fontes, triagem, investigação, elementos, relações, evidências, questões, evolução e projeções

#### Scenario: Equivalência das avaliações qualitativas
- **WHEN** a equivalência do domínio `avaliacoes_qualitativas` é executada
- **THEN** ela DEVE comparar tickers, critérios, campos, evidências, datas e decimais exatos

#### Scenario: Validação reprovada bloqueia cutover
- **WHEN** alguma verificação de equivalência reprova
- **THEN** o cutover NÃO DEVE ser ativado e o relatório DEVE indicar a falha

#### Scenario: Cutover com backup verificado
- **WHEN** importação e validação passam e o cutover é solicitado ou executado pela automação
- **THEN** um backup obrigatório DEVE ser gerado e o domínio DEVE registrar `active_source='sqlite'`

#### Scenario: Rollback restaura o legado
- **WHEN** o operador solicita restauração de backup ou rollback de um domínio após o cutover
- **THEN** o backup DEVE ser restaurado para recuperação de dados no SQLite e a fonte ativa NÃO DEVE voltar a `legacy`

#### Scenario: Arranque não migra
- **WHEN** a aplicação inicia com os domínios de mapa mental e qualitativas já em SQLite ou sem legado elegível
- **THEN** nenhuma importação ou alteração de `cutover_state` DEVE ser executada para esses domínios

#### Scenario: Automação migra os domínios independentemente
- **WHEN** a aplicação usa os domínios de mapa mental e qualitativas com fonte ativa `legacy`
- **THEN** cada domínio DEVE ser importado, validado, ter backup gerado e ser ativado para SQLite sem comando manual, sem que falha de um altere o estado do outro

### Requirement: Gate de fonte ativa e escrita única

Os consumidores do mapa mental (painel, atualização, Chat AI, CLI e MCP) e das avaliações qualitativas (motor fundamentalista) DEVEM selecionar legado ou SQLite pela fonte ativa do respectivo domínio. Antes do cutover o comportamento anterior DEVE ser preservado; após o cutover o SQLite é a única fonte de verdade, sem dual-write, e os arquivos legados permanecem no local.

#### Scenario: Comportamento legado antes do cutover
- **WHEN** a fonte ativa do domínio é `legacy`
- **THEN** os consumidores DEVEM ler e gravar nos stores legados como antes

#### Scenario: Leitura e escrita somente SQLite após cutover
- **WHEN** a fonte ativa do domínio é `sqlite`
- **THEN** os consumidores NÃO DEVEM ler nem gravar os stores legados como fonte de verdade

#### Scenario: Sem dual-write
- **WHEN** um mapa mental ou avaliação qualitativa é gravado após o cutover
- **THEN** apenas o repositório SQLite DEVE ser escrito

### Requirement: Operação explícita de migração pela CLI

A CLI DEVE oferecer `flowscope persistencia migrar-mapa-mental` e `flowscope persistencia migrar-avaliacoes-qualitativas` para executar importar, validar, gerar backup e ativar SQLite, imprimindo relatório JSON estruturado. Falha na importação ou validação DEVE impedir a ativação e reexecução após o cutover NÃO DEVE duplicar dados.

#### Scenario: Migração completa com sucesso
- **WHEN** o comando é executado com legado válido
- **THEN** ele DEVE importar, validar, gerar backup e ativar SQLite, imprimindo relatório JSON estruturado

#### Scenario: Falha impede ativação
- **WHEN** a importação ou a validação falha durante o comando
- **THEN** o comando DEVE retornar erro sem ativar SQLite e informar o motivo no relatório

#### Scenario: Reexecução após cutover não duplica
- **WHEN** o comando é reexecutado após o cutover
- **THEN** ele DEVE informar o estado atual sem duplicar registros

### Requirement: Tokens de estado do mapa para invalidação do Chat AI

A persistência do mapa mental DEVE expor tokens determinísticos de estado por ticker, incluindo identificação do ticker e hash do conteúdo persistido, para que a assinatura de estado do Chat AI reflita criação ou atualização tanto no legado quanto no SQLite.

#### Scenario: Criação ou atualização gera novo token
- **WHEN** o mapa de um ticker é criado ou atualizado
- **THEN** o token de estado desse ticker DEVE mudar

#### Scenario: Estado sem mudança mantém tokens
- **WHEN** nenhum mapa é alterado entre dois turnos
- **THEN** os tokens de estado DEVEM permanecer idênticos e determinísticos

### Requirement: Matriz decimal dos campos persistidos

Todo campo decimal da capability DEVE ser classificado na matriz/inventário decimal e convertido pelo componente central, sem `float` em valor financeiro e sem arredondamento silencioso. Valores aproximados da LLM PODEM usar representação aproximada apenas com justificativa explícita na matriz.

#### Scenario: Decimais qualitativos com ida e volta exata
- **WHEN** confiança ou `valor_rubrica` de avaliação qualitativa é persistido e recuperado
- **THEN** o valor recuperado DEVE ser numericamente igual ao `Decimal` original

#### Scenario: Confiança aproximada do mapa justificada
- **WHEN** a confiança do elemento do mapa é projetada para consulta
- **THEN** ela DEVE constar da matriz como escore aproximado da LLM com justificativa explícita

#### Scenario: `float` rejeitado em valor financeiro
- **WHEN** um valor financeiro decimal chega como `float` para persistência
- **THEN** a conversão DEVE rejeitá-lo explicitamente

### Requirement: Portas orientadas ao domínio sem SQLite na aplicação

A persistência do mapa mental e das avaliações qualitativas DEVE ser acessada por portas orientadas ao domínio na camada de aplicação e implementada por repositórios SQLite na infraestrutura. `domain` e `application` NÃO DEVEM importar `sqlite3`; operações compostas DEVEM confirmar ou desfazer na mesma unidade de trabalho.

#### Scenario: Fronteira arquitetural respeitada
- **WHEN** o código de `domain` ou `application` é inspecionado
- **THEN** ele NÃO DEVE importar `sqlite3` nem abrir conexão SQLite

#### Scenario: Operação composta atômica
- **WHEN** uma gravação composta falha no meio
- **THEN** payload e projeções DEVEM ser revertidos sem escrita parcial
