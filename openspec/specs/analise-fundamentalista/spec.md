# analise-fundamentalista Specification

## Purpose

Avaliar deterministicamente ativos da B3 segundo as filosofias independentes de Benjamin Graham e Warren Buffett, produzindo dimensões de Qualidade e Preço, bloqueios, recomendações explicáveis, resultados versionados e histórico auditável.

## Requirements

### Requirement: Independência das filosofias Graham e Buffett
O sistema DEVE produzir avaliações independentes para Graham e Buffett, com critérios, elegibilidade, bloqueios, matriz de decisão e recomendação próprios. Não DEVE existir pontuação combinada nem recomendação única que misture as duas filosofias.

#### Scenario: Avaliações divergem para o mesmo ativo
- **WHEN** o mesmo ativo tem Qualidade `55` e Preço `95` sem bloqueios e com cobertura suficiente
- **THEN** Graham DEVE produzir `Oportunidade` e Buffett DEVE produzir `Evitar`

#### Scenario: Recomendações armazenadas separadamente
- **WHEN** uma avaliação é persistida
- **THEN** o resultado DEVE conter recomendações Graham e Buffett distintas, sem campo de recomendação combinada

### Requirement: Dimensões independentes de Qualidade e Preço
Cada filosofia DEVE possuir pontuação separada de Qualidade e de Preço na escala de 0 a 100. Preço alto significa oportunidade de compra mais atrativa; Qualidade alta significa melhor qualidade econômica, financeira e operacional.

#### Scenario: Dimensões calculadas separadamente
- **WHEN** os critérios de Qualidade e de Preço de uma filosofia são avaliados
- **THEN** o resultado DEVE conter duas pontuações distintas, cada uma com sua classificação

#### Scenario: Preço não altera Qualidade
- **WHEN** apenas a cotação de referência muda, mantidos os demais dados
- **THEN** a pontuação de Qualidade DEVE permanecer igual na mesma versão de critérios

### Requirement: Faixas de classificação das dimensões
O sistema DEVE classificar cada pontuação de 0 a 100 nas faixas versionadas: `Excelente` (90–100), `Muito bom` (75–89), `Bom` (60–74), `Fraco` (40–59) e `Muito fraco` (0–39). Os limites DEVEM integrar a versão dos critérios e ser configuráveis sem alteração de código.

#### Scenario: Classificação no limite superior
- **WHEN** a pontuação de uma dimensão é `90`
- **THEN** a classificação DEVE ser `Excelente`

#### Scenario: Classificação no limite inferior
- **WHEN** a pontuação de uma dimensão é `39`
- **THEN** a classificação DEVE ser `Muito fraco`

### Requirement: Estados explícitos dos critérios
Cada critério DEVE assumir um estado explícito: `AVALIADO`, `REPROVADO`, `NAO_APLICAVEL`, `SEM_DADOS`, `DESATUALIZADO` ou `CONFLITANTE`. O resultado DEVE distinguir critério reprovado de bloqueio, critério não aplicável, ausência de dados, dados desatualizados e evidência contraditória.

#### Scenario: Critério não aplicável não reprova
- **WHEN** um critério de fluxo de caixa livre não se aplica a um banco
- **THEN** o critério DEVE ser registrado como `NAO_APLICAVEL`, sem reduzir a pontuação nem gerar bloqueio

#### Scenario: Critério sem dados não é zero
- **WHEN** um critério aplicável não possui dado em nenhuma fonte
- **THEN** o critério DEVE ser registrado como `SEM_DADOS` e NÃO DEVE receber pontuação zero nem pontuação positiva

#### Scenario: Dado desatualizado é distinto de dado ausente
- **WHEN** existe dado do critério, mas fora da janela de validade da sua fonte
- **THEN** o critério DEVE ser registrado como `DESATUALIZADO`, preservando a referência do dado

#### Scenario: Fontes contraditórias
- **WHEN** duas fontes confiáveis informam valores incompatíveis para o mesmo critério na mesma data de referência
- **THEN** o critério DEVE ser registrado como `CONFLITANTE`, com as duas fontes e os valores preservados

### Requirement: Ausência de dados não é evidência
O sistema NÃO DEVE interpretar ausência de dados como reprovação, como risco confirmado ou como evidência favorável. Critérios `SEM_DADOS` ou `DESATUALIZADO` NÃO DEVEM compor pontuação e DEVEM reduzir a cobertura da dimensão.

#### Scenario: Ausência de dado de risco não favorece o ativo
- **WHEN** nenhum dado de inadimplência está disponível para um FII de papel
- **THEN** o critério de inadimplência DEVE ficar `SEM_DADOS`, sem contribuir positivamente para a Qualidade

#### Scenario: Cobertura registrada no resultado
- **WHEN** uma avaliação é concluída com critérios sem dados
- **THEN** o resultado DEVE registrar critérios avaliados, não aplicáveis e sem dados, com a cobertura resultante

### Requirement: Critérios não aplicáveis ficam fora do denominador
Critérios `NAO_APLICAVEL` DEVEM ser excluídos do cálculo da pontuação da dimensão e registrar justificativa baseada na classe, subtipo, setor ou natureza econômica do ativo. A ausência de justificativa DEVE impedir a classificação do critério como não aplicável.

#### Scenario: Exclusão justificada
- **WHEN** um critério é marcado como `NAO_APLICAVEL` por se tratar de instituição financeira
- **THEN** a justificativa DEVE ser armazenada e o critério NÃO DEVE entrar no numerador nem no denominador da dimensão

#### Scenario: Não aplicável sem justificativa
- **WHEN** um critério é candidato a `NAO_APLICAVEL` sem justificativa registrada
- **THEN** o sistema NÃO DEVE classificá-lo como não aplicável

### Requirement: Cobertura mínima, confiança e emissão de pontuação
Uma dimensão só DEVE receber pontuação quando todos os critérios críticos aplicáveis tiverem sido avaliados e a cobertura ponderada dos critérios aplicáveis atingir `cobertura_minima_ponderada` versionada (`0,50` em `GB_PARAMS_V2`; `0,75` em `GB_PARAMS_V1`). Cobertura `>= 0,75` DEVE produzir `confianca = ALTA`; entre o mínimo e `0,75`, `MEDIA`; sem dimensão conclusiva, `INDETERMINADA`. Caso contrário, a dimensão DEVE ser marcada como não conclusiva.

#### Scenario: Cobertura insuficiente
- **WHEN** a cobertura ponderada de Qualidade fica abaixo do mínimo versionado
- **THEN** a Qualidade DEVE ficar sem pontuação conclusiva e a recomendação DEVE ser `Inconclusivo`

#### Scenario: Cobertura parcial com confiança média
- **WHEN** todos os críticos aplicáveis estão avaliados e a cobertura fica entre `0,50` e `0,75` em `GB_PARAMS_V2`
- **THEN** a dimensão DEVE emitir pontuação, a recomendação PODE ser conclusiva e o resultado DEVE registrar `confianca = MEDIA` e as limitações das lacunas

#### Scenario: Critério crítico pendente
- **WHEN** um critério crítico aplicável está `SEM_DADOS` ou `CONFLITANTE`
- **THEN** a dimensão correspondente NÃO DEVE emitir pontuação conclusiva

#### Scenario: Cobertura suficiente
- **WHEN** todos os critérios críticos aplicáveis foram avaliados e a cobertura atinge o mínimo
- **THEN** a pontuação DEVE ser calculada pela agregação versionada dos critérios avaliados, sem renormalizar critérios não aplicáveis como se fossem ausentes

### Requirement: Agregação ponderada justificada e versionada
A pontuação de cada dimensão DEVE usar pesos explícitos por critério, filosofia, classe e subtipo, normalizados entre os critérios avaliados aplicáveis, com arredondamento apenas na apresentação. Pesos, fórmulas, faixas e limiares DEVEM possuir justificativa documentada e versão própria.

#### Scenario: Mesmos dados e versão produzem mesma pontuação
- **WHEN** a avaliação é repetida com os mesmos dados normalizados, data de referência, versões e parâmetros
- **THEN** as pontuações DEVEM ser idênticas, com precisão decimal completa no cálculo

#### Scenario: Mudança de peso altera a versão
- **WHEN** qualquer peso ou limiar de um critério é alterado
- **THEN** a versão dos critérios DEVE mudar e a nova avaliação DEVE registrar a nova versão

### Requirement: Critérios próprios de Graham
A avaliação Graham DEVE priorizar solidez financeira, estabilidade de resultados, histórico de lucros e dividendos, qualidade dos ativos, indicadores de valuation, margem de segurança e proteção contra perda permanente de capital, usando critérios e interpretação próprios.

#### Scenario: Graham prioriza margem de segurança
- **WHEN** um ativo possui qualidade adequada e preço com desconto excepcional
- **THEN** a avaliação Graham DEVE considerar o preço excepcional conforme sua matriz, sem exigir qualidade equivalente à exigida por Buffett

#### Scenario: Graham reprova por risco de capital
- **WHEN** existe bloqueio crítico de continuidade ou solvência
- **THEN** a recomendação Graham DEVE ser `Evitar`, mesmo com pontuação de Preço elevada

### Requirement: Critérios próprios de Buffett
A avaliação Buffett DEVE priorizar compreensibilidade do negócio, vantagem competitiva duradoura, qualidade da gestão e alocação de capital, rentabilidade consistente, geração de caixa, previsibilidade, endividamento sustentável, crescimento econômico de longo prazo e valor intrínseco com margem de segurança.

#### Scenario: Buffett exige qualidade antes do preço
- **WHEN** a Qualidade Buffett é inferior a `75` e os dados essenciais estão completos
- **THEN** a recomendação Buffett DEVE ser `Evitar`, independentemente da pontuação de Preço

#### Scenario: Buffett aguarda preço
- **WHEN** a Qualidade Buffett atende ao mínimo, não há bloqueios e o Preço não atinge o limiar da matriz
- **THEN** a recomendação Buffett DEVE ser `Aguardar preço`

### Requirement: Matriz de decisão de Graham
Sem bloqueios e com dados suficientes, a matriz Graham DEVE atribuir: `Evitar` para Qualidade abaixo de `60`; para Qualidade entre `60` e `74`, `Oportunidade` se Preço `>= 90` e `Aguardar preço` caso contrário; para Qualidade `>= 75`, `Oportunidade` se Preço `>= 75` e `Aguardar preço` caso contrário. `Excelente oportunidade` DEVE exigir Qualidade `>= 90` e Preço `>= 90`.

#### Scenario: Qualidade adequada com preço excepcional
- **WHEN** Qualidade Graham é `68`, Preço é `92` e não há bloqueios
- **THEN** a recomendação Graham DEVE ser `Oportunidade`

#### Scenario: Qualidade adequada sem preço excepcional
- **WHEN** Qualidade Graham é `68`, Preço é `88` e não há bloqueios
- **THEN** a recomendação Graham DEVE ser `Aguardar preço`

#### Scenario: Excelente oportunidade Graham
- **WHEN** Qualidade Graham é `91`, Preço é `90` e não há bloqueios
- **THEN** a recomendação Graham DEVE ser `Excelente oportunidade`

### Requirement: Matriz de decisão de Buffett
Sem bloqueios e com dados suficientes, a matriz Buffett DEVE atribuir: `Evitar` para Qualidade abaixo de `75`; para Qualidade `>= 75`, `Oportunidade` se Preço `>= 75` e `Aguardar preço` se Preço `< 75`. `Excelente oportunidade` DEVE exigir Qualidade `>= 90` e Preço `>= 90`.

#### Scenario: Qualidade elevada com preço suficiente
- **WHEN** Qualidade Buffett é `80`, Preço é `76` e não há bloqueios
- **THEN** a recomendação Buffett DEVE ser `Oportunidade`

#### Scenario: Qualidade elevada sem preço suficiente
- **WHEN** Qualidade Buffett é `80`, Preço é `70` e não há bloqueios
- **THEN** a recomendação Buffett DEVE ser `Aguardar preço`

#### Scenario: Ativo barato sem qualidade
- **WHEN** Qualidade Buffett é `55`, Preço é `95` e os dados essenciais estão completos
- **THEN** a recomendação Buffett DEVE ser `Evitar`

### Requirement: Regras de bloqueio independentes da pontuação
O sistema DEVE avaliar bloqueios independentemente das pontuações, incluindo risco de insolvência ou descontinuidade, endividamento incompatível com a capacidade financeira, deterioração grave dos resultados, risco de crédito elevado, distribuição sem cobertura sustentável, dados essenciais ausentes ou inconsistentes, impossibilidade de estimar valor intrínseco e evidências contraditórias ou desatualizadas.

#### Scenario: Bloqueio confirmado prevalece
- **WHEN** existe bloqueio crítico confirmado e Qualidade e Preço são `95`
- **THEN** a recomendação da filosofia afetada DEVE ser `Evitar`, sem neutralização pela pontuação

#### Scenario: Bloqueio por dados essenciais ausentes
- **WHEN** falta dado essencial para estimar valor intrínseco com confiabilidade suficiente
- **THEN** a recomendação DEVE ser `Inconclusivo`, não `Evitar` por reprovação

#### Scenario: Bloqueio incerto
- **WHEN** há indício de risco crítico sem evidência suficiente para confirmá-lo
- **THEN** o resultado DEVE registrar a limitação e a recomendação DEVE ser `Inconclusivo` quando a incerteza impedir a decisão

### Requirement: Precedência das recomendações
A decisão final DEVE seguir a precedência: bloqueio crítico confirmado produz `Evitar`; dados essenciais ausentes, inconsistentes, desatualizados ou contraditórios que impeçam a conclusão produzem `Inconclusivo`; somente então a matriz de Qualidade e Preço é aplicada. A recomendação `Inconclusivo` NÃO DEVE ser tratada como reprovação.

#### Scenario: Dados insuficientes antes da matriz
- **WHEN** a Qualidade não pode ser calculada por falta de cobertura mínima
- **THEN** a recomendação DEVE ser `Inconclusivo`, sem aplicar a matriz

#### Scenario: Bloqueio confirmado prevalece sobre dúvida de dados não essencial
- **WHEN** existe bloqueio crítico confirmado e falta apenas um critério não essencial
- **THEN** a recomendação DEVE ser `Evitar` e a limitação DEVE ser registrada

### Requirement: Significado padronizado das recomendações
O sistema DEVE usar somente `Excelente oportunidade`, `Oportunidade`, `Aguardar preço`, `Evitar` e `Inconclusivo`, com os significados definidos pela especificação. A recomendação DEVE ser explicada pela combinação de elegibilidade, bloqueios, cobertura, Qualidade, Preço e critérios determinantes.

#### Scenario: Recomendação explicável
- **WHEN** uma recomendação é produzida
- **THEN** o resultado DEVE listar os critérios, bloqueios e limitações que determinaram a decisão

#### Scenario: Valor fora do conjunto padronizado
- **WHEN** o motor tenta emitir uma recomendação fora do conjunto padronizado
- **THEN** o resultado NÃO DEVE ser persistido como avaliação válida

### Requirement: Normalização determinística de insumos
Antes da pontuação, o sistema DEVE normalizar periodicidade, unidades, moeda, efeitos de splits/grupamentos, quantidade de ações ou cotas, eventos extraordinários, resultados não recorrentes, inflação e variação cambial quando aplicáveis. O sistema NÃO DEVE inferir recorrência sem evidência registrada.

#### Scenario: Resultado extraordinário evidenciado
- **WHEN** há evidência de evento não recorrente em um resultado
- **THEN** a normalização DEVE registrar a evidência e o ajuste aplicado, preservando o valor original e o normalizado

#### Scenario: Recorrência sem evidência
- **WHEN** um resultado atípico não possui evidência que comprove recorrência ou não recorrência
- **THEN** o sistema NÃO DEVE tratá-lo como recorrente nem como extraordinário de forma automática

#### Scenario: Mudança na quantidade de ações
- **WHEN** a quantidade de ações ou cotas mudou no período analisado
- **THEN** os indicadores por ação ou cota DEVEM usar a base normalizada e registrar a regra aplicada

### Requirement: Critérios adequados à classe e ao subtipo
O sistema DEVE selecionar critérios universais, específicos da classe, do subtipo e do setor, aplicando `NAO_APLICAVEL` quando a natureza econômica do ativo tornar o critério inadequado. A mesma métrica PODE ser usada por Graham e Buffett com pesos, limiares e interpretação diferentes.

#### Scenario: Classe sem dados suficientes
- **WHEN** um ativo é classificado em uma classe cujos dados essenciais não estão disponíveis
- **THEN** a avaliação DEVE ser `Inconclusivo` para a filosofia afetada, sem aplicar critérios de outra classe

#### Scenario: Mesmo indicador com pesos diferentes
- **WHEN** um indicador comum é avaliado por Graham e Buffett
- **THEN** cada filosofia PODE atribuir peso, limiar e sentido de interpretação próprios, registrados no resultado

### Requirement: Critérios de avaliação de ações
Para ações, o sistema DEVE avaliar em Graham tamanho e liquidez, solidez, estabilidade de lucros, dividendos, crescimento, valuation e margem de segurança; e em Buffett compreensibilidade, moat, gestão, ROE/ROIC, margens, endividamento, fluxo de caixa livre, conversão de lucro em caixa, crescimento e valor intrínseco.

#### Scenario: Ação avalia os blocos Graham e Buffett
- **WHEN** uma ação possui dados para os critérios de cada filosofia
- **THEN** o resultado DEVE conter os critérios aplicáveis de Graham e de Buffett com pesos, escores e estados próprios de cada filosofia

#### Scenario: Critério de ação sem fonte aplicável
- **WHEN** um critério de ação não possui dado na fonte
- **THEN** ele DEVE ficar `SEM_DADOS` e reduzir a cobertura da dimensão correspondente

### Requirement: Critérios para instituições financeiras e setores específicos
Bancos, seguradoras e empresas intensivas em capital DEVEM ter critérios adequados à sua natureza econômica e NÃO DEVEM receber automaticamente liquidez corrente ou fluxo de caixa livre tradicional. Empresas cíclicas DEVEM ter o contexto do ciclo registrado na interpretação dos resultados.

#### Scenario: Banco sem liquidez corrente tradicional
- **WHEN** uma ação é classificada como banco e o critério de liquidez corrente não é aplicável
- **THEN** liquidez corrente DEVE ser `NAO_APLICAVEL` e indicadores adequados de capital, qualidade de ativos e eficiência DEVEM ser usados quando disponíveis

#### Scenario: Seguradora sem fluxo de caixa livre tradicional
- **WHEN** uma ação é classificada como seguradora e o fluxo de caixa livre tradicional não é aplicável
- **THEN** o critério DEVE ser `NAO_APLICAVEL`, sem prejuízo automático à Qualidade

#### Scenario: Empresa cíclica
- **WHEN** uma ação é classificada como cíclica
- **THEN** a avaliação DEVE registrar a característica setorial e considerar o contexto do ciclo na interpretação dos resultados

#### Scenario: Empresa intensiva em capital
- **WHEN** uma ação é classificada como intensiva em capital
- **THEN** os critérios de caixa e endividamento DEVEM considerar a natureza de capital da empresa, sem presumir que o fluxo de caixa livre tradicional seja automaticamente aplicável

### Requirement: Critérios adicionais para BDRs
Além dos critérios de ação aplicáveis, a avaliação de BDR DEVE considerar moeda funcional e exposição cambial, proporção entre BDR e ativo subjacente, jurisdição e ambiente regulatório, governança, liquidez e spread no mercado brasileiro e disponibilidade e qualidade das informações financeiras.

#### Scenario: BDR sem fundamentos da subjacente
- **WHEN** o BDR não possui dados fundamentalistas da empresa subjacente
- **THEN** os critérios dependentes desses dados DEVEM ficar `SEM_DADOS` e a avaliação DEVE ser `Inconclusivo` quando a cobertura mínima não for atingida

#### Scenario: Risco cambial e de liquidez
- **WHEN** o BDR possui exposição cambial e spread de liquidez relevantes
- **THEN** esses fatores DEVEM ser registrados nos critérios específicos de BDR, sem substituir os critérios da empresa subjacente

### Requirement: Critérios para ETFs
A avaliação de ETF DEVE considerar qualidade dos ativos subjacentes, concentração e diversificação, valuation agregado, custos de administração, tracking error e tracking difference, liquidez e spread, método de replicação e custódia e risco de contraparte, aplicando análise *look-through* sempre que houver dados dos ativos subjacentes.

#### Scenario: ETF sem look-through
- **WHEN** não há dados dos ativos subjacentes de um ETF
- **THEN** os critérios de qualidade e valuation agregados DEVEM ficar `SEM_DADOS` e a recomendação DEVE ser `Inconclusivo` quando a cobertura não bastar

#### Scenario: Desconto ou prêmio frente ao NAV não é margem de segurança
- **WHEN** um ETF negocia com pequeno desconto ou prêmio frente ao NAV
- **THEN** o sistema NÃO DEVE tratar esse desvio como margem de segurança fundamentalista dos ativos da carteira

### Requirement: Critérios para FIIs de papel
A avaliação de FII de papel DEVE considerar qualidade dos CRIs e devedores, garantias, LTV, concentração, inadimplência e renegociações, indexadores e spreads, alavancagem, sustentabilidade das distribuições e NAV ajustado ao risco de crédito.

#### Scenario: Ausência de dados de crédito
- **WHEN** o FII de papel não possui dados de inadimplência, LTV ou qualidade dos devedores
- **THEN** os critérios correspondentes DEVEM ficar `SEM_DADOS`, sem pontuação positiva pela ausência de evidência de risco

#### Scenario: Distribuição acima do FFO sem cobertura
- **WHEN** a distribuição do FII de papel excede a geração coberta de caixa sem evidência de sustentabilidade
- **THEN** o sistema DEVE registrar o risco como critério reprovado ou bloqueio conforme a severidade

### Requirement: Critérios para FIIs de tijolo
A avaliação de FII de tijolo DEVE considerar qualidade e localização dos imóveis, estado de conservação, vacância física e financeira, concentração por imóvel, região e locatário, qualidade e duração dos contratos, garantias contratuais, endividamento, cobertura das distribuições, qualidade e atualidade dos laudos e NAV ajustado.

#### Scenario: Dados imobiliários insuficientes
- **WHEN** o FII de tijolo possui apenas quantidade de imóveis e cap rate, sem dados de contratos, concentração ou laudos
- **THEN** os critérios sem dados DEVEM ser registrados como `SEM_DADOS` e limitar a confiança da avaliação

#### Scenario: Vacância e concentração disponíveis
- **WHEN** vacância e concentração por imóvel ou locatário estão disponíveis
- **THEN** elas DEVEM ser avaliadas nos critérios de Qualidade do FII de tijolo

### Requirement: Identificação da composição de FIAGROs e FIINFRAs
Antes de avaliar um FIAGRO, o sistema DEVE identificar sua composição predominante entre recebíveis, imobiliário, participações e híbrido. Sem essa identificação, NÃO DEVE presumir que o fundo seja de recebíveis. FIINFRAs DEVEM ser avaliados conforme sua natureza econômica e os dados disponíveis, sem reutilização automática dos critérios de FII imobiliário.

#### Scenario: FIAGRO com composição desconhecida
- **WHEN** a composição predominante de um FIAGRO não pode ser identificada
- **THEN** os critérios dependentes da composição DEVEM ficar `SEM_DADOS` e a avaliação DEVE ser `Inconclusivo` quando a cobertura não bastar

#### Scenario: FIAGRO de participações
- **WHEN** a composição predominante de um FIAGRO é participações
- **THEN** os critérios DEVEM ser adaptados à natureza de participações, incluindo riscos do setor e das participadas disponíveis

#### Scenario: FIAGRO híbrido
- **WHEN** a composição predominante de um FIAGRO é híbrida
- **THEN** os critérios de cada componente relevante DEVEM ser combinados com pesos justificados e versionados, sem tratar o fundo como recebíveis puro

### Requirement: Avaliações qualitativas assistidas por IA são entradas estruturadas
Modelos de IA PODEM fornecer avaliações qualitativas sobre moat, gestão, riscos, modelo de negócio, documentos e previsibilidade, mas essas avaliações DEVEM ser entradas estruturadas no motor, nunca a recomendação final. Cada avaliação DEVE registrar conclusão, evidências, fontes, data de referência, premissas, confiança, limitações e identificação do modelo ou agente.

#### Scenario: IA sem evidência documental
- **WHEN** uma avaliação qualitativa de IA não possui evidência ou fonte rastreável
- **THEN** ela DEVE ser rejeitada ou registrada como `SEM_DADOS`/hipótese não confirmada, sem contribuir como fato para a pontuação

#### Scenario: IA tenta definir recomendação
- **WHEN** a saída de IA tenta fornecer diretamente uma recomendação Graham ou Buffett
- **THEN** o sistema NÃO DEVE usar essa saída como recomendação final nem como substituta do motor determinístico

#### Scenario: Evidência contraditória ou desatualizada
- **WHEN** uma avaliação qualitativa contradiz outra evidência ou está fora da data de validade
- **THEN** o estado resultante DEVE ser `CONFLITANTE` ou `DESATUALIZADO` e a limitação DEVE constar do resultado

### Requirement: Determinismo e reprodutibilidade
Para a mesma combinação de dados normalizados, data de referência, versão dos critérios, parâmetros e configuração, o sistema DEVE produzir exatamente o mesmo resultado. O cálculo NÃO DEVE depender de relógio, ordem não determinística, locale, rede ou aleatoriedade.

#### Scenario: Reprodução idêntica
- **WHEN** duas execuções usam as mesmas entradas, data de referência, parâmetros e versões, inclusive com entradas em ordem diferente
- **THEN** pontuações, estados de critério, bloqueios e recomendações DEVEM ser idênticos

#### Scenario: Mudança de dados gera nova avaliação
- **WHEN** qualquer dado normalizado, data de referência, versão ou parâmetro muda
- **THEN** a nova execução DEVE registrar as novas entradas e versões, sem sobrescrever o histórico anterior

### Requirement: Resultado estruturado e auditável
Cada avaliação DEVE armazenar ticker, classe e subtipo, data e preço de referência, dados de entrada normalizados e suas fontes, versão dos critérios e parâmetros, pontuações e classificações de Qualidade e Preço, critérios avaliados, não aplicáveis e sem dados, evidências, bloqueios, limitações, recomendações Graham e Buffett, data da execução e identificador da execução.

#### Scenario: Rastreabilidade de uma recomendação
- **WHEN** o usuário ou auditor consulta uma avaliação
- **THEN** o sistema DEVE permitir recuperar entradas, fontes, versões, critérios, evidências e bloqueios que levaram à recomendação

#### Scenario: Evidência por critério
- **WHEN** um critério é avaliado
- **THEN** a avaliação DEVE registrar fórmula aplicada, valor observado, valor normalizado quando houver, unidade, data de referência, fontes e resultado da regra

### Requirement: Histórico append-only e causa das mudanças
O sistema DEVE preservar o histórico das avaliações sem sobrescrever silenciosamente uma execução anterior e DEVE classificar a causa da mudança de recomendação como alteração de preço, dados financeiros, evidências qualitativas, critérios, classificação do ativo ou outra causa registrada. As avaliações DEVEM ser persistidas no repositório de motores analíticos, identificadas por instrumento, tipo de análise, perfil, versões, data de referência e fingerprint quando disponível, selecionando legado ou SQLite pela fonte ativa do domínio.

#### Scenario: Nova execução preserva anterior
- **WHEN** uma nova avaliação é gravada para o mesmo ticker
- **THEN** a execução anterior DEVE permanecer recuperável com suas entradas, versões e recomendações

#### Scenario: Mudança apenas de preço
- **WHEN** a recomendação muda entre duas execuções porque apenas a cotação de referência mudou
- **THEN** a evolução DEVE registrar alteração de preço como causa

#### Scenario: Mudança de critérios
- **WHEN** a recomendação muda após atualização da versão dos critérios com os mesmos dados
- **THEN** a evolução DEVE registrar alteração de critérios como causa e preservar as duas versões

#### Scenario: Persistência pela fonte ativa
- **WHEN** a avaliação completa é registrada antes ou depois do cutover de `motores_analiticos`
- **THEN** ela DEVE usar o store legado ou o repositório SQLite conforme a fonte ativa, sem dual-write, mantendo o mesmo resultado e histórico recuperáveis
### Requirement: Modo quantitativo inicial e proxies transparentes
Na ausência de séries históricas anuais e evidências qualitativas rastreáveis, `GB_CRITERIA_V2` PODE usar proxies quantitativos explícitos (ROE e margem operacional correntes para os critérios Buffett correspondentes) e `GB_VALUATION_V1` PODE capitalizar o LPA corrente por taxa exigida versionada. Cada proxy e valuation DEVE registrar limitação explícita, versão e reduzir a confiança quando aplicável; a ausência de insumo continua sendo `SEM_DADOS`, nunca zero ou aprovação implícita.

#### Scenario: Proxy corrente registrado
- **WHEN** uma ação não possui série de ROE/margem de 5 anos, mas possui valores correntes positivos
- **THEN** o critério DEVE ser avaliado com o proxy corrente e a limitação DEVE constar do resultado

#### Scenario: Valuation por capitalização do LPA
- **WHEN** uma ação possui LPA positivo e preço, sem valor intrínseco explícito
- **THEN** `GB_VALUATION_V1` PODE derivar o valor intrínseco e registrar fórmula, taxa exigida e limitação

### Requirement: Preservação dos campos brutos do Fundamentus
A avaliação DEVE preservar no histórico fundamental os campos brutos já expostos pelo adaptador do Fundamentus (liquidez corrente, dívidas, margens, EBIT, receita, lucro líquido, volume médio e EV/EBIT), com codec retrocompatível e versão de schema própria. Units sem classificação determinística DEVEM usar o rótulo de exibição para selecionar a classe sem presumir FII.

#### Scenario: Campos brutos disponíveis na avaliação
- **WHEN** a análise fundamentalista de uma ação obtém liquidez corrente, dívida e margem do Fundamentus
- **THEN** esses valores DEVEM constar da observação persistida e alimentar o pacote normalizado de avaliação

### Requirement: Reaproveitamento de dados existentes sem sobrescrever cache financeiro
A avaliação DEVE reutilizar os dados normalizados disponíveis no FlowScope e persistir seus resultados em armazenamento próprio, sem sobrescrever silenciosamente o cache histórico fundamentalista. Lacunas de fontes DEVEM ser registradas como limitações da avaliação.

#### Scenario: Avaliação não altera observação fundamental
- **WHEN** uma avaliação é executada para um ticker com observação fundamental existente
- **THEN** a observação fundamental original DEVE permanecer inalterada e a avaliação DEVE referenciar os dados e fontes usados

#### Scenario: Fonte indisponível
- **WHEN** uma fonte de dados falha durante uma avaliação
- **THEN** o sistema DEVE registrar a indisponibilidade, degradar os critérios afetados para `SEM_DADOS` e não interromper os demais tickers
