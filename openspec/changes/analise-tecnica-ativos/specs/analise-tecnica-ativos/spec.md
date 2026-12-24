# Spec Delta

## Purpose

Define o motor independente e determinístico de análise técnica dos ativos, sua configuração versionada, o contrato de resultado e a persistência pelo repositório de motores analíticos compartilhada pelas três apresentações da interface.

## ADDED Requirements

### Requirement: Motor independente e determinístico

O sistema DEVE possuir um motor de análise técnica independente das interfaces gráficas, que usa exclusivamente dados históricos de mercado já disponíveis, não utiliza LLM e produz os mesmos resultados para as mesmas entradas, perfil e versão das regras.

#### Scenario: Mesmas entradas produzem o mesmo resultado
- **WHEN** a análise técnica é executada duas vezes para o mesmo ticker, mesma série de dados, mesmo perfil e mesma versão de cálculo
- **THEN** os indicadores, movimentos, sinais, evidências e racionais produzidos DEVEM ser idênticos

#### Scenario: Motor não depende da interface
- **WHEN** o motor é executado sem qualquer interface gráfica ou widget
- **THEN** ele DEVE produzir o resultado completo apenas com os dados, o perfil e a versão de regras informados

#### Scenario: Sem uso de LLM
- **WHEN** a análise técnica é calculada
- **THEN** nenhuma chamada ou dependência de LLM DEVE ser usada para indicadores, movimentos ou sinal consolidado

### Requirement: Série real em cache como única fonte

O motor DEVE usar a série real de cotações diárias (OHLCV) já presente no cache de mercado da B3 até a data de referência, com os pontos reais disponíveis, sem amostragem, interpolação, preenchimento artificial ou aquisição de rede, e NÃO DEVE confundir essa fonte com o histórico fundamentalista.

#### Scenario: Série contínua e não amostrada
- **WHEN** o cache contém pregões reais do ticker e a interface usa um método de amostragem de evolução
- **THEN** o motor DEVE usar todos os pontos reais válidos disponíveis até a data de referência, sem aplicar a amostragem da interface

#### Scenario: Sem aquisição de rede pela análise
- **WHEN** a análise técnica é solicitada
- **THEN** o sistema NÃO DEVE baixar, completar ou buscar histórico em fonte remota

#### Scenario: Independência do histórico fundamentalista
- **WHEN** o ticker possui ou não observações no cache histórico de fundamentos
- **THEN** a série usada pela análise técnica DEVE ser apenas a série real de mercado em cache, sem ler nem combinar o histórico fundamentalista

#### Scenario: Pontos inválidos ignorados
- **WHEN** a série em cache contém registros com preço não positivo, data inválida ou campos obrigatórios ausentes
- **THEN** esses pontos NÃO DEVEM ser usados como cotações válidas

### Requirement: Resultado para qualquer quantidade de pontos

O sistema DEVE produzir um resultado sempre que houver ao menos um ponto real válido, sem exigir uma janela mínima global de histórico, e DEVE retornar `insufficient_data` apenas quando não houver nenhum dado utilizável.

#### Scenario: Série curta ainda gera resultado
- **WHEN** o cache contém poucos pregões reais para o ticker, insuficientes para indicadores longos
- **THEN** o sistema DEVE produzir um resultado com as dimensões e classificações computáveis, declarando os indicadores e movimentos omitidos por histórico insuficiente e rebaixando a confiança

#### Scenario: Série vazia retorna insufficient_data
- **WHEN** não existe nenhum ponto real válido do ticker em cache até a data de referência
- **THEN** o resultado DEVE ter status `insufficient_data`, sem classificação consolidada inventada e sem movimentos

#### Scenario: Cobertura declarada
- **WHEN** um indicador ou classificação não pode ser avaliado por falta de histórico
- **THEN** o resultado DEVE listar explicitamente a ausência de avaliação e o requisito mínimo não atingido

### Requirement: Dimensões analisadas

O motor DEVE avaliar quatro dimensões independentes: tendência, momentum, estrutura de preços e volatilidade e risco, registrando indicadores, evidências e racional de cada classificação produzida.

#### Scenario: Tendência avaliada
- **WHEN** há dados suficientes para médias móveis e estrutura de preços
- **THEN** o resultado DEVE registrar tendência primária, tendência secundária, alinhamento entre médias disponíveis, inclinação e consistência do movimento e topos ou fundos identificados

#### Scenario: Momentum avaliado
- **WHEN** há dados suficientes para RSI e MACD
- **THEN** o resultado DEVE registrar RSI, MACD, aceleração ou desaceleração e eventuais divergências com critérios objetivos

#### Scenario: Estrutura de preços avaliada
- **WHEN** a série permite identificar suportes, resistências, consolidação ou distância às médias
- **THEN** o resultado DEVE registrar rompimentos, lateralização, pullback, correções, possíveis reversões e distanciamento das médias

#### Scenario: Volatilidade e risco avaliados
- **WHEN** há dados suficientes para ATR e volume
- **THEN** o resultado DEVE registrar ATR, expansão ou contração de volatilidade, intensidade das oscilações, volume médio quando disponível e condições de exaustão

### Requirement: Indicadores iniciais e requisitos próprios

O sistema DEVE adotar como configuração inicial SMA 20, SMA 50, SMA 200, RSI 14, MACD 12/26/9, ATR 14 e volume médio 20, com requisitos mínimos de dados próprios por indicador e parâmetros configuráveis por perfil de cálculo.

#### Scenario: Indicador só é calculado com dados mínimos
- **WHEN** a série possui menos pontos que o requisito mínimo de um indicador
- **THEN** esse indicador NÃO DEVE ser produzido nem usado em classificações

#### Scenario: Requisitos independentes por indicador
- **WHEN** a série permite calcular RSI 14, mas não SMA 200
- **THEN** o RSI DEVE ser calculado e a SMA 200 DEVE ser declarada indisponível, sem impedir o restante da análise

#### Scenario: Parâmetros definidos no perfil de cálculo
- **WHEN** um perfil de cálculo define parâmetros diferentes dos iniciais
- **THEN** o motor DEVE usar os parâmetros do perfil selecionado sem exigir alteração nas interfaces gráficas

### Requirement: Classificação de movimentos não exclusiva

O motor DEVE identificar movimentos técnicos por regras quantitativas reproduzíveis entre tendência de alta, tendência de baixa, lateralização, rompimento de resistência, rompimento de suporte, pullback de alta, correção em tendência de alta, reversão de tendência, exaustão de alta, exaustão de baixa, divergência de alta e divergência de baixa, sem torná-los mutuamente exclusivos.

#### Scenario: Movimentos coexistem
- **WHEN** o ativo apresenta tendência primária de alta, correção secundária e condição de sobrecompra
- **THEN** o resultado DEVE registrar o movimento predominante e os movimentos secundários aplicáveis, sem descartar um pelo outro

#### Scenario: Distinção entre predominante e secundário
- **WHEN** mais de um movimento é identificado
- **THEN** o resultado DEVE indicar qual é o movimento predominante e quais são os movimentos secundários

#### Scenario: Movimento contém racional e evidências
- **WHEN** um movimento é identificado
- **THEN** ele DEVE conter nome, descrição, racional do cálculo, indicadores e evidências que o sustentam, sinal, significado e grau de confiança

#### Scenario: Regra documentada
- **WHEN** uma classificação de movimento é implementada
- **THEN** os critérios quantitativos e limiares usados DEVEM estar documentados e versionados junto ao cálculo

### Requirement: Sinal consolidado por dimensões e conflitos

O sistema DEVE produzir um sinal consolidado entre `favorable`, `moderately_favorable`, `neutral`, `moderately_unfavorable` e `unfavorable`, mais o estado `insufficient_data`, considerando dimensões independentes, pesos, regras de precedência, conflitos e evidências, sem usar média aritmética simples dos indicadores.

#### Scenario: Sinal consolidado com evidências
- **WHEN** o resultado possui dimensões avaliáveis
- **THEN** o sinal consolidado DEVE ser acompanhado das evidências que justificaram a classificação

#### Scenario: Conflito entre dimensões tratado explicitamente
- **WHEN** tendência é favorável e momentum é desfavorável
- **THEN** o sistema DEVE aplicar a regra de precedência e conflito definida no perfil/versão, registrando o efeito no sinal e na confiança

#### Scenario: Sem média aritmética simples
- **WHEN** o sinal consolidado é calculado
- **THEN** ele NÃO DEVE ser a média aritmética simples dos indicadores ou dimensões

#### Scenario: Dados insuficientes não viram neutro
- **WHEN** não há nenhum dado utilizável para avaliação
- **THEN** o resultado DEVE usar `insufficient_data`, sem transformar ausência de dados em `neutral`

### Requirement: Configuração exclusiva em config.json

O sistema DEVE selecionar a análise técnica e o perfil de cálculo exclusivamente pelo bloco `technical_analysis` do `config.json`, com `enabled` e `calculation_profile`, sem oferecer seletor ou alteração de perfil na interface gráfica e sem configuração duplicada em outro arquivo.

#### Scenario: Perfil lido da configuração
- **WHEN** `config.json` define `technical_analysis.enabled` como verdadeiro e `calculation_profile` como `standard_v1`
- **THEN** o sistema DEVE usar esse perfil para calcular e interpretar a análise técnica

#### Scenario: Ausência de seletor na interface
- **WHEN** a interface gráfica é exibida
- **THEN** nenhum controle de seleção ou alteração do perfil de cálculo da análise técnica DEVE aparecer

#### Scenario: Perfil inválido gera erro explícito
- **WHEN** `technical_analysis.enabled` é verdadeiro e `calculation_profile` contém um identificador presente e desconhecido ou inválido
- **THEN** o sistema DEVE reportar erro de configuração explícito, sem substituir silenciosamente por outro perfil

#### Scenario: Análise desabilitada
- **WHEN** `technical_analysis.enabled` é falso
- **THEN** o sistema NÃO DEVE calcular a análise técnica nem exibir classificação técnica nas apresentações

#### Scenario: Ausência de configuração
- **WHEN** o bloco `technical_analysis` está ausente
- **THEN** o sistema DEVE seguir somente o default formalmente definido pela configuração da aplicação, sem perfil escolhido pela interface

### Requirement: Versionamento de perfil, cálculo e schema

O sistema DEVE separar a identidade do perfil de cálculo, a versão do cálculo controlada pelo código-fonte e a versão do schema do resultado persistido, e NÃO DEVE reutilizar resultados de versões incompatíveis.

#### Scenario: Mudança de regra atualiza versão de cálculo
- **WHEN** uma alteração modifica o resultado matemático, as regras de identificação de movimentos, os critérios de classificação ou a interpretação textual
- **THEN** a versão de cálculo DEVE ser atualizada no código-fonte

#### Scenario: Mudança de estrutura atualiza schema
- **WHEN** a estrutura persistida do resultado tem alteração incompatível
- **THEN** a versão do schema do resultado persistido DEVE ser incrementada

#### Scenario: Identidade própria do perfil
- **WHEN** parâmetros ou regras de um perfil mudam de forma a alterar seus resultados
- **THEN** o perfil DEVE receber nova identidade ou versão

#### Scenario: Versão incompatível não é reutilizada
- **WHEN** um resultado persistido foi produzido por perfil, versão de cálculo ou schema incompatível
- **THEN** esse resultado NÃO DEVE ser reutilizado como válido

### Requirement: Identidade e fingerprint do resultado

A identidade lógica de um resultado persistido no repositório de motores analíticos DEVE considerar ticker, tipo `tecnica`, perfil de cálculo, versão do cálculo, versão do schema, data de referência dos dados e fingerprint canônico das entradas efetivamente usadas no cálculo.

#### Scenario: Fingerprint cobre os dados usados
- **WHEN** um resultado é armazenado
- **THEN** o fingerprint DEVE ser derivado dos pontos e campos efetivamente usados no cálculo, e não apenas da data da última cotação

#### Scenario: Correção retroativa invalida a identidade
- **WHEN** um pregão antigo do cache é corrigido sem mudar a data mais recente
- **THEN** o fingerprint DEVE mudar e o resultado anterior NÃO DEVE ser reutilizado

#### Scenario: Data de referência distinta
- **WHEN** duas análises usam datas de referência diferentes
- **THEN** elas NÃO DEVEM compartilhar indevidamente o mesmo resultado persistido

### Requirement: Persistência no repositório de motores analíticos com leitura sob demanda

O sistema DEVE persistir o resultado da análise técnica no repositório SQLite de motores analíticos (`analise_resultado`, `tipo_analise='tecnica'`, perfil, versão, data, fingerprint, status e payload versionado), sobrevivendo ao encerramento e à reabertura da aplicação, reutilizando resultados compatíveis e calculando somente quando não houver resultado válido.

#### Scenario: Primeira solicitação calcula e persiste
- **WHEN** não existe resultado válido persistido para a identidade solicitada
- **THEN** o sistema DEVE calcular, persistir o resultado com seus metadados e disponibilizá-lo para leitura

#### Scenario: Solicitação seguinte reutiliza o resultado persistido
- **WHEN** já existe resultado válido e compatível no repositório
- **THEN** o sistema DEVE devolver o conteúdo persistido sem recalcular

#### Scenario: Reinício preserva o resultado persistido
- **WHEN** a aplicação é encerrada e reaberta
- **THEN** os resultados persistidos DEVEM continuar disponíveis para reutilização

#### Scenario: Interface nunca recalcula
- **WHEN** o grid, a evolução ou o mapa mental exibem a análise técnica
- **THEN** eles DEVEM consumir o resultado persistido, sem calcular indicadores ou regras próprias

### Requirement: Validade, invalidação e isolamento no repositório

Um resultado somente DEVE ser reutilizado quando ticker, tipo `tecnica`, perfil, versão de cálculo, versão de schema, fingerprint e data de referência forem compatíveis; resultados obsoletos DEVEM ser identificados e novos resultados anexados sem comprometer resultados válidos de outros ativos.

#### Scenario: Novo pregão invalida o resultado do ticker
- **WHEN** uma nova cotação do ticker altera a série usada
- **THEN** o resultado anterior daquele ticker DEVE ser considerado desatualizado e recalculado

#### Scenario: Invalidação isolada por ativo
- **WHEN** o resultado de um ticker é invalidado ou substituído
- **THEN** os resultados válidos de outros tickers DEVEM permanecer disponíveis

#### Scenario: Correção e consistência antes de incremental
- **WHEN** a primeira implementação precisa escolher entre recálculo completo e otimização incremental
- **THEN** ela DEVE priorizar correção e consistência com recálculo completo a partir da série usada

### Requirement: Concorrência e integridade da persistência

O sistema DEVE evitar cálculos redundantes, escritas inconsistentes, corrupção e substituição indevida quando houver solicitações simultâneas para o mesmo ativo, e DEVE gravar o resultado de forma atômica.

#### Scenario: Solicitações simultâneas para o mesmo ativo
- **WHEN** duas solicitações concorrentes pedem a análise do mesmo ticker com a mesma identidade
- **THEN** o sistema DEVE evitar cálculo redundante e escritas concorrentes inconsistentes

#### Scenario: Falha não deixa registro parcial
- **WHEN** a persistência falha durante a gravação
- **THEN** nenhum registro parcial ou aparentemente válido DEVE ficar disponível

#### Scenario: Resultado antigo não sobrescreve recente
- **WHEN** um cálculo com dados antigos termina após um cálculo com dados mais recentes
- **THEN** o resultado antigo NÃO DEVE substituir indevidamente o resultado mais recente

### Requirement: Falhas sem classificação artificial

Se o cálculo falhar, o sistema DEVE registrar o erro, NÃO DEVE persistir resultado incompleto como válido, NÃO DEVE apresentar classificação inventada ou `neutral` como substituição e DEVE permitir nova tentativa em solicitação posterior.

#### Scenario: Falha de cálculo não vira resultado válido
- **WHEN** o motor falha ao calcular a análise de um ticker
- **THEN** nenhum resultado válido DEVE ser persistido e a classificação NÃO DEVE ser preenchida com valor inventado ou `neutral`

#### Scenario: Nova tentativa após falha
- **WHEN** uma solicitação posterior ocorre após uma falha
- **THEN** o sistema DEVE tentar calcular novamente

#### Scenario: Resultado desatualizado claramente identificado
- **WHEN** a aplicação opta por exibir um resultado anterior desatualizado
- **THEN** ele DEVE ser identificado como desatualizado, informando a data de referência

### Requirement: Contrato de dados extensível

O resultado persistido DEVE seguir um contrato estruturado contendo ticker, status, sinal consolidado, movimento predominante, movimentos secundários, indicadores, perfil, versões, data de referência, fingerprint e data de cálculo, com campos de movimento nome, descrição, racional, evidências, sinal, significado e confiança.

#### Scenario: Contrato suporta novos movimentos
- **WHEN** um novo tipo de movimento técnico é adicionado no futuro
- **THEN** o contrato DEVE representá-lo sem exigir alteração estrutural nas três apresentações

#### Scenario: Confiança não é probabilidade
- **WHEN** o resultado exibe o grau de confiança de um movimento
- **THEN** ele DEVE refletir qualidade e consistência das evidências, sem ser apresentado como probabilidade estatística sem calibração

#### Scenario: Resultado estruturado para auditoria
- **WHEN** o resultado é consultado
- **THEN** ele DEVE expor indicadores, racionais, evidências, versões e datas necessários à reprodução e auditoria

### Requirement: Fonte única para as três apresentações

O mesmo resultado técnico calculado uma única vez e persistido no repositório de motores analíticos DEVE alimentar integralmente o grid de Fundamentos, a sub-aba `Evolução > Fundamentos` e o nó `Análise técnica` do Mapa Mental.

#### Scenario: Consistência entre as três apresentações
- **WHEN** o grid, a evolução e o mapa mental exibem a análise técnica do mesmo ticker
- **THEN** a classificação consolidada e os movimentos exibidos DEVEM derivar do mesmo resultado persistido

#### Scenario: Nenhuma apresentação reinterpreta indicadores
- **WHEN** uma apresentação monta o texto ou as folhas do mapa mental
- **THEN** ela DEVE consumir o contrato persistido, sem novos cálculos ou interpretações independentes

### Requirement: Independência da análise fundamentalista

A análise técnica DEVE permanecer independente dos perfis Graham e Buffett, sem modificar cálculos fundamentalistas existentes nem combinar indicadores técnicos com scores fundamentalistas nesta entrega.

#### Scenario: Perfis fundamentalistas não são alterados
- **WHEN** a análise técnica é calculada ou exibida
- **THEN** critérios, resultados, recomendações e históricos de Graham e Buffett DEVEM permanecer inalterados

#### Scenario: Sem camada de síntese nesta entrega
- **WHEN** fundamentos e análise técnica divergem ou convergem
- **THEN** o sistema NÃO DEVE produzir nesta entrega uma classificação combinada entre as duas dimensões

#### Scenario: Módulos e histórico técnicos próprios
- **WHEN** o resultado técnico é persistido
- **THEN** ele DEVE usar configuração e módulos próprios, persistindo pelo repositório comum de motores analíticos, sem reutilizar stores ou tipos de resultado fundamentalistas

### Requirement: Particularidades de FIIs

A análise técnica DEVE considerar as características dos FIIs, incluindo baixa liquidez, descontinuidades por distribuições de rendimentos, ausência ou insuficiência de volume e histórico curto, sem transformar o resultado em recomendação individual de compra ou venda.

#### Scenario: Volume ausente ou baixo
- **WHEN** o ativo não possui dados de volume ou apresenta baixa liquidez
- **THEN** o resultado DEVE sinalizar a limitação e reduzir a confiança das classificações afetadas

#### Scenario: Descontinuidade por proventos
- **WHEN** a série apresenta salto compatível com evento de distribuição ou rendimento
- **THEN** o resultado DEVE registrar a ressalva e evitar interpretar a descontinuidade como movimento orgânico sem evidência

#### Scenario: Sobrecompra não é venda automática
- **WHEN** o ativo apresenta condição de sobrecompra
- **THEN** o sistema NÃO DEVE converter a condição automaticamente em recomendação de venda

#### Scenario: Tendência positiva não significa desconto
- **WHEN** o ativo apresenta tendência positiva
- **THEN** o sistema NÃO DEVE tratar isso como evidência de preço descontado

#### Scenario: Sem longo prazo com histórico curto
- **WHEN** o histórico disponível é curto para classificações de longo prazo
- **THEN** essas classificações NÃO DEVEM ser emitidas e a limitação DEVE ser declarada

#### Scenario: Análise não é recomendação individual
- **WHEN** o resultado técnico é exibido
- **THEN** ele NÃO DEVE ser apresentado como recomendação individual de compra ou venda
