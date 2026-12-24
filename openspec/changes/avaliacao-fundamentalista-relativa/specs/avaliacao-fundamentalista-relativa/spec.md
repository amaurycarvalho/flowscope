# Spec Delta

## Purpose

Oferecer o perfil independente e versionado de Avaliação Fundamentalista Relativa, posicionando ações e FIIs de tijolo dentro de universos compatíveis com dimensões separadas de qualidade e preço, percentis, cobertura, amostra e confiança.

## ADDED Requirements

### Requirement: Perfil relativo selecionável por configuração
O sistema DEVE implementar `GB_RELATIVE_V1`, selecionável apenas por `fundamental_profile` com valor normalizado `gb_relative_v1`, mantendo `GB_SIMPLE_V1` como padrão. Valor presente e desconhecido DEVE ser rejeitado explicitamente no módulo fundamentalista; chave ausente ou vazia usa o padrão.

#### Scenario: Ativação do perfil relativo
- **WHEN** `fundamental_profile` contém `gb_relative_v1` ou `GB_RELATIVE_V1`
- **THEN** o perfil ativo DEVE ser `GB_RELATIVE_V1`

#### Scenario: Padrão preservado
- **WHEN** `fundamental_profile` está ausente ou vazio
- **THEN** o perfil ativo DEVE continuar sendo `GB_SIMPLE_V1`, sem migração automática de instalações existentes

#### Scenario: Identificador desconhecido
- **WHEN** `fundamental_profile` contém um identificador presente e não reconhecido
- **THEN** o módulo fundamentalista DEVE reportar erro explícito e NÃO DEVE executar outro perfil silenciosamente

#### Scenario: Configuração apenas interna
- **WHEN** a interface é exibida com o perfil relativo ativo
- **THEN** ela NÃO DEVE oferecer seletor nem exibir o identificador interno do perfil

### Requirement: Independência dos perfis absolutos
O perfil relativo NÃO DEVE reutilizar `Recomendacao`, `Filosofia` ou pontuações absolutas, e sua execução NÃO DEVE alterar critérios, resultados, histórico ou exibição padrão de Graham/Buffett. O resultado relativo DEVE expressar posição competitiva, não oportunidade ou evitar.

#### Scenario: Resultados absolutos preservados
- **WHEN** o perfil relativo é executado para um ticker que já possui avaliações Graham/Buffett
- **THEN** resultados e históricos absolutos DEVEM permanecer idênticos e recuperáveis

#### Scenario: Sem recomendação absoluta
- **WHEN** uma avaliação relativa é produzida
- **THEN** ela NÃO DEVE conter `Excelente oportunidade`, `Oportunidade`, `Aguardar preço` ou `Evitar`

#### Scenario: Históricos separados
- **WHEN** uma avaliação relativa é persistida
- **THEN** ela DEVE ser persistida no histórico do perfil `gb_relative_v1` no repositório de motores analíticos, sem misturar linhas com outros perfis

### Requirement: Composição de ações
Para ações, Qualidade Relativa DEVE usar Rentabilidade ROE/ROIC 35%, Margens operacional/líquida 25%, Solidez dívida líquida/EBITDA e dívida/PL 25%, Condição operacional corrente EBIT/lucro positivos 10% e Liquidez de negociação volume médio 5%; Preço Relativo DEVE usar P/L 35%, P/VP 25%, margem de segurança Graham 30% e DY 10%.

#### Scenario: Pesos de qualidade de ações
- **WHEN** uma ação não financeira é avaliada e todos os indicadores estão válidos
- **THEN** os percentis de ROE e ROIC, margens, solidez, condição corrente e volume DEVEM compor Qualidade Relativa nos pesos definidos

#### Scenario: Pesos de preço de ações
- **WHEN** uma ação não financeira é avaliada e todos os indicadores de preço estão válidos
- **THEN** os percentis de P/L, P/VP, margem Graham e DY DEVEM compor Preço Relativo nos pesos definidos

#### Scenario: Porte não domina a qualidade
- **WHEN** o valor de mercado está disponível para os pares
- **THEN** ele DEVE permanecer auxiliar e NÃO DEVE receber peso predefinido na pontuação de qualidade

### Requirement: Pesos atômicos configuráveis
Os blocos de peso DEVEM ser decompostos em pesos atômicos explícitos, configuráveis e versionados, aplicados somente a indicadores válidos. O mesmo indicador NÃO DEVE compor mais de um bloco, e alterações de parâmetros DEVEM integrar a versão ou o registro efetivo da avaliação.

#### Scenario: Peso de bloco distribuído entre indicadores
- **WHEN** um bloco possui mais de um indicador, como ROE e ROIC
- **THEN** cada indicador DEVE ter peso atômico explícito e a soma dos pesos atômicos do bloco DEVE igualar o peso do bloco

#### Scenario: Indicador duplicado rejeitado
- **WHEN** a configuração tenta usar o mesmo indicador em dois blocos da mesma dimensão
- **THEN** a configuração DEVE ser rejeitada com erro explícito

#### Scenario: Pesos inválidos rejeitados
- **WHEN** um peso configurado é negativo, zero quando obrigatório ou deixa um bloco sem indicador aplicável
- **THEN** a configuração DEVE ser rejeitada sem produzir avaliação

### Requirement: Composição de FII de tijolo
Para FII de tijolo, Qualidade Relativa DEVE usar vacância 25%, cobertura das distribuições pelo FFO 35%, cap rate 20%, escala e diversificação aproximada 10% e liquidez 10%; Preço Relativo DEVE usar P/VP 30%, P/FFO 35%, desconto sobre NAV ajustado parcial 25% e DY 10%.

#### Scenario: Qualidade de FII de tijolo
- **WHEN** um FII de tijolo é comparado com pares de tijolo e os indicadores estão válidos
- **THEN** vacância, cobertura por FFO, cap rate, escala/diversificação aproximada e liquidez DEVEM compor Qualidade Relativa nos pesos definidos

#### Scenario: Preço de FII de tijolo
- **WHEN** um FII de tijolo é comparado com pares de tijolo e os indicadores estão válidos
- **THEN** P/VP, P/FFO, desconto sobre NAV ajustado parcial e DY DEVEM compor Preço Relativo nos pesos definidos

#### Scenario: NAV parcial declarado
- **WHEN** o desconto de preço usa NAV ajustado parcial
- **THEN** o resultado DEVE identificá-lo como parcial, sem tratá-lo como valor justo completo dos imóveis

#### Scenario: Quantidade de imóveis não comprova diversificação
- **WHEN** a escala/diversificação aproximada usa quantidade de imóveis
- **THEN** o resultado DEVE declarar que é aproximação de escala, não diversificação comprovada por locatário, região ou imóvel

### Requirement: Validade e significado econômico dos indicadores
Indicadores sem significado econômico válido NÃO DEVEM ser convertidos em valores extremos nem em posições favoráveis. P/L e P/FFO não positivos, P/VP inválido, Graham Number impossível e DY sem distribuição válida DEVEM ser excluídos do ranking com o motivo registrado.

#### Scenario: P/L ou P/FFO negativo
- **WHEN** P/L ou P/FFO do ativo é menor ou igual a zero
- **THEN** o indicador DEVE ser excluído do ranking e registrar ausência de comparação válida, sem receber percentil favorável

#### Scenario: ROE ou ROIC negativo
- **WHEN** ROE ou ROIC do ativo ou de um par é negativo
- **THEN** o valor DEVE permanecer comparável como desempenho econômico, sem ser descartado nem interpretado como ausência de dado

#### Scenario: DY sem sustentabilidade
- **WHEN** o DY está presente sem distribuição válida ou, em ação, sem lucro e dividendos que permitam cobertura
- **THEN** o DY NÃO DEVE contribuir positivamente e DEVE ser excluído com motivo registrado

#### Scenario: DY de FII sem cobertura
- **WHEN** o DY de FII não possui cobertura por FFO suficiente
- **THEN** o DY NÃO DEVE receber posição favorável e DEVE ser excluído com motivo registrado

#### Scenario: Dado ausente não é zero
- **WHEN** um indicador aplicável está ausente
- **THEN** ele NÃO DEVE ser interpretado como nota zero, valor extremo ou posição desfavorável

### Requirement: Instituições financeiras e classes incompatíveis
Bancos e seguradoras NÃO DEVEM ser comparados automaticamente com empresas não financeiras em liquidez corrente, dívida/EBITDA, dívida/PL ou margens industriais. Sem universo e indicadores regulatórios/setoriais adequados, o resultado DEVE ser inconclusivo.

#### Scenario: Banco sem pares e indicadores regulatórios
- **WHEN** uma ação é classificada como banco ou seguradora e não há indicadores setoriais compatíveis
- **THEN** o resultado relativo DEVE ser inconclusivo, sem aplicar métricas industriais como substitutas

#### Scenario: Segregação de natureza econômica
- **WHEN** ações não financeiras são comparadas no IBOV
- **THEN** instituições financeiras NÃO DEVEM contaminar a amostra das métricas industriais, e essa filtragem DEVE ser registrada no universo efetivo

### Requirement: Percentis determinísticos e orientação
Cada indicador válido DEVE ser convertido em percentil de 0 a 100 dentro do universo efetivo. Percentis mais altos DEVEM representar posição melhor; para indicadores menor-melhor, a orientação DEVE ser invertida. Empates DEVEM usar método determinístico que independa da ordem de entrada.

#### Scenario: Maior é melhor
- **WHEN** o indicador é maior-melhor e o ativo supera a maioria dos pares válidos
- **THEN** seu percentil DEVE ficar acima de 50

#### Scenario: Menor é melhor
- **WHEN** o indicador é menor-melhor e o ativo possui valor menor que a maioria dos pares válidos
- **THEN** seu percentil invertido DEVE ficar acima de 50

#### Scenario: Empates determinísticos
- **WHEN** dois ou mais ativos possuem o mesmo valor no indicador
- **THEN** eles DEVEM receber o mesmo percentil calculado pela média dos postos empatados

#### Scenario: Independência da ordem de entrada
- **WHEN** a ordem dos ativos no snapshot muda
- **THEN** os percentis de todos os ativos DEVEM permanecer idênticos

### Requirement: Tratamento de valores extremos
Valores extremos DEVEM ser tratados por winsorização ou limites baseados em percentis, com parâmetros configuráveis e método documentado. O tratamento NÃO DEVE transformar valor inválido em valor extremo artificial nem depender da ordem dos dados.

#### Scenario: Outlier limitado
- **WHEN** um par possui valor muito acima dos demais em indicador maior-melhor
- **THEN** seu efeito na comparação DEVE ser limitado conforme os parâmetros de winsorização registrados

#### Scenario: Inválido continua excluído
- **WHEN** um valor é inválido para o indicador
- **THEN** a winsorização NÃO DEVE convertê-lo em valor válido nem em extremo artificial

### Requirement: Pontuação composta e cobertura
A pontuação de cada dimensão DEVE ser a média ponderada dos percentis válidos, normalizada apenas pelos pesos válidos; esse valor É o percentil composto usado nas faixas. A cobertura DEVE ser o peso dos indicadores válidos dividido pelo peso total aplicável, incluindo os excluídos por valor inválido e excluindo apenas não aplicáveis justificados.

#### Scenario: Pontuação com indicadores parciais
- **WHEN** apenas parte dos indicadores aplicáveis é válida
- **THEN** a pontuação DEVE ser calculada só com os válidos, sem renormalizar a cobertura

#### Scenario: Indicador inválido reduz cobertura
- **WHEN** P/L negativo é excluído do ranking
- **THEN** seu peso DEVE permanecer no denominador da cobertura e NÃO DEVE integrar a pontuação

#### Scenario: Não aplicável sai do denominador
- **WHEN** um indicador é comprovadamente não aplicável à classe ou natureza econômica, com justificativa registrada
- **THEN** ele NÃO DEVE entrar na pontuação nem na cobertura

#### Scenario: Cobertura não é percentil
- **WHEN** o resultado relativo é exibido
- **THEN** cobertura e percentil composto DEVEM ser apresentados como informações distintas

### Requirement: Amostra mínima por indicador e consolidada
A amostra válida DEVE ser calculada por indicador e considerada no consolidado. Indicador com menos de 10 ativos válidos NÃO DEVE emitir percentil; amostra de 10 a 19 limita a confiança; 20 ou mais permite classificação relativa normal, sujeita à cobertura.

#### Scenario: Indicador com amostra insuficiente
- **WHEN** um indicador possui menos de 10 ativos válidos no universo efetivo
- **THEN** ele NÃO DEVE emitir percentil e DEVE registrar amostra insuficiente

#### Scenario: Amostra limitada
- **WHEN** um indicador aplicável possui entre 10 e 19 ativos válidos
- **THEN** ele PODE emitir percentil, mas a confiança DEVE ficar limitada ao nível máximo médio

#### Scenario: Amostra normal
- **WHEN** os indicadores considerados possuem ao menos 20 ativos válidos e a cobertura permite
- **THEN** a classificação relativa normal DEVE ser permitida

#### Scenario: Amostra consolidada registrada
- **WHEN** a avaliação é persistida
- **THEN** a quantidade de observações válidas DEVE constar por indicador e no resultado consolidado

### Requirement: Confiança independente e monotônica
A confiança DEVE partir da pior cobertura entre Qualidade e Preço (`>=80%` alta, `60–79%` média, `40–59%` baixa, `<40%` insuficiente), ser limitada por amostra, atualidade e qualidade da composição, e refletir a pior dimensão. Excluir indicador NÃO DEVE aumentar a confiança.

#### Scenario: Pior cobertura prevalece
- **WHEN** Qualidade tem cobertura 90% e Preço tem cobertura 55%
- **THEN** a confiança base global DEVE ser baixa

#### Scenario: Exclusão não eleva confiança
- **WHEN** um indicador de amostra pequena é excluído do cálculo
- **THEN** a confiança final NÃO DEVE ficar maior do que seria se ele tivesse permanecido aplicável

#### Scenario: Composição histórica limitada
- **WHEN** a composição do universo não corresponde à data de referência ou não possui proveniência histórica
- **THEN** a confiança DEVE ser reduzida e a limitação registrada

#### Scenario: Confiança global pela pior dimensão
- **WHEN** Qualidade tem confiança alta e Preço tem confiança baixa
- **THEN** a confiança global DEVE ser baixa

#### Scenario: Confiança insuficiente
- **WHEN** a cobertura fica abaixo de 40% ou a amostra não permite comparação válida
- **THEN** a dimensão correspondente DEVE resultar inconclusiva

### Requirement: Faixas de posição relativa
As pontuações relativas DEVEM ser interpretadas como posição frente aos pares: 90–100 muito superior, 75–<90 superior, 40–<75 intermediário, 10–<40 inferior e 0–<10 muito inferior. A classificação NÃO DEVE ser convertida em recomendação de investimento.

#### Scenario: Muito superior aos pares
- **WHEN** a pontuação de uma dimensão está entre 90 e 100
- **THEN** a classificação DEVE ser `Muito superior aos pares`

#### Scenario: Intermediário
- **WHEN** a pontuação de uma dimensão está entre 40 e menos de 75
- **THEN** a classificação DEVE ser `Intermediário`

#### Scenario: Sem recomendação
- **WHEN** a classificação relativa é exibida
- **THEN** ela NÃO DEVE ser apresentada como `Oportunidade` ou `Evitar` e DEVE indicar que é comparação relativa

### Requirement: Resultado relativo rastreável
Cada resultado DEVE conter Qualidade e Preço Relativos, percentis, coberturas, confiança, universo, data de referência, quantidade de ativos válidos, indicadores, pesos, percentis individuais, exclusões, limitações e referência ao snapshot. A reprodução com mesmos dados, configuração e snapshot DEVE ser idêntica.

#### Scenario: Conteúdo mínimo do resultado
- **WHEN** uma avaliação relativa concluída é consultada
- **THEN** todos os campos de pontuação, percentil, cobertura, confiança, universo, data, amostra, indicadores, pesos, exclusões e limitações DEVEM estar disponíveis

#### Scenario: Reprodução histórica
- **WHEN** uma avaliação é recalculada com o mesmo snapshot e os mesmos parâmetros efetivos
- **THEN** pontuações, percentis, cobertura, confiança e exclusões DEVEM ser idênticos

#### Scenario: Snapshot posterior não altera histórico
- **WHEN** a composição do universo muda em data posterior
- **THEN** avaliações anteriores DEVEM continuar referenciando o snapshot original, sem alteração silenciosa

#### Scenario: Persistência append-only
- **WHEN** uma nova avaliação relativa é gravada para o mesmo ticker
- **THEN** as avaliações anteriores DEVEM permanecer recuperáveis com seus parâmetros e referências

### Requirement: Parâmetros versionados e reproduzíveis
Universos, indicadores, pesos, limites de amostra, faixas de confiança e parâmetros de winsorização DEVEM ser configuráveis e validados. Cada avaliação DEVE registrar os parâmetros efetivos ou fingerprint suficiente para reprodução, e mudança de regra DEVE gerar nova versão sem alterar avaliações anteriores.

#### Scenario: Configuração inválida
- **WHEN** a configuração contém chave desconhecida, universo desconhecido, indicador desconhecido ou limites incoerentes
- **THEN** a configuração DEVE ser rejeitada com erro explícito

#### Scenario: Mudança de parâmetros registrada
- **WHEN** pesos, limites ou política de winsorização são alterados
- **THEN** novas avaliações DEVEM registrar os parâmetros efetivos e as anteriores DEVEM permanecer reproduzíveis com os parâmetros antigos

#### Scenario: Versão futura
- **WHEN** a metodologia muda de forma incompatível
- **THEN** uma nova versão de perfil DEVE ser usada, sem sobrescrever resultados da versão anterior
