# analise-fundamentalista-simplificada Specification

## Purpose

Oferecer a modalidade independente Graham/Buffett Simplificados (`GB_SIMPLE_V1`) para avaliar ações não financeiras e FIIs de tijolo com os indicadores efetivamente disponíveis no pipeline, separando pontuação, cobertura e confiança, explicitando aproximações, limitações e riscos essenciais pendentes e preservando integralmente o motor fundamentalista completo.

## Requirements

### Requirement: Perfil independente e versionado

O sistema DEVE implementar o perfil `GB_SIMPLE_V1` como modalidade independente do motor fundamentalista completo, com configuração, critérios, pesos, limiares, regras de decisão, adaptador de entrada, resultado, codec e histórico próprios. O perfil simplificado NÃO DEVE alterar critérios, pesos, limiares, resultados ou histórico do motor completo. O histórico do perfil DEVE ser separado por tipo de análise e perfil no repositório de motores analíticos, selecionando legado ou SQLite pela fonte ativa do domínio.

#### Scenario: Motor completo preservado
- **WHEN** o perfil simplificado é executado para um ticker que já possui avaliação completa
- **THEN** o resultado e o histórico do motor completo DEVEM permanecer idênticos e recuperáveis

#### Scenario: Adaptador não muta o pacote do motor completo
- **WHEN** o perfil simplificado usa dados de FFO ou margens de FII que não estão no pacote do motor completo
- **THEN** esses dados DEVEM entrar por adaptador próprio, sem alterar `DadosAvaliacao` nem o resultado do bloqueio de distribuição do motor principal

#### Scenario: Mudança de regra exige nova versão
- **WHEN** qualquer peso, limiar, curva, fórmula, taxa exigida, janela de validade ou regra de risco do perfil simplificado é alterada
- **THEN** uma nova versão interna do perfil DEVE ser registrada, sem sobrescrever avaliações anteriores

#### Scenario: Históricos separados por perfil
- **WHEN** o resultado simplificado é persistido
- **THEN** ele DEVE ser armazenado no histórico do perfil configurado dentro do repositório de motores analíticos, sem misturar linhas de evolução com o histórico de outro perfil

#### Scenario: Persistência pela fonte ativa
- **WHEN** o resultado simplificado é registrado antes ou depois do cutover de `motores_analiticos`
- **THEN** ele DEVE usar o store legado ou o repositório SQLite conforme a fonte ativa, sem dual-write
### Requirement: Critérios atômicos, pontuação e cobertura

Os blocos de peso do perfil simplificado DEVEM ser decompostos em critérios atômicos com pesos explícitos. Cada dimensão DEVE ser pontuada por `Σ(nota_i × peso_i) / Σ(peso_i)` somente sobre critérios avaliados ou reprovados aplicáveis, e a cobertura DEVE ser `peso avaliado / peso total aplicável`, incluindo critérios aplicáveis não avaliados no denominador e excluindo `NAO_APLICAVEL`.

#### Scenario: Subindicador ausente reduz cobertura
- **WHEN** um subindicador de um bloco, como liquidez corrente, está ausente
- **THEN** o critério atômico correspondente DEVE ficar `SEM_DADOS`, não pontuar e reduzir a cobertura da dimensão

#### Scenario: Dado ausente não é zero
- **WHEN** um critério aplicável não possui dado
- **THEN** ele DEVE ficar `SEM_DADOS` e NÃO DEVE receber nota zero nem nota positiva

#### Scenario: Dado presente e inválido é reprovado
- **WHEN** um valor presente é inválido para um critério que exige valor positivo, como P/L `<= 0` ou LPA `<= 0`
- **THEN** o critério DEVE ficar `REPROVADO` com nota zero, distinto de `SEM_DADOS`

#### Scenario: Critério não aplicável não reduz cobertura
- **WHEN** um critério é registrado como `NAO_APLICAVEL` com justificativa setorial
- **THEN** ele NÃO DEVE entrar no numerador nem no denominador da pontuação ou da cobertura

#### Scenario: Dados insuficientes para pontuar a dimensão
- **WHEN** uma dimensão tem cobertura inferior a `40%` ou menos de dois critérios atômicos avaliados/reprovados
- **THEN** a dimensão NÃO DEVE emitir pontuação conclusiva e a recomendação DEVE ser `Inconclusivo`

#### Scenario: Cálculo determinístico
- **WHEN** a avaliação é repetida com os mesmos dados, data de referência, perfil e versão
- **THEN** notas, cobertura, confiança e recomendação DEVEM ser idênticas, sem arredondamento intermediário

### Requirement: Confiança independente da pontuação

A confiança global DEVE ser derivada da pior cobertura entre Qualidade e Preço e ajustada por tetos determinísticos de limitação, independentemente da pontuação obtida. As faixas base DEVEM ser: `>= 80%` alta; `60% a menos de 80%` média; `40% a menos de 60%` baixa; abaixo de `40%` insuficiente.

#### Scenario: Faixas de confiança
- **WHEN** a pior cobertura entre as dimensões é `80%`, `60%`, `40%` ou `39%`
- **THEN** a confiança base DEVE ser, respectivamente, alta, média, baixa ou insuficiente

#### Scenario: Pior cobertura prevalece
- **WHEN** Qualidade tem cobertura `90%` e Preço tem cobertura `55%`
- **THEN** a confiança global base DEVE ser baixa

#### Scenario: Renormalização não eleva confiança
- **WHEN** poucos critérios disponíveis recebem notas altas e a cobertura é baixa
- **THEN** a confiança NÃO DEVE subir para alta, média ou baixa apenas pela renormalização dos pesos

#### Scenario: Limitação material limita a confiança
- **WHEN** a avaliação usa proxy material, indicador derivado, condição corrente como proxy de resiliência, NAV parcial ou ausência de histórico/qualitativo
- **THEN** a confiança final DEVE ficar limitada ao teto `MEDIA`

#### Scenario: Dado desatualizado limita a confiança
- **WHEN** a data de referência está ausente ou excede a janela `validade_dias = 365` em relação à data explícita de avaliação
- **THEN** a confiança final DEVE ficar limitada ao teto `BAIXA` e a limitação DEVE ser registrada

#### Scenario: Confiança insuficiente
- **WHEN** a confiança global é insuficiente
- **THEN** a recomendação DEVE ser `Inconclusivo`

### Requirement: Critérios Graham Simplificado para ações não financeiras

Graham Simplificado para ações DEVE usar os critérios atômicos e pesos versionados de Qualidade — liquidez corrente (17,5), endividamento (17,5), ROE (12), ROIC (12), margem operacional (6), margem líquida (5), valor de mercado (7,5), volume médio (7,5), EBIT positivo (7,5) e lucro positivo (7,5) — e de Preço — margem de segurança Graham (45), P/L (25), P/VP (20) e DY com cobertura (10).

#### Scenario: Graham Number válido
- **WHEN** LPA, VPA e preço estão presentes e LPA e VPA são positivos
- **THEN** a margem de segurança DEVE ser calculada como `(sqrt(22,5 × LPA × VPA) − preço) / sqrt(22,5 × LPA × VPA)`

#### Scenario: Graham Number impossível
- **WHEN** LPA ou VPA é nulo, negativo ou ausente
- **THEN** o critério DEVE registrar reprovação para valor presente inválido ou `SEM_DADOS` para ausência, sem nota positiva e sem conversão de ausência em zero

#### Scenario: P/L negativo não é barato
- **WHEN** o P/L é negativo
- **THEN** o critério `P/L` DEVE ficar `REPROVADO` com nota zero

#### Scenario: Rentabilidade e margens individuais
- **WHEN** ROE, ROIC e margens estão disponíveis
- **THEN** cada indicador DEVE ser pontuado em seu próprio critério atômico, sem contar o mesmo indicador em mais de um critério

#### Scenario: Condição operacional corrente
- **WHEN** EBIT ou lucro corrente é negativo
- **THEN** o respectivo critério DEVE ser reprovado com nota zero, registrado como aproximação corrente e não como comprovação de estabilidade histórica

#### Scenario: DY elevado sem cobertura demonstrável
- **WHEN** o DY é elevado, mas não há lucro corrente positivo e dividendos cobertos por ele
- **THEN** o critério DEVE ficar `SEM_DADOS` ou `REPROVADO` conforme a causa, sem contribuir positivamente para o Preço

### Requirement: Critérios Buffett Simplificado para ações não financeiras

Buffett Simplificado para ações DEVE usar Qualidade — ROE (25), ROIC (30), margem operacional (20), endividamento (15) e condição operacional corrente com EBIT (4), lucro (3) e receita (3) — e Preço — desconto sobre `LPA / taxa_exigida` (70), P/L (20) e P/VP (10).

#### Scenario: Proxy de valuation por capitalização
- **WHEN** o LPA é positivo e o preço está disponível
- **THEN** o valor estimado DEVE ser `LPA / 0,12` com a taxa configurável registrada no resultado e identificado como proxy de capitalização de lucro, não como DCF ou valor intrínseco completo

#### Scenario: LPA não positivo
- **WHEN** o LPA é zero ou negativo
- **THEN** o critério de desconto sobre valor estimado DEVE ficar `REPROVADO` com nota zero e NÃO DEVE produzir falsa indicação de desconto

#### Scenario: Referência de ROIC
- **WHEN** o ROIC é avaliado sem WACC
- **THEN** o limiar de 12% DEVE ser registrado como referência simplificada e o resultado NÃO DEVE afirmar comprovação de retorno superior ao custo de capital

#### Scenario: Critérios qualitativos ausentes
- **WHEN** moat, gestão, compreensibilidade, conversão de caixa, crescimento ou previsibilidade não possuem dados
- **THEN** eles NÃO DEVEM receber notas artificiais e a ausência DEVE limitar a confiança da avaliação

#### Scenario: Bom fundamento com preço caro
- **WHEN** a Qualidade Buffett é adequada, mas o Preço fica abaixo do limiar da matriz
- **THEN** a recomendação DEVE ser `Aguardar preço`, não `Oportunidade`

#### Scenario: Preço baixo com fundamento ruim
- **WHEN** a Qualidade Buffett é insuficiente e o Preço aparenta ser atrativo
- **THEN** a recomendação DEVE ser `Evitar` ou `Inconclusivo` conforme as regras de dados, nunca `Oportunidade`

### Requirement: BDRs e instituições financeiras inconclusivos

BDRs e instituições financeiras (bancos e seguradoras) DEVEM resultar em `Inconclusivo` no perfil `GB_SIMPLE_V1` quando faltarem fundamentos da empresa subjacente ou indicadores regulatórios/setoriais essenciais, respectivamente. Indicadores locais de BDR, liquidez corrente e dívida/EBITDA industrial NÃO DEVEM ser usados como substitutos.

#### Scenario: BDR sem fundamentos da subjacente
- **WHEN** um BDR possui cotação, liquidez e dividendos locais, mas não possui fundamentos da empresa subjacente
- **THEN** o resultado DEVE ser `Inconclusivo`, sem pontuação de qualidade baseada nos indicadores locais e com justificativa explícita

#### Scenario: Banco sem indicadores regulatórios
- **WHEN** uma ação é classificada como banco e faltam capital regulatório, qualidade da carteira de crédito e provisões
- **THEN** o resultado DEVE ser `Inconclusivo`, registrando liquidez corrente e dívida/EBITDA como `NAO_APLICAVEL`

#### Scenario: Seguradora sem indicadores setoriais
- **WHEN** uma ação é classificada como seguradora e faltam solvência, reservas técnicas ou indicadores equivalentes
- **THEN** o resultado DEVE ser `Inconclusivo`, sem aplicar automaticamente critérios industriais

### Requirement: FII de tijolo com avaliação parcial

FIIs de tijolo DEVEM ser avaliados parcialmente com o mesmo scorecard simplificado para Graham e Buffett, mantendo matrizes independentes. Qualidade DEVE usar vacância (30), cobertura das distribuições pelo FFO (30), porte (7,5), liquidez (7,5), cap rate (7,5), geração operacional (7,5) e quantidade de imóveis (10). Preço DEVE usar desconto sobre NAV ajustado parcial (40), P/FFO (35), P/VP (15) e DY com cobertura (10).

#### Scenario: Vacância elevada
- **WHEN** a vacância do FII de tijolo é elevada
- **THEN** o critério de vacância DEVE receber nota proporcionalmente baixa conforme a curva versionada e a recomendação NÃO DEVE tratar DY alto como compensação automática

#### Scenario: FFO insuficiente ou negativo
- **WHEN** o FFO 12m é negativo com distribuições positivas ou a cobertura distribuições/FFO excede 1
- **THEN** o critério de cobertura DEVE ficar `REPROVADO` com nota zero, o risco grave de distribuição sem cobertura DEVE ser registrado e a recomendação DEVE ser `Evitar`

#### Scenario: FFO ausente ou inconsistente
- **WHEN** o FFO 12m ou as distribuições necessárias estão ausentes ou inconsistentes
- **THEN** o critério de cobertura DEVE ficar `SEM_DADOS` ou `CONFLITANTE`, sem presumir cobertura pelo DY

#### Scenario: NAV ajustado parcial
- **WHEN** existe NAV ajustado apenas com haircut de vacância
- **THEN** o critério DEVE identificá-lo como NAV ajustado parcial, não como valor justo completo dos imóveis, e NÃO DEVE usar NAV ausente ou inválido para gerar desconto positivo

#### Scenario: Limitações imobiliárias obrigatórias
- **WHEN** o resultado de FII de tijolo é produzido sem dados de qualidade/localização, laudos, concentração, contratos, garantias ou governança
- **THEN** essas ausências DEVEM constar como limitações obrigatórias, limitar a confiança a `MEDIA` e impedir `Excelente oportunidade`

### Requirement: Demais classes permanecem inconclusivas

FIIs de papel, FIIs híbridos sem composição conhecida, FIAGROs, FIINFRAs, ETFs e ativos de classe desconhecida DEVEM permanecer `Inconclusivo` no perfil simplificado quando faltarem os riscos essenciais ou dados específicos de sua natureza.

#### Scenario: FII de papel sem crédito
- **WHEN** um FII de papel possui P/VP, P/FFO e DY, mas não possui dados de crédito, garantias, LTV, inadimplência, concentração e renegociação
- **THEN** o resultado DEVE ser `Inconclusivo` com explicação de que os múltiplos e o rendimento não substituem a análise de crédito

#### Scenario: FII híbrido sem composição
- **WHEN** a composição ponderada da carteira de um FII híbrido não é conhecida
- **THEN** o resultado DEVE ser `Inconclusivo`, sem avaliá-lo como papel ou tijolo

#### Scenario: FIAGRO sem composição
- **WHEN** a composição predominante de um FIAGRO não pode ser identificada
- **THEN** o resultado DEVE ser `Inconclusivo` e os critérios dependentes da composição DEVEM ficar `SEM_DADOS`

#### Scenario: FIINFRA sem dados específicos
- **WHEN** um FIINFRA não possui dados de concessões, contratos, regulação, geração de caixa e alavancagem específicos
- **THEN** o resultado DEVE ser `Inconclusivo`, sem reutilizar automaticamente critérios imobiliários

#### Scenario: ETF sem look-through
- **WHEN** um ETF não possui dados de composição/look-through
- **THEN** o resultado em Graham/Buffett DEVE ser `Inconclusivo`; eventual análise de custos, liquidez e tracking DEVE ser identificada como análise do veículo, não como avaliação Graham/Buffett

### Requirement: Regras de recomendação e precedência

A decisão do perfil simplificado DEVE seguir a precedência: risco grave confirmado → `Evitar`; risco essencial impeditivo, dimensão não conclusiva ou confiança insuficiente → `Inconclusivo`; então matriz própria da filosofia. Recomendações positivas exigem confiança no mínimo média, e `Excelente oportunidade` exige confiança alta e ausência de pendência essencial.

#### Scenario: Risco grave confirmado prevalece
- **WHEN** há patrimônio líquido negativo confirmado, dívida líquida/PL acima de 1,5 ou dívida líquida/EBITDA acima de 4 em ação não financeira, ou distribuição sem cobertura em FII de tijolo
- **THEN** a recomendação DEVE ser `Evitar`, ainda que outras notas sejam altas

#### Scenario: Recomendação positiva com confiança baixa
- **WHEN** a matriz produziria `Oportunidade` ou `Excelente oportunidade`, mas a confiança global for baixa
- **THEN** a recomendação DEVE ser `Inconclusivo` por evidência insuficiente para recomendação positiva

#### Scenario: Excelente oportunidade exige alta confiança
- **WHEN** Qualidade e Preço são ambos `>= 90`, mas a confiança é média ou existe pendência essencial
- **THEN** a recomendação NÃO DEVE ser `Excelente oportunidade`

#### Scenario: Filosofias independentes
- **WHEN** os mesmos dados produzem Qualidade e Preço que se enquadram em matrizes diferentes de Graham e Buffett
- **THEN** as duas recomendações DEVEM ser calculadas e persistidas separadamente, sem média entre filosofias

#### Scenario: Dados insuficientes são inconclusivos
- **WHEN** não há dados suficientes para formar avaliação minimamente representativa
- **THEN** a recomendação DEVE ser `Inconclusivo`, não `Evitar` por falta de dado

### Requirement: Resultado, proxies e rastreabilidade

Cada avaliação simplificada DEVE registrar perfil e versão, filosofia, classe e segmento, data/hora da avaliação, data de referência, preço, indicadores de entrada, notas, pesos, critérios ausentes/não aplicáveis/reprovados, cobertura e pontuação das dimensões, confiança global, recomendação, aproximações, pendências essenciais, riscos/bloqueios, limitações e justificativa. O resultado DEVE ser reproduzível a partir das entradas e da configuração registradas.

#### Scenario: Auditoria de uma recomendação
- **WHEN** uma avaliação simplificada é consultada
- **THEN** o sistema DEVE recuperar perfil/versão, entradas, fontes, notas, pesos, cobertura, confiança, aproximações, pendências e justificativa que levaram à recomendação

#### Scenario: Aproximações explicitadas
- **WHEN** a avaliação usa `LPA / 0,12`, cobertura de DY pelo lucro corrente, condição corrente como proxy de resiliência, NAV ajustado parcial, cap rate ou quantidade de imóveis
- **THEN** a taxa/regra aplicada, a natureza aproximada e a limitação correspondente DEVEM constar do resultado

#### Scenario: Histórico reproduzível
- **WHEN** uma nova avaliação simplificada é gravada para o mesmo ticker
- **THEN** as avaliações anteriores DEVEM permanecer recuperáveis com suas versões, entradas e recomendações, sem sobrescrita silenciosa

#### Scenario: Avaliação não pode ser excelente com poucos indicadores
- **WHEN** poucos indicadores disponíveis recebem notas elevadas, mas a cobertura é inferior a `80%` ou há pendência essencial
- **THEN** a recomendação NÃO DEVE ser `Excelente oportunidade`

### Requirement: Apresentação do perfil simplificado

A modalidade simplificada DEVE ser o padrão de exibição das colunas `Graham` e `Buffett` e da seção de avaliação fundamentalista do Mapa Mental, com a escolha do perfil configurada internamente em `config.json` e sem exibir identificador ou seletor ao usuário final. Recomendações conclusivas DEVEM ser exibidas como `Recomendação · confiança <nível>`; `Inconclusivo` DEVE indicar motivo curto de insuficiência ou de dados essenciais ausentes; `N/A` permanece reservado à ausência de avaliação.

#### Scenario: Recomendação com confiança
- **WHEN** a avaliação simplificada produz `Oportunidade` com confiança média
- **THEN** a coluna correspondente DEVE exibir `Oportunidade · confiança média`

#### Scenario: Inconclusivo por dados insuficientes
- **WHEN** a avaliação não tem cobertura suficiente para conclusão
- **THEN** a coluna DEVE exibir `Inconclusivo · dados insuficientes`

#### Scenario: Inconclusivo por risco essencial
- **WHEN** a avaliação é de BDR, banco, seguradora ou classe com risco essencial ausente
- **THEN** a coluna DEVE exibir `Inconclusivo · dados essenciais ausentes`

#### Scenario: Sem avaliação
- **WHEN** o ticker não possui avaliação simplificada
- **THEN** a coluna DEVE exibir `N/A`

#### Scenario: Detalhamento completo
- **WHEN** o usuário abre o detalhamento da avaliação
- **THEN** o sistema DEVE exibir notas, cobertura, confiança, critérios, aproximações, pendências essenciais, limitações, data de referência e justificativa, sem exibir identificador ou seletor de perfil
