# persistencia-direitos-obrigacoes Specification

## Purpose

Persistir no SQLite o snapshot corrente por instrumento dos títulos de renda fixa (obrigações, direitos, agregados, ausências e fontes), com projeção de cabeçalho, payload versionado, importação legada e cutover próprios.

## Requirements

### Requirement: Snapshot corrente por instrumento

O sistema DEVE manter um snapshot corrente de direitos e obrigações por `instrumento_id`, substituído atomicamente a cada nova carteira, sem manter histórico de versões nesta etapa.

#### Scenario: Primeira gravação
- **WHEN** uma carteira é gravada para um instrumento sem snapshot
- **THEN** o sistema DEVE criar o snapshot corrente daquele instrumento

#### Scenario: Substituição de snapshot
- **WHEN** uma nova carteira é gravada para um instrumento que já possui snapshot
- **THEN** o snapshot anterior DEVE ser substituído atomicamente pelo novo, sem duplicar registros

#### Scenario: Sem histórico automático
- **WHEN** o mesmo instrumento recebe uma carteira com nova `data_referencia`
- **THEN** o sistema DEVE manter apenas o snapshot corrente, sem acumular versões antigas

### Requirement: Cabeçalho tipado com payload versionado

O snapshot DEVE ter colunas tipadas para o cabeçalho (`instrumento_id`, `parser_version`, `data_referencia`, `adquirido_em`, assinatura, CNPJ e tipo de ativo) e um payload JSON contendo a carteira normalizada completa, incluindo fontes, obrigações, direitos, agregados e ausências.

#### Scenario: Cabeçalho recuperável
- **WHEN** um snapshot é lido
- **THEN** a versão do parser, a data de referência, o instante de aquisição, a assinatura, o CNPJ e o tipo de ativo DEVEM ser recuperáveis da projeção tipada

#### Scenario: Carteira reconstruída fielmente
- **WHEN** o consumidor lê o snapshot
- **THEN** o sistema DEVE reconstruir a carteira normalizada completa com as mesmas fontes, títulos, agregados e ausências gravados

### Requirement: Fidelidade e ausência de valores inventados

O snapshot DEVE preservar os valores, datas, proveniências e estados de ausência da carteira normalizada, distinguindo ausência de valor zero e sem inventar títulos, agregados ou valores não fornecidos pela fonte.

#### Scenario: Ausência preservada
- **WHEN** uma fonte não fornece um campo opcional de um título ou uma carteira não possui título nem agregado
- **THEN** o snapshot DEVE preservar a ausência ou o nó de ausência de fonte, sem substituir por zero ou valor calculado

#### Scenario: Zero explícito preservado
- **WHEN** a fonte informa valor zero em um título ou agregado
- **THEN** o snapshot DEVE preservar zero, distinto de ausência

### Requirement: Importação legada idempotente e sem recálculo

O sistema DEVE importar as carteiras legadas de direitos e obrigações por ticker pelo framework de importação, preservando versão do parser, data de referência, instante de aquisição, assinatura, fontes, títulos, agregados e ausências, sem recalcular nem alterar os arquivos de origem.

#### Scenario: Preservação sem recálculo
- **WHEN** uma carteira legada é importada
- **THEN** o snapshot DEVE preservar `parser_version`, `data_referencia`, `adquirido_em`, assinatura e conteúdo normalizado sem executar a aquisição CVM/B3

#### Scenario: Reexecução idempotente
- **WHEN** a importação é reexecutada para o mesmo legado
- **THEN** o sistema NÃO DEVE duplicar snapshots nem alterar conteúdo já confirmado com o mesmo hash

#### Scenario: Retomada após falha
- **WHEN** um lote falha durante a importação
- **THEN** os dados e o progresso do lote DEVEM ser revertidos, a falha registrada e a retomada DEVE prosseguir do último checkpoint consistente

#### Scenario: Fonte somente leitura
- **WHEN** a importação termina com sucesso ou falha
- **THEN** os arquivos legados DEVEM permanecer inalterados no local

### Requirement: Identidade por ticker na importação

Ao importar uma carteira, o sistema DEVE resolver o instrumento pelo alias de ticker ativo e, na ausência dele, por alias histórico; se não houver instrumento correspondente, DEVE criar um instrumento mínimo com o alias de ticker observado, sem inventar outros aliases.

#### Scenario: Ticker já registrado
- **WHEN** o ticker legado corresponde a um alias ativo de instrumento
- **THEN** o snapshot DEVE ser vinculado ao `instrumento_id` existente

#### Scenario: Ticker histórico
- **WHEN** o ticker legado corresponde apenas a um alias histórico
- **THEN** o snapshot DEVE ser vinculado ao instrumento correspondente, sem reativar ou duplicar o alias

#### Scenario: Ticker desconhecido
- **WHEN** o ticker legado não corresponde a nenhum alias
- **THEN** o sistema DEVE criar um instrumento mínimo com alias de ticker e vinculá-lo ao snapshot, registrando a criação no relatório de importação

### Requirement: Validação de equivalência e cutover próprio

O cutover do domínio `direitos_obrigacoes` DEVE exigir validação de equivalência aprovada e backup verificado, ocorrer automaticamente após importação/validação bem-sucedidas ou por operação explícita idempotente, ser one-way e não permitir retorno ao tratamento legado.

#### Scenario: Validação compara legado e banco
- **WHEN** a validação de equivalência é executada
- **THEN** ela DEVE comparar instrumentos, versão do parser, data de referência, instante de aquisição, assinatura, cabeçalho tipado e a carteira decodificada campo a campo, incluindo contagens de títulos, agregados, ausências e fontes

#### Scenario: Validação reprovada bloqueia cutover
- **WHEN** alguma verificação de equivalência reprova
- **THEN** o cutover NÃO DEVE ativar o SQLite e a fonte legada DEVE permanecer ativa

#### Scenario: Cutover gera backup e ativa SQLite
- **WHEN** a validação é aprovada e o cutover é solicitado ou executado pela automação
- **THEN** o sistema DEVE gerar backup verificado e ativar `active_source='sqlite'` apenas para o domínio `direitos_obrigacoes`

#### Scenario: Rollback restaura o legado
- **WHEN** o operador solicita restauração de backup ou rollback após o cutover
- **THEN** o backup DEVE ser restaurado para recuperação de dados no SQLite e a fonte ativa NÃO DEVE voltar a `legacy`

#### Scenario: Arranque não migra
- **WHEN** a aplicação inicia com o domínio `direitos_obrigacoes` já em SQLite ou sem legado elegível
- **THEN** nenhuma importação ou alteração de `cutover_state` DEVE ser executada para esse domínio

#### Scenario: Automação migra o domínio
- **WHEN** a aplicação usa o domínio `direitos_obrigacoes` com fonte ativa `legacy` e o legado está íntegro
- **THEN** importação, validação, backup e ativação de SQLite DEVEM ocorrer sem comando manual, respeitando o lock de migração

#### Scenario: Falha mantém o legado
- **WHEN** importação ou validação falha durante a automação
- **THEN** nenhuma alteração de `cutover_state` para SQLite DEVE ocorrer e a falha DEVE ser registrada

### Requirement: Consumidores preservados pela fonte ativa

Os consumidores existentes de direitos e obrigações DEVEM manter o mesmo contrato de leitura e escrita e o mesmo comportamento visível antes e depois do cutover, selecionando arquivo legado ou snapshot SQLite pela fonte ativa do domínio.

#### Scenario: Antes do cutover
- **WHEN** a fonte ativa de `direitos_obrigacoes` é `legacy`
- **THEN** os consumidores DEVEM continuar usando o repositório legado com o mesmo comportamento anterior

#### Scenario: Depois do cutover
- **WHEN** a fonte ativa de `direitos_obrigacoes` é `sqlite`
- **THEN** leituras e gravações DEVEM usar somente o snapshot SQLite, sem dual-write e sem ler o JSON legado como fonte de verdade

#### Scenario: Navegação sem downloads
- **WHEN** a árvore de direitos e obrigações ou o Chat AI lê um ticker após o cutover
- **THEN** nenhum download, extração ou chamada à CVM/B3 DEVE ocorrer e a carteira exibida DEVE ser equivalente à anterior

### Requirement: Operação explícita de migração de direitos e obrigações

O sistema DEVE oferecer uma operação explícita `flowscope persistencia migrar-direitos-obrigacoes` que executa importar, validar, gerar backup e ativar SQLite, retornando relatório estruturado e impedindo a ativação se importação ou validação falhar.

#### Scenario: Migração bem-sucedida
- **WHEN** a operação é executada com o legado íntegro
- **THEN** o relatório DEVE indicar sucesso, o estado ativo e o backup gerado

#### Scenario: Reexecução após cutover
- **WHEN** a operação é executada novamente após o cutover
- **THEN** o relatório DEVE informar o estado atual sem duplicar dados nem repetir a ativação
