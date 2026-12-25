# Spec Delta

## Purpose

Definir universos de comparação, elegibilidade entre classes e segmentos e snapshots imutáveis de composição e métricas dos pares, garantindo comparação compatível, ausência de viés de sobrevivência e rastreabilidade histórica.

## ADDED Requirements

### Requirement: Universos configuráveis por classe
O sistema DEVE usar IBOV como universo inicial de ações e IFIX como universo inicial de FIIs, ambos substituíveis por outros universos configurados compatíveis. A arquitetura DEVE permitir novos universos sem presumir que IBOV representa todas as ações da B3.

#### Scenario: Ação constituinte do IBOV
- **WHEN** uma ação pertence aos constituintes do IBOV no snapshot de referência e o IBOV é o universo configurado
- **THEN** ela PODE receber avaliação relativa contra os pares elegíveis desse universo

#### Scenario: Ação fora do IBOV
- **WHEN** uma ação não pertence aos constituintes do IBOV no snapshot selecionado
- **THEN** ela NÃO DEVE receber posição calculada contra os constituintes do IBOV

#### Scenario: Universo substituto
- **WHEN** outro universo compatível, como IBrX 100 ou universo setorial, é configurado e fornecido por fonte com proveniência
- **THEN** a avaliação DEVE usar esse universo sem alterar a metodologia de cálculo

#### Scenario: FII fora do IFIX
- **WHEN** um FII não pertence aos constituintes do IFIX no snapshot selecionado
- **THEN** ele NÃO DEVE receber posição calculada contra os constituintes do IFIX

### Requirement: Status explícito fora do universo
Ativo não pertencente ao universo efetivo selecionado DEVE receber status `Fora do universo`, com identificação do universo, sem percentil, pontuação ou ranking incompatível. Esse estado DEVE ser distinto de inconclusivo por dados insuficientes.

#### Scenario: Fora do universo informado
- **WHEN** o ativo não é constituinte do universo selecionado na data de referência
- **THEN** o resultado DEVE informar `Fora do universo` e NÃO DEVE emitir percentis ou pontuações relativas

#### Scenario: Fora do universo não é inconclusivo por dados
- **WHEN** o ativo está fora do universo, mesmo possuindo todos os indicadores
- **THEN** o motivo DEVE ser a não participação no universo, não ausência de dados

### Requirement: Compatibilidade de classes e segmentos
A comparação DEVE ocorrer apenas entre ativos de classes e segmentos compatíveis. FIIs de papel, tijolo e híbridos NÃO DEVEM ser misturados indiscriminadamente; a comparação dentro do segmento DEVE ser preferencial e o subtipo/segmento DEVE ser preservado com origem.

#### Scenario: FII de tijolo contra tijolo
- **WHEN** um FII de tijolo é avaliado no IFIX com amostra suficiente de FIIs de tijolo
- **THEN** sua comparação DEVE usar apenas pares de tijolo

#### Scenario: Segmento insuficiente
- **WHEN** o segmento do FII não possui amostra mínima
- **THEN** o sistema DEVE resultar inconclusivo ou usar fallback amplo somente se os indicadores forem configurados como comparáveis e a limitação for registrada

#### Scenario: Mistura de papel e tijolo
- **WHEN** a configuração tenta comparar qualidade de FII de papel com FII de tijolo
- **THEN** a comparação DEVE ser rejeitada ou resultar inconclusiva, sem produzir ranking misto

#### Scenario: Subtipo desconhecido
- **WHEN** o subtipo ou segmento de um FII não pode ser determinado de forma rastreável
- **THEN** o FII NÃO DEVE ser incluído automaticamente em amostra de tijolo ou papel

### Requirement: Classes sem comparação compatível
BDR, FII de papel, FII híbrido sem composição, FIAGRO, FIINFRA, ETF e classe desconhecida DEVEM resultar inconclusivos quando faltarem dados de natureza, crédito, composição ou look-through que permitam comparação metodologicamente válida.

#### Scenario: BDR sem subjacente
- **WHEN** um BDR não possui dados fundamentalistas da empresa subjacente
- **THEN** ele NÃO DEVE ser ranqueado contra ações brasileiras usando apenas indicadores locais

#### Scenario: FII de papel sem crédito
- **WHEN** um FII de papel não possui indicadores de crédito, garantias, inadimplência e risco
- **THEN** ele DEVE resultar inconclusivo, sem reutilizar o scorecard de tijolo

#### Scenario: FIAGRO ou FIINFRA sem composição
- **WHEN** FIAGRO ou FIINFRA não possuem composição e indicadores específicos compatíveis
- **THEN** eles DEVEM resultar inconclusivos, sem ranking por semelhança superficial de ticker

#### Scenario: ETF sem look-through
- **WHEN** um ETF não possui composição ou dados look-through dos ativos subjacentes
- **THEN** ele NÃO DEVE receber ranking fundamentalista contra ações ou FIIs

### Requirement: Universo efetivo de ações
O universo efetivo de ações DEVE registrar os filtros de classe, natureza econômica e segmento aplicados. Instituições financeiras DEVEM ser tratadas em conjunto próprio com indicadores adequados, sem mistura automática com empresas não financeiras.

#### Scenario: Universo não financeiro
- **WHEN** uma ação não financeira é comparada no IBOV
- **THEN** o universo efetivo DEVE excluir bancos e seguradoras das métricas industriais e registrar a filtragem e a contagem resultantes

#### Scenario: Universo financeiro sem indicadores
- **WHEN** um banco ou seguradora é avaliado sem pares financeiros e indicadores regulatórios suficientes
- **THEN** o resultado DEVE ser inconclusivo, sem usar dívida/EBITDA ou liquidez corrente industrial como substitutos

### Requirement: Snapshot imutável do universo
Cada avaliação DEVE referenciar um snapshot analítico imutável persistido em `snapshot_analitico` contendo identificador do universo, data de referência, constituintes, segmento, fonte, versão da composição quando disponível, indicadores brutos dos pares e hash de conteúdo. O snapshot NÃO DEVE ser alterado após o registro e é idempotente pelo mesmo hash.

#### Scenario: Criação de snapshot
- **WHEN** o universo é capturado para uma data de referência
- **THEN** o snapshot DEVE registrar composição, fonte, data, participantes e métricas usadas, com identificador e hash estáveis

#### Scenario: Avaliação referencia snapshot
- **WHEN** uma avaliação relativa é persistida
- **THEN** ela DEVE registrar o `snapshot_hash` do snapshot utilizado para reproduzir os percentis

#### Scenario: Snapshot imutável
- **WHEN** uma nova captura é feita para a mesma data ou para data posterior
- **THEN** o snapshot anterior DEVE permanecer recuperável e inalterado

### Requirement: Composição histórica e data de referência
A composição do universo DEVE corresponder à data de referência da avaliação. A composição corrente NÃO DEVE ser aplicada retroativamente como se fosse histórica; sem snapshot compatível, a avaliação histórica DEVE resultar inconclusiva e informar a limitação.

#### Scenario: Snapshot histórico ausente
- **WHEN** uma avaliação é solicitada para data passada sem snapshot capturado para essa data
- **THEN** o resultado DEVE ser inconclusivo por composição histórica indisponível, sem usar a composição atual

#### Scenario: Data da fonte diferente da referência
- **WHEN** a única composição disponível tem data de origem diferente da data de referência
- **THEN** a diferença DEVE ser registrada e NÃO DEVE ser apresentada como composição histórica exata

#### Scenario: Limitação de fonte corrente
- **WHEN** a fonte B3 fornece apenas a carteira corrente no momento da captura
- **THEN** o snapshot DEVE registrar a data de captura e a limitação de não possuir composição histórica anterior

### Requirement: Captura sob demanda e isolamento de falhas
Quando o perfil relativo estiver ativo e não houver snapshot válido para a avaliação, o sistema DEVE capturar o universo em background com progresso e cancelamento, podendo reutilizar caches existentes. A watchlist NÃO DEVE ser usada como substituta do universo, e falha de um constituinte NÃO DEVE corromper o snapshot nem virar nota zero.

#### Scenario: Captura automática necessária
- **WHEN** o perfil relativo está ativo e falta snapshot para o universo e data necessários
- **THEN** o sistema DEVE iniciar a captura do universo fora da thread da interface, com progresso e possibilidade de cancelamento

#### Scenario: Watchlist não define universo
- **WHEN** a watchlist contém apenas parte dos constituintes do IBOV ou IFIX
- **THEN** os percentis DEVEM usar o snapshot do universo completo, não apenas os tickers visualizados

#### Scenario: Falha parcial de constituinte
- **WHEN** a coleta de um constituinte falha durante a captura
- **THEN** o snapshot DEVE registrar a ausência ou cobertura parcial daquele constituinte sem perder os demais dados válidos

#### Scenario: Snapshot parcial
- **WHEN** muitos constituintes não possuem determinado indicador
- **THEN** o snapshot DEVE registrar a cobertura real por indicador e a amostra resultante, sem completar valores ausentes artificialmente

### Requirement: Dados dos pares no escopo do universo
A captura DEVE obter, para todos os constituintes elegíveis, os indicadores fundamentalistas e os dados de mercado necessários no escopo do universo e na data de referência, reutilizando fontes e caches existentes. Indicadores não disponíveis DEVEM ser omitidos com motivo, sem criar dependência obrigatória de dado inexistente.

#### Scenario: Dados de mercado dos constituintes
- **WHEN** a avaliação usa preço, volume médio ou margem Graham
- **THEN** o snapshot DEVE conter esses dados para os pares no escopo do universo, não apenas para a watchlist

#### Scenario: Indicador indisponível para um par
- **WHEN** um constituinte não possui um dos indicadores
- **THEN** apenas aquele indicador DEVE ficar ausente para o par, sem invalidar os demais indicadores nem convertê-lo em zero

#### Scenario: Fonte de composição futura
- **WHEN** um provedor futuro fornecer composição histórica versionada para outro universo
- **THEN** o snapshot DEVE preservar fonte, versão e data dessa composição para uso nas avaliações correspondentes
