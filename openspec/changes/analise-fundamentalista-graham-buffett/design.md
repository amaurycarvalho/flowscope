# Design

## Context

Ver `proposal.md` para a motivação. Esta seção consolida o diagnóstico da base atual e as restrições que condicionam a implementação.

### Diagnóstico da arquitetura e dos dados existentes

O FlowScope segue `presentation -> application -> domain`, com `infrastructure` integrando fontes e cache e sem dependências de `domain` para as demais camadas (`openspec/specs/layer-boundaries/spec.md`). A análise fundamentalista atual vive principalmente em:

- `domain/fii/`: classificação determinística (`classification.py`), modelos normalizados (`analysis.py`, `metrics.py`), motor de métricas de FII com evidências e versão (`metrics.py`).
- `application/fundamental_analysis.py`, `application/fundamental_*.py` e `application/fundamental/`: orquestração por ticker, cálculo de métricas, formatação de linhas, filtro, ordenação e seleção de colunas.
- `infrastructure/fii/`: adaptador do Fundamentus, provedores B3/CVM, histórico fundamental versionado por data e codecs JSON.
- `domain/mapa_mental/`, `application/mapa_mental/` e `infrastructure/mind_map_*`: mapa mental investigativo gerado por IA, cache JSON por ticker, árvore, validação e Markdown.
- `presentation/gui/charts/fundamental_table.py` e `mapa_mental_panel.py`: renderização da tabela e do mapa mental.

Componentes diretamente reutilizáveis:

- Classificação de tipo/subtipo (`TipoAtivo`, `SubTipoFii`, `SubTipoAcao`) e fonte de classificação.
- Coleção de observações fundamentalistas por ticker e data (`AnaliseFundamental`) e codec JSON versionado.
- Padrão de evidência por métrica (`MetricEvidence`) com fórmula, entradas, fontes, data de referência e versão.
- Heurísticas determinísticas de faixas e tendências já validadas por testes.
- Tabela: definição centralizada de colunas em `_COLUNAS`, montagem de linhas/CSV, filtro, ordenação e seleção de colunas por padrão automático.
- Mapa Mental: store JSON atômico, codec, validação, renderização Markdown e treeview com painel de detalhes; o cache e o schema do mapa gerado por IA não precisam mudar.

Classes e subtipos efetivamente suportados hoje:

- `ACAO`, com subtipos `Ordinária` e `Preferencial` (e `ETF` no enum de ação para exibição).
- `FII`, com subtipos `Tijolo`, `Papel`, `Híbrido`, `FIAGRO`, `FIINFRA` e `Desconhecido`.
- `ETF`.
- `BDR`.
- `DESCONHECIDO`.

O setor e o subsetor de ações vêm do Fundamentus e compõem o subtipo de exibição; não existe ainda uma classificação explícita para banco, seguradora, empresa cíclica ou empresa intensiva em capital. Para FIIs, o subtipo é inferido de Fundamentus/B3/taxonomia; FIAGRO é reconhecido como subtipo, mas sua composição predominante não é identificada.

### Inventário de dados e lacunas

O modelo `AtivoFundamental` do Fundamentus já preserva indicadores, balanço, demonstrativos de 12m/3m, composição de ativos e dados de imóveis no mapa bruto. O adaptador atual expõe à análise um subconjunto: cotação, 52 semanas, P/L, P/VP, DY, LPA, VPA/VP/Cota, ROE, ROIC, FFO, receita, rendimentos distribuídos, patrimônio, cotas, administrador/gestor, setor/subsetor/segmento, imóveis e indexadores. Campos presentes no parser bruto mas ainda não integrados à avaliação (por exemplo margens, liquidez corrente, dívida bruta/líquida, EBIT/lucro líquido em 12m/3m, volume médio de 2 meses) podem ser incorporados via adaptador desde que a origem e a limitação sejam registradas; não se deve presumir que o dado esteja disponível em todos os ativos.

| Classe / subtipo | Dados disponíveis | Lacunas relevantes | Consequência inicial |
|---|---|---|---|
| Ações | Cotação, 52 semanas, P/L, P/VP, DY, LPA, VPA, ROE, ROIC, margens, receita/EBIT/lucro/FFO 12m e 3m, proventos, setor/subsistema | Série anual de 5–10 anos, fluxo de caixa livre/operacional, dívida detalhada, cobertura de juros, liquidez corrente normalizada, quantidade de ações histórica, indicadores específicos de bancos/seguradoras/cíclicas | Critérios históricos e de caixa ficam `SEM_DADOS` até nova fonte; avaliação pode ser `Inconclusivo` |
| BDRs | Identidade, país, setor, auditor, dividendos, programa, ISIN | Fundamentos da companhia subjacente, exposição cambial, proporção BDR/ativo, liquidez/spread, governança | Fundamentos da subjacente `SEM_DADOS`; BDR tende a `Inconclusivo` na fase inicial |
| ETFs | Identidade, CNPJ, administrador, gestor, patrimônio, tipo de fundo | Carteira para look-through, custos, tracking error/difference, réplica, custódia, spread | Critérios de qualidade/valuation agregados `SEM_DADOS`; sem look-through não há conclusão |
| FII de papel | FFO (quando aplicável), DY, P/VP, P/FFO, FFO/Receita, dividendos/Receita, dividendos/FFO, indexadores, composição parcial, patrimônio, cotistas | Qualidade dos CRIs/devedores, garantias, LTV, concentração, inadimplência, renegociações, alavancagem, NAV ajustado ao crédito | Critérios de crédito `SEM_DADOS`; sem eles a cobertura mínima não é atingida |
| FII de tijolo | Qtd de imóveis, área, cap rate, vacância média, aluguel/m², preço/m², imóveis/PL, FFO e cobertura | Localização, conservação, contratos/duração, garantias, concentração, laudos, NAV ajustado | Critérios imobiliários parciais; conclusão limitada enquanto faltarem contratos/laudos |
| FIAGRO | Classificação `FII/FIAGRO`; dados de FII quando houver; não elegível a FFO | Composição predominante (recebíveis/imobiliário/participações/híbrido), crédito, garantias, LTV, clima/safra/commodities | Sem composição identificada, critérios dependentes ficam `SEM_DADOS` e recomendação `Inconclusivo` |
| FIINFRA | Classificação `FII/FIINFRA` | Natureza dos ativos, concessões/contratos, regulação, alavancagem, geração de caixa | Critérios específicos ausentes; não reutilizar automaticamente regras de FII imobiliário |

O histórico fundamental atual é um mapa `ticker -> data` com retenção de 365 dias e uma observação por dia; ele serve à evolução da tabela, mas não substitui uma série histórica de demonstrações nem o histórico de avaliações. Qualquer ajuste em `AnaliseFundamental` deve preservar compatibilidade com o codec e o cache existentes.

### Restrições

- Determinismo, `Decimal` sem arredondamento intermediário, sem relógio/rede/locale/aleatoriedade no cálculo.
- Camadas respeitando `layer-boundaries`; regras de negócio não podem ficar em `presentation` ou `infrastructure`.
- Funcionamento offline/cache-first; falhas por fonte e por ticker precisam ser isoladas.
- Sem novas dependências obrigatórias; persistência local em arquivos JSON/JSONL do diretório de cache.
- Verificação da implementação por `make lint`, `make complexity` e testes impactados; suíte completa apenas com autorização explícita, conforme `openspec/config.yaml`.
- Decisão aprovada para as colunas: `Graham` e `Buffett` seguem as mesmas regras de visibilidade das demais (ocultação automática quando todas as células exibidas são `N/A`).

## Goals / Non-Goals

**Goals:**

- Motor puro, determinístico, versionado e explicável com duas filosofias independentes.
- Critérios por classe/subtipo/setor, com estados explícitos de dado, aplicabilidade e bloqueio.
- Resultado auditável e histórico append-only com causa da mudança.
- Integração aditiva na tabela e no Mapa Mental, preservando comportamento existente.
- Deixar explícitas as lacunas de dados em vez de simular precisão.

**Non-Goals:**

- Implementar o motor ou adquirir novas fontes nesta change; a change é de especificação e planejamento.
- Criar recomendação combinada Graham/Buffett, score único ou ranking de compra/venda.
- Substituir o mapa mental investigativo por IA ou alterar seu schema/cache.
- Considerar avaliações de IA como fatos, evidências validadas automaticamente ou recomendação final.
- Usar múltiplos isolados como substitutos de valor intrínseco ou confundir valor patrimonial contábil com valor econômico realizável.
- Persistir avaliação em banco de dados/serviço externo ou introduzir dependência de rede para calcular.

## Decisions

### D1 — Contexto separado e reutilização dos dados normalizados

Criar um contexto de análise fundamentalista próprio, com modelos próprios para avaliação, dimensões, critérios, evidências, bloqueios, recomendações e histórico, reutilizando os dados normalizados existentes por meio de portas/adaptadores. Não acoplar as regras de Graham/Buffett ao domínio de FII nem inflar `AnaliseFundamental` com campos de pontuação.

Alternativas consideradas: estender `fii-fundamental-metrics` (mistura responsabilidades e acopla o motor a FII); criar um serviço separado (complexidade e operação desnecessárias); calcular na apresentação (viola `layer-boundaries` e não é auditável).

### D2 — Duas filosofias independentes, duas dimensões e precedência de decisão

Cada filosofia tem critérios, pesos, regras de elegibilidade, bloqueios, matriz e recomendação próprios. A decisão segue a precedência: bloqueio crítico confirmado -> `Evitar`; dados essenciais ausentes/inconsistentes/desatualizados/contraditórios -> `Inconclusivo`; cobertura suficiente -> matriz de Qualidade × Preço. Qualidade e Preço são escalas independentes (0–100, Preço alto = mais atrativo). Não existe média entre dimensões nem pontuação combinada entre filosofias.

Alternativas consideradas: matriz genérica única (contradiz o requisito de filosofias distintas); média ponderada Qualidade/Preço (mistura incompatíveis e esconde bloqueios); média Graham/Buffett (perde a independência).

### D3 — Estados explícitos de critério e tratamento de dados ausentes

Estados: `AVALIADO`, `REPROVADO`, `NAO_APLICAVEL`, `SEM_DADOS`, `DESATUALIZADO`, `CONFLITANTE`. `NAO_APLICAVEL` exige justificativa e sai do denominador; `SEM_DADOS` não pontua, não reprova e reduz cobertura; `DESATUALIZADO`/`CONFLITANTE` reduzem cobertura e podem bloquear quando essenciais. Critérios críticos precisam estar avaliados; a cobertura ponderada mínima inicial é 75% dos critérios aplicáveis. Abaixo disso a dimensão não emite pontuação conclusiva e a recomendação é `Inconclusivo`.

Alternativas consideradas: tratar ausência como zero (pune o ativo por falta de fonte); ignorar ausência e renormalizar (dá nota alta com pouca evidência); permitir recomendação com cobertura baixa (risco de falsa precisão).

Parâmetros iniciais versionados: `cobertura_minima_ponderada = 0,75`; 100% dos critérios críticos aplicáveis avaliados. A justificativa é preservar pelo menos três quartos do peso de evidência; a calibração futura exige nova versão de parâmetros, não alteração silenciosa.

### D4 — Escores, pesos e funções de mapeamento

Cada critério recebe um escore 0–100 por uma função de mapeamento versionada: tabela de pontos de corte com interpolação linear entre pontos adjacentes e truncamento em [0, 100]. Critérios de direção "menor é melhor" usam os pontos já ordenados no sentido de atratividade (ex.: P/L menor recebe maior escore). A pontuação da dimensão é a média ponderada dos escores dos critérios `AVALIADO` aplicáveis, dividida pela soma dos pesos desses critérios (pesos normalizados por filosofia, classe e subtipo, somando 100 na configuração completa). Nenhum arredondamento intermediário; apresentação com 2 casas.

Alternativas consideradas: média aritmética simples (ignora relevância econômica); faixas rígidas 0/50/100 (perde granularidade em limiares); score ad hoc por classe sem tabela (não auditável).

### D5 — Matrizes de decisão aprovadas

Sem bloqueios e com cobertura suficiente:

| Filosofia | Qualidade | Preço | Resultado |
|---|---:|---:|---|
| Graham | `< 60` | qualquer | `Evitar` |
| Graham | `60–74` | `>= 90` | `Oportunidade` |
| Graham | `60–74` | `< 90` | `Aguardar preço` |
| Graham | `>= 75` | `>= 75` | `Oportunidade` (ou `Excelente oportunidade` se `Q >= 90` e `P >= 90`) |
| Graham | `>= 75` | `< 75` | `Aguardar preço` |
| Buffett | `< 75` | qualquer | `Evitar` |
| Buffett | `>= 75` | `>= 75` | `Oportunidade` (ou `Excelente oportunidade` se `Q >= 90` e `P >= 90`) |
| Buffett | `>= 75` | `< 75` | `Aguardar preço` |

O limite mínimo de Qualidade Graham é `60` (`Bom`); qualidade `Fraco` (40–59) não recebe recomendação positiva. Buffett exige `Muito bom` (>= 75). `Excelente oportunidade` exige as duas dimensões `Excelente` (`>= 90`). O piso de Graham foi escolhido para alinhar "qualidade apenas adequada" à faixa `Bom`, preservando a exigência de margem de segurança extraordinária (`Preço >= 90`) nesse caso; a alternativa de permitir `Fraco` com preço excepcional foi rejeitada por ampliar risco de perda permanente de capital.

### D6 — Bloqueios e precedência

Bloqueios são avaliados independentemente e têm prioridade sobre a pontuação. Um bloqueio só é confirmado com evidência mínima; indício sem evidência suficiente gera limitação e, quando impedir a decisão, `Inconclusivo`. Tabela inicial de bloqueios (parâmetros versionados; limiares são políticas e exigem justificativa documentada):

| Bloqueio | Condição inicial proposta | Aplicabilidade | Observação |
|---|---|---|---|
| Continuidade/insolvência | Patrimônio líquido `<= 0` confirmado; ou evidência de incapacidade de honrar obrigações | Universais aplicáveis | Para financeiras, exigir evidência regulatória/capital; não inferir de liquidez corrente |
| Endividamento incompatível | Dívida líquida / patrimônio líquido `> 1,5` ou dívida líquida / EBITDA `> 4,0` em não financeira; capital regulatório abaixo do mínimo em financeira | Ações, BDRs, FIIs conforme dados | Sem dado de dívida/EBITDA/capital: `SEM_DADOS`, não confirmar bloqueio |
| Deterioração grave de resultados | Resultado recorrente negativo em 2 exercícios consecutivos, ou queda `> 50%` com margem operacional negativa, com evidência de recorrência | Ações, BDRs, FIIs | Resultado sem evidência de recorrência não vira bloqueio automático |
| Risco de crédito elevado | Inadimplência material, renegociação relevante ou concentração `> 50%` em devedor com deterioração comprovada; LTV `> 80%` em garantia de crédito | FII papel, FIAGRO, híbrido | Limiares iniciais de crédito; exigem dados da carteira |
| Distribuição sem cobertura | Dividendos/FFO `> 100%` (FII elegível a FFO) ou distribuição acima da geração de caixa recorrente confirmada | FIIs, FIAGRO, ações | Para papel/FIAGRO sem FFO, exige geração de caixa/cobertura; ausência não confirma |
| Dados essenciais ausentes/inconsistentes | Critério crítico `SEM_DADOS`, cobertura `< 75%`, conflito entre fontes ou dado fora da janela de validade | Universais | Produz `Inconclusivo`, não `Evitar` |
| Valor intrínseco não confiável | Insumos essenciais do método de valuation ausentes ou inconsistentes | Ações, BDRs, ETFs com look-through, FIIs, FIAGRO, FIINFRA | Produz `Inconclusivo` |
| Evidência contraditória/desatualizada | Fontes/evidências qualitativas ou financeiras contraditórias ou fora da validade | Universais | Produz `Inconclusivo` quando impedir a conclusão |

### D7 — Critérios e pesos iniciais por filosofia e classe

Os pesos abaixo somam 100 por dimensão. Um critério pode ser crítico (obrigatório para a dimensão concluir); `NAO_APLICAVEL` sai do denominador; `SEM_DADOS` reduz cobertura. Pesos e pontos de corte são `GB_PARAMS_V1` e podem ser recalibrados apenas com nova versão.

#### Ações (não financeiras) — Graham

| Dimensão | Critério | Peso | Crítico | Regra de escore inicial (0–100) | Fonte/observação |
|---|---|---:|---|---|---|
| Qualidade | Solidez financeira | 25 | sim | Liquidez corrente: `>=2` 100; `1,5` 75; `1` 50; `<=0,5` 0. Dívida bruta/PL: `<=0,3` 100; `0,5` 80; `1,0` 40; `>=1,5` 0. Combinação média dos subitens disponíveis | Indicadores/balanço do Fundamentus; se faltar, `SEM_DADOS` |
| Qualidade | Estabilidade dos lucros | 20 | não | Anos com lucro positivo nos últimos 10 anos: `10/10` 100; `8/10` 75; `5/10` 40; `0/10` 0; interpolação linear | Exige série histórica anual; hoje `SEM_DADOS` |
| Qualidade | Histórico de dividendos | 15 | não | Anos consecutivos com dividendo: `>=20` 100; `10` 60; `5` 30; `0` 0; interpolação linear | Proventos históricos; exige histórico longo |
| Qualidade | Crescimento do LPA | 15 | não | CAGR do LPA em 10 anos: `>=3% a.a.` 100; `0` 30; `<0` 0; linear | Série histórica; hoje `SEM_DADOS` |
| Qualidade | Qualidade dos ativos | 15 | não | VPA positivo e ROIC: `>=12%` 100; `8%` 60; `0` 30; `<0` 0; combinação com VPA positivo; VPA negativo -> 0 | Indicadores do Fundamentus; documentar limitação |
| Qualidade | Tamanho e liquidez | 10 | não | Valor de mercado: `>=1 bi` 100; `300 mi` 60; `<=50 mi` 0; volume médio 2m: `>=5 mi` 100; `1 mi` 60; `<=100 mil` 0; média dos dois disponíveis | Fundamentus; limiares de liquidez são política inicial |
| Preço | P/L | 20 | não | `<=15` 100; `20` 50; `30` 0; `>30` 0; P/L `<=0` reprovado (0) | Graham clássico: P/L máximo 15 |
| Preço | P/VP | 20 | não | `<=1,0` 100; `1,5` 75; `3,0` 0; `>3` 0; patrimônio negativo reprovado (0) | Graham clássico: P/VP máximo 1,5 |
| Preço | Margem de segurança Graham | 45 | sim | `GrahamNumber = sqrt(22,5 × LPA × VPA)`; margem `(GrahamNumber − preço)/GrahamNumber`: `>=30%` 100; `15%` 50; `0%` 0; `<0` 0; LPA/VPA `<=0` reprovado (0) | Fórmula clássica 15×P/L × 1,5×P/VP; não confundir com desconto sobre contábil |
| Preço | Dividend yield com cobertura | 15 | não | DY 12m sobre preço, somente se cobertura por lucro/FCF recorrente confirmada: `>=6%` 100; `3%` 60; `0` 0; sem cobertura `SEM_DADOS` | Evita premiar dividendo sem sustentabilidade |

Critérios críticos iniciais: Solidez financeira e Margem de segurança Graham.

#### Ações (não financeiras) — Buffett

| Dimensão | Critério | Peso | Crítico | Regra de escore inicial (0–100) | Fonte/observação |
|---|---|---:|---|---|---|
| Qualidade | Moat (vantagem competitiva duradoura) | 20 | sim | Rubrica estruturada: 0–20 nenhum/erodindo; 21–40 fraco; 41–60 médio; 61–80 forte; 81–100 excepcional | Evidência qualitativa/fontes; sem evidência `SEM_DADOS` |
| Qualidade | Gestão e alocação de capital | 15 | não | Rubrica estruturada com evidências de governança, histórico de alocação e transparência | Evidência qualitativa/documentos |
| Qualidade | Compreensibilidade do negócio | 10 | não | Rubrica estruturada: modelo de negócio, receitas e riscos compreensíveis a partir de documentos/fontes | Evidência qualitativa |
| Qualidade | ROE consistente | 12 | não | Média/consistência de ROE em 5 anos: `>=15%` 100; `12%` 75; `8%` 40; `<=0` 0; interpolação | Exige histórico; série atual curta -> `SEM_DADOS` |
| Qualidade | ROIC acima do custo de capital | 12 | sim | `ROIC − WACC` positivo; na ausência de WACC, limiar explícito `ROIC >=12%` 100; `8%` 40; `<=0` 0, registrado como limitação | Indicador Fundamentus; proxy de WACC documentado |
| Qualidade | Margens operacionais e estabilidade | 8 | não | Margem operacional média e dispersão em 5 anos; níveis `>=15%` 100; `10%` 70; `5%` 40; `<=0` 0, penalizando dispersão | Exige série; hoje parcial |
| Qualidade | Endividamento sustentável | 8 | não | Dívida líquida/PL `<=0,3` 100; `0,5` 80; `1,0` 40; `>=1,5` 0; Dívida líquida/EBITDA como sanity quando disponível | Ajustar para financeiras (capital regulatório) |
| Qualidade | Conversão de lucro em caixa | 5 | não | FCF/lucro líquido: `>=80%` 100; `50%` 50; `<=0` 0 | Exige fluxo de caixa; hoje `SEM_DADOS` |
| Qualidade | Crescimento econômico sustentável | 5 | não | CAGR de receita/LPA: `>=8%` 100; `5%` 70; `0%` 30; `<0` 0; crescimento deve ser compatível com ROIC | Exige série histórica |
| Qualidade | Previsibilidade dos resultados | 5 | não | Regularidade de lucro/margem e baixa dispersão em série histórica; rubrica objetiva por anos positivos | Exige série histórica |
| Preço | Valor intrínseco e margem de segurança | 70 | sim | Margem `(valor intrínseco − preço)/valor intrínseco`: `>=30%` 100; `15%` 50; `0%` 0; `<0` 0; `SEM_DADOS` se valuation não confiável | Método de valuation versionado por classe; múltiplos não substituem |
| Preço | Múltiplos de sanidade | 30 | não | P/L, P/VP e EV/EBIT em faixas de consistência com o valuation; avaliação apenas como sanity check e nunca positiva isoladamente | Indicadores Fundamentus; divergência registra limitação |

Critérios críticos iniciais: Moat, ROIC acima do custo de capital, Valor intrínseco e margem de segurança. Sem moat/management/valuation, a recomendação Buffett em ações deve ser `Inconclusivo`, não uma conclusão fraca.

#### Instituições financeiras, seguradoras e empresas intensivas em capital

- **Bancos:** substituir Liquidez Corrente e FCF tradicional por capital regulatório (Basileia), qualidade da carteira de crédito/inadimplência, provisões, custo de crédito, eficiência operacional e rentabilidade sobre patrimônio; não aplicar `Dívida Líquida/EBITDA` como se fosse empresa industrial. Sem dados regulatórios, critérios ficam `SEM_DADOS` e a avaliação pode ser `Inconclusivo`.
- **Seguradoras:** usar solvência regulatória, reservas técnicas, sinistralidade, *combined ratio* e alocação de ativos; fluxo de caixa livre tradicional e liquidez corrente de indústria não são automaticamente aplicáveis.
- **Intensivas em capital e cíclicas:** manter margem de segurança e endividamento, mas ajustar a leitura de lucro/margem à natureza do ciclo, registrar a característica setorial e evitar penalizar ou premiar mecanicamente um único ano de pico ou vale. O ajuste exige evidência e regra versionada.
- **Detecção setorial:** usar setor/subsetor do Fundamentus e, quando necessário, classificação adicional explícita e versionada; não inferir pelo nome do ativo.

#### FIIs de papel — Graham e Buffett (bases adaptadas)

Critérios Graham (Qualidade): qualidade dos CRIs/devedores e garantias (25), LTV e concentração (15), inadimplência/renegociações (20), sustentabilidade das distribuições e cobertura de caixa (20), endividamento/alavancagem (10), tamanho/liquidez (10). Preço: desconto sobre NAV ajustado ao risco de crédito (40), rendimento/distribuições sustentáveis com cobertura (30), múltiplos de sanidade P/VP/P/FFO quando aplicáveis (30). Buffett (Qualidade): qualidade de crédito dos ativos e garantias (25), gestão/alocação de capital (15), previsibilidade e cobertura das distribuições (20), indexadores/spreads e concentração (15), alavancagem (10), governança/transparência (15). Preço: valor intrínseco/NAV ajustado ao crédito com margem de segurança (70), sanity check de rendimento e múltiplos (30).

O NAV ajustado ao risco de crédito NÃO é o valor patrimonial contábil bruto: deve incorporar, quando houver dados, provisões para inadimplência/renegociação, haircut por garantia/LTV e concentração, com fórmula e parâmetros versionados. Sem dados de crédito suficientes, os critérios correspondentes ficam `SEM_DADOS` e a avaliação é `Inconclusivo` quando a cobertura mínima não é atingida. FII de papel não é elegível a FFO no motor atual; a cobertura usa geração de caixa/distribuições e dados de crédito, não um FFO presumido.

#### FIIs de tijolo e híbridos

Graham Qualidade: qualidade/localização/conservação dos imóveis e laudos (25), vacância física e financeira (15), concentração por imóvel/região/locatário (15), qualidade/duração dos contratos e garantias (15), cobertura e sustentabilidade das distribuições via FFO (20), endividamento (10). Graham Preço: desconto sobre NAV ajustado (40), P/FFO (30), rendimento com cobertura (20), sanity P/VP (10). Buffett Qualidade: qualidade dos ativos e contratos (25), vantagem/localização e barreiras (15), gestão/alocação (15), previsibilidade e cobertura das distribuições (15), endividamento (10), rentabilidade/FFO consistente (10), liquidez e governança (10). Buffett Preço: valor intrínseco/NAV ajustado com margem de segurança (70), sanity check de múltiplos P/FFO e P/VP (30).

Para FIIs elegíveis a FFO, usar o motor determinístico existente de FFO e cobertura (Dividendos/FFO), evitando duplicar fórmulas. Para híbridos, aplicar os dois blocos de critérios com pesos específicos e registrar a composição; não tratar como papel puro nem tijolo puro sem dados. NAV ajustado deve considerar vacância, qualidade/idade de laudo, concentração e contratos, com regras versionadas; o valor contábil não é substituto automático.

#### ETFs

Graham/Buffett Qualidade (matriz específica): qualidade dos ativos subjacentes (25), concentração/diversificação (15), custos de administração (15), tracking error e tracking difference (15), liquidez e spread (10), método de replicação/custódia/contraparte (15), qualidade das informações e governança (5). Preço: valuation agregado via look-through e valor intrínseco/NAV ajustado com margem de segurança (70), sanity check de custos e desvios (30). Se não houver look-through/dados dos ativos subjacentes, os critérios de qualidade e valuation ficam `SEM_DADOS`; o resultado deve ser `Inconclusivo` quando a cobertura não bastar. Pequeno desconto ou prêmio frente ao NAV NÃO é, por si, margem de segurança fundamentalista dos ativos da carteira.

#### FIAGROs e FIINFRAs

O primeiro passo é identificar a composição predominante do FIAGRO (`recebíveis`, `imobiliário`, `participações`, `híbrido`). A composição desconhecida impede presumir recebíveis: critérios dependentes ficam `SEM_DADOS` e a recomendação é `Inconclusivo` quando a cobertura não bastar. Depois, adaptar os critérios:

- recebíveis: qualidade do crédito, garantias, LTV, concentração, inadimplência, riscos de safra/clima/commodities e cobertura das distribuições;
- imobiliário: critérios de FII de tijolo;
- participações: qualidade e riscos das participadas, governança, liquidez e valuation;
- híbrido: combinar blocos com pesos versionados justificados, sem tratar como recebíveis puro.

FIINFRAs devem ser avaliados pela natureza dos ativos, contratos/concessões, regulação, alavancagem e geração de caixa; os dados atuais são insuficientes para uma conclusão padrão e o resultado deve exponer a lacuna.

#### BDRs

Aplicar os critérios da companhia subjacente quando houver dados e adicionar o *overlay* de BDR: moeda funcional e exposição cambial (10), proporção BDR/ativo subjacente (5), jurisdição e ambiente regulatório (10), governança (10), liquidez e spread no mercado brasileiro (10), disponibilidade e qualidade da informação financeira (10) — pesos do overlay são redistribuídos entre os critérios aplicáveis da classe, com versionamento. Sem fundamentos da subjacente, os critérios de qualidade/valuation da ação ficam `SEM_DADOS`; não usar a cotação do BDR como evidência de qualidade da empresa.

### D8 — Avaliações qualitativas e papel da IA

A IA pode produzir avaliações qualitativas estruturadas (moat, gestão, riscos, modelo de negócio, interpretação documental, previsibilidade e sustentabilidade), com registro obrigatório de: conclusão, evidências (id_fonte/trecho/fonte), fontes, data de referência, premissas, nível de confiança, limitações, modelo/agente e versão de prompt. A saída é armazenada em store separado e validada com o mesmo rigor epistemológico do mapa mental. Sem evidência rastreável, a avaliação é rejeitada ou fica `SEM_DADOS`; contradição -> `CONFLITANTE`; desatualização -> `DESATUALIZADO`. O LLM nunca devolve pontuação final nem recomendação; a conversão para insumo de critério é feita por regra determinística versionada.

Alternativas consideradas: usar o texto do Mapa Mental diretamente como score (não determinístico e sem controle de evidência); deixar a IA escolher a recomendação (viola o requisito); ignorar IA por completo (impede critérios qualitativos como moat e gestão; a porta fica preparada, mas a ausência vira `SEM_DADOS`).

### D9 — Resultado e histórico append-only

Cada execução gera um registro imutável e autocontido com: `schema_version`, `execution_id`, ticker, classe/subtipo/setor, data e preço de referência, `criteria_version`, `parameters_version`, `valuation_version`, `engine_version`, hash das entradas normalizadas, entradas normalizadas e referências de origem, resultado Graham, resultado Buffett (cada um com dimensões, critérios, bloqueios, cobertura, recomendação, racional), limitações e `created_at`. Critérios carregam fórmula, entradas, fontes, datas, unidade, valor normalizado, escore, peso, estado e resultado da regra.

Persistência inicial recomendada: JSONL por ticker em `~/.cache/flowscope/fundamental-ratings/<TICKER>.jsonl`, com escrita serializada/atômica e tolerância a linha inválida; cada linha é uma execução completa; leitura do estado atual pega a execução mais recente aplicável à data de referência; o histórico nunca é sobrescrito silenciosamente. Compactação só explícita. O cache fundamental existente e o cache de mapas mentais não são alterados.

Causa da mudança: comparar a execução atual com a anterior do mesmo ticker, em ordem determinística: `classificacao` (tipo/subtipo/setor), `criterios` (versão/parâmetros/fórmulas), `dados_financeiros` (hash das entradas financeiras normalizadas), `evidencias_qualitativas` (hash das evidências estruturadas), `preco` (preço/data de referência) e `outra` com detalhe. Múltiplas causas podem coexistir; a causa é metadado de evolução, não altera o cálculo.

### D10 — Integração com a tabela

- Inserir `Graham` e `Buffett` em `_COLUNAS` imediatamente após `p_pt` e antes de `vp`; o cabeçalho CSV resultante terá 36 colunas na ordem aprovada.
- Valores exibidos: uma das cinco recomendações padronizadas ou `N/A`; alinhamento à esquerda, como colunas textuais.
- Ordenação: ordem semântica crescente `Evitar` < `Aguardar preço` < `Oportunidade` < `Excelente oportunidade`; `Inconclusivo` e `N/A` permanecem ao final em ambas as direções, nesta ordem, com empates estáveis. A implementação deve tratar esse grupo não ordenável de forma explícita, sem colocar `Inconclusivo` como pior recomendação na ordem inversa.
- Filtro: as colunas entram automaticamente no seletor/regras e são comparadas pelo texto exibido, como as demais.
- **Visibilidade (decisão aprovada):** não criar regra especial; `Graham` e `Buffett` seguem a ocultação automática para colunas inteiramente `N/A` e podem ser reexibidas/ocultadas manualmente no diálogo. Consequência prática: antes de existir qualquer avaliação para as linhas exibidas, as colunas ficam ocultas por padrão; passam a aparecer quando ao menos uma linha tiver recomendação. O CSV continua sempre completo e independente da visibilidade.
- Orientação da sub-aba Fundamentos deve explicar as duas colunas, a independência das filosofias, `Inconclusivo` e `N/A`.

### D11 — Integração com o Mapa Mental

A seção `## Avaliação fundamentalista — Graham & Buffett` é uma projeção determinística composta na apresentação/view-model a partir do resultado versionado e do histórico, separada do `MapaMental` gerado por IA; não se cria um novo `GrupoMapa` no schema/cache do mapa. Na treeview, o ticker permanece raiz e a seção é um ramo de primeiro nível com dois filhos independentes (`Graham`, `Buffett`); cada filho é folha com detalhe em Markdown ou agrupamento de detalhes, sem transformar descrição/evidências/limitações em nós separados desnecessários. A seção aparece mesmo sem mapa de IA e sem LLM configurada; a orientação de geração do mapa coexiste com ela quando o mapa de IA não existe.

Conteúdo por núcleo: descrição permanente da filosofia, recomendação atual, Qualidade/Preço (pontuação, classificação, cobertura), critérios relevantes com estados e evidências/fontes, bloqueios e riscos, critérios não aplicáveis e sem dados, limitações, interpretação da recomendação e evolução histórica (data, recomendação anterior/nova, causa). Conexões com elementos do mapa de IA só são criadas quando há relação fundamentada por evidência/fonte comum; sem mapa de IA, as conexões limitam-se às evidências da própria avaliação. A classificação epistemológica do elemento de origem é preservada (inferência/hipótese não vira fato).

`Copiar mapa` copia o mapa de IA (quando existe) e a seção determinística (quando existe), sendo habilitado se houver ao menos um dos dois; o conteúdo é determinístico e não chama IA. O store de mapas mentais de IA não é modificado.

### D12 — Interfaces e camadas

Responsabilidades conceituais:

1. **Financial Data Layer (infrastructure):** adaptadores para dados já coletados e novas fontes; produzem um pacote normalizado com origem, data e limitações.
2. **Asset Classification & Normalization (domain/application):** tipo/subtipo/setor/classe econômica (financeira/seguradora/cíclica/intensiva em capital), composição FIAGRO, normalização de séries, unidades, splits, periodicidade, recorrência e conflitos.
3. **Graham Analyzer / Buffett Analyzer (domain):** funções puras, catálogo de critérios, escores, agregação e bloqueios; sem I/O.
4. **Recommendation Engine (domain):** precedência, matrizes, cobertura, explicação e recomendação independente por filosofia.
5. **Result model e store (domain/application/infrastructure):** resultado imutável, codec versionado, histórico append-only e detecção de causa de mudança.
6. **Mind Map e Fundamentals Table Integration (application/presentation):** view-models que apenas formatam/montam a partir do resultado, sem recalcular regras na UI.

Fluxo: `adapter -> dados normalizados -> normalização/classificação -> analyzers puros -> recommendation engine -> resultado versionado -> store -> view-models -> tabela/mapa mental`. Não há chamada de rede no domínio nem cálculo na apresentação.

### D13 — Estratégia de testes e validação

- Unitários por critério: fórmula, unidade, direção, pontos de corte, interpolação, valores negativos/zero, `SEM_DADOS`, `NAO_APLICAVEL`, `REPROVADO`.
- Agregação: pesos por filosofia/classe/subtipo, cobertura mínima, critério crítico ausente, critérios não aplicáveis fora do denominador.
- Matrizes: todas as células de Graham e Buffett, incluindo fronteiras 59/60, 74/75, 89/90, bloqueios e `Inconclusivo`.
- Precedência: bloqueio confirmado vs dado ausente vs cobertura; bloqueio nunca neutralizado por score.
- Normalização: splits, quantidade de ações, 12m vs 3m, resultados extraordinários, inflação/câmbio, distribuições, recorrência sem evidência.
- Determinismo: repetição com ordem de entradas permutada, `Decimal`, ausência de relógio/rede; hash e versões iguais -> resultado idêntico; mudança de versão/dado gera nova execução.
- Histórico/rastreabilidade: append-only, corrupção tolerada, causa da mudança para preço, dados financeiros, evidências qualitativas, critérios e classificação; recuperação de todos os campos auditáveis.
- Integração: colunas na posição exata, CSV completo de 36 colunas, filtro, ordenação semântica, N/A e Inconclusivo no final, visibilidade padrão das colunas, orientação, mapa mental com/sem IA, cópia Markdown, conexões e evidências.
- Regressão: preservar saídas observáveis dos painéis existentes; testes de apresentação apenas conforme orçamento da spec `layer-boundaries`.
- Casos de referência sintéticos (claramente identificados como fictícios, nunca como dados financeiros reais) para cada classe: favorável, desfavorável, limítrofe e inconclusivo, com valores de entrada e saída esperados.

## Especificação matemática — fórmulas, unidades e exemplos

### Funções e unidades

- Todas as grandezas monetárias em BRL (`Decimal`), percentuais em fração decimal interna (`0,15` = 15%) e apresentados com `%`; razões em múltiplos (`x`); prazos em anos/dias conforme definição. A conversão de exibição ocorre na apresentação.
- Escores de critério e dimensão: `Decimal` em `[0, 100]`. Função de mapeamento por pontos `(x_i, y_i)`, com `x` crescente e interpolação linear entre pontos; fora dos extremos, usa o valor do ponto extremo; quando o critério é reprovado por valor inválido (ex.: patrimônio negativo), o escore é `0` e o estado é `REPROVADO`, distinto de `SEM_DADOS`.
- Pontuação da dimensão: `Σ(score_i × peso_i) / Σ(peso_i)` sobre critérios `AVALIADO` aplicáveis, apenas se todos os críticos aplicáveis estiverem `AVALIADO` e a cobertura `Σ(peso_i aplicáveis) / Σ(peso_i aplicáveis + peso_i sem dados/desatualizado/conflitante)` (considerando apenas aplicáveis) for `>= 0,50` em `GB_PARAMS_V2` (mínimo `0,75` em `GB_PARAMS_V1`). Cobertura `>= 0,75` produz `confianca = ALTA`; entre `0,50` e `0,75`, `confianca = MEDIA`. Critérios `REPROVADO` entram com escore definido pela regra (geralmente 0); `NAO_APLICAVEL` sai do denominador.

### Exemplos numéricos sintéticos (não são dados reais)

**Exemplo 1 — Ação fictícia com dados completos.**

Graham Qualidade (pesos e escores): solidez 80×25, estabilidade 70×20, dividendos 100×15, crescimento 60×15, ativos 70×15, tamanho/liquidez 90×10. Soma ponderada = `(2000+1400+1500+900+1050+900)/100 = 77,50` -> `Muito bom`. Graham Preço: P/L 80×20, P/VP 70×20, margem Graham 90×45, DY com cobertura 50×15 = `(1600+1400+4050+750)/100 = 78,00` -> `Muito bom`. Sem bloqueios, cobertura 100%: Graham Qualidade >= 75 e Preço >= 75 -> `Oportunidade` (não `Excelente`, pois Qualidade < 90 e Preço < 90).

Buffett Qualidade: moat 85×20, gestão 80×15, compreensibilidade 90×10, ROE 90×12, ROIC 85×12, margens 80×8, endividamento 90×8, conversão em caixa 70×5, crescimento 75×5, previsibilidade 80×5 = `(1700+1200+900+1080+1020+640+720+350+375+400)/100 = 83,85` -> `Muito bom`. Buffett Preço: margem de segurança 40×70 (valor intrínseco com margem de 12%), múltiplos de sanidade 75×30 = `(2800+2250)/100 = 50,50` -> `Fraco`. Sem bloqueios: Buffett Qualidade >= 75, Preço < 75 -> `Aguardar preço`. O exemplo mostra recomendações diferentes para o mesmo ativo sem média entre dimensões ou filosofias.

**Exemplo 2 — Ação fictícia com lacuna histórica.**

Se a série de 10 anos de lucros/dividendos está ausente, os critérios correspondentes de Graham são `SEM_DADOS`; mesmo que solidez, ativos, tamanho e preço estejam disponíveis, a cobertura cai abaixo de 75% ou um critério crítico fica pendente: Qualidade/Preço não emite pontuação conclusiva -> `Inconclusivo`. Para Buffett, se moat/valor intrínseco não têm evidência suficiente, os críticos ficam `SEM_DADOS` -> `Inconclusivo`, mesmo com P/L e P/VP baixos.

**Exemplo 3 — FII de papel fictício com P/VP baixo e crédito sem dados.**

P/VP `0,80` e DY `12%` podem gerar escore de preço favorável se disponíveis, mas sem inadimplência, LTV, garantias e concentração os critérios críticos de crédito ficam `SEM_DADOS`; a cobertura de Qualidade não atinge o mínimo e a recomendação de ambas as filosofias é `Inconclusivo`. O sistema não deve transformar desconto contábil em aprovação.

**Exemplo 4 — Bloqueio confirmado.**

Ativo fictício com Qualidade Graham `95` e Preço `95`, porém com patrimônio líquido negativo confirmado: o bloqueio de continuidade/insolvência produz Recomendação `Evitar`, registrando o bloqueio e sua evidência; o score não neutraliza o bloqueio.

### D13 — Revisão pós-diagnóstico de dados reais (Fase 8)

O diagnóstico dos caches reais mostrou que o desenho inicial produzia `Inconclusivo` em massa por lacunas de captura de dados já disponíveis e por um corte rígido de cobertura. A Fase 8 altera de forma versionada os pontos abaixo.

1. **Encanamento de campos brutos:** `AnaliseFundamental` e seu codec passam a preservar `liquidez_corrente`, `div_bruta_pl`, `div_liquida_pl`, `div_liquida_ebitda`, margens, `ebit`, `receita`, `lucro_liquido`, `volume_medio` e `ev_ebit` já expostos pelo adaptador do Fundamentus. `SCHEMA_VERSION_FUNDAMENTOS` sobe para `3`; observações antigas não são reescritas.
2. **Units e fallback de classe:** tickers `11` sem classificação determinística (ex.: units) usam o rótulo de exibição `Papel`/`FII`/`BDR` para selecionar a classe no pacote de avaliação, registrando a fonte como fallback.
3. **Cobertura em duas faixas e confiança:** `GB_PARAMS_V1` permanece inalterado (`0,75`). `GB_PARAMS_V2` passa a usar `cobertura_minima_ponderada = 0,50` para emissão de recomendação e `cobertura_minima_confianca_alta = 0,75`; o resultado ganha `confianca` (`ALTA`, `MEDIA`, `BAIXA`/`INDETERMINADA`). Críticos continuam obrigatórios.
4. **Modo quantitativo inicial de ações:** `GB_CRITERIA_V2` reduz o peso qualitativo Buffett (moat 20 não crítico, gestão 10, compreensibilidade 5) e redistribui peso para ROE 15, ROIC 15, margens 10 e endividamento 10, mantendo soma 100. Sem série de 5 anos, ROE e margem correntes podem ser usados como proxies explícitos, com limitação registrada; o valuation Buffett usa `GB_VALUATION_V1` (capitalização do LPA corrente por taxa exigida versionada), também com limitação explícita. Indicadores sem fonte continuam `SEM_DADOS`.
5. **Derivações e FIIs:** valor de mercado é derivado de preço × cotas; cobertura de DY usa payout corrente `DY × P/L` quando aplicável; cobertura de distribuições de tijolo/híbrido reutiliza a margem `dividendos/FFO` existente; `haircut_vacancia` usa a vacância média reportada, gerando NAV ajustado parcial com limitação explícita (laudo/concentração continuam pendentes).
6. **Qualitativos:** a Fase 8 disponibiliza o store `~/.cache/flowscope/fundamental-qualitative/<TICKER>.json`, ligado ao serviço de rating; avaliações sem evidência rastreável ou fora da validade são ignoradas e os critérios permanecem `SEM_DADOS`.
7. **Lacunas mantidas:** FII de papel/FIAGRO sem crédito/LTV/inadimplência, contratos/laudos/concentração de tijolo, séries históricas anuais de ações e fundamentos de BDR continuam `SEM_DADOS`. A UI/resultado expõe a causa da inconclusão e a confiança; não há simulação.

## Plano incremental de implementação

A ordem abaixo é uma proposta de entregas verificáveis; cada fase deve preservar compatibilidade e testes de regressão.

1. **Fundação do motor e modelo de dados:** contexto de domínio puro, catálogo de critérios/parâmetros versionados, funções de escore/agregação, precedência, codecs, store JSONL append-only, normalização base, casos de referência sintéticos e testes de determinismo. Sem UI ainda.
2. **Ações e BDRs:** adaptador dos dados disponíveis do Fundamentus para o pacote normalizado; classificação setorial/financeira; captura de lacunas históricas e de fluxo de caixa; critérios Graham/Buffett de ações; overlay BDR. Aquisição de séries históricas necessárias é dependência explícita desta fase.
3. **ETFs:** critérios de ETF, adaptador de identidade/patrimônio e dependência de dados de look-through, custos, réplica e tracking; sem esses dados, resultados `Inconclusivo`.
4. **FIIs e FIAGROs/FIINFRAs:** adaptação dos critérios de papel/tijolo/híbrido aos dados B3/CVM/Fundamentus existentes; identificação de composição de FIAGRO; dependências de crédito, contratos, laudos e NAV ajustado; FIINFRAs sem reutilização indevida.
5. **Integração com a tabela de Fundamentos:** inserção das colunas, formatação, CSV, filtro, ordenação semântica, regras de visibilidade aprovadas e orientação; testes de regressão de colunas/filtros/ordenador.
6. **Integração com o Mapa Mental:** view-model e renderização da seção determinística, dois núcleos, estados vazios, cópia Markdown, ausência de IA, conexões por evidência e histórico de evolução; sem alterar cache do mapa de IA.
7. **Histórico, auditoria e refinamentos:** evolução e causa de mudança, calibração de pesos/limiares com nova versão, auditoria de resultados, limpeza/compactação explícita, acessos de consulta e documentação; avaliar cobertura de lacunas e novas fontes sem criar dependência obrigatória.

Dependências: a fase 5 depende de resultados persistidos (fase 1 e ao menos uma classe); a fase 6 depende do store/histórico; as fases 2–4 têm dependências de dados externas que podem ser implementadas como coleta separada e permanecerem `Inconclusivo` enquanto ausentes.

## Risks / Trade-offs

- **[Limiares e pesos serem interpretados como verdade objetiva]** -> Versionar todos os parâmetros, documentar justificativa, manter casos de referência e permitir calibração explícita com nova versão; não alterar parâmetros silenciosamente.
- **[Dados históricos ausentes produzirem muitos `Inconclusivo`]** -> É o comportamento correto; priorizar aquisição de fontes anuais e séries de proventos, exibir cobertura e dados ausentes no resultado e evitar preencher lacunas por inferência.
- **[Valor intrínseco circular ou arbitrário]** -> Definir método de valuation versionado por classe, cenários conservadores, sensibilidade e bloqueio `Inconclusivo` quando insumos essenciais faltarem; múltiplos ficam apenas como sanity check.
- **[NAV contábil ser confundido com valor econômico]** -> Usar NAV ajustado com regras versionadas de crédito/vacância/laudo; manter valor contábil e ajustado separados; não tratar desconto contábil como margem de segurança automática.
- **[Dividend yield alto ser confundido com qualidade]** -> DY só pontua com cobertura confirmada; distribuição sem cobertura é critério reprovado/bloqueio conforme severidade; FII de papel sem FFO não recebe FFO presumido.
- **[Instituições financeiras e setores regulados distorcidos por critérios industriais]** -> Classificação setorial explícita, critérios substitutos e `NAO_APLICAVEL` justificado; falta de dados regulatórios gera `SEM_DADOS`.
- **[Mapa Mental misturar IA e determinismo]** -> Projeção separada, renderização determinística, vínculo apenas por evidência, cache de IA intocado; IA continua sem emitir recomendação.
- **[Colunas Graham/Buffett não aparecerem inicialmente por serem todas N/A]** -> Comportamento intencional pela decisão de visibilidade; documentar na orientação e permitir reexibição manual; o CSV permanece completo.
- **[Persistência append-only crescer ou corromper]** -> JSONL autocontido por linha, escrita serializada/atômica, tolerância a linha inválida, compactação somente explícita e retenção configurável; nunca descartar histórico silenciosamente.
- **[Fonte externa instável ou scraping quebrar]** -> Adaptadores isolados, falha por ticker/fonte vira limitação/`SEM_DADOS`, logs e testes de contrato; nenhuma falha de fonte deve produzir recomendação positiva ou derrubar a análise dos demais tickers.
- **[Escopo amplo e qualidade de testes]** -> Implementação faseada, casos de referência por classe, testes nas camadas `domain`/`application` e orçamento de testes de UI conforme `layer-boundaries`; suíte completa apenas com autorização explícita.

## Migration Plan

- Mudança aditiva: nenhum dado de cache existente precisa ser migrado.
- `Graham` e `Buffett` entram como novas colunas; com a decisão de visibilidade aprovada, ficam ocultas por padrão quando todas as células exibidas são `N/A` e aparecem automaticamente com conteúdo ou quando o usuário as marcar no diálogo.
- O store de avaliações/histórico é novo e não substitui `fundamental_history_store`; o cache de mapas mentais gerado por IA permanece com o mesmo schema/arquivo.
- Rollback: desativar a renderização das novas colunas/seção e deixar de ler o novo store não afeta dados existentes; nenhum arquivo legado é reescrito.
- Documentação a atualizar na implementação: `docs/misc/indicators.md` (seção fundamentalista), `docs/misc/panels.md` (tabela e Mapa Mental), referência de colunas/filtro/orientação e specs de integração.

## Open Questions

As questões abaixo não alteram a arquitetura nem os contratos desta change; são decisões de aquisição de dados e calibração a resolver nas fases correspondentes:

- Qual fonte será usada para séries anuais de 5–10 anos de ações (dados abertos CVM, outro provedor público ou expansão do Fundamentus) e como será o cache/atualização?
- Quais fontes fornecerão *look-through*, custos, réplica e tracking de ETFs?
- Quais fontes fornecerão carteira de crédito/garantias/LTV/e inadimplência de FIIs de papel e contratos/laudos/localização de FIIs de tijolo?
- Qual método de valor intrínseco versionado será adotado por classe na primeira implementação conclusiva (ex.: fluxo de caixa descontado conservador, earnings power) e quais dados mínimos serão exigidos?
- Após os primeiros casos de referência com dados reais, os limiares/pesos de `GB_PARAMS_V1` precisarão de calibração documentada e nova versão; a decisão de calibração será registrada sem alterar silenciosamente resultados históricos.
