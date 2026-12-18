# PRD — FlowScopeBR

## 1. Problema

Pequenos investidores pessoa física não têm acesso a ferramentas gratuitas e objetivas que traduzam os dados públicos da B3, da CVM e do Fundamentus em respostas claras sobre dominância de compradores e vendedores, convicção dos movimentos, fundamentos, documentos, proventos, notícias e informações regulatórias.

## 2. Público-Alvo

- Pequenos investidores pessoa física que operam no mercado acionário brasileiro
- Analistas técnicos e quantitativos autônomos
- Profissionais que desejam exportar indicadores para planilhas externas
- Pessoas que querem consultar os dados locais por CLI ou integrar chats e modelos externos via MCP

## 3. Funcionalidades

### Análise da carteira (aba "Análise Geral")

- Carregar dados consolidados de negociação da B3 (`TradeInformationConsolidated`) para a data de referência escolhida, com suporte a período e amostragem.
- **VWAP:** comparar a distribuição de preços e o fechamento de cada ativo com o preço médio ponderado pelo volume.
- **Quadrantes:** classificar os ativos por CLV e desvio do VWAP.
- **Dominância do Pregão:** ranking de dominância compradora/vendedora no último pregão.
- **Performance:** comparar o retorno de cada ativo com o índice de referência (IBOV, IDIV ou IFIX), com excesso de retorno em pontos percentuais.
- **Rede de Correlação:** visualizar correlação assinada, cointegração, meia-vida de reversão, comunidades e centralidade da carteira.
- **Fundamentos:** consolidar identidade, classificação, cotação, Preço Típico, P/L, P/VP, Dividend Yield, dividendos, short interest, cotas/cotistas, patrimônio, FFO de FIIs, informações adicionais e dados fiscais.
- **Notícias:** navegar notícias do Plantão B3 e informações regulatórias (censuras públicas, condições excepcionais e programas de aquisição de ações), com cache local, busca na árvore, pré-visualização, abertura no navegador e resumo por IA.
- **Atualizar tudo:** diálogo modal de seleção de etapas (Documentos, Notícias, Resumos e Mapas mentais), com execução apenas das etapas marcadas, na ordem exibida, cancelamento entre etapas, isolamento de falhas e desfecho agregado.
- **Orientação contextual:** explicar o significado de cada painel e como interpretar os indicadores.

### Análise de um ativo (aba "Análise do Ticker")

A primeira sub-aba, **Evolução**, agrupa:

- **Fundamentos:** série histórica do cache de cotação, VP/Cota, P/VP, Dividend Yield, último dividendo, cotistas, cotas e Shorts%.
- **Dominância:** histórico de dominância por pregão.
- **Amplitude de Preço:** posição do fechamento no range, amplitude, eficiência e classificação do pregão.
- **Fluxo Financeiro:** Daily Money Flow, fluxo financeiro acumulado, CLV, pressões de compra e venda e score normalizado.

Após Evolução vêm **Documentos** — árvore de documentos do ticker com Guidance, Documentos (avisos aos acionistas, informes mensais e documentos relevantes) e Direitos e obrigações (renda fixa), com busca na árvore, pré-visualização e resumos por IA — e **Mapa Mental** — mapa de conhecimento investigativo do ticker, persistido em cache, com agrupamentos, evidências, relações classificadas, atualização manual com IA e cópia em Markdown.

### Feriados e recursos transversais

- **Feriados:** consulta dos feriados nacionais que a B3 não trata como dias úteis, obtidos da ANBIMA e disponíveis no cache local.
- **Chat AI (opcional):** conversa em linguagem natural sobre fundamentos, documentos, guidance, direitos e obrigações, notícias e informações da própria aplicação, com árvore de conhecimento local e exibição de fontes.
- **Resumos com IA (opcional):** resumos curtos e longos de documentos e notícias, persistidos em cache; podem ser executados em lote pela ação "Resumir pendentes" ou como etapa "Resumos" de "Atualizar tudo".
- **Atualização em lote ("Atualizar tudo"):** executa apenas as etapas marcadas — Documentos, Notícias, Resumos e Mapas mentais —, na ordem de exibição, com defaults leves (Documentos e Notícias), etapas de IA desabilitadas sem provedor configurado, cancelamento cooperativo inclusive entre etapas, recarga dos painéis afetados e limite próprio de inatividade de 600 s. O passo Resumos de notícias não exibe confirmação de finalização e contabiliza itens não conclusivos no desfecho.
- **Cache e uso offline:** os painéis leem primeiro o cache local; a rede é usada nas ações de atualização.
- **Atualizações em segundo plano:** progresso, cancelamento e preservação do que já foi baixado; o lote "Atualizar tudo" possui limite de inatividade próprio de 600 s, mantendo 120 s para os demais jobs.
- **Exportação e automação:** cópia/exportação em CSV e JSON pela interface e pela CLI, comandos headless para agendamento externo (`atualizar`, `exportar`, `consultar`, `resumir`) e servidor MCP via stdio.
- **Filtro de tickers editável** com seleção múltipla e suporte a índices (IBOV, IDIV, IFIX).

## 4. Restrições

- Fontes de dados: APIs públicas da B3, CVM, Fundamentus e ANBIMA (conforme disponibilidade e regras de cache/fallback documentadas).
- Interface gráfica desktop em Python/Tkinter; CLI e servidor MCP como alternativas.
- Binário único distribuível por plataforma (PyInstaller): Linux, Windows e macOS.
- Deve funcionar offline com os dados já em cache.
- Interfaces e documentação em português brasileiro.
- Licença GPL-3.0-only.
- Recursos de IA são opcionais e dependem de configuração de provedor pelo usuário.

## 5. Critérios de Sucesso

- Um analista consegue, em menos de 3 cliques, identificar quais ativos tiveram dominância compradora ou vendedora em um pregão.
- Os indicadores são autoexplicativos com o painel de orientação.
- Dados de um pregão com ~50 ativos são carregados e processados em <30s.
- Os painéis abrem com o cache local sem depender de rede, e as atualizações preservam dados já baixados.
