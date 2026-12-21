# Tasks

> Tarefas de implementação futura. Nesta change de planejamento nenhuma delas foi executada.

## 1. Fundação do motor e modelo de dados

- [x] 1.1 Definir os modelos de domínio da avaliação (filosofia, dimensão, estado de critério, resultado de critério, bloqueio, cobertura, recomendação e evidência) em `src/flowscope/domain/` respeitando `layer-boundaries`; verificar com teste de importação de fronteira e revisão de tipos.
- [x] 1.2 Implementar funções puras de mapeamento de escore (pontos de corte, interpolação linear, truncamento 0–100, direção e reprovação), com testes de todos os pontos de corte e extremos.
- [x] 1.3 Implementar agregação ponderada por filosofia/classe/subtipo, cobertura mínima de 75%, exigência de critérios críticos e exclusão de `NAO_APLICAVEL`; verificar com testes de dimensão conclusiva e inconclusiva.
- [x] 1.4 Implementar o catálogo versionado `GB_PARAMS_V1` e `GB_CRITERIA_V1` com pesos, pontos de corte, justificativas e metadados de versão; verificar com teste de que mudança de parâmetro exige nova versão.
- [x] 1.5 Implementar o motor de precedência e as matrizes Graham e Buffett, incluindo bloqueio confirmado, dados insuficientes e `Excelente oportunidade`; verificar todas as células e fronteiras 59/60, 74/75 e 89/90 em testes unitários.
- [x] 1.6 Implementar normalização base de unidades, periodicidade, splits, quantidade de ações/cotas, resultados extraordinários e evidência de recorrência; verificar com testes de normalização e de não inferência sem evidência.
- [x] 1.7 Implementar o modelo de resultado versionado e o codec JSON de leitura/escrita; verificar com teste de round-trip preservando `Decimal`, datas, enums, `None` e estados.
- [x] 1.8 Implementar o store append-only JSONL por ticker em `~/.cache/flowscope/fundamental-ratings/<TICKER>.jsonl`, com escrita serializada/atômica e tolerância a linha inválida; verificar preservação de histórico, corrupção parcial e ausência de sobrescrita.
- [x] 1.9 Implementar a detecção determinística de causa de mudança (classificação, critérios, dados financeiros, evidências qualitativas, preço e outra); verificar cada causa e múltiplas causas simultâneas em testes.
- [x] 1.10 Criar casos de referência sintéticos por estado e filosofia (favorável, desfavorável, limítrofe e inconclusivo), deixando explícito que não são dados reais; verificar que os testes de determinismo repetem o resultado com ordem de entradas permutada.
- [x] 1.11 Verificar a fundação com `make lint`, `make complexity` e os testes dos módulos novos/impactados.

## 2. Ações e BDRs

- [x] 2.1 Criar o adaptador de pacote normalizado para ações a partir do Fundamentus, expondo também os campos já presentes no parser bruto (margens, liquidez corrente, dívida, EBIT/lucro e volume médio) com fonte, data e limitações; verificar com fixtures e testes de mapeamento.
- [x] 2.2 Implementar classificação econômica adicional (banco, seguradora, cíclica, intensiva em capital) com fonte versionada e `NAO_APLICAVEL` justificado; verificar cenários de banco, seguradora e empresa cíclica.
- [x] 2.3 Definir e implementar a obtenção de séries históricas anuais necessárias a estabilidade de lucros, dividendos, crescimento, ROE, margens e conversão em caixa; enquanto a fonte não estiver disponível, garantir estado `SEM_DADOS` e `Inconclusivo` sem simulação. Verificar com teste de lacuna e com teste de série completa quando a fonte existir.
- [x] 2.4 Implementar os critérios Graham de ações e seus pesos/críticos, incluindo Graham Number, margem de segurança e DY com cobertura; verificar fórmula, pontos de corte, valores negativos e reprovação em testes unitários.
- [x] 2.5 Implementar os critérios Buffett de ações, incluindo rubricas qualitativas estruturadas, ROE/ROIC, margens, endividamento, conversão em caixa, crescimento, previsibilidade e valuation com margem de segurança; verificar cenários de qualidade alta/baixa e preço alto/baixo.
- [x] 2.6 Implementar a porta de entrada de avaliações qualitativas auxiliadas por IA, com validação de conclusão, evidências, fontes, data, premissas, confiança, limitações e modelo/prompt, rejeitando saída sem evidência e ignorando tentativa de recomendação direta; verificar com testes de rejeição, contradição, desatualização e evidência válida.
- [x] 2.7 Implementar o overlay de critérios de BDR (câmbio, proporção, jurisdição, governança, liquidez/spread e qualidade da informação) e o comportamento `Inconclusivo` sem fundamentos da subjacente; verificar testes de BDR com e sem dados.
- [x] 2.8 Atualizar `docs/misc/indicators.md` e `docs/misc/datasources.md` com os critérios, fontes, limitações e regras de ações/BDR; verificar que os documentos descrevem os mesmos limiares e estados dos testes.
- [x] 2.9 Verificar a fase com `make lint`, `make complexity` e os testes de ações, BDR, qualitativos e store impactados.

## 3. ETFs

- [x] 3.1 Implementar/adaptar a coleta dos dados necessários a ETF (look-through, custos, tracking error/difference, réplica, custódia/contraparte e liquidez/spread), registrando ausência como `SEM_DADOS`; verificar com fixtures e teste de fonte indisponível.
- [x] 3.2 Implementar os critérios de ETF e o bloqueio de conclusão sem look-through/valuation agregado, impedindo tratar desconto/prêmio ao NAV como margem de segurança fundamentalista; verificar casos com e sem look-through.
- [x] 3.3 Atualizar a documentação de ETF com escopo, fontes e limitações; verificar que o texto não atribui margem de segurança fundamentalista ao mero desconto de NAV.
- [x] 3.4 Verificar a fase com `make lint`, `make complexity` e os testes de ETF impactados.

## 4. FIIs, FIAGROs e FIINFRAs

- [x] 4.1 Reutilizar o motor determinístico de FFO e cobertura existente na composição dos critérios de FII elegível, sem duplicar fórmulas; verificar com testes de integração usando os casos já cobertos pelo motor FII.
- [x] 4.2 Implementar os critérios Graham e Buffett de FII de papel (crédito, garantias, LTV, concentração, inadimplência/renegociação, indexadores/spreads, alavancagem, cobertura e NAV ajustado ao crédito); verificar com casos completos, sem dados de crédito e com distribuição sem cobertura.
- [x] 4.3 Implementar os critérios de FII de tijolo e híbrido (imóveis, vacância, contratos, concentração, garantias, laudos, endividamento, cobertura, FFO e NAV ajustado); verificar `NAO_APLICAVEL`, `SEM_DADOS` e casos limítrofes.
- [x] 4.4 Implementar a identificação da composição predominante de FIAGRO (`recebíveis`, `imobiliário`, `participações`, `híbrido`) e recusar avaliação de recebíveis quando desconhecida; verificar os quatro subtipos e o estado `Inconclusivo` sem composição.
- [x] 4.5 Implementar os critérios adaptados de FIAGRO por composição (crédito/garantias/LTV/safra/clima/commodities; imobiliário; participações; híbrido) e o tratamento de FIINFRA sem reutilização automática de FII imobiliário; verificar com casos sintéticos por composição.
- [x] 4.6 Implementar as regras versionadas de NAV ajustado (crédito/vacância/laudo/concentração) separando valor contábil de valor ajustado; verificar que patrimônio contábil não é usado como sinônimo de valor econômico realizável.
- [x] 4.7 Atualizar a documentação de FIIs, FIAGROs e FIINFRAs com critérios, limitações e fontes; verificar consistência com os testes e specs.
- [x] 4.8 Verificar a fase com `make lint`, `make complexity` e os testes de FII/FIAGRO/FIINFRA impactados.

## 5. Integração com a tabela de Fundamentos

- [x] 5.1 Adicionar `Graham` e `Buffett` à definição central de colunas em `src/flowscope/application/fundamental/linhas.py` imediatamente após `P / PT` e antes de `VP (VP/Cota)`, mantendo alinhamento à esquerda e o cabeçalho CSV de 36 colunas; verificar com teste de ordem de colunas e de cabeçalho.
- [x] 5.2 Montar o valor exibido de cada coluna a partir do resultado persistido (recomendação padronizada ou `N/A` sem avaliação), sem recalcular regras na apresentação; verificar os cinco valores, `N/A` e recarga pela data de referência.
- [x] 5.3 Implementar a ordenação semântica crescente `Evitar` < `Aguardar preço` < `Oportunidade` < `Excelente oportunidade`, com `Inconclusivo` e `N/A` ao final em ambas as direções e empates estáveis; verificar os cenários da spec `ordenar-fundamentos`.
- [x] 5.4 Atualizar o filtro global para as 36 colunas, comparando pelo texto exibido, incluindo regras de igualdade, `Contém Texto` e `N/A` em Graham/Buffett; verificar com testes de filtro e de contagem de colunas.
- [x] 5.5 Confirmar que Graham/Buffett seguem a mesma regra de visibilidade das demais colunas (ocultas por padrão quando todas as células exibidas são `N/A`, reexibíveis manualmente, visíveis quando há conteúdo e sempre presentes no CSV); verificar cenários de visibilidade, reexibição e CSV completo.
- [x] 5.6 Atualizar a orientação da sub-aba Fundamentos e os textos/documentação de painéis, explicando recomendações independentes, `Inconclusivo`, `N/A` e independência de média; verificar testes de orientação e atualizar `docs/misc/panels.md`.
- [x] 5.7 Atualizar testes de regressão existentes de tabela, filtro, ordenação, colunas e CSV para as 36 colunas e verificar com `make lint`, `make complexity` e os testes impactados.

## 6. Integração com o Mapa Mental

- [x] 6.1 Implementar o view-model/projeção determinística da seção `Análise fundamentalista` a partir do resultado e histórico, sem alterar `MapaMental` nem o cache JSON de IA; verificar que o arquivo de mapa de IA permanece idêntico.
- [x] 6.2 Renderizar na treeview a seção de primeiro nível com os núcleos independentes `Graham` e `Buffett`, incluindo recomendação, dimensões, critérios, evidências/fontes, bloqueios, cobertura, dados ausentes, limitações, interpretação e evolução; verificar painel de detalhes de cada núcleo.
- [x] 6.3 Implementar a coexistência com o estado vazio de IA (seção visível sem mapa/LLM; orientação de geração preservada) e o comportamento sem mapa e sem avaliação; verificar cenários de empty state.
- [x] 6.4 Implementar conexões por evidência/fonte com elementos do mapa de IA quando existentes, preservando classificação epistemológica e registrando contradições; verificar conexão, ausência de mapa e hipótese não convertida em fato.
- [x] 6.5 Atualizar `Copiar mapa` para incluir a seção determinística quando existir e habilitar a cópia com apenas a seção (sem mapa de IA), sem chamar IA; verificar Markdown copiado, botão habilitado/desabilitado e determinismo.
- [x] 6.6 Exibir a evolução histórica por núcleo a partir do histórico append-only, com data, recomendação anterior/nova e causa; verificar mudança de preço, dados, critérios, qualitativo e classificação.
- [x] 6.7 Atualizar `docs/misc/panels.md` e testes de mapa mental para a nova seção; verificar com `make lint`, `make complexity` e os testes de mapa mental impactados.

## 7. Histórico, auditoria e refinamentos

- [x] 7.1 Implementar consulta/auditoria do resultado por ticker e data de referência, recuperando entradas normalizadas, fontes, versões, critérios, evidências, bloqueios e recomendações; verificar recuperação completa em teste de rastreabilidade.
- [x] 7.2 Implementar política explícita de retenção/compactação do JSONL sem descarte silencioso; verificar que nenhuma compactação ocorre sem ação explícita e que o histórico anterior permanece recuperável.
- [x] 7.3 Adicionar mecanismo de calibração versionada de pesos/limiares com registro de nova versão e preservação das avaliações antigas; verificar que mudar parâmetro cria nova versão e nova execução, sem alterar histórico.
- [x] 7.4 Revisar as questões abertas de fontes de dados e documentar as decisões adotadas nas fases 2–4; verificar que as fontes escolhidas têm cache, proveniência e tratamento de falha documentados.
- [x] 7.5 Executar verificação final de integração dos fluxos tabela/mapa mental/histórico com `make lint`, `make complexity` e os testes relacionados/impactados; registrar resultados.
- [x] 7.6 (Manual do usuário) Executar a suíte completa `make test` e o quality gate completo `make quality-gate` apenas se o usuário autorizar ou considerar necessário pela amplitude da mudança.

## 8. Fase 8 — Destravamento pós-diagnóstico de dados reais

- [x] 8.1 Persistir em `AnaliseFundamental` e no codec os campos brutos já expostos pelo Fundamentus, com retrocompatibilidade e bump de `SCHEMA_VERSION_FUNDAMENTOS`; verificar round-trip e leitura de observação antiga.
- [x] 8.2 Mapear em `dados_analise` campos brutos, valor de mercado derivado, cobertura de DY por payout, cobertura FFO de tijolo/híbrido, NAV parcial por vacância e fallback de classe para units; verificar com testes.
- [x] 8.3 Introduzir `GB_PARAMS_V2` com cobertura de recomendação 50% e confiança alta 75%, campo `confianca` no resultado, codec e engine; preservar `GB_PARAMS_V1` e histórico antigo; verificar cenários de cobertura.
- [x] 8.4 Introduzir `GB_CRITERIA_V2` para ações Buffett com pesos quantitativos rebalanceados, moat não crítico e proxies correntes explícitos de ROE/margem; verificar versão e limitações.
- [x] 8.5 Implementar `GB_VALUATION_V1` (capitalização do LPA corrente por taxa exigida versionada) e derivar valor intrínseco com limitação; verificar fórmula, ausência de LPA e versão.
- [x] 8.6 Expor a confiança e os motivos de inconclusão na orientação/resultado e atualizar documentação de indicadores, fontes e painéis.
- [x] 8.7 Executar lint, complexity e testes impactados da Fase 8.
- [x] 8.8 Disponibilizar store JSON de avaliações qualitativas rastreáveis e ligá-lo ao serviço de rating; verificar validação, validade e aplicação de rubrica.
- [x] 8.9 (Fonte externa) Integrar séries históricas anuais de ações via CVM DFP/ITR/DFC; enquanto ausentes, manter proxies e limitações explícitas. — encaminhada para change futura.
- [x] 8.10 (Fonte externa) Integrar dados de crédito/garantias/LTV/inadimplência de FIIs de papel, contratos/laudos/concentração de tijolo, composição de FIAGRO e fundamentos subjacentes de BDR; enquanto ausentes, manter `SEM_DADOS`/`Inconclusivo`. — encaminhada para change futura.

## 9. Graham/Buffett Simplificados — GB_SIMPLE_V1

- [x] 9.1 Criar o perfil `GB_SIMPLE_V1` em módulos próprios de domínio, com configuração versionada (critérios atômicos, pesos, curvas, limiares, taxa exigida `0,12`, janela `validade_dias=365`), estados, pontuação, cobertura de 40% com mínimo de 2 critérios, confiança em quatro faixas com tetos determinísticos, riscos essenciais e precedência de recomendação; verificar com testes unitários de limites, arredondamento e determinismo.
- [x] 9.2 Criar adaptador de entrada próprio do perfil simplificado a partir de `AnaliseFundamental`/dados normalizados, sem modificar `DadosAvaliacao`, o pacote, o codec ou o motor completo; verificar que `ffo_12m`, `margens.ffo_receita_12m`, `cap_rate`, `vacancia_media`, `lucro_liquido` e dividendos entram apenas no pacote simplificado e que resultados completos permanecem idênticos.
- [x] 9.3 Criar modelo de resultado, codec e store append-only próprios (`~/.cache/flowscope/fundamental-ratings-simple/<TICKER>.jsonl`, schema versionado) com perfil/versão, entradas, pesos, aproximações, pendências essenciais, cobertura, confiança, recomendação, fingerprint da configuração e tolerância a linha inválida; verificar round-trip, reprodutibilidade e preservação de histórico.
- [x] 9.4 Implementar Graham e Buffett Simplificados para ações não financeiras com os critérios atômicos e pesos aprovados, Graham Number, regra de DY coberto, proxy `LPA / 0,12`, condição operacional corrente, referência de ROIC em 12% e riscos graves; verificar todos os pontos de corte, invalidades e cenários de fundamento/preço divergentes.
- [x] 9.5 Implementar BDR e instituições financeiras com resultado `Inconclusivo` e justificativa explícita, critérios inadequados como `NAO_APLICAVEL` e sem pontuação de qualidade local/setorial; verificar que BDR não usa P/L derivado nem liquidez local como qualidade e que banco/seguradora não recebem conclusão industrial.
- [x] 9.6 Implementar FII de tijolo com scorecard único para as duas filosofias e matrizes próprias, incluindo vacância, cobertura por FFO bruto (ausente, negativo ou inconsistente), porte/liquidez, cap rate, geração operacional, quantidade de imóveis, NAV ajustado parcial e DY coberto; verificar vacância alta, FFO insuficiente/negativo, NAV inválido/ausente e limitações imobiliárias obrigatórias.
- [x] 9.7 Implementar o tratamento `Inconclusivo` de FII de papel, FII híbrido sem composição, FIAGRO, FIINFRA, ETF e classe desconhecida, com pendências essenciais explícitas e sem reutilização indevida de critérios de ações/tijolo; verificar cada classe e a separação da eventual análise de veículo de ETF.
- [x] 9.8 Integrar o perfil simplificado como padrão das colunas `Graham` e `Buffett`, formatando `Recomendação · confiança <nível>` e `Inconclusivo · dados insuficientes`/`dados essenciais ausentes`/`N/A`, atualizando ordenação com desempate por confiança, filtro pelo texto completo, visibilidade, orientação e detalhamento com seletor/consulta ao perfil completo; atualizar testes de tabela, filtro, ordenação e CSV.
- [x] 9.9 Integrar o perfil simplificado à seção determinística do Mapa Mental, exibindo perfil/versão, confiança/motivo curto, cobertura, aproximações, pendências essenciais, limitações, data de referência e evolução histórica por perfil sem misturar históricos nem alterar o cache de IA; atualizar testes de mapa mental.
- [x] 9.10 Implementar e executar os testes obrigatórios da modalidade simplificada: indicadores completos/parciais/ausentes/desatualizados/inválidos, LPA/VPA nulos ou negativos, P/L negativo, DY alto sem cobertura, faixas de confiança, renormalização sem elevação artificiosa, `NAO_APLICAVEL` fora da cobertura, bons fundamentos/preço caro, fundamentos ruins/preço barato, FII de tijolo com vacância/FFO insuficiente, FII de papel sem crédito, BDR sem subjacente, instituições financeiras sem indicadores setoriais, independência Graham/Buffett e reprodutibilidade histórica.
- [x] 9.11 Atualizar a documentação `docs/misc/graham-buffett.md`, `docs/misc/indicators.md`, `docs/misc/datasources.md` e `docs/misc/panels.md` com o perfil `GB_SIMPLE_V1`, pesos, curvas, confiança, aproximações, limitações, apresentação e coexistência com o motor completo.
- [x] 9.12 Verificar ativos reais do universo disponível para documentos de aceite, registrando casos de `Inconclusivo` e lacunas remanescentes sem simular dados; executar `make lint`, `make complexity` e os testes novos/impactados da modalidade simplificada.

## 10. Correção de integração da seção no Mapa Mental

- [x] 10.1 Garantir que o provedor de avaliações do perfil configurado esteja disponível antes da construção do painel do Mapa Mental (ou seja resolvido sob demanda na construção da aba), para que a seção apareça já na primeira carga do ticker com avaliação persistida; verificar com caso de regressão equivalente a `AGRO3` sem troca de ticker.
- [x] 10.2 Recarregar/atualizar a seção do Mapa Mental do ticker atualmente exibido quando novas avaliações fundamentalistas forem persistidas, sem exigir troca de ticker nem recriação da aba; verificar com teste headless de wiring.
- [x] 10.3 Atualizar documentação e artefatos da change para refletir a parametrização interna sem exibição/seletor e a correção de disponibilidade/atualização da seção; executar `make lint`, `make complexity` e os testes impactados.
- [x] 10.4 Posicionar o nó `Análise fundamentalista` (folhas `Graham` e `Buffett`) após o nó `Análise SWOT` na árvore do Mapa Mental, tanto para o perfil simplificado quanto para o alternativo; verificar com teste de ordem dos filhos com mapa de IA.

## Workflow follow-up

- Arquivar a change após a implementação e a revisão do projeto cumprirem os requisitos de aceite.
- Sincronizar as specs principais conforme o fluxo pós-merge do repositório.
