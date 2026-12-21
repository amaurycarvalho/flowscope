# Avaliação Fundamentalista — Graham e Buffett

Este documento descreve o cálculo implementado no motor determinístico Graham/Buffett do FlowScopeBR: o cálculo geral aplicado a todos os ativos, as regras específicas por tipo de ativo (ação, BDR, ETF, FII de papel, FII de tijolo, FII híbrido, FIAGRO, FIINFRA) e o que está efetivamente disponível — ou ausente — no pacote de dados que o FlowScope monta a partir de suas fontes.

Os módulos correspondentes estão em `src/flowscope/domain/fundamental/`, `src/flowscope/application/fundamental/` e `src/flowscope/infrastructure/fundamental/`. A seção resumida do motor também aparece em [indicators.md](indicators.md).

## 1. Princípios gerais

- **Duas filosofias independentes:** `Graham` e `Buffett` são avaliadas separadamente. Não há média entre filosofias nem recomendação combinada.
- **Duas dimensões independentes por filosofia:** `Qualidade` e `Preço`, cada uma de 0 a 100. Preço alto significa preço mais atrativo (margem de segurança/desconto maiores), não preço mais caro.
- **Determinismo e precisão:** todos os cálculos usam `Decimal`, sem arredondamento intermediário. A apresentação arredonda; o resultado persistido mantém o valor integral.
- **Ausência não é reprovação:** dado ausente gera `SEM_DADOS` (não pontua, não reprova), reduz a cobertura e nunca é convertido em zero.
- **Decisão com precedência:** bloqueio crítico confirmado (`Evitar`) → impedimento de conclusão (`Inconclusivo`) → matriz `Qualidade × Preço`.
- **Versionamento:** parâmetros, catálogo, NAV, valuation, engine e mapeamento qualitativo têm versões próprias; mudança de regra exige nova versão.

Versões correntes (`GB_ENGINE_V1`):

| Componente | Versão corrente | Observação |
| --- | --- | --- |
| Parâmetros | `GB_PARAMS_V2` | Cobertura mínima 0,50; confiança alta a partir de 0,75 |
| Critérios e pesos | `GB_CRITERIA_V2` | Rebalanceia pesos Buffett de ações e torna `b_moat` não crítico |
| NAV ajustado | `GB_NAV_V1` | Fórmula versionada de haircuts |
| Valuation | `GB_VALUATION_V1` | Capitalização do LPA corrente a 12% ao ano |
| Avaliação qualitativa | `GB_QUAL_V1` | Validação de rubricas e evidências |
| Engine | `GB_ENGINE_V1` | Orquestração e hash de entradas |

## 2. Cálculo geral (todas as classes)

### 2.1 Estados de critério

Cada critério avaliado recebe um dos estados:

| Estado | Significado | Efeito |
| --- | --- | --- |
| `AVALIADO` | Dado presente e regra aplicada | Entra na pontuação com o escore calculado |
| `REPROVADO` | Dado presente, porém considerado inválido pela regra (ex.: P/L ≤ 0) | Entra na pontuação com escore `0` |
| `NAO_APLICAVEL` | Critério inadequado à classe/economia (ex.: endividamento industrial em banco) | Sai do denominador; exige justificativa |
| `SEM_DADOS` | Insumo necessário ausente | Não pontua; reduz a cobertura |
| `DESATUALIZADO` | Dado fora da janela de validade | Não pontua; reduz a cobertura |
| `CONFLITANTE` | Evidências contraditórias | Não pontua; reduz a cobertura |

### 2.2 Escore de um critério

Cada critério é mapeado por uma tabela de pontos `(valor_entrada, escore)` com **interpolação linear** entre pontos adjacentes:

- valores abaixo do primeiro ponto assumem o escore do primeiro ponto;
- valores acima do último ponto assumem o escore do último ponto;
- o resultado é truncado em `[0, 100]`;
- `direcao="menor_melhor"` inverteria o escore (`100 − escore`), embora os critérios correntes já declarem os pontos em ordem de atratividade;
- `reprovado=True` devolve escore `0` sem depender do valor;
- valor ausente devolve `None` e o critério vira `SEM_DADOS`.

Rubricas estruturadas (`moat`, `gestao`, `compreensibilidade`, `previsibilidade`, `governanca`, `credito_qualidade`, `garantias`, etc.) são escores prontos de 0 a 100, mapeados pela identidade `(0, 0) → (100, 100)`.

### 2.3 Pontuação, cobertura e classificação da dimensão

Para uma dimensão (Qualidade ou Preço), considerando apenas critérios aplicáveis (`NAO_APLICAVEL` sai do denominador):

```text
peso_aplicavel = Σ peso_i                        (critérios aplicáveis)
peso_avaliado  = Σ peso_i                        (AVALIADO ou REPROVADO)
cobertura      = peso_avaliado / peso_aplicavel
pontuacao      = Σ (escore_i × peso_i) / Σ peso_i   (sobre avaliados/reprovados)
```

A dimensão é **conclusiva** somente se:

1. não houver critério crítico aplicável pendente (isto é, crítico em `SEM_DADOS`, `DESATUALIZADO` ou `CONFLITANTE`); e
2. `cobertura >= cobertura_minima_ponderada`.

Na `GB_PARAMS_V2`, `cobertura_minima_ponderada = 0,50` (`GB_PARAMS_V1` preserva `0,75`). Abaixo disso ou com crítico pendente, a dimensão fica sem pontuação e com motivo explícito (`Critérios críticos pendentes: ...` ou `Cobertura ponderada ... abaixo do mínimo ...`).

Classificação da dimensão:

| Faixa | Classificação |
| --- | --- |
| `>= 90` | Excelente |
| `>= 75` | Muito bom |
| `>= 60` | Bom |
| `>= 40` | Fraco |
| `< 40` | Muito fraco |

Confiança da filosofia (`ResultadoFilosofia.confianca`):

- `INDETERMINADA` se Qualidade ou Preço não for conclusiva;
- `ALTA` se a pior cobertura entre Qualidade e Preço for `>= 0,75`;
- `MEDIA` caso contrário (entre `0,50` e `0,75` em `GB_PARAMS_V2`).

### 2.4 Matriz de decisão

Aplicada apenas quando as duas dimensões são conclusivas e não há bloqueio impeditivo.

**Graham:**

| Qualidade | Preço | Recomendação |
| --- | --- | --- |
| `< 60` | qualquer | `Evitar` |
| `60–74` (`Bom`) | `>= 90` | `Oportunidade` |
| `60–74` (`Bom`) | `< 90` | `Aguardar preço` |
| `>= 75` (`Muito bom` ou `Excelente`) | `>= 75` | `Oportunidade` |
| `>= 75` | `< 75` | `Aguardar preço` |

**Buffett:**

| Qualidade | Preço | Recomendação |
| --- | --- | --- |
| `< 75` | qualquer | `Evitar` |
| `>= 75` | `>= 75` | `Oportunidade` |
| `>= 75` | `< 75` | `Aguardar preço` |

Em ambas as filosofias, `Qualidade >= 90` **e** `Preço >= 90` elevam `Oportunidade` para `Excelente oportunidade`.

### 2.5 Bloqueios e precedência

Ordem de decisão (`decidir_recomendacao`):

1. **`Evitar`:** primeiro bloqueio aplicável, crítico, confirmado e com efeito `Evitar`.
2. **`Inconclusivo`:** bloqueio crítico aplicável confirmado com efeito `Inconclusivo`, ou bloqueio com indício não confirmado; depois, dimensão ausente ou não conclusiva.
3. **Matriz:** somente então aplica-se a matriz `Qualidade × Preço`.

Bloqueios estruturais avaliados:

| Bloqueio | Aplicabilidade | Condição de confirmação | Efeito |
| --- | --- | --- | --- |
| `continuidade` | Universal | `patrimonio` (ou `nav_contabil`) `<= 0`, ou incapacidade de honrar obrigações, ou ausência de capacidade de pagamento | `Evitar` |
| `endividamento` | Ações/BDR não financeiras e FII | `div_liquida_pl > 1,5` ou `div_liquida_ebitda > 4,0` | `Evitar` |
| `deterioracao` | Universal | `resultado_recorrente_negativo_2a == True` | `Evitar` |
| `credito` | FII `papel`, `hibrido`, `fiagro` | `ltv > 0,80`, ou (deterioração do devedor em `extras` e concentração `> 0,50`), ou `inadimplencia >= 0,10`, ou `renegociacao >= 0,10` | `Evitar` |
| `distribuicao` | FII, ações e BDRs | `extras["distribuicao_sem_cobertura_confirmada"] == True`, ou `dividendos_12m / ffo_12m > 1`, ou (FII) `distribuicoes_cobertura > 1` | `Evitar` |
| `dados_essenciais` | Universal | Qualidade ou Preço não conclusiva | `Inconclusivo` |
| `valor_intrinseco` | Buffett | Critério `b_valor_intrinseco` em `SEM_DADOS`, `CONFLITANTE` ou `DESATUALIZADO` | `Inconclusivo` |

Observações de implementação:

- Em `endividamento`, financeiras (banco/seguradora) não são bloqueadas por dívida industrial; o bloqueio não se aplica a ETF nem a `DESCONHECIDO`.
- `deterioracao` e `credito` dependem de campos que hoje não são preenchidos no pipeline de produção (seção 5), logo não confirmam bloqueio por ausência de dado.
- No pipeline atual, `ffo_12m` é sempre `None`; portanto `distribuicao` só pode ser confirmado via `distribuicoes_cobertura > 1` em FII (derivada de `dividendos/FFO` de tijolo/híbrido) ou via `extras` preenchido diretamente.

### 2.6 Fórmulas clássicas e derivadas

| Fórmula | Implementação | Uso |
| --- | --- | --- |
| Graham Number | `sqrt(22,5 × LPA × VPA)`; exige LPA > 0 e VPA > 0 | `g_margem_seguranca` (ações/BDR) |
| Margem de segurança | `(valor_referencia − preço) / valor_referencia`; exige referência > 0 | Margem Graham e valor intrínseco Buffett |
| Valor intrínseco por LPA | `LPA / 0,12` (`GB_VALUATION_V1`), se LPA > 0 | `b_valor_intrinseco` de ações/BDR |
| NAV ajustado | `max(NAV_contábil − provisões, 0) × Π(1 − haircut_i)`, com cada haircut limitado a `[0,1]` e piso final 0 | Critérios de NAV de FII/FIAGRO/FIINFRA |
| Cobertura de distribuições | `dividendos_12m / ffo_12m` (`dividendos_ffo`) ou `distribuicoes_cobertura` direto; valores `> 2` e `<= 100` são tratados como percentual e divididos por 100 | Critérios de cobertura/rendimento de fundos |

`nav_ajustado_de_dados` usa o NAV ajustado explícito quando `nav_ajustado` e `nav_contabil` existem; caso contrário calcula a partir de `nav_contabil` somente se houver ao menos um insumo de ajuste (`provisoes_credito`, `haircut_garantia`, `haircut_vacancia`, `haircut_laudo`, `haircut_concentracao`). Sem nenhum ajuste, o NAV ajustado é `None` — o contábil bruto não é usado como substituto.

### 2.7 Seleção por classe e subtipo

`_criterios_por_classe` decide o conjunto de critérios:

| `tipo` normalizado | `subtipo` | Conjunto de critérios |
| --- | --- | --- |
| `ACAO` | qualquer | Graham/Buffett de ações |
| `BDR` | qualquer | Graham/Buffett de ações + overlay BDR |
| `ETF` | qualquer | Critérios de ETF |
| `FII` | `papel` | FII de papel |
| `FII` | `tijolo` | FII de tijolo |
| `FII` | `hibrido` | Blocos de papel + tijolo concatenados |
| `FII` | `fiagro` | FIAGRO por composição |
| `FII` | `fiinfra` | FIINFRA |
| `DESCONHECIDO` ou outro | — | Nenhum critério (dimensões sem cobertura → `Inconclusivo`) |

A classe econômica de ações/BDR é inferida de `setor`/`subsetor` normalizados (ou de `classificacao_economica` explícita): `banco`, `seguradora`, `ciclica` (mineração, siderurgia, petróleo, química, papel/celulose, construção civil, automóveis, commodities, etc.), `intensiva_capital` (energia elétrica, saneamento, telecomunicações, logística, transporte, rodovias, infraestrutura, gás, água) e `nao_financeira`.

## 3. Critérios específicos por tipo de ativo

Legenda: `P` = peso; `Crít.` = crítico; `SE` = `SEM_DADOS` quando o insumo está ausente.

### 3.1 Ações — Graham

**Qualidade** (pesos somam 100):

| ID | Critério | P | Crít. | Cálculo e pontos de escore |
| --- | --- | ---: | :---: | --- |
| `g_solidez` | Solidez financeira | 25 | sim | Média dos subitens disponíveis: liquidez corrente `(0,5→0; 1→50; 1,5→75; 2→100)` e dívida bruta/PL `(0→100; 0,3→100; 0,5→80; 1→40; 1,5→0)`. Para banco: capital regulatório `(0,04→0; 0,08→60; 0,12→100)` e qualidade da carteira; para seguradora: solvência `(1→0; 1,5→60; 2→100)` e reservas técnicas |
| `g_estabilidade_lucros` | Estabilidade dos lucros | 20 | não | Anos com lucro positivo em 10 anos: `(0→0; 5→40; 8→75; 10→100)`; exige série ou contagem explícita |
| `g_historico_dividendos` | Histórico de dividendos | 15 | não | Anos consecutivos com dividendo: `(0→0; 5→30; 10→60; 20→100)` |
| `g_crescimento_lpa` | Crescimento do LPA | 15 | não | CAGR do LPA em 10 anos: `(-1→0; 0→30; 0,03→100; 10→100)` |
| `g_qualidade_ativos` | Qualidade dos ativos | 15 | não | VPA `<= 0` reprova (0); com VPA > 0, ROIC `(-1→0; 0→30; 0,08→60; 0,12→100)` |
| `g_tamanho_liquidez` | Tamanho e liquidez | 10 | não | Média disponível entre valor de mercado `(0 e 50 mi→0; 300 mi→60; 1 bi→100)` e volume médio `(0 e 100 mil→0; 1 mi→60; 5 mi→100)` |

**Preço** (pesos somam 100):

| ID | Critério | P | Crít. | Cálculo e pontos de escore |
| --- | --- | ---: | :---: | --- |
| `g_pl` | P/L | 20 | não | P/L `<= 0` reprova (0); senão `(0→100; 15→100; 20→50; 30→0)` |
| `g_pvp` | P/VP | 20 | não | P/VP `<= 0`, patrimônio `<= 0` ou VPA `<= 0` reprova (0); senão `(0→100; 1→100; 1,5→75; 3→0)` |
| `g_margem_seguranca` | Margem de segurança Graham | 45 | sim | `(GrahamNumber − preço) / GrahamNumber`; margem `(-1→0; 0→0; 0,15→50; 0,30→100)`. LPA ou VPA `<= 0` reprova (0) |
| `g_dy_cobertura` | Dividend yield com cobertura | 15 | não | Exige `dy` e cobertura confirmada (`dy_cobertura_confirmada == True`, derivada de `DY × P/L <= 1` no pacote). DY `(0→0; 0,03→60; 0,06→100)` |

Sem dados históricos, os critérios `g_estabilidade_lucros`, `g_historico_dividendos` e `g_crescimento_lpa` ficam `SEM_DADOS`; a cobertura máxima de Qualidade realizável com os dados atuais é 50% (solidez 25 + ativos 15 + tamanho 10). Em Preço, os dados atuais permitem até 100% (ou 85% sem DY coberto).

### 3.2 Ações — Buffett

Pesos de `GB_CRITERIA_V2` (diferenças em relação a V1 indicadas):

**Qualidade** (pesos somam 100):

| ID | Critério | P | Crít. | Cálculo e pontos de escore |
| --- | --- | ---: | :---: | --- |
| `b_moat` | Moat | 20 | não (era crítico em V1) | Rubrica estruturada 0–100 |
| `b_gestao` | Gestão e alocação de capital | 10 | não | Rubrica 0–100 |
| `b_compreensibilidade` | Compreensibilidade do negócio | 5 | não | Rubrica 0–100 |
| `b_roe` | ROE consistente | 15 | não | Média de ROE em 5 anos; sem série, usa ROE corrente como proxy explícito (`extras.proxy_corrente`). Pontos `(-1→0; 0→0; 0,08→40; 0,12→75; 0,15→100)` |
| `b_roic` | ROIC acima do custo de capital | 15 | sim | Com WACC: `ROIC − WACC` `(-1→0; 0→0; 0,02→60; 0,04→100)`. Sem WACC: ROIC contra limiar explícito de 12% `(-1→0; 0→0; 0,08→40; 0,12→100)`, registrando limitação |
| `b_margens` | Margens operacionais e estabilidade | 10 | não | Margem operacional média de 5 anos (ou proxy corrente): `(-1→0; 0→0; 0,05→40; 0,10→70; 0,15→100)`, menos penalidade `dispersão × 100` se houver dispersão |
| `b_endividamento` | Endividamento sustentável | 10 | não | Banco/seguradora: `NAO_APLICAVEL`. Usa dívida líquida/PL (ou bruta/PL se ausente); se dívida líquida/EBITDA `> 4,0`, eleva o valor para pelo menos `1,5`. Pontos `(0→100; 0,3→100; 0,5→80; 1→40; 1,5→0)` |
| `b_conversao_caixa` | Conversão de lucro em caixa | 5 | não | Banco/seguradora: `NAO_APLICAVEL`. `FCF / lucro líquido` (ou `fcf_lucro_ratio`): `(-1→0; 0→0; 0,5→50; 0,8→100)` |
| `b_crescimento` | Crescimento econômico sustentável | 5 | não | CAGR de receita/LPA: `(-1→0; 0→30; 0,05→70; 0,08→100)` |
| `b_previsibilidade` | Previsibilidade dos resultados | 5 | não | Rubrica `previsibilidade` se presente; senão anos positivos na série `(0→0; 5→50; 8→80; 10→100)` |

**Preço** (pesos somam 100):

| ID | Critério | P | Crít. | Cálculo e pontos de escore |
| --- | --- | ---: | :---: | --- |
| `b_valor_intrinseco` | Valor intrínseco e margem de segurança | 70 | sim | `(valor_intrinseco − preço) / valor_intrinseco`; margem `(-1→0; 0→0; 0,15→50; 0,30→100)`. Em `GB_VALUATION_V1`, o valor intrínseco de ações/BDR é `LPA / 0,12` |
| `b_multiplos_sanidade` | Múltiplos de sanidade | 30 | não | Rubrica `multiplos_sanidade` se presente; senão média disponível dos subescores de P/L `(0→100; 15→100; 20→50; 30→0)` e P/VP `(0→100; 1→100; 1,5→75; 3→0)`. `EV/EBIT` não é usado no cálculo padrão |

Detalhe importante: em `GB_CRITERIA_V2`, `b_moat`, `b_gestao` e `b_compreensibilidade` continuam sem fonte automática e ficam `SEM_DADOS`; mas `b_moat` deixou de ser crítico e o peso foi redistribuído para ROE/ROIC/margens/endividamento. Assim, Buffett pode concluir com cobertura de Qualidade de 50% (ROE + ROIC + margens + endividamento), desde que `b_roic` (crítico) e `b_valor_intrinseco` (crítico) estejam avaliados.

### 3.3 BDR

Aplicam-se os critérios de ações (Graham e Buffett) e, adicionalmente, um overlay:

| ID | Critério | Filosofia | P | Crít. | Fonte no pacote |
| --- | --- | --- | ---: | :---: | --- |
| `bdr_cambio` | Moeda funcional e exposição cambial | Graham | 10 | não | `exposicao_cambial` (rubrica) |
| `bdr_proporcao` | Proporção BDR/ativo subjacente | Graham | 5 | não | `proporcao_bdr` (rubrica) |
| `bdr_jurisdicao` | Jurisdição e ambiente regulatório | Graham | 10 | não | `jurisdicao` (rubrica) |
| `bdr_liquidez` | Liquidez e spread no mercado brasileiro | Graham | 10 | não | `liquidez_bdr` (rubrica) |
| `bdr_governanca` | Governança | Buffett | 10 | não | `governanca_bdr` (rubrica) |
| `bdr_qualidade_info` | Disponibilidade e qualidade da informação | Buffett | 10 | não | `qualidade_informacao` (rubrica) |

O overlay acrescenta critérios aos critérios de ação; a agregação normaliza pelos pesos efetivamente avaliados. Se a companhia subjacente não possui fundamentos (`fundamentos_subjacente is False` ou `pl`, `pvp`, `lpa`, `vpa` e `lucro_liquido` todos ausentes), os critérios de ação são marcados `SEM_DADOS` com motivo `Fundamentos da companhia subjacente indisponíveis.` e o resultado tende a `Inconclusivo`.

### 3.4 ETF

Todos os ETFs recebem o mesmo conjunto de critérios na implementação atual. Note que, no catálogo, os critérios `e_*` estão declarados sob `Filosofia.GRAHAM`, mas `_criterios_por_classe` retorna `criterios_etf` para ambas as filosofias — ou seja, Graham e Buffett recebem a mesma lista de critérios de ETF.

**Qualidade** (100):

| ID | Critério | P | Crít. | Cálculo / bloqueio |
| --- | --- | ---: | :---: | --- |
| `e_ativos_subjacentes` | Qualidade dos ativos subjacentes | 25 | sim | Rubrica 0–100; `SEM_DADOS` sem look-through |
| `e_concentracao` | Concentração e diversificação | 15 | não | Rubrica 0–100; `SEM_DADOS` sem look-through |
| `e_custos` | Custos de administração | 15 | não | Rubrica 0–100 |
| `e_tracking` | Tracking error e difference | 15 | não | Média simples dos valores presentes; `SEM_DADOS` sem look-through |
| `e_liquidez` | Liquidez e spread | 10 | não | Rubrica 0–100 |
| `e_replicacao_custodia` | Replicação, custódia e contraparte | 15 | não | Rubrica 0–100 |
| `e_governanca` | Qualidade das informações e governança | 5 | não | Rubrica 0–100 |

**Preço** (100):

| ID | Critério | P | Crít. | Cálculo / bloqueio |
| --- | --- | ---: | :---: | --- |
| `e_valuation_agregado` | Valuation agregado com margem de segurança | 70 | sim | Margem `(-1→0; 0→0; 0,15→50; 0,30→100)`; exige look-through e `valuation_agregado`; desconto/prêmio ao NAV não é usado como margem |
| `e_sanity_custos` | Sanity check de custos e desvios | 30 | não | Média simples de custos, tracking error e tracking difference disponíveis; não é valuation |

`look_through` precisa ser explicitamente `True`; qualquer outro valor (`True` ausente/`None`/`False`) bloqueia os critérios sujeitos a look-through. Sem look-through e/ou `valuation_agregado`, os dois críticos ficam `SEM_DADOS` e o resultado é `Inconclusivo`.

### 3.5 FII de papel

**Graham** — Qualidade (100): `fp_credito` (25, crítico; média de `credito_qualidade` e `garantias`), `fp_ltv_concentracao` (15; média dos subescores de LTV `(0→100; 0,5→100; 0,8→0)` e concentração `(0→100; 0,25→100; 0,5→40; 1→0)`), `fp_inadimplencia` (20; média de inadimplência `(0→100; 0,05→50; 0,10→0)` e renegociação `(0→100; 0,10→50; 0,25→0)`), `fp_distribuicoes` (20; cobertura de distribuições `(0→100; 0,8→100; 1→50; 1,5→0)`), `fp_alavancagem` (10; `alavancagem` como rubrica ou dívida líquida/PL `(0→100; 0,3→100; 0,5→80; 1→40; 1,5→0)`), `fp_tamanho_liquidez` (10; rubrica).

**Graham** — Preço (100): `fp_nav_margem` (40, crítico; margem sobre NAV ajustado `(-1→0; 0→0; 0,15→50; 0,30→100)`; NAV ajustado `<= 0` reprova), `fp_rendimento` (30; DY `(0→0; 0,03→60; 0,06→100)` somente com cobertura confirmada ou cobertura `<= 1`), `fp_multiplos` (30; média disponível de P/VP `(0→100; 1→100; 1,5→75; 3→0)` e P/FFO `(0→100; 8→100; 12→60; 20→0)`).

**Buffett** — Qualidade (100): `fb_credito` (25, crítico; média de crédito e garantias), `fb_gestao` (15; rubrica `gestao_fii`), `fb_previsibilidade` (20; média de `previsibilidade_fii` e subescore da cobertura de distribuições), `fb_indexadores` (15; média de `indexadores_score` e subescore de concentração), `fb_alavancagem` (10; endividamento), `fb_governanca` (15; `governanca_fii` ou `governanca`).

**Buffett** — Preço (100): `fb_valor_intrinseco` (70, crítico; margem sobre NAV ajustado), `fb_sanity` (30; média de P/VP e P/FFO).

Observação: FII de papel **não** é elegível ao FFO no motor atual. A cobertura de distribuições para papel não presume FFO; usa `ffo_payout`/geração de caixa quando disponível. Na prática, o pipeline não preenche `distribuicoes_cobertura` para papel (ver seção 5).

### 3.6 FII de tijolo

**Graham** — Qualidade (100):

| ID | Critério | P | Crít. | Cálculo |
| --- | --- | ---: | :---: | --- |
| `ft_imoveis` | Qualidade, localização e laudos | 25 | sim | Média disponível de `qualidade_imoveis`, `localizacao` e laudo (`laudo_atual=True` → 100; `False` → 20) |
| `ft_vacancia` | Vacância física e financeira | 15 | não | Vacância `(0→100; 0,05→70; 0,15→30; 0,30→0)` |
| `ft_concentracao` | Concentração por imóvel/região/locatário | 15 | não | Concentração `(0→100; 0,25→100; 0,5→40; 1→0)` |
| `ft_contratos` | Contratos e garantias | 15 | não | Média disponível de `contratos_duracao` e `garantias_contratuais` (rubricas) |
| `ft_cobertura_ffo` | Cobertura e sustentabilidade via FFO | 20 | não | Cobertura de distribuições `(0→100; 0,8→100; 1→50; 1,5→0)` |
| `ft_endividamento` | Endividamento | 10 | não | `alavancagem` ou dívida líquida/PL |

**Graham** — Preço (100): `ft_nav_desconto` (40, crítico; margem sobre NAV ajustado), `ft_p_ffo` (30; P/FFO `(0→100; 8→100; 12→60; 20→0)`), `ft_rendimento_cobertura` (20; DY com cobertura), `ft_sanity_pvp` (10; P/VP `(0→100; 1→100; 1,5→75; 3→0)`).

**Buffett** — Qualidade (100): `fb_ativos_contratos` (25, crítico; média de imóveis/localização/laudo), `fb_vantagem_localizacao` (15; rubrica `localizacao`), `fb_gestao_fii` (15; rubrica `gestao_fii`), `fb_previsibilidade_fii` (15; média de `previsibilidade_fii` e cobertura), `fb_endividamento_fii` (10; endividamento), `fb_rentabilidade_ffo` (10; rubrica `ffo_consistente`), `fb_liquidez_governanca` (10; média de `tamanho_liquidez` e `governanca_fii`/`governanca`).

**Buffett** — Preço (100): `fb_valor_fii` (70, crítico; margem sobre NAV ajustado), `fb_multiplos_fii` (30; média de P/VP e P/FFO).

NAV ajustado de tijolo/híbrido no pipeline: o único haircut derivado automaticamente é o de vacância (`haircut_vacancia = vacância_media`), gerando NAV ajustado parcial quando `vp_cota` e `vacancia_media` existem. Laudo, concentração, garantias e provisões permanecem pendentes salvo preenchimento direto do pacote.

### 3.7 FII híbrido

`_criterios_fii_hibrido` concatena os blocos de papel e de tijolo da mesma filosofia (pesos não são reescalados explicitamente; a agregação normaliza pelos pesos avaliados). Na prática, o híbrido herda simultaneamente:

- os críticos de crédito do papel (`fp_credito`/`fb_credito`) e de NAV do papel (`fp_nav_margem`);
- os críticos imobiliários (`ft_imoveis`/`fb_ativos_contratos`) e de NAV do tijolo (`ft_nav_desconto`/`fb_valor_fii`);
- a cobertura `dividendos/FFO` e o haircut de vacância (habilitados para `tijolo` e `hibrido`).

Como os insumos de crédito e imobiliários não existem no pipeline atual, o híbrido permanece `Inconclusivo`.

### 3.8 FIAGRO

Primeiro passo: normalizar a composição predominante (`composicao_fiagro`) em `recebiveis`, `imobiliario`, `participacoes`, `hibrido` ou `desconhecida`. Reconhecimento por substring no texto normalizado: `recebivel/recebiveis/cri/credito` → recebíveis; `imobiliario/imovel/tijolo` → imobiliário; `participacao/participacoes/equity` → participações; `hibrido/misto/multicategoria` → híbrido.

- **`desconhecida`:** não se presume recebível. Graham marca `fg_credito`, `fg_producao`, `fg_distribuicoes`, `fg_concentracao`, `fg_valuation`, `fg_rendimento` e `fg_sanity` como `SEM_DADOS`; Buffett marca `fb_fg_qualidade`, `fb_fg_gestao`, `fb_fg_previsibilidade`, `fb_fg_riscos`, `fb_fg_alavancagem`, `fb_fg_valor` e `fb_fg_sanity` como `SEM_DADOS`. Resultado: `Inconclusivo`.
- **`imobiliario`:** delega integralmente para os critérios de FII de tijolo (Graham e Buffett), com os pesos de tijolo.
- **`recebiveis`, `participacoes`, `hibrido`:** usa os critérios `fg_*`/`fb_fg_*` do catálogo de FIAGRO.

**Graham — FIAGRO** (pesos somam 100 por dimensão):

| ID | Dimensão | P | Crít. | Cálculo |
| --- | --- | ---: | :---: | --- |
| `fg_credito` | Qualidade | 30 | sim | Média disponível dos componentes conforme composição: `credito_qualidade`, `garantias`, subescore de LTV; em participações, `credito=participacoes_qualidade`, `garantias=governanca_fii/governanca`; em híbrido, inclui também `participacoes_qualidade` |
| `fg_producao` | Qualidade | 20 | não | Recebíveis/híbrido: rubrica `safra_clima_commodities` (em híbrido, média com `participacoes_qualidade`); participações: rubrica `participacoes_qualidade` |
| `fg_distribuicoes` | Qualidade | 20 | não | Cobertura de distribuições |
| `fg_concentracao` | Qualidade | 30 | não | Concentração `(0→100; 0,25→100; 0,5→40; 1→0)` |
| `fg_valuation` | Preço | 50 | sim | Margem sobre NAV ajustado |
| `fg_rendimento` | Preço | 30 | não | DY com cobertura confirmada |
| `fg_sanity` | Preço | 20 | não | Média de P/VP e P/FFO |

**Buffett — FIAGRO**:

| ID | Dimensão | P | Crít. | Cálculo |
| --- | --- | ---: | :---: | --- |
| `fb_fg_qualidade` | Qualidade | 30 | sim | Participações: `participacoes_qualidade`; demais: `credito_qualidade`; híbrido: média de crédito e participações |
| `fb_fg_gestao` | Qualidade | 20 | não | `gestao_fii` ou `gestao` |
| `fb_fg_previsibilidade` | Qualidade | 20 | não | `previsibilidade_fii` e cobertura de distribuições |
| `fb_fg_riscos` | Qualidade | 15 | não | Participações: `participacoes_qualidade`; demais: `safra_clima_commodities`; híbrido: média dos dois |
| `fb_fg_alavancagem` | Qualidade | 15 | não | Endividamento/alavancagem |
| `fb_fg_valor` | Preço | 70 | sim | Margem sobre NAV ajustado |
| `fb_fg_sanity` | Preço | 30 | não | Média de P/VP e P/FFO |

### 3.9 FIINFRA

Não reutiliza automaticamente regras de FII imobiliário nem de FIAGRO. Usa os IDs `fg_*`/`fb_fg_*` do catálogo, mas com mapeamentos próprios:

**Graham**: `fg_credito` (crítico, 30; média de `natureza_ativos` e `concessoes_contratos`), `fg_producao` (20; `regulacao`), `fg_distribuicoes` (20; `geracao_caixa_fiinfra`), `fg_concentracao` (30; `governanca_fii`/`governanca`), `fg_valuation` (crítico, 50; NAV ajustado), `fg_rendimento` (30; DY com cobertura), `fg_sanity` (20; P/VP e P/FFO).

**Buffett**: `fb_fg_qualidade` (crítico, 30; `natureza_ativos`), `fb_fg_gestao` (20; governança), `fb_fg_previsibilidade` (20; `geracao_caixa_fiinfra`), `fb_fg_riscos` (15; `regulacao`), `fb_fg_alavancagem` (15; endividamento), `fb_fg_valor` (crítico, 70; NAV ajustado), `fb_fg_sanity` (30; P/VP e P/FFO).

## 4. Como o pacote de dados é montado

O serviço `AvaliacaoFundamentalService` recebe uma `AnaliseFundamental` (já coletada do Fundamentus/B3/CVM) e chama `dados_de_analise_fundamental`, que converte para `DadosAvaliacao`. Mapeamento efetivo:

| Campo de `DadosAvaliacao` | Origem em `AnaliseFundamental` / derivação |
| --- | --- |
| `ticker`, `data_referencia`, `setor`, `subsetor` | Campos diretos; setor/subsetor podem vir do rótulo de exibição |
| `tipo`, `subtipo` | `classificacao.tipo`/`sub_tipo`, com fallback para o rótulo de exibição (`Tijolo:`, `Papel:`, etc.) |
| `preco` | `cotacao` |
| `pl` | `p_l` (ação: fonte; FII: `cotação / (último dividendo × 12)`; BDR: `cotação / (último dividendo × 4)`) |
| `pvp`, `dy`, `p_ffo` | `metricas.p_vp`, `metricas.dividend_yield`, `metricas.p_ffo` |
| `dy_cobertura_confirmada` | Derivado: `dy >= 0` e `pl > 0` e `dy × pl <= 1` |
| `lpa`, `vpa`, `roe`, `roic` | `lpa`, `vp_cota`, `roe`, `roic` |
| `liquidez_corrente`, `div_bruta_pl`, `div_liquida_pl`, `div_liquida_ebitda` | Campos diretos do adaptador Fundamentus; `div_bruta_pl = dívida bruta / patrimônio` |
| `margem_bruta`, `margem_operacional`, `margem_liquida`, `ebit`, `receita`, `lucro_liquido`, `ev_ebit`, `volume_medio` | Campos diretos |
| `valor_mercado` | `metricas.market_value` ou `cotacao × cotas` |
| `patrimonio`, `cotas` | Campos diretos (FII: B3/CVM com fallback Fundamentus; ação: Fundamentus) |
| `dividendos_12m` | `dividendos_12m_por_cota × cotas` |
| `p_ffo` | `metricas.p_ffo` (Fundamentus: `1 / FFO Yield` ou `cotação / FFO/Cota`) |
| `ffo_12m` | **Sempre `None`** no mapeamento atual |
| `nav_contabil` | `vp_cota` |
| `vacancia` | `vacancia_media` |
| `haircut_vacancia` | `vacancia_media` limitada a `[0,1]` somente para `tijolo` e `hibrido` |
| `qtd_imoveis`, `cap_rate` | Campos diretos (disponíveis, mas não consumidos por nenhum critério atual) |
| `distribuicoes_cobertura` | Tijolo/híbrido: margem `dividendos_ffo_12m`; demais: `metricas.ffo_payout` (geralmente `None`) |
| `valor_intrinseco` | Ações/BDR: `LPA / 0,12` (`GB_VALUATION_V1`); outros: `None` |
| `extras["proxy_corrente"]` | `True` somente para `ACAO`/`BDR` (autoriza proxy de ROE/margem correntes) |
| `extras["classificacao_fonte"]` | Fonte da classificação |

`AvaliacaoFundamentalService.avaliar` ainda aplica, antes do motor:

1. `aplicar_series_historicas`: incorpora séries anuais se existir um `SeriesHistoricasProvider`. No pipeline da GUI o provider não é passado, então a limitação `Fonte de séries históricas anuais indisponível.` é registrada e as séries ficam vazias.
2. `aplicar_qualitativas`: lê rubricas qualitativas válidas de um `QualitativeEvaluationProvider`. O pipeline fornece `JsonQualitativeEvaluationStore`, que lê `<cache>/fundamental-qualitative/<TICKER>.json`; não há, no código, escrito automático desse arquivo. Sem JSON válido/manual, as rubricas ficam `None` e os critérios correspondentes viram `SEM_DADOS`.

Validação de uma avaliação qualitativa (`GB_QUAL_V1`): exige conclusão, ao menos uma evidência com `id_fonte` e fonte/id rastreável, lista de fontes, `data_referencia`, `confianca` entre 0 e 1, `modelo`, `prompt_version` e `valor_rubrica` entre 0 e 100. Avaliação contraditória ou fora da validade (padrão de 365 dias) é descartada; recomendação direta vinda da IA é ignorada. Só o `valor_rubrica` é incorporado aos campos `moat`, `gestao`, `gestao_fii`, `compreensibilidade`, `previsibilidade`, `governanca`, `governanca_fii`.

## 5. Disponibilidade efetiva dos dados no FlowScope

Esta seção separa o que o motor *sabe usar* do que o pipeline de produção *efetivamente preenche* a partir das fontes existentes (Fundamentus, B3, CVM e avisos BDR). Vários critérios existem no domínio e são testáveis com pacotes sintéticos, mas permanecem `SEM_DADOS` com os dados reais atuais.

### 5.1 Campos efetivamente disponíveis

Disponíveis para ações e, quando a fonte os fornecer, também para FIIs/ETFs cuja página do Fundamentus traga o indicador:

- Cotação, mínima/máxima de 52 semanas, cotas/ações emitidas (Fundamentus; preço de fechamento também da B3).
- P/L, P/VP, Dividend Yield, LPA, VPA/VP/Cota, EV/EBIT.
- ROE, ROIC, margem bruta, margem operacional (`Marg. EBIT` ou EBIT/receita), margem líquida.
- Liquidez corrente, dívida bruta, dívida líquida, dívida líquida/patrimônio, dívida líquida/EBIT.
- EBIT, receita, lucro líquido, patrimônio líquido, FFO e receita/rendimentos 12m e 3m (usados nas margens de FII).
- Volume médio de 2 meses, cap rate, vacância média, quantidade de imóveis (FII), dividendos/proventos, identidade e classificação (`tipo`, `subtipo`, setor/subsetor/segmento, gestão).
- Valores derivados no mapeamento: valor de mercado, dividendos 12m totais, P/FFO (via FFO Yield ou FFO/Cota), cobertura do DY por payout (`DY × P/L`), cobertura `dividendos/FFO` 12m de tijolo/híbrido, haircut de vacância, NAV contábil e NAV ajustado parcial de tijolo/híbrido, valor intrínseco `LPA / 0,12`.

### 5.2 Campos ausentes no pipeline atual

Os campos abaixo existem em `DadosAvaliacao` e são consumidos por critérios, mas **não são preenchidos** por `dados_de_analise_fundamental` (permanecem `None`, `()`, vazios ou `False`):

- **Séries históricas anuais:** `serie_lucros_10a`, `serie_dividendos_10a`, `serie_roe_5a`, `serie_margem_operacional_5a`, `serie_receita_10a`, `anos_lucro_positivo_10`, `anos_dividendos_consecutivos`, `cagr_lpa_10a`, `cagr_receita_lpa`, `roe_medio_5a`, `margem_operacional_media_5a`, `margem_operacional_dispersao`, `previsibilidade_anos_positivos`, `fcf_lucro_ratio`. O `SeriesHistoricasProvider` não é ligado na GUI; o `AnaliseFundamental` tem observações datadas, mas elas não são convertidas em séries anuais de demonstrações.
- **Caixa e custo de capital:** `fcf`, `fcf_lucro_ratio`, `wacc` (WACC sempre `None`; Buffett usa o limiar explícito de 12% como proxy e registra limitação).
- **Rubricas qualitativas:** `moat`, `gestao`, `compreensibilidade`, `previsibilidade`, `governanca`, `gestao_fii`, `governanca_fii`, `governanca_bdr` (só via JSON manual/externo em `<cache>/fundamental-qualitative/`).
- **Governança/gestão em rubrica de FII:** `gestao_fii`, `governanca_fii`, `previsibilidade_fii`, `tamanho_liquidez`, `ffo_consistente`, `qualidade_imoveis`, `localizacao`, `laudo_atual`, `contratos_duracao`, `garantias_contratuais`. O nome do gestor/administrador existe em `AnaliseFundamental` para FIIs, mas não é convertido em rubrica.
- **Crédito e carteira de FII/FIAGRO:** `credito_qualidade`, `garantias`, `ltv`, `concentracao`, `inadimplencia`, `renegociacao`, `provisoes_credito`, `haircut_garantia`, `haircut_laudo`, `haircut_concentracao`, `indexadores_score`, `safra_clima_commodities`, `participacoes_qualidade`, `natureza_ativos`, `concessoes_contratos`, `regulacao`, `geracao_caixa_fiinfra`, `alavancagem`. O dicionário `indexadores` é coletado em `AnaliseFundamental`, mas não é mapeado para `indexadores_score`.
- **FFO detalhado:** `ffo_12m`, `ffo_3m` em `DadosAvaliacao` são sempre `None`; `p_ffo` e a cobertura `dividendos/FFO` chegam por caminhos indiretos (métricas e margens).
- **Composição FIAGRO:** `composicao_fiagro` nunca é preenchida pelo mapeamento; `dados.composicao()` retorna sempre `desconhecida` no pipeline atual.
- **ETF:** `look_through`, `qualidade_ativos_subjacentes`, `concentracao_etf`, `custos_administracao`, `tracking_error`, `tracking_difference`, `liquidez_spread_etf`, `replicacao_custodia`, `governanca_etf`, `valuation_agregado`, `desconto_nav_etf`. A identidade/patrimônio do ETF existe em outras partes do app, mas não alimenta esses campos.
- **BDR:** `exposicao_cambial`, `proporcao_bdr`, `jurisdicao`, `governanca_bdr`, `liquidez_bdr`, `qualidade_informacao`, `fundamentos_subjacente` e os fundamentos da companhia subjacente. O adaptador do Fundamentus retorna vazio para BDR (o portal não cobre esses ativos); a análise BDR agrega identidade e dividendos, mas não fundamentos.
- **Bloqueios e evidências de recorrência:** `resultado_recorrente_negativo_2a`, `capacidade_pagamento_obrigacoes`, `incapacidade_honrar_obrigacoes`, `distribuicao_sem_cobertura_confirmada` (em `extras`) e `deterioracao_devedor` (em `extras`).
- **ETFs/FIIs genéricos:** `nav_ajustado` explícito, `haircut_*` além do de vacância, `fcf_recorrente_confirmado`, `dy_cobertura_confirmada` para fundos sem P/L positivo (sem P/L, a cobertura de DY fica `None`).

### 5.3 Consolidação por classe

| Classe | O que os critérios conseguem usar hoje | O que falta → consequência prática |
| --- | --- | --- |
| **Ação** | Cotação, P/L, P/VP, DY (com cobertura por payout), LPA, VPA, ROE, ROIC, liquidez, dívidas, margens, EBIT/receita/lucro, volume, valor de mercado, `LPA/0,12` | Séries de 5–10 anos, FCF, WACC, rubricas qualitativas e dados regulatórios de banco/seguradora. Graham pode concluir com cobertura de 50% (se solidez e margem Graham estiverem presentes); Buffett pode concluir com ROE/ROIC/margens/endividamento + valor intrínseco + múltiplos. Critérios históricos, moat, gestão, compreensibilidade, conversão em caixa, crescimento e previsibilidade ficam `SEM_DADOS`; confiança tende a `MEDIA` |
| **BDR** | Identidade, dividendos, P/L derivado e DY derivado; sem fundamentos da subjacente | Todos os critérios de ação ficam `SEM_DADOS`; todos os campos do overlay estão vazios → `Inconclusivo` nas duas filosofias |
| **ETF** | Identidade/classificação e eventuais campos de exibição; nenhum dos campos de ETF dos critérios é mapeado | `look_through` ausente e `valuation_agregado` ausente bloqueiam os críticos de Qualidade e Preço → `Inconclusivo` nas duas filosofias |
| **FII de papel** | P/VP, P/FFO, DY/cobertura por payout, preço, valor de mercado; NAV contábil sem ajustes; cobertura de distribuições geralmente `None` | Crédito/garantias, LTV, inadimplência, renegociação, concentração, provisões/haircuts de crédito e NAV ajustado. Críticos `fp_credito`/`fb_credito` e `fp_nav_margem`/`fb_valor_intrinseco` ficam `SEM_DADOS` → `Inconclusivo` |
| **FII de tijolo** | P/VP, P/FFO, DY/cobertura, vacância (gera haircut e NAV ajustado parcial), cobertura `dividendos/FFO` 12m, patrimônio/cotas, cap rate/qtd. imóveis (coletados, não usados pelos critérios) | Qualidade/localização/laudo, contratos/garantias, concentração, alavancagem, gestão/governança, FFO consistente. Críticos `ft_imoveis`/`fb_ativos_contratos` ficam `SEM_DADOS` → dimensão Qualidade não conclui → `Inconclusivo`; Preço pode concluir |
| **FII híbrido** | Combinação do disponível em papel e tijolo | Críticos de crédito e imobiliários pendentes → `Inconclusivo` |
| **FIAGRO** | Herda dados de FII quando existirem | `composicao_fiagro` sempre `desconhecida` no pipeline; todos os critérios dependentes de composição ficam `SEM_DADOS` → `Inconclusivo` |
| **FIINFRA** | Nenhum insumo específico de infraestrutura é mapeado | `natureza_ativos`, concessões, regulação, geração de caixa e governança ausentes; críticos `fg_credito`/`fb_fg_qualidade` e `fg_valuation`/`fb_fg_valor` pendentes → `Inconclusivo` |
| **DESCONHECIDO** | Nenhum critério selecionado | Cobertura zero → `Inconclusivo` |

Em resumo, com o conjunto atual de dados encontrados no FlowScope, **ações** são a única classe que consegue produzir recomendação conclusiva em condições normais (graças ao modo quantitativo inicial, aos proxies correntes e ao valuation `LPA/0,12`). BDRs, ETFs, FIIs (papel, tijolo, híbrido), FIAGROs e FIINFRAs permanecem `Inconclusivo` até que as fontes/mapeamentos das lacunas acima sejam implementados — respeitando a regra de que ausência de dado nunca vira aprovação implícita nem reprovação.

## 6. Limitações registradas automaticamente

O resultado inclui limitações declaradas no pacote e derivadas:

- `Avaliação montada a partir dos dados já coletados; lacunas históricas e de crédito permanecem SEM_DADOS.`
- `Fonte de séries históricas anuais indisponível.` (quando não há provider).
- `Valor intrínseco derivado por GB_VALUATION_V1: capitalização do LPA corrente a 12% ao ano, sem crescimento nem FCF.` (ações/BDR com LPA > 0).
- `Modo quantitativo inicial: ROE/margem correntes usados como proxy quando a série de 5 anos está ausente.`
- `Cobertura do DY confirmada por payout corrente (DY x P/L), sem FCF.`
- `NAV ajustado parcial: haircut de vacância igual à vacância média; laudo e concentração permanecem pendentes.`
- Contexto econômico: empresa cíclica, intensiva em capital, banco (critérios regulatórios substituem liquidez corrente/FCF) ou seguradora (solvência/reservas).
- Classe: ETF (desconto/prêmio ao NAV não é margem de segurança), FIAGRO sem composição identificada, FIINFRA sem regras imobiliárias, BDR sem fundamentos da subjacente.
- Buffett com ROIC presente e WACC ausente: `WACC ausente: limiar explícito de ROIC de 12% usado como proxy.`
- Quando a avaliação falha e há observação completa anterior do mesmo dia no histórico fundamental, ela é preservada; falhas por ticker são isoladas.

## 7. Persistência e auditoria

- Cada execução gera um `ResultadoAvaliacao` imutável com ticker, classe/subtipo/setor, data e preço de referência, versões (`criteria_version`, `parameters_version`, `valuation_version`, `engine_version`), hashes de entradas (total, financeiro e qualitativo), entradas normalizadas, fontes, resultados Graham e Buffett (dimensões, critérios com evidência/fórmula/pontos, bloqueios, cobertura, confiança, interpretação e limitações), limitações consolidadas, `execution_id` e `created_at`.
- O histórico é append-only em JSONL por ticker em `<cache>/fundamental-ratings/<TICKER>.jsonl`.
- A causa da mudança entre execuções é classificada como `classificacao`, `criterios`, `dados_financeiros`, `evidencias_qualitativas`, `preco` ou `outra`; múltiplas causas podem coexistir.
- Na tabela de Fundamentos, `Graham` e `Buffett` exibem a recomendação do motor de avaliação configurado com confiança ou motivo curto; a configuração do perfil é interna e não é exibida ao usuário.

## 8. Modalidade Graham/Buffett Simplificados

A modalidade simplificada é independente do motor principal e não altera `GB_PARAMS_V2`, `GB_CRITERIA_V2`, `GB_VALUATION_V1`, `DadosAvaliacao`, o pacote, o codec ou o histórico do motor principal.

### 8.1 Independência e persistência

- Próprios módulos de domínio (`domain/fundamental_simplificado/`), aplicação (`application/fundamental_simplificado/`) e store (`infrastructure/fundamental_simplificado/`).
- Adaptador próprio lê `AnaliseFundamental` sem mutá-la, preservando o pacote original intocado (em especial `ffo_12m = None` no pacote original).
- Histórico append-only em `~/.cache/flowscope/fundamental-ratings-simple/<TICKER>.jsonl`, com schema próprio versionado, escrita atômica, tolerância a linha inválida e compactação apenas explícita.
- Cada resultado registra ticker, classe/subtipo/setor, identificador interno versionado, data/hora e data de referência, preço, entradas/fontes, critérios atômicos com estado/nota/peso/fórmula, aproximações, pendências essenciais, cobertura e pontuação por dimensão, confiança global, recomendação, riscos/bloqueios, limitações, justificativa, `config_fingerprint`, `hash_entradas` e `execution_id`.
- Qualquer mudança de peso, limiar, curva, fórmula, taxa exigida, janela de validade ou regra de risco exige nova versão interna do perfil, sem sobrescrever o histórico anterior.

### 8.2 Pontuação, cobertura e confiança

- Critérios atômicos com pesos explícitos; `NAO_APLICAVEL` sai do denominador; `SEM_DADOS`/`DESATUALIZADO`/`CONFLITANTE` não pontuam e reduzem cobertura; `REPROVADO` entra com nota 0 quando o valor presente é inválido; ausência nunca vira zero.
- Dimensão: `Score = Σ(nota_i × peso_i) / Σ(peso_i)` sobre critérios avaliados/reprovados aplicáveis. Só pontua com cobertura `>= 40%` e ao menos 2 critérios avaliados/reprovados.
- Confiança base pela pior cobertura entre Qualidade e Preço: `>= 80%` alta; `60–79%` média; `40–59%` baixa; `< 40%` insuficiente. Sem dimensão conclusiva, `Inconclusivo`.
- Tetos determinísticos: proxies/derivados materiais, ausência de histórico/qualitativo e dependência de poucos indicadores limitam a confiança a `MEDIA`; pendência essencial de FII de tijolo limita a `MEDIA` e bloqueia `Excelente oportunidade`; data de referência ausente ou com mais de `validade_dias = 365` limita a `BAIXA`.
- Precedência: risco grave confirmado → `Evitar`; pendência essencial impeditiva, dimensão não conclusiva ou confiança insuficiente → `Inconclusivo`; confiança baixa impede recomendação positiva; então matriz própria da filosofia. `Excelente oportunidade` exige confiança alta e ausência de pendência essencial; `Oportunidade` exige confiança no mínimo média.
- Risco grave: patrimônio/NAV contábil `<= 0`; em ação não financeira, dívida líquida/PL `> 1,5` ou dívida líquida/EBITDA `> 4,0`; em FII de tijolo, distribuição sem cobertura por FFO (FFO não positivo com distribuição ou distribuição/FFO `> 1`).

### 8.3 Critérios por classe

- **Graham ações não financeiras — Qualidade:** liquidez corrente 17,5; endividamento 17,5 (prefere dívida líquida/PL, fallback dívida bruta/PL); ROE 12; ROIC 12; margem operacional 6; margem líquida 5; valor de mercado 7,5; volume médio 7,5; EBIT corrente positivo 7,5; lucro corrente positivo 7,5. **Preço:** margem de segurança Graham 45; P/L 25; P/VP 20; DY com cobertura 10.
- **Buffett ações não financeiras — Qualidade:** ROE 25; ROIC 30 (referência simplificada de 12%, sem WACC); margem operacional 20; endividamento 15; condição operacional corrente com EBIT 4, lucro 3 e receita 3. **Preço:** desconto sobre `LPA / taxa_exigida` 70 (`taxa_exigida = 0,12`, proxy de capitalização, não DCF); P/L 20; P/VP 10.
- **FII de tijolo (mesmo scorecard para Graham e Buffett, matrizes independentes) — Qualidade:** vacância 30; cobertura das distribuições pelo FFO 12m bruto 30; porte 7,5; liquidez 7,5; cap rate 7,5; geração operacional (FFO/receita 12m) 7,5; quantidade de imóveis 10. **Preço:** desconto sobre NAV ajustado parcial (haircut de vacância) 40; P/FFO 35; P/VP 15; DY com cobertura 10. Limitações imobiliárias/contratuais obrigatórias limitam a confiança a `MEDIA` e impedem `Excelente oportunidade`.
- **Ações financeiras (bancos/seguradoras):** `Inconclusivo` sem indicadores regulatórios/setoriais essenciais; liquidez corrente e dívida/EBITDA industrial são `NAO_APLICAVEL`.
- **BDR:** `Inconclusivo` sem fundamentos da empresa subjacente; indicadores locais não substituem fundamentos da emissora.
- **FII de papel, FII híbrido sem composição, FIAGRO, FIINFRA, ETF e classe desconhecida:** `Inconclusivo` com pendência essencial explícita, sem reutilizar critérios de ações/tijolo; ETF sem look-through trata custos/liquidez/tracking, se avaliados, como análise do veículo.

### 8.4 Apresentação e coexistência

- A modalidade simplificada é o padrão da tabela e da seção do Mapa Mental: conclusivas exibem `Recomendação · confiança <nível>`; `Inconclusivo · dados insuficientes` ou `Inconclusivo · dados essenciais ausentes`; `N/A` sem avaliação.
- Ordenação extrai o prefixo da recomendação, desempata por confiança (`INSUFICIENTE < BAIXA < MEDIA < ALTA` na crescente) e mantém `Inconclusivo` e `N/A` ao final em ambas as direções. Filtro compara o texto exibido completo.
- Detalhamento e Mapa Mental exibem confiança, cobertura, critérios por estado, aproximações, pendências essenciais, riscos, limitações, data de referência, justificativa e evolução. A interface não exibe o identificador do perfil nem oferece seletor; a escolha é feita apenas nos parâmetros da aplicação.
- Os históricos dos perfis são mantidos separados, sem fallback automático entre eles.

## 9. Verificação em ativos reais do cache local (21/12/2026)

Leitura somente-cache do histórico fundamental disponível, sem simulação de dados e sem gravar novas avaliações:

- **Amostra:** 46 ativos com observação no schema atual — 16 ações (15 ordinárias e uma unit/ação sem subtipo), 11 FIIs de tijolo, 10 FIIs de papel, 2 FIAGROs, 6 ETFs e 1 BDR.
- **Graham:** 6 `Oportunidade`, 5 `Aguardar preço`, 13 `Evitar` e 22 `Inconclusivo` (`dados_essenciais_ausentes`); as conclusivas ficaram com confiança `MEDIA`.
- **Buffett:** 3 `Oportunidade`, 6 `Aguardar preço`, 15 `Evitar` e 22 `Inconclusivo` (`dados_essenciais_ausentes`); as conclusivas ficaram com confiança `MEDIA`.
- **Exemplos conclusivos:** `CMIG3` — Graham `Oportunidade` (Qualidade 82,85; Preço 79,21) e Buffett `Aguardar preço`; `JHSF3` — Buffett `Oportunidade` (Qualidade 99,55; Preço 100, confiança média); `NSLU11` — FII de tijolo `Oportunidade` nas duas filosofias, com limitações imobiliárias obrigatórias; `AGRO3` e `KLBN11` — `Evitar` por risco grave confirmado de endividamento; `BTLG11` — `Evitar` por risco grave de FII de tijolo (distribuição sem cobertura por FFO).
- **Inconclusivos e lacunas:** os 22 ativos inconclusivos em cada filosofia concentram-se em BDR sem fundamentos da subjacente, FII de papel sem crédito/garantias/LTV/inadimplência, FIAGRO sem composição predominante, ETF sem look-through e subtipos financeiros/desconhecidos sem indicadores regulatórios. Permanecem lacunas estruturais: séries históricas anuais de ações, dados qualitativos, crédito/contratos/laudos de FIIs, composição de FIAGRO/FIINFRA e fundamentos de BDR. Nenhum dado ausente foi convertido em nota zero ou aprovação implícita.

## 10. Parametrização do perfil de avaliação

O perfil de avaliação fundamentalista é um parâmetro interno da aplicação, lido de `~/.flowscope/config.json` no campo `fundamental_profile`; o valor padrão seleciona a modalidade simplificada versionada. O identificador é um detalhe de configuração/auditoria, não um conceito exibido na interface: a sub-aba Mapa Mental, a tabela de Fundamentos e os detalhamentos não mostram o perfil nem oferecem seletor ao usuário final.

- **Padrão:** o perfil simplificado é usado quando o campo está ausente, vazio ou inválido; a aplicação não faz fallback automático para outro perfil durante a mesma execução.
- **Alteração:** para usar o perfil alternativo versionado, altere o campo em `config.json` antes de iniciar a aplicação; valores são normalizados sem diferenciar maiúsculas/minúsculas. Identificadores desconhecidos voltam ao padrão simplificado.
- **Históricos e parâmetros:** cada perfil mantém histórico e parâmetros próprios; executar novamente o perfil simplificado não altera resultados, parâmetros ou histórico do motor principal.
- **Exibição:** recomendação, confiança, cobertura, aproximações, limitações e evolução continuam visíveis; apenas o identificador interno do perfil e a seleção de perfil ficam restritos à configuração da aplicação.
- **Integração do Mapa Mental:** o provedor de avaliações do perfil configurado é ligado antes da construção da sub-aba (ou resolvido sob demanda no composition root), garantindo a seção determinística já na primeira carga de um ticker com avaliação persistida; ao término de novas avaliações, a seção do ticker atual é recarregada automaticamente, sem exigir troca de ticker nem recriação da aba. O nó `Análise fundamentalista` com as folhas `Graham` e `Buffett` é posicionado após o nó `Análise SWOT`.
