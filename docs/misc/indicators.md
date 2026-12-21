# Indicadores Calculados pelo FlowScopeBR

## Categoria: Preço

### Range (Amplitude)
- **ID:** `range`
- **Descrição:** Amplitude absoluta da oscilação do ativo no pregão.
- **Fórmula:** `Máxima − Mínima`
- **Aplicabilidade:** Mede a volatilidade intradiária do ativo. Valores elevados indicam maior dispersão de preços.

### Range Percentual
- **ID:** `range_percentual`
- **Descrição:** Amplitude do dia normalizada pelo preço médio.
- **Fórmula:** `Range / PreçoMédio`
- **Aplicabilidade:** Permite comparar a volatilidade entre ativos de diferentes patamares de preço. Útil para rankear volatilidade relativa.

### Typical Price (Preço Típico)
- **ID:** `typical_price`
- **Descrição:** Média simples dos preços máximo, mínimo e fechamento.
- **Fórmula:** `(Máxima + Mínima + Fechamento) / 3`
- **Aplicabilidade:** Referência de preço de equilíbrio do pregão. Usado como proxy do preço médio negociado em análises sintéticas.

### Median Price (Preço Mediano)
- **ID:** `median_price`
- **Descrição:** Ponto médio da faixa de preços do dia.
- **Fórmula:** `(Máxima + Mínima) / 2`
- **Aplicabilidade:** Medida de tendência central do intervalo de preços, ignorando o viés do fechamento.

### Weighted Close (Fechamento Ponderado)
- **ID:** `weighted_close`
- **Descrição:** Média que atribui peso duplo ao preço de fechamento.
- **Fórmula:** `(Máxima + Mínima + 2 × Fechamento) / 4`
- **Aplicabilidade:** Suaviza o fechamento contra os extremos do dia. Útil para identificar viés de fechamento em relação à faixa de negociação.

---

## Categoria: Fluxo Financeiro

### CLV — Close Location Value
- **ID:** `clv`
- **Descrição:** Posição do fechamento dentro da faixa de preços do dia, variando de −1 a +1.
- **Fórmula:** `((Fechamento − Mínima) − (Máxima − Fechamento)) / (Máxima − Mínima)`
- **Aplicabilidade:** −1 indica fechamento no pior preço do dia (pressão vendedora máxima); +1 indica fechamento no melhor preço (pressão compradora máxima). Revela direcionalidade intradiária.

### Money Flow Multiplier (Multiplicador de Fluxo Financeiro)
- **ID:** `money_flow_multiplier`
- **Descrição:** Aliás do CLV. Mesmo cálculo e interpretação.
- **Fórmula:** Idêntica ao CLV.
- **Aplicabilidade:** Usado como insumo para o cálculo do Money Flow Volume. Nomenclatura语义 para análise de fluxo de ordens.

### Buying Pressure (Pressão Compradora)
- **ID:** `buying_pressure`
- **Descrição:** Fração do range que representa o movimento comprador (do piso até o fechamento).
- **Fórmula:** `(Fechamento − Mínima) / (Máxima − Mínima)`
- **Aplicabilidade:** Varia de 0 a 1. Próximo de 1 indica que o fechamento ocorreu próximo à máxima, sugerindo dominância compradora ao longo do dia.

### Selling Pressure (Pressão Vendedora)
- **ID:** `selling_pressure`
- **Descrição:** Fração do range que representa o movimento vendedor (do fechamento até o teto).
- **Fórmula:** `(Máxima − Fechamento) / (Máxima − Mínima)`
- **Aplicabilidade:** Complementar à Buying Pressure (soma = 1). Próximo de 1 indica fechamento próximo à mínima, sugerindo dominância vendedora.

### Money Flow Volume (Volume de Fluxo Financeiro)
- **ID:** `money_flow_volume`
- **Descrição:** Volume financeiro acumulado ponderado pelo sinal do Money Flow Multiplier.
- **Fórmula:** `Σ(MFM × VolumeFinanceiro)` para todos os dias do período.
- **Aplicabilidade:** Valor positivo indica fluxo líquido comprador no período; negativo indica fluxo líquido vendedor. Útil para identificar acúmulo ou distribuição.

### Daily Money Flow (Fluxo Financeiro Diário)
- **ID:** `daily_money_flow`
- **Descrição:** Fluxo financeiro diário ponderado pelo sinal do CLV.
- **Fórmula:** `CLV × VolumeFinanceiro` por data.
- **Dependência:** Depende do indicador `clv`.
- **Aplicabilidade:** Diferente do Money Flow Volume (que acumula), este é calculado por data. Valor positivo indica fluxo comprador líquido naquele pregão; negativo indica fluxo vendedor. É o indicador principal do painel Fluxo Financeiro (sub-aba "Análise do Ticker"), onde aparece em milhões de reais no card de classificação ao lado do score normalizado. Também utilizado como traço horizontal no gráfico de evolução da dominância.

### Dominance Score (Score de Dominância)
- **ID:** `dominance_score`
- **Descrição:** Combina direção do fechamento (CLV) com a convicção do movimento (Daily Efficiency).
- **Fórmula:** `CLV × DailyEfficiency` por data.
- **Dependências:** Depende dos indicadores `clv` e `daily_efficiency`.
- **Aplicabilidade:** Valores positivos altos indicam forte dominância compradora com alta convicção; valores negativos baixos indicam forte dominância vendedora. Valores próximos de zero sugerem indecisão ou movimento lateral, independentemente da direção do CLV.

---

## Categoria: Tamanho de Negócios

### Average Trade Size (Ticket Médio em Quantidade)
- **ID:** `average_trade_size`
- **Descrição:** Quantidade média de instrumentos por negócio.
- **Fórmula:** `QuantidadeTotal / NúmeroDeNegócios`
- **Aplicabilidade:** Valores elevados sugerem participação institucional (grandes blocos). Valores baixos sugerem predominância de investidores de varejo.

### Average Financial Ticket (Ticket Médio Financeiro)
- **ID:** `average_financial_ticket`
- **Descrição:** Valor financeiro médio por negócio.
- **Fórmula:** `VolumeFinanceiro / NúmeroDeNegócios`
- **Aplicabilidade:** Similar ao ticket médio em quantidade, mas em termos monetários. Auxilia na detecção de fluxo institucional vs. varejo.

---

## Categoria: Volume

### VWAP — Volume-Weighted Average Price
- **ID:** `vwap`
- **Descrição:** Preço médio ponderado pelo volume de instrumentos negociados no período.
- **Fórmula:** `Σ(PreçoMédio × Quantidade) / Σ(Quantidade)`
- **Aplicabilidade:** Referência de preço justo (fair value) do período. Utilizado como linha de suporte/resistência dinâmica. Desvios do VWAP indicam regiões de sobrecompra/sobrevenda intradiária.

### VWAP Distance (Desvio do VWAP)
- **ID:** `vwap_distance`
- **Descrição:** Desvio percentual do último preço negociado em relação ao VWAP diário (TradAvrgPric).
- **Fórmula:** `(LastPric − TradAvrgPric) / TradAvrgPric`
- **Dependência:** Depende do indicador `vwap` (utiliza o `daily_vwap` de cada data como denominador).
- **Aplicabilidade:** Mede se o fechamento de cada dia ocorreu acima (valor positivo) ou abaixo (valor negativo) do preço médio ponderado negociado naquele dia. Valores positivos indicam viés comprador no fechamento; negativos, viés vendedor. Útil como coordenada Y no gráfico de quadrantes e para identificar distorções de preço relativas ao valor justo do dia.

### Volume Profile (Perfil de Volume)
- **ID:** `volume_profile`
- **Descrição:** Distribuição do volume financeiro em buckets de preço (tick a tick) entre mínima e máxima do ativo.
- **Fórmula:** Volume financeiro distribuído uniformemente em faixas de preço de tamanho igual ao tick size (R$ 0,01).
- **Aplicabilidade:** Visualizado como gráfico de violino. Revela regiões de maior concentração de volume (alta liquidez) e gaps de preço com baixa atividade.

### Top Tickers (Principais Ativos)
- **ID:** `top_tickers`
- **Descrição:** Seleciona os N ativos com maior volume financeiro acumulado no período.
- **Fórmula:** Agregação de `NtlFinVol` por ticker, ordenação decrescente, filtro dos N primeiros (padrão = 15).
- **Aplicabilidade:** Utilizado como filtro padrão de tickers para análise quando nenhuma lista é fornecida. Foca a análise nos ativos mais líquidos.

---

## Categoria: Eficiência

### Daily Efficiency (Eficiência Diária)
- **ID:** `daily_efficiency`
- **Descrição:** Mede quanto do range do dia foi convertido em deslocamento líquido de preço (do preço médio ao fechamento).
- **Fórmula:** `|Fechamento − PreçoMédio| / Range`
- **Aplicabilidade:** Próximo de 0 indica um dia lateral (price oscillates but returns). Próximo de 1 indica um dia direcional forte (todo o range foi usado para movimento líquido). Útil para identificar convicção direcional.

---

## Categoria: Densidade

### Financial Density (Densidade Financeira)
- **ID:** `financial_density`
- **Descrição:** Volume financeiro negociado por unidade de variação de preço.
- **Fórmula:** `VolumeFinanceiro / Range`
- **Aplicabilidade:** Quanto maior o valor, mais intensa foi a atividade financeira em relação à oscilação de preço. Picos indicam alta liquidez concentrada em pequenas faixas de preço.

### Trade Density (Densidade de Negócios)
- **ID:** `trade_density`
- **Descrição:** Número de negócios realizados por unidade de variação de preço.
- **Fórmula:** `QuantidadeDeNegócios / Range`
- **Aplicabilidade:** Indica a intensidade de negociação (fragmentação). Valores altos sugerem grande número de ordens em faixas estreitas de preço, típico de momentos de indecisão ou microestrutura ativa.

### Volume Density (Densidade de Volume)
- **ID:** `volume_density`
- **Descrição:** Quantidade de instrumentos negociados por unidade de variação de preço.
- **Fórmula:** `QuantidadeDeInstrumentos / Range`
- **Aplicabilidade:** Mede a concentração de volume em relação à oscilação. Complementa a densidade financeira, mas em termos de quantidade de ativos (livre do efeito preço).

---

## Categoria: Performance

### Retorno Acumulado
- **ID:** `retorno_acumulado`
- **Descrição:** Variação percentual do ativo entre a primeira e a última observação do período.
- **Fórmula:** `(PreçoFinal / PreçoInicial − 1) × 100`
- **Aplicabilidade:** Base da sub-aba Performance. Para IFIX e IDIV compara o retorno total, com proventos reinvestidos; para o IBOV compara o retorno de preço. O sistema não ajusta preços para split, grupamento, desdobramento ou bonificação e sinaliza possível distorção no hover.

### Excesso de Retorno
- **ID:** `excesso_retorno`
- **Descrição:** Diferença, em pontos percentuais, entre o retorno do ativo e o retorno do índice de referência no mesmo período.
- **Fórmula:** `RetornoAtivo − RetornoBenchmark`
- **Aplicabilidade:** Valores positivos indicam desempenho acima do benchmark; negativos, abaixo. O benchmark pode ser IBOV, IDIV ou IFIX, conforme o tipo dos ativos selecionados.

---

## Categoria: Correlação e Cointegração

### Correlação dos Retornos
- **ID:** `correlacao_retornos`
- **Descrição:** Correlação assinada entre os retornos alinhados de dois ativos, entre observações consecutivas.
- **Fórmula:** Coeficiente de correlação de Pearson (−1 a +1).
- **Aplicabilidade:** Na Rede de Correlação, define a cor da aresta em escala divergente. Exige ao menos 30 observações alinhadas.

### Cointegração do Spread
- **ID:** `cointegração_spread`
- **Descrição:** Indício de relação de equilíbrio de longo prazo entre dois ativos pelo teste de Engle-Granger com ADF e defasagem escolhida por BIC.
- **Aplicabilidade:** Na Rede de Correlação, define o estilo/espessura da aresta (sólida e grossa quando cointegrado). Exige ao menos 40 observações alinhadas; o resultado é direcional e exploratório sob amostragem irregular.

### Meia-vida de Reversão do Spread
- **ID:** `meia_vida_spread`
- **Descrição:** Tempo estimado para o spread voltar à metade do desvio de equilíbrio.
- **Aplicabilidade:** Exibida no detalhe dos pares cointegrados; indica a velocidade de reversão à média.

### Comunidades, Centralidade e Modularidade
- **ID:** `comunidades_rede`, `centralidade`, `modularidade`
- **Descrição:** Agrupamentos de ativos com comportamento semelhante e importância relativa de cada nó na rede.
- **Aplicabilidade:** Na Rede de Correlação, a cor do nó identifica a comunidade, o tamanho representa a centralidade (grau) e a modularidade avalia a separação dos grupos.

---

## Categoria: Fundamentalista

Métricas usadas na tabela de Fundamentos (aba "Análise Geral") e na sub-aba Fundamentos de Evolução (aba "Análise do Ticker"). Os valores são calculados com precisão decimal completa e arredondados somente na apresentação; `N/A` indica ausência do dado.

### Valor de Mercado
- **ID:** `market_value`
- **Descrição:** Valor de mercado do ativo.
- **Fórmula:** `Cotação × Nº de cotas/ações emitidas`
- **Aplicabilidade:** Base para o Dividend Yield, o FFO Yield e o P/FFO; dimensiona o ativo.

### Preço Típico (52 semanas)
- **ID:** `preco_tipico`
- **Descrição:** Referência de preço médio de 52 semanas.
- **Fórmula:** `(Máxima 52s + Mínima 52s + Cotação) / 3`
- **Aplicabilidade:** Referência para o P / PT e para identificar prêmio/desconto da cotação frente ao histórico.

### P / PT (Cotação sobre Preço Típico)
- **ID:** `p_pt`
- **Descrição:** Desconto (negativo) ou prêmio (positivo) da cotação frente ao Preço Típico.
- **Fórmula:** `(Cotação − Preço Típico) / Preço Típico`

### P/L (Preço/Lucro)
- **ID:** `p_l`
- **Descrição:** Quantos anos de lucro (ou dividendo) são necessários para recuperar o preço.
- **Fórmula:** ações — valor reportado pela fonte; FIIs — `Cotação / (Último dividendo × 12)`; BDRs — `Cotação / (Último dividendo × 4)`.
- **Aplicabilidade:** No FII o dividendo mensal é anualizado (× 12) para expressar anos, como no P/L de uma ação; no BDR, o dividendo trimestral é anualizado (× 4).

### P/VP (Preço/Valor Patrimonial)
- **ID:** `p_vp`
- **Descrição:** Relação entre o valor de mercado e o patrimônio líquido.
- **Fórmula:** `Valor de Mercado / Patrimônio Líquido`
- **Aplicabilidade:** Abaixo de 1 indica cota negociando abaixo do patrimônio.

### Dividend Yield
- **ID:** `dividend_yield`
- **Descrição:** Rendimento dos dividendos acumulados em 12 meses sobre o valor de mercado.
- **Fórmula:** `Dividendos (12m) / Valor de Mercado`

### Último Dividendo e Tendência
- **ID:** `ultimo_dividendo`, `dividendo_anterior`, `tendencia_dividendo`
- **Descrição:** Último dividendo (tipo Rendimento), o anterior e a tendência entre eles.
- **Fórmula:** `(Último − Anterior) / Anterior`
- **Aplicabilidade:** Faixas: Forte Alta (≥ +5%), Leve Alta (> 0), Estável (= 0), Leve Queda (≥ −5%) e Forte Queda (< −5%). Sem dividendo anterior a tendência é `N/A`.

### FFO/Receita (12m e 3m)
- **ID:** `ffo_receita_12m`, `ffo_receita_3m`
- **Descrição:** Fração da receita convertida em caixa operacional (FFO).
- **Fórmula:** `FFO / Receita`
- **Aplicabilidade:** Receita ou FFO negativos exibem texto de motivo em vez de número; insumo ausente ou receita zero exibem `N/A`.

### Dividendos/Receita (12m e 3m)
- **ID:** `dividendos_receita_12m`, `dividendos_receita_3m`
- **Descrição:** Fração da receita destinada a dividendos.
- **Fórmula:** `Dividendos / Receita`

### Dividendos/FFO (12m e 3m)
- **ID:** `dividendos_ffo_12m`, `dividendos_ffo_3m`
- **Descrição:** Quanto do caixa operacional é consumido pelos dividendos.
- **Fórmula:** `Dividendos / FFO`
- **Aplicabilidade:** Abaixo de 100% o FFO cobre os dividendos; acima de 100% os dividendos superam o FFO; negativo indica FFO negativo no período.

### FFO Trend
- **ID:** `ffo_trend`
- **Descrição:** Tendência do FFO/Receita comparando a janela de 3 meses com a de 12 meses.
- **Fórmula:** `FFO/Receita (3m) − FFO/Receita (12m)`
- **Aplicabilidade:** Faixas em pontos percentuais: Forte Alta (≥ +20 p.p.), Leve Alta (≥ +5 p.p.), Estável, Leve Queda (≥ −20 p.p.) e Forte Queda (< −20 p.p.).

### FFO Yield
- **ID:** `ffo_yield`
- **Descrição:** Rendimento do caixa operacional sobre o valor de mercado.
- **Fórmula:** `FFO (12m) / Valor de Mercado`

### P/FFO
- **ID:** `p_ffo`
- **Descrição:** Múltiplo do caixa operacional sobre o valor de mercado.
- **Fórmula:** `Valor de Mercado / FFO (12m)`

### FFO Momentum
- **ID:** `ffo_momentum`
- **Descrição:** Variação do FFO recente anualizado frente ao FFO de 12 meses.
- **Fórmula:** `(FFO (3m) × 4) / FFO (12m) − 1`

### Shorts% (Short Interest sobre o free float)
- **ID:** `shorts_pct`
- **Descrição:** Fração do *free float* (ações em circulação) que está alugada e ainda não foi devolvida; mede a magnitude relativa da aposta baixista.
- **Fórmula:** `Ações Alugadas / Free Float`
- **Aplicabilidade:** O *free float* vem do CVM FRE (`Quantidade_Total_Acoes_Circulacao`); na sua ausência, o denominador é o total emitido (ações/cotas) e, para FIIs, o total de cotas. Insumo ausente ou denominador zero exibem `N/A`; apresentado em percentual com uma casa decimal. Também é exibido como série temporal na sub-aba Fundamentos de Evolução (aba "Análise do Ticker").

### Volume de Shorts
- **ID:** `volume_shorts`
- **Descrição:** Classificação qualitativa da magnitude do Shorts%.
- **Fórmula:** Classificação categórica do `Shorts%` (ver tabela em Classificações Qualitativas).
- **Aplicabilidade:** `Inexistente` para `0%` ou `N/A`; `Muito Baixo` (< 1%); `Baixo` (< 3%); `Alto` (≤ 10%); `Muito Alto` (> 10%).

### Fechamento Shorts (SIR — Short Interest Ratio)
- **ID:** `sir`
- **Descrição:** Número de dias necessários para que os vendedores a descoberto recomprem as ações alugadas ao volume médio diário de negociação; mede a dificuldade operacional de fechamento.
- **Fórmula:** `Ações Alugadas / Volume Médio Diário de Negociação`
- **Aplicabilidade:** O volume médio é a média do `fin_instr_qty` dos dias disponíveis em memória. Sem dias, volume médio zero ou ações alugadas ausentes exibem `N/A`; apresentado em dias, com uma casa decimal e sufixo `d` (ex.: `5,0d`).

### Risco Fechamento
- **ID:** `risco_fechamento`
- **Descrição:** Classificação qualitativa da dificuldade de fechamento (risco de *short squeeze*).
- **Fórmula:** Classificação categórica do `SIR` (ver tabela em Classificações Qualitativas).
- **Aplicabilidade:** `Inexistente` para `0` ou `N/A`; `Muito Baixo` (< 2); `Baixo` (< 4); `Alto` (≤ 5); `Muito Alto` (> 5).

### Classes de Cotistas e de Patrimônio
- **ID:** `classe_cotistas`, `classe_patrimonio`
- **Descrição:** Classificação determinística do nº de cotistas/acionistas e do tamanho do patrimônio.
- **Aplicabilidade:** Cotistas: Micro (≤ 250), Muito Pequeno (≤ 1.000), Pequeno (≤ 5.000), Médio (≤ 35.000), Grande (≤ 65.000), Muito Grande (≤ 100.000) e Gigante (> 100.000). Patrimônio: Micro (< R$ 50 mi), Pequeno (≤ R$ 100 mi), Médio (≤ R$ 250 mi), Grande (≤ R$ 500 mi), Muito Grande (≤ R$ 1 bi) e Gigante (> R$ 1 bi).

---

## Contexto do Chat com I.A.

O chat não calcula indicadores novos: ele expõe o estado local já em cache como uma **árvore de conhecimento navegável** que a LLM percorre por operações antes de responder. A árvore é montada estritamente a partir do cache local — não resume, não extrai texto, não baixa e não consulta a B3/CVM — e cada informação é resolvida por um caminho canônico. A aba "Chat AI" mantém a árvore, o manifesto e a sessão em memória e recebe os dados pela `LLMPort`.

### Ramos da árvore
- **`/flowscope`** — conhecimento do próprio aplicativo: `meta/<chave>` (apresentação, licença, versão, data de release e repositório), `abas/<aba>` e `abas/<aba>/subabas/<sub>` (os textos de orientação das sub-abas) e `indicadores/<indicador>` (quando curados). Ramos internos sem itens são omitidos.
- **`/fundamentos`** — `tickers`, `campos` e `valores/<ticker>` (uma linha por ticker da watchlist completa), a partir da tabela da sub-aba "Fundamentos".
- **`/documentos`** — por ticker, `indice` e, por chave estável, as folhas `curto`, `longo` e `texto`.
- **`/guidance`** — por ticker, `indice` e as folhas por ano/mês, com o guidance de distribuição dos Relatórios Gerenciais avaliados.
- **`/direitos-obrigacoes`** — `data-referencia`, `obrigacoes` e `direitos` → `titulos/<tipo>/<id>/{geral,adicionais,ltv,documentos}`, `agregado/resumo` e `sem-fonte`, montados exclusivamente do cache por ticker.
- **`/noticias`** — `grupos` (as quatro categorias), `indice` por grupo e, por chave curta, as folhas `titulo`, `resumo` e `texto`.

### Operações de navegação
- **`listar(caminho)`** — filhos imediatos (nome + metadado curto).
- **`obter(caminho, offset, limite)`** — conteúdo do nó; textos longos são paginados, com o indicador `continua`.
- **`contar(caminho)`** — número de nós da subárvore (aceita um `*` final como coringa).
- **`existe(caminho)`** — booleano.
- **`buscar(caminho, regex, em=[...], max)`** — busca determinística por campos, com timeout de regex e limite de resultados.
- **`buscar_semantico(caminho, consulta, max)`** — busca por similaridade; sem índice vetorial responde `indice_indisponivel` e o chat segue na busca determinística (evolução futura `llm-chat-rag`).
- **`resetar_navegacao()`** — descarta a navegação acumulada e o foco.

O ticker referido é inferido pela LLM a partir da pergunta (não há seletor de escopo na interface), que pede esclarecimento quando a pergunta for ambígua quanto ao ativo.

### Documentos em cache
- **Resumos:** os `short_summary` (até 450 caracteres) e `long_summary` (até 2.000 caracteres) da sub-aba "Documentos", lidos do `JsonDocumentSummaryStore`; o índice traz só uma prévia e o conteúdo completo é obtido pelas folhas `curto`/`longo`.
- **Texto integral:** lido do cache de textos apenas para os alvos pedidos, em páginas de `obter`.
- **Preparação sob demanda:** fora da árvore, quando o texto ou o resumo não estão em cache, são preparados reutilizando a extração de HTML/PDF e o `ResumirDocumentoUseCase`.

### Notícias e informações regulatórias em cache
- **Categorias de topo:** "Censuras Públicas", "Condições Excepcionais" e "Programas de Aquisição de Ações" (RFC-004) e "Geral" (notícias do Plantão B3).
- **Recuperabilidade:** apenas itens com resumo ou texto já em cache viram nós da árvore; itens pendentes de extração ou de resumo são omitidos em silêncio, e um apontador da "Geral" cujo documento vinculado (CVM RAD/FNET) não foi baixado não é considerado recuperável.
- **Índice compacto:** cada grupo expõe uma linha por item com data, tipo, título e uma chave curta estável (`n<sha1[:10]>`), sem o corpo da notícia.
- **Resumos e texto:** o resumo longo (com fallback para o curto) é exposto por nó e o texto integral, quando disponível, é paginado.
- **Leitura sem rede:** a fonte lê somente o índice de metadados (`noticias/index.json`) e o cache local, sem consultar a B3 nem extrair conteúdo sob demanda; a listagem e o download ocorrem apenas no botão "Atualizar".

### Orçamento de contexto
- **Manifesto:** teto de 4.000 tokens; ao exceder, degrada para "só chaves" e, no limite, trunca.
- **Histórico:** até 10 mensagens e 8.000 caracteres, descartando os turnos mais antigos.
- **Loop de navegação:** até 10 ciclos e até 8 operações por turno, com cota acumulada de navegação de 32.000 tokens e teto de 64.000 tokens por turno (acima disso, o FlowScopeBR pede autorização de custo).
- **Página de conteúdo pesado:** 12.000 caracteres por leitura de `obter`.

---

## Classificações Qualitativas

Rótulos derivados dos indicadores para uso nos painéis e no card de classificação.

### Dominância (por CLV)
| Faixa de CLV | Classificação |
|---|---|
| < −0,70 | Venda Muito Forte |
| −0,70 a −0,40 | Venda Forte |
| −0,40 a −0,15 | Venda Moderada |
| −0,15 a +0,15 | Equilíbrio |
| +0,15 a +0,40 | Compra Moderada |
| +0,40 a +0,70 | Compra Forte |
| ≥ +0,70 | Compra Muito Forte |

### Convicção (por Eficiência Diária)
| Faixa de Eficiência | Classificação |
|---|---|
| < 0,20 | Muito Baixa |
| 0,20 a 0,40 | Baixa |
| 0,40 a 0,60 | Moderada |
| 0,60 a 0,80 | Alta |
| ≥ 0,80 | Muito Alta |

### Fluxo Financeiro (por Score normalizado)
| Faixa de Score | Classificação |
|---|---|
| < −0,15 | Fluxo Muito Forte (Vendedor) |
| −0,15 a −0,08 | Fluxo Forte (Vendedor) |
| −0,08 a −0,03 | Fluxo Moderado (Vendedor) |
| −0,03 a −0,01 | Fluxo Fraco (Vendedor) |
| −0,01 a +0,01 | Neutro |
| +0,01 a +0,03 | Fluxo Fraco (Comprador) |
| +0,03 a +0,08 | Fluxo Moderado (Comprador) |
| +0,08 a +0,15 | Fluxo Forte (Comprador) |
| ≥ +0,15 | Fluxo Muito Forte (Comprador) |

### Volume de Shorts (por Shorts%)
| Faixa de Shorts% | Classificação |
|---|---|
| 0% ou N/A | Inexistente |
| > 0% e < 1% | Muito Baixo |
| ≥ 1% e < 3% | Baixo |
| ≥ 3% e ≤ 10% | Alto |
| > 10% | Muito Alto |

### Risco Fechamento (por SIR)
| Faixa de SIR | Classificação |
|---|---|
| 0 ou N/A | Inexistente |
| > 0 e < 2 | Muito Baixo |
| ≥ 2 e < 4 | Baixo |
| ≥ 4 e ≤ 5 | Alto |
| > 5 | Muito Alto |

---

## Campos do CSV de Pregão (B3 — TradeInformationConsolidated)

| Coluna no CSV | Campo no `TradeDay` | Tipo | Descrição |
|---|---|---|---|
| `RptDt` | `date` | `date` | Data do pregão (formato ISO ou brasileiro) |
| `TckrSymb` | `ticker` | `Ticker` | Código de negociação do ativo (ticker) |
| `SgmtNm` | `segment` | `str` | Nome do segmento de listagem (ex.: CASH). Usado como filtro nos dados |
| `MinPric` | `min_price` | `Price` | Menor preço negociado no dia |
| `MaxPric` | `max_price` | `Price` | Maior preço negociado no dia |
| `TradAvrgPric` | `avg_price` | `Price` | Preço médio ponderado dos negócios realizados |
| `LastPric` | `last_price` | `Price` | Último preço negociado (fechamento) |
| `TradQty` | `trades_qty` | `Volume` | Quantidade total de negócios realizados no dia |
| `NtlFinVol` | `fin_vol` | `Decimal` | Volume financeiro total negociado (R$) |
| `FinInstrmQty` | `fin_instr_qty` | `int` | Quantidade total de instrumentos negociados |


## Análise fundamentalista Graham e Buffett

O motor determinístico avalia cada ativo separadamente sob as filosofias de Benjamin Graham e Warren Buffett, sem média entre filosofias nem pontuação combinada. Cada filosofia possui dimensões independentes de **Qualidade** e **Preço** (0–100), classificadas como `Excelente` (>= 90), `Muito bom` (>= 75), `Bom` (>= 60), `Fraco` (>= 40) e `Muito fraco` (< 40).

- **Recomendações padronizadas:** `Excelente oportunidade`, `Oportunidade`, `Aguardar preço`, `Evitar` e `Inconclusivo`. Graham exige Qualidade >= 60 (com Preço >= 90 para Qualidade entre 60 e 74); Buffett exige Qualidade >= 75; `Excelente oportunidade` exige Qualidade e Preço >= 90 nas duas filosofias.
- **Critérios e estados:** cada critério é `AVALIADO`, `REPROVADO`, `NAO_APLICAVEL` (com justificativa e fora do denominador), `SEM_DADOS`, `DESATUALIZADO` ou `CONFLITANTE`. Em `GB_PARAMS_V2`, a cobertura ponderada mínima para recomendação é 50% (`GB_PARAMS_V1` mantém 75%) e todos os critérios críticos aplicáveis precisam estar avaliados. Cobertura `>= 75%` gera `confianca = ALTA`; entre 50% e 75%, `MEDIA`; sem dimensão conclusiva, `INDETERMINADA`. Abaixo do mínimo ou com crítico pendente a dimensão fica inconclusiva e a recomendação é `Inconclusivo`, nunca `Evitar` por ausência de dado.
- **Modo quantitativo inicial:** `GB_CRITERIA_V2` rebalanceia os pesos Buffett de ações (moat não crítico) e usa proxies explícitos de ROE/margem correntes quando a série de 5 anos falta; `GB_VALUATION_V1` capitaliza o LPA corrente a 12% ao ano com limitação registrada. `GB_PARAMS_V1`/`GB_CRITERIA_V1` continuam preservados no histórico.
- **Precedência:** bloqueio crítico confirmado produz `Evitar`; dados essenciais ausentes/inconsistentes, valor intrínseco não confiável ou evidência contraditória/desatualizada produzem `Inconclusivo`; somente então a matriz de Qualidade × Preço é aplicada.
- **Ações:** Graham usa solidez financeira, estabilidade de lucros, histórico de dividendos, crescimento do LPA, qualidade dos ativos, tamanho/liquidez, P/L, P/VP, Graham Number (margem de segurança) e DY com cobertura. Buffett usa moat, gestão, compreensibilidade, ROE, ROIC, margens, endividamento, conversão de lucro em caixa, crescimento, previsibilidade, valor intrínseco com margem de segurança e múltiplos apenas como sanity check. Bancos e seguradoras substituem critérios industriais por capital/solvência regulatória e marcam critérios inadequados como `NAO_APLICAVEL`; empresas cíclicas e intensivas em capital registram contexto e limitações.
- **BDRs:** aplicam os critérios da companhia subjacente quando disponíveis e um overlay de câmbio, proporção, jurisdição, governança, liquidez/spread e qualidade da informação. Sem fundamentos da subjacente os critérios críticos ficam `SEM_DADOS` e o resultado é `Inconclusivo`.
- **ETFs:** usam qualidade dos ativos subjacentes via look-through, concentração, custos, tracking error/difference, liquidez/spread, replicação/custódia e governança; sem look-through/valuation agregado o resultado é `Inconclusivo`. Desconto ou prêmio frente ao NAV não é tratado como margem de segurança fundamentalista.
- **FIIs, FIAGROs e FIINFRAs:** critérios específicos para papel (crédito, garantias, LTV, concentração, inadimplência/renegociação, distribuições e NAV ajustado ao crédito), tijolo/híbrido (imóveis, laudos, vacância, contratos, concentração, FFO/cobertura e NAV ajustado) e FIAGRO por composição predominante (`recebiveis`, `imobiliario`, `participacoes`, `hibrido`); composição desconhecida mantém critérios dependentes `SEM_DADOS` e resultado `Inconclusivo`. FIINFRAs não reutilizam automaticamente regras de FII imobiliário. O NAV contábil e o NAV ajustado são mantidos separados; o contábil não é sinônimo automático de valor econômico realizável.
- **Normalização e versionamento:** unidades, periodicidade, splits, quantidade de ações/cotas e resultados extraordinários são normalizados com evidência; sem evidência de recorrência o resultado não é tratado automaticamente como recorrente ou extraordinário. Pesos, limiares e fórmulas são versionados (`GB_PARAMS_V1`, `GB_CRITERIA_V1`, `GB_NAV_V1`, `GB_VALUATION_V1`); qualquer calibração exige nova versão. O pacote de avaliação deriva valor de mercado de preço × cotas, confirma cobertura de DY por payout corrente (`DY × P/L`) quando possível, reutiliza a cobertura `dividendos/FFO` de tijolo/híbrido e usa a vacância média como haircut parcial do NAV, sempre registrando limitações.
- **Histórico:** cada execução é persistida de forma append-only em JSONL por ticker (`~/.cache/flowscope/fundamental-ratings/<TICKER>.jsonl`), com causa de mudança (`classificacao`, `criterios`, `dados_financeiros`, `evidencias_qualitativas`, `preco` ou `outra`). Compactação só ocorre por ação explícita.

### Graham/Buffett Simplificados

Modalidade independente, padrão na tabela e no Mapa Mental, com motor, configuração, adaptador, codec e histórico próprios. Não altera o motor principal. O perfil ativo é um parâmetro interno de `config.json`, não exibido ao usuário final.

- **Pontuação e cobertura:** critérios atômicos ponderados; `NAO_APLICAVEL` fora do denominador; `SEM_DADOS`/`DESATUALIZADO`/`CONFLITANTE` reduzem cobertura sem virar zero; `REPROVADO` recebe nota 0 para valor presente inválido. Dimensão só pontua com cobertura `>= 40%` e ao menos 2 critérios avaliados/reprovados. Equação: `Σ(nota × peso) / Σ(peso)`.
- **Confiança:** pela pior cobertura `>= 80%` alta, `60–79%` média, `40–59%` baixa, `< 40%` insuficiente. Tetos: proxy/derivado material, ausência de histórico/qualitativo e poucos indicadores → `MEDIA`; pendência essencial de FII de tijolo → `MEDIA` e bloqueio de `Excelente`; data de referência ausente ou acima de 365 dias → `BAIXA`.
- **Decisão:** risco grave confirmado → `Evitar`; pendência essencial impeditiva/dimensão não conclusiva/confiança insuficiente → `Inconclusivo`; confiança baixa impede recomendação positiva; `Excelente oportunidade` exige confiança alta e ausência de pendência essencial; então aplica-se a matriz própria de cada filosofia (Graham: qualidade mínima 60, preço mínimo 75, preço excepcional 90; Buffett: qualidade mínima 75, preço mínimo 75; excelente com ambas `>= 90`). Risco grave inclui patrimônio/NAV `<= 0`, dívida líquida/PL `> 1,5`, dívida líquida/EBITDA `> 4,0` em ação não financeira e distribuição sem cobertura por FFO em FII de tijolo.
- **Ações não financeiras:** Graham usa liquidez corrente, endividamento, ROE, ROIC, margens operacional/líquida, valor de mercado, volume médio, EBIT/lucro correntes positivos; no Preço, Graham Number, P/L, P/VP e DY coberto pelo lucro corrente. Buffett usa ROE, ROIC (referência de 12% sem WACC), margem operacional, endividamento, condição corrente (EBIT, lucro, receita); no Preço, desconto sobre `LPA / 0,12` (proxy de capitalização, não DCF), P/L e P/VP.
- **FII de tijolo:** avaliação parcial com scorecard único para as duas filosofias e matrizes independentes: vacância, cobertura das distribuições por FFO 12m bruto, porte, liquidez, cap rate, FFO/receita 12m e quantidade de imóveis; no Preço, desconto sobre NAV ajustado parcial (haircut de vacância), P/FFO, P/VP e DY coberto. Limitações imobiliárias, contratuais, laudos, concentração e governança são obrigatórias, limitam a confiança a `MEDIA` e impedem `Excelente oportunidade`.
- **Demais classes:** BDR, banco/seguradora, FII de papel, FII híbrido sem composição, FIAGRO, FIINFRA, ETF sem look-through e classe desconhecida resultam `Inconclusivo` com pendência essencial explícita, sem pontuação local/setorial ou reutilização indevida de critérios.
- **Resultado e apresentação:** o histórico append-only usa schema próprio versionado e o diretório `~/.cache/flowscope/fundamental-ratings-simple/<TICKER>.jsonl`; o resultado registra identificador interno versionado, entradas/fontes, critérios/pesos/notas/estados, cobertura, confiança, aproximações, pendências, riscos, limitações, justificativa, fingerprint da configuração e hashes. Conclusivas exibem `Recomendação · confiança <nível>`; `Inconclusivo` exibe motivo curto; `N/A` indica ausência de avaliação. O identificador e a escolha do perfil ficam restritos à configuração da aplicação e não são exibidos na interface; históricos são mantidos separados, sem fallback automático.
