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

A seção `## Análise fundamentalista` é uma projeção determinística composta na apresentação/view-model a partir do resultado versionado e do histórico, separada do `MapaMental` gerado por IA; não se cria um novo `GrupoMapa` no schema/cache do mapa. Na treeview, o ticker permanece raiz e a seção é um ramo de primeiro nível com dois filhos independentes (`Graham`, `Buffett`); cada filho é folha com detalhe em Markdown ou agrupamento de detalhes, sem transformar descrição/evidências/limitações em nós separados desnecessários. A seção aparece mesmo sem mapa de IA e sem LLM configurada; a orientação de geração do mapa coexiste com ela quando o mapa de IA não existe.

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

## Segunda modalidade — Graham/Buffett Simplificados (`GB_SIMPLE_V1`)

Esta modalidade é independente do motor completo descrito nas seções anteriores. Ela não altera `GB_PARAMS_V2`, `GB_CRITERIA_V2`, `GB_VALUATION_V1`, o pacote `DadosAvaliacao`, o motor, o codec ou o histórico do perfil completo. O perfil completo permanece preservado e reproduzível; o perfil simplificado é uma nova modalidade com o objetivo de produzir avaliações úteis, transparentes e reproduzíveis apenas com os dados efetivamente disponíveis no pipeline atual.

### S1 — Independência, coexistência e persistência

```text
                    AnaliseFundamental
                           |
          +----------------+----------------+
          |                                 |
  pacote do motor completo        adaptador GB_SIMPLE_V1
  (DadosAvaliacao, intocado)      (pacote próprio, somente leitura)
          |                                 |
  motor completo                  motor simplificado
  GB_PARAMS_V2 / GB_CRITERIA_V2   GB_SIMPLE_V1 (perfil versionado)
          |                                 |
  fundamental-ratings/            fundamental-ratings-simple/
          |                                 |
          +----------> apresentacao <-------+
                    (perfil ativo identificado)
```

Decisões:

- O motor simplificado vive em módulos próprios de domínio, aplicação e infraestrutura (por exemplo, `domain/fundamental_simplificado/`, `application/fundamental_simplificado/` e store próprio). Pode compartilhar tipos puros de finalidade geral (ex.: `Decimal`, enums de recomendação), mas não deve importar regras, catálogo ou parâmetros do motor completo para calcular.
- O adaptador de entrada do perfil simplificado lê `AnaliseFundamental` e/ou dados normalizados sem modificar `DadosAvaliacao`, `AnaliseFundamental` ou o codec do histórico fundamental. Isso é obrigatório porque `ffo_12m` hoje é sempre `None` no pacote do motor completo; preenchê-lo nesse pacote faria o bloqueio de distribuição do motor completo mudar de resultado silenciosamente.
- O perfil simplificado pode acessar diretamente os campos brutos de `AnaliseFundamental` necessários à sua finalidade, como `metricas.ffo_12m`, `margens.ffo_receita_12m`, `margens.dividendos_ffo_12m`, `lucro_liquido`, `dividendos_12m_por_cota`, `cap_rate` e `vacancia_media`, desde que registre fonte, data e limitação.
- O perfil simplificado possui identificador interno versionado (`gb_simple_v1` como default). Mudança de peso, limiar, fórmula, curva, taxa exigida, janela de validade, regra de risco ou conjunto de critérios exige nova versão interna, sem sobrescrever avaliações históricas.
- O resultado simplificado registra, no mínimo: ticker, classe/subtipo/setor, filosofia, perfil e versão, data/hora da avaliação, data de referência dos dados, preço de referência, indicadores de entrada e fontes, critérios com estado/nota/peso/fórmula, aproximações usadas, pendências essenciais, cobertura e pontuação por dimensão, confiança global, recomendação, bloqueios/riscos, limitações, justificativa e fingerprint da configuração do perfil.
- O histórico simplificado é append-only em JSONL por ticker em diretório próprio (`~/.cache/flowscope/fundamental-ratings-simple/<TICKER>.jsonl`), com schema próprio (`GB_SIMPLE_RESULT_V1`), escrita serializada/atômica e tolerância a linha inválida. O histórico completo (`fundamental-ratings`) não é lido, alterado nem misturado com o simplificado.
- A escolha do perfil é um parâmetro interno da aplicação em `config.json` (`fundamental_profile`), com `gb_simple_v1` como padrão e `gb_complete_v1` como alternativo interno, normalizado sem diferenciar maiúsculas/minúsculas e sem fallback automático para identificador inválido (volta ao padrão). A interface não exibe o identificador nem oferece seletor de perfil ao usuário final; os históricos permanecem separados e não são misturados na evolução.

### S2 — Estados, critérios atômicos, pontuação e cobertura

- Estados de critério: os mesmos conceitos do projeto — `AVALIADO`, `REPROVADO`, `NAO_APLICAVEL`, `SEM_DADOS`, `DESATUALIZADO` e `CONFLITANTE`. `NAO_APLICAVEL` exige justificativa e sai do denominador; `REPROVADO` entra com a nota definida pela regra (0 quando o valor é inválido para o critério); `SEM_DADOS`/`DESATUALIZADO`/`CONFLITANTE` não pontuam e reduzem a cobertura.
- Dado ausente nunca vira zero. Dado presente, porém inválido para um critério que exige valor positivo (P/L, P/VP, LPA, VPA, NAV ajustado etc.), é `REPROVADO` com nota 0, distinto de ausência. Dado desatualizado preserva a referência e é tratado por limitação/cobertura, conforme S4.
- Cada bloco de peso da orientação é decomposto em critérios atômicos com pesos explícitos. Assim, a ausência de um subindicador reduz a cobertura em vez de desaparecer dentro de uma média interna de bloco.
- Fórmula da dimensão: `Score = Σ(nota_i × peso_i) / Σ(peso_i)` somente sobre critérios avaliados/reprovados aplicáveis. A pontuação não é emitida se a cobertura da dimensão for `< 40%` ou se houver menos de 2 critérios atômicos avaliados/reprovados.
- Cobertura: `peso dos critérios avaliados/reprovados / peso total dos critérios aplicáveis`, incluindo no denominador os critérios aplicáveis não avaliados; `NAO_APLICAVEL` fica fora. Apresentada em percentual, sem arredondamento intermediário no cálculo.
- Escore por interpolação linear em `[0,100]`, com `Decimal`, sem arredondamento intermediário e sem relógio/rede/aleatoriedade no domínio. A data de avaliação é entrada explícita para avaliar atualidade.

### S3 — Ações e BDRs

#### Graham Simplificado — ações não financeiras

**Qualidade (pesos 100; critérios atômicos):**

| ID | Critério | Peso | Insumo e nota inicial |
| --- | --- | ---: | --- |
| `gbs_g_liquidez_corrente` | Liquidez corrente | 17,5 | `liquidez_corrente`: `(0,5→0; 1→50; 1,5→75; 2→100)`; banco/seguradora `NAO_APLICAVEL` |
| `gbs_g_endividamento` | Endividamento | 17,5 | Preferir `div_liquida_pl`; fallback `div_bruta_pl` registra limitação: `(0→100; 0,3→100; 0,5→80; 1→40; 1,5→0)` |
| `gbs_g_roe` | ROE | 12 | `roe`: `(-1→0; 0→0; 0,08→40; 0,12→75; 0,15→100)` |
| `gbs_g_roic` | ROIC | 12 | `roic`: `(-1→0; 0→0; 0,08→40; 0,12→100)` |
| `gbs_g_margem_operacional` | Margem operacional | 6 | `margem_operacional`: `(-1→0; 0→0; 0,05→40; 0,10→70; 0,15→100)` |
| `gbs_g_margem_liquida` | Margem líquida | 5 | `margem_liquida`: `(-1→0; 0→0; 0,03→40; 0,06→70; 0,10→100)` |
| `gbs_g_valor_mercado` | Valor de mercado | 7,5 | valor de mercado derivado (preço × cotas, com limitação): `(0 e 50 mi→0; 300 mi→60; 1 bi→100)` |
| `gbs_g_volume_medio` | Volume médio | 7,5 | `volume_medio`: `(0 e 100 mil→0; 1 mi→60; 5 mi→100)` |
| `gbs_g_condicao_ebit` | EBIT corrente positivo | 7,5 | EBIT > 0 → 100; EBIT `<= 0` → 0 (REPROVADO); apenas aproximação de resiliência corrente |
| `gbs_g_condicao_lucro` | Lucro corrente positivo | 7,5 | lucro líquido > 0 → 100; `<= 0` → 0 (REPROVADO); apenas aproximação de resiliência corrente |

**Preço (pesos 100):**

| ID | Critério | Peso | Insumo e nota inicial |
| --- | --- | ---: | --- |
| `gbs_g_margem_graham` | Margem de segurança Graham | 45 | `sqrt(22,5 × LPA × VPA)`; margem `(-1→0; 0→0; 0,15→50; 0,30→100)`; LPA ou VPA `<= 0` → REPROVADO 0; ausência de um deles → `SEM_DADOS` |
| `gbs_g_pl` | P/L | 25 | `(0→100; 15→100; 20→50; 30→0)`; P/L `<= 0` → REPROVADO 0 |
| `gbs_g_pvp` | P/VP | 20 | `(0→100; 1→100; 1,5→75; 3→0)`; P/VP `<= 0` ou patrimônio/VPA `<= 0` → REPROVADO 0; registrar cautela para negócios dependentes de intangíveis |
| `gbs_g_dy_coberto` | Dividend Yield com cobertura | 10 | DY > 0 com cobertura demonstrável por lucro corrente: lucro líquido > 0 e `dividendos_12m <= lucro_liquido`; DY `(0→0; 0,03→60; 0,06→100)`. Sem lucro positivo, sem dividendos ou sem condição de cobertura → `SEM_DADOS`; dividendos acima do lucro corrente → REPROVADO 0 com limitação de cobertura. O payout `DY × P/L` é apenas sanity/limitação, não prova de sustentabilidade |

#### Buffett Simplificado — ações não financeiras

**Qualidade (pesos 100):**

| ID | Critério | Peso | Insumo e nota inicial |
| --- | --- | ---: | --- |
| `gbs_b_roe` | ROE | 25 | `roe`: `(-1→0; 0→0; 0,08→40; 0,12→75; 0,15→100)` |
| `gbs_b_roic` | ROIC | 30 | Referência simplificada de 12% (não comprova retorno acima do custo de capital): `(-1→0; 0→0; 0,08→40; 0,12→100)`; registrar limitação obrigatória |
| `gbs_b_margem_operacional` | Margem operacional | 20 | `margem_operacional`: `(-1→0; 0→0; 0,05→40; 0,10→70; 0,15→100)` |
| `gbs_b_endividamento` | Endividamento | 15 | `div_liquida_pl` com fallback `div_bruta_pl` registrado; pontos de endividamento de S3; banco/seguradora `NAO_APLICAVEL` |
| `gbs_b_condicao_operacional` | Condição operacional corrente | 10 | Três critérios atômicos com subpesos: EBIT > 0 (4), lucro líquido > 0 (3), receita > 0 (3), cada um 100 ou 0 (REPROVADO quando não positivo) |

**Preço (pesos 100):**

| ID | Critério | Peso | Insumo e nota inicial |
| --- | --- | ---: | --- |
| `gbs_b_valor_estimado` | Desconto sobre `LPA / 0,12` | 70 | `valor_estimado = LPA / taxa_exigida`, com `taxa_exigida = 0,12` configurável no perfil e registrada no resultado; margem `(-1→0; 0→0; 0,15→50; 0,30→100)`. LPA `<= 0` → REPROVADO 0; ausência de LPA/preço → `SEM_DADOS`; identificar como proxy de capitalização de lucro, não DCF nem valor intrínseco completo, e registrar risco de LPA corrente não recorrente/atípico |
| `gbs_b_pl` | P/L | 20 | Mesmos pontos e regra de invalidade de S3 |
| `gbs_b_pvp` | P/VP | 10 | Mesmos pontos e regra de invalidade de S3 |

Moat, gestão, compreensibilidade, conversão de caixa, crescimento histórico, previsibilidade e histórico de estabilidade não recebem nota artificial: ficam fora da pontuação e geram limitação de confiança.

#### BDRs e instituições financeiras

- **BDR:** resultado `Inconclusivo` em `GB_SIMPLE_V1`, sem pontuação de qualidade baseada em indicadores locais, com justificativa explícita de ausência de fundamentos da empresa subjacente. Liquidez, cotação, dividendos e P/L derivado do BDR não substituem fundamentos da emissora. A pendência é essencial e impede recomendação positiva.
- **Bancos e seguradoras:** resultado `Inconclusivo` em `GB_SIMPLE_V1` enquanto não houver indicadores setoriais/regulatórios suficientes (capital regulatório, qualidade da carteira de crédito, provisões, solvência, reservas técnicas etc.). Liquidez corrente, dívida/EBITDA industrial e fluxo de caixa livre tradicional são registrados como `NAO_APLICAVEL`; os indicadores remanescentes podem ser exibidos como informação, mas não produzem recomendação conclusiva. Modelo setorial específico futuro exigirá outra versão de perfil.

### S4 — FII de tijolo

O FII de tijolo é avaliado parcialmente com o mesmo scorecard simplificado para Graham e Buffett, mantendo matrizes e limiares próprios por filosofia.

**Qualidade (pesos 100; ambos os perfis de filosofia):**

| ID | Critério | Peso | Insumo e nota inicial |
| --- | --- | ---: | --- |
| `gbs_ft_vacancia` | Vacância | 30 | `vacancia`: `(0→100; 0,05→70; 0,15→30; 0,30→0)`; ausência → `SEM_DADOS` |
| `gbs_ft_cobertura_ffo` | Cobertura das distribuições pelo FFO | 30 | Usar FFO 12m bruto e distribuições 12m do adaptador próprio. FFO ausente ou distribuições ausentes → `SEM_DADOS`; FFO `<= 0` e distribuições `> 0` ou `distribuições/FFO > 1` → REPROVADO 0 + risco grave confirmado (Evitar); FFO `<= 0` sem distribuição → REPROVADO 0; cobertura válida em `[0,1]`: `(0→100; 0,8→100; 1→50; 1,5→0)`; inconsistência/invalidado → `SEM_DADOS`/`CONFLITANTE` com limitação. DY alto não é qualidade sem essa cobertura |
| `gbs_ft_porte` | Porte | 7,5 | valor de mercado derivado: `(0 e 50 mi→0; 300 mi→60; 1 bi→100)` |
| `gbs_ft_liquidez` | Liquidez | 7,5 | volume médio: `(0 e 100 mil→0; 1 mi→60; 5 mi→100)` |
| `gbs_ft_cap_rate` | Cap rate | 7,5 | `cap_rate`: `(0→0; 0,04→30; 0,06→60; 0,08→85; 0,10→100)`, limitado a 100; registrar que cap rate alto pode refletir risco e não é avaliação do imóvel |
| `gbs_ft_geracao_operacional` | Geração operacional | 7,5 | Margem FFO/receita 12m (`margens.ffo_receita_12m`): `(-1→0; 0→0; 0,5→50; 0,75→80; 1,0→100)`; ausente → `SEM_DADOS` |
| `gbs_ft_qtd_imoveis` | Quantidade de imóveis | 10 | `qtd_imoveis`: `(0→0; 1→25; 3→50; 5→75; 10→100)`, limitado a 100; aproximação de escala/diversificação, não análise de concentração |

**Preço (pesos 100; ambos os perfis de filosofia):**

| ID | Critério | Peso | Insumo e nota inicial |
| --- | --- | ---: | --- |
| `gbs_ft_nav_desconto` | Desconto sobre NAV ajustado parcial | 40 | `(NAV ajustado parcial − preço) / NAV ajustado parcial`, margem `(-1→0; 0→0; 0,15→50; 0,30→100)`; NAV ajustado ausente ou insuficiente → `SEM_DADOS`; NAV presente `<= 0` → REPROVADO 0. Identificar como NAV ajustado parcial (na prática, haircut de vacância), não valor justo completo dos imóveis |
| `gbs_ft_p_ffo` | P/FFO | 35 | `(0→100; 8→100; 12→60; 20→0)`; P/FFO `<= 0` → REPROVADO 0 |
| `gbs_ft_pvp` | P/VP | 15 | `(0→100; 1→100; 1,5→75; 3→0)`; inválido → REPROVADO 0 |
| `gbs_ft_dy_coberto` | Dividend Yield com cobertura | 10 | DY `(0→0; 0,03→60; 0,06→100)` somente com cobertura de FFO válida `<= 1`; sem DY ou sem cobertura válida → `SEM_DADOS`; cobertura `> 1`/FFO não positivo com distribuição → REPROVADO 0 + risco grave |

**Limitações obrigatórias do FII de tijolo:** registrar sempre a ausência de qualidade/localização dos imóveis, laudos, concentração por imóvel/locatário/região/setor, duração e qualidade dos contratos, garantias/riscos contratuais, governança/gestão, bem como a natureza parcial do NAV e as aproximações de cap rate e quantidade de imóveis. Essas limitações geram teto de confiança `MEDIA` e impedem `Excelente oportunidade`; uma pontuação favorável não confirma qualidade dos imóveis nem segurança dos rendimentos.

### S5 — Demais classes e regra de bloqueio por risco essencial

| Classe/subtipo | Resultado em `GB_SIMPLE_V1` | Pendência/justificativa |
| --- | --- | --- |
| Ação não financeira | Avaliação simplificada | Limitações históricas, qualitativas e proxies explícitas |
| BDR | `Inconclusivo`, sem pontuação de qualidade | Fundamentos da empresa subjacente ausentes |
| Banco/seguradora | `Inconclusivo`, sem pontuação conclusiva | Indicadores regulatórios/setoriais essenciais ausentes |
| FII de tijolo | Avaliação parcial | Limitações imobiliárias/contratuais obrigatórias; teto `MEDIA` |
| FII de papel | `Inconclusivo` | Crédito, garantias, LTV, inadimplência, concentração e renegociação essenciais ausentes; P/VP, P/FFO e DY não substituem |
| FII híbrido | `Inconclusivo` sem composição ponderada conhecida | Não tratar como papel ou tijolo sem composição |
| FIAGRO | `Inconclusivo` | Composição e riscos dos ativos subjacentes ausentes |
| FIINFRA | `Inconclusivo` | Concessões/contratos, regulação, geração de caixa e alavancagem específicos ausentes |
| ETF | `Inconclusivo` em Graham/Buffett | Sem look-through não há fundamentos dos ativos subjacentes; custos/liquidez/tracking, se avaliados, são análise do veículo separada |
| Desconhecido | `Inconclusivo` | Sem critérios aplicáveis |

Risco essencial é uma pendência de resultado, não um critério pontuável nem aprovação implícita. Ele é registrado com identificador, descrição, efeito e limitação; nunca recebe nota 0 nem nota positiva. Nas classes com risco essencial totalmente ausente (tabela acima), a pendência impede conclusão e mantém `Inconclusivo`. Em FII de tijolo, a pendência é obrigatória, limita a confiança e bloqueia `Excelente oportunidade`, mas não impede a avaliação parcial.

### S6 — Confiança, limitações, recomendação e precedência

- `Confiança base` pela pior cobertura entre Qualidade e Preço: `>= 80%` ALTA; `60–79%` MEDIA; `40–59%` BAIXA; `< 40%` INSUFICIENTE. Sem dimensão conclusiva, INSUFICIENTE/`Inconclusivo`.
- A confiança final é a mais restritiva entre a base e os tetos de limitação (ordem `INSUFICIENTE < BAIXA < MEDIA < ALTA`), sem descontos numéricos arbitrários:
  - proxy/indicador derivado material (LPA/0,12, cobertura de DY por lucro corrente, condição corrente como proxy de resiliência, cap rate/quantidade de imóveis, NAV parcial), ausência de histórico/qualitativo e dependência de poucos indicadores → teto `MEDIA`;
  - pendência essencial de FII de tijolo → teto `MEDIA` e bloqueio de `Excelente oportunidade`;
  - dado desatualizado, data de referência ausente ou fora da janela `validade_dias = 365` do perfil (referenciada à data explícita de avaliação) → teto `BAIXA` e limitação;
  - pendência essencial que impeça a classe → `Inconclusivo`, sem confiança conclusiva.
- Recomendação:
  1. risco grave confirmado nos indicadores disponíveis → `Evitar` (patrimônio/NAV contábil `<= 0`; em ação não financeira, dívida líquida/PL `> 1,5` ou dívida líquida/EBITDA `> 4,0`; em FII de tijolo, distribuição sem cobertura por FFO conforme S4);
  2. classe com risco essencial impeditivo, dimensão ausente/não conclusiva ou confiança `INSUFICIENTE` → `Inconclusivo`;
  3. confiança global `BAIXA` quando a matriz produziria recomendação positiva → `Inconclusivo` com motivo de evidência insuficiente para recomendação positiva (Baixa permite `Evitar` ou `Aguardar preço`);
  4. caso contrário, matriz própria do perfil, com os mesmos limiares iniciais do motor (`Graham`: qualidade mínima 60, preço mínimo 75, preço excepcional 90; `Buffett`: qualidade mínima 75, preço mínimo 75; `Excelente` com Qualidade `>= 90` e Preço `>= 90`), armazenados em configuração própria.
- `Excelente oportunidade` exige adicionalmente confiança global `ALTA` e ausência de pendência essencial. `Oportunidade` exige confiança global no mínimo `MEDIA`. A matriz é aplicada somente após as regras acima e nunca sobrepõe bloqueio grave.
- `Inconclusivo` não é reprovação; `Evitar` não é falta de dado; `Aguardar preço` não é recomendação de compra.

### S7 — Apresentação, tabela e Mapa Mental

- Colunas `Graham` e `Buffett`: exibem o resultado do perfil configurado internamente como texto único: para recomendação conclusiva, `{Recomendação} · confiança {alta|média|baixa}`; para `Inconclusivo` por cobertura/evidência insuficiente, `Inconclusivo · dados insuficientes`; por risco essencial/setor/BDR, `Inconclusivo · dados essenciais ausentes`; para ausência de avaliação, `N/A`.
- O detalhamento exibe: data/hora e data de referência, indicadores de entrada, notas, pesos, critérios avaliados, indisponíveis, não aplicáveis e reprovados, pontuação e cobertura de cada dimensão, confiança global, aproximações usadas, pendências essenciais, riscos/bloqueios, limitações, justificativa e recomendação final, sem exibir identificador ou seletor de perfil e sem recalcular nem misturar históricos.
- Ordenação: extrai o prefixo da recomendação (antes de ` · `), aplica a ordem semântica existente; em empates de recomendação, desempata por confiança (`INSUFICIENTE < BAIXA < MEDIA < ALTA` na ordem crescente), preservando ordem relativa em empates totais. `Inconclusivo` e `N/A` continuam ao final em ambas as direções, nesta ordem.
- Filtro: compara o texto completo exibido (recomendação + confiança/motivo), inclusive igualdade e `Contém Texto`; `N/A` continua comparável textualmente.
- Visibilidade: mantém a regra geral de ocultação automática apenas quando todas as células exibidas forem `N/A`; `Inconclusivo · ...` não é `N/A`.
- Mapa Mental: a seção `## Análise fundamentalista` exibe recomendação com confiança, cobertura, aproximações, pendências essenciais, limitações e evolução histórica do perfil configurado, sem exibir identificador/seletor de perfil. O histórico de cada perfil não é misturado na mesma linha de evolução. O cache/schema do mapa de IA permanece intocado.
- Garantia operacional do Mapa Mental: o provedor de avaliações do perfil configurado deve estar disponível antes da construção do painel (ou ser resolvido sob demanda pelo composition root durante a construção da aba), para que a seção apareça já na primeira carga do ticker quando houver avaliação persistida. Quando novas avaliações são persistidas, o painel deve recarregar o ticker atual sem exigir troca de ticker ou recriação da aba. Na treeview com mapa de IA, o nó `Análise fundamentalista` (folhas `Graham` e `Buffett`) deve ser inserido após o nó `Análise SWOT`.
- A orientação da sub-aba Fundamentos explica a independência das filosofias, o significado de confiança/cobertura/Inconclusivo/N/A e as aproximações/limitações, sem exibir nome ou seletor de perfil; a parametrização fica restrita a `config.json`.

### S8 — Testes obrigatórios da modalidade simplificada

Além dos testes já existentes do motor completo, a implementação deve cobrir: todos os indicadores disponíveis; indicadores parcialmente ausentes; ausência de indicadores essenciais; indicadores inválidos/desatualizados; LPA/VPA negativos ou nulos; P/L negativo; DY elevado sem cobertura demonstrável; cobertura abaixo dos limites de confiança; bons fundamentos com preço caro; fundamentos ruins com preço aparentemente barato; FII de tijolo com vacância elevada; FII de tijolo com FFO insuficiente/negativo para cobrir distribuições; FII de papel sem crédito; BDR sem fundamentos da subjacente; instituições financeiras sem indicadores setoriais. Deve verificar ainda: dado ausente nunca vira nota zero; renormalização não eleva confiança; `NAO_APLICAVEL` não reduz cobertura; risco essencial ausente impede recomendações positivas indevidas; `Excelente` não surge de poucos indicadores; Graham e Buffett divergem quando aplicável; resultados históricos permanecem reproduzíveis; o motor principal continua com resultados/histórico intactos; o painel do Mapa Mental construído antes do controller/avaliações recebe o provedor do perfil configurado; e novas avaliações persistidas atualizam a seção do ticker atual sem exigir troca de ticker (caso de regressão `AGRO3`).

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
