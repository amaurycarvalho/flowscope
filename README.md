# FlowScopeBR

FlowScopeBR é uma plataforma open source de análise de ativos da B3 que reúne a leitura do fluxo de ordens dos pregões, a consolidação de fundamentos de ações e FIIs, o acompanhamento de dividendos, short interest e documentos corporativos, e a curadoria de notícias e informações regulatórias — com recursos opcionais de IA para resumir documentos e conversar sobre os dados.

[![Spec-Driven Development](https://img.shields.io/badge/SDD-OpenSpec-yellow)](openspec/specs/project-constitution/spec.md)

## Descrição

A principal diretriz do FlowScopeBR é explicar o mercado, não apenas exibir [indicadores](docs/misc/indicators.md). Cada painel busca responder a uma única pergunta em linguagem simples, com um gráfico limpo, uma classificação qualitativa e um breve resumo textual. O foco da interface é traduzir, via [painéis](docs/misc/panels.md) simples, os [indicadores](docs/misc/indicators.md) envolvidos em respostas claras sobre quem dominou o pregão, quanto capital foi necessário para mover o preço, se há sinais de atuação institucional e quão convincente foi o movimento.

Desenvolvido em Python, oferece interface gráfica (GUI) e linha de comando (CLI), com suporte multiplataforma para Linux, Windows e macOS.

---

## ✨ Funcionalidades

O FlowScopeBR foi feito para quem quer entender o mercado sem decorar indicadores. Cada tela responde a uma pergunta simples, com gráficos, uma classificação em palavras e uma explicação do que os números significam.

### Visão geral da carteira

Na aba **Análise Geral**, você acompanha a sua lista de ativos (watchlist) em conjunto:

- **VWAP:** mostra se cada ativo está negociando acima ou abaixo do preço médio do período.
- **Quadrantes:** separa os ativos em quatro grupos para ver quem comprou ou vendeu com mais força e quem fechou acima ou abaixo do valor médio.
- **Dominância do Pregão:** aponta quem venceu a disputa diária entre compradores e vendedores.
- **Performance:** compara o retorno de cada ativo com o IBOV, IDIV ou IFIX no período escolhido.
- **Rede de Correlação:** mostra quais ativos costumam se mover juntos e quais mantêm relação de equilíbrio ao longo do tempo.
- **Fundamentos:** reúne, em uma tabela, identidade, cotação, P/L, P/VP, Dividend Yield, dividendos, short interest, número de cotistas, patrimônio, métricas de FFO de FIIs e dados fiscais.
- **Notícias:** organiza Plantão B3, censuras públicas, condições excepcionais e programas de aquisição de ações, com leitura do cache local, pré-visualização, abertura no navegador e resumo por IA.

### Análise de um ativo

Na aba **Análise do Ticker**, você aprofunda um ativo específico. A primeira sub-aba, **Evolução**, reúne os painéis de evolução temporal:

- **Fundamentos:** gráficos da evolução de cotação, VP/Cota, P/VP, Dividend Yield, último dividendo, cotistas, cotas e Shorts%.
- **Dominância:** histórico de quem dominou cada pregão.
- **Amplitude de Preço:** mostra se o preço só oscilou ou se houve um movimento direcional convincente.
- **Fluxo Financeiro:** indica se o movimento foi sustentado por volume financeiro.

Em seguida vêm:

- **Documentos:** árvore com **Guidance** (distribuição de proventos), **Documentos** (avisos, informes mensais e documentos relevantes) e **Direitos e obrigações** (títulos de renda fixa), com pré-visualização e resumos por IA.
- **Mapa Mental:** mapa de conhecimento investigativo do ticker, com agrupamentos, relações, evidências e classificações, gerado sob demanda com IA, salvo em cache e copiável em Markdown.

### Outros recursos

- **Feriados:** calendário anual de feriados que não são dias úteis na B3, obtido da ANBIMA e consultável sem internet a partir do cache local.
- **Chat AI (opcional):** conversa em linguagem natural sobre os dados já carregados (fundamentos, documentos, notícias e orientações), mostrando as fontes consultadas e sem baixar ou processar documentos durante a conversa.
- **Resumos com IA (opcional):** gera resumos curtos e longos de documentos e notícias, com cache para reaproveitamento.
- **Atualizar tudo:** abre um diálogo para escolher quais etapas executar em lote — Documentos, Notícias, Resumos e Mapas mentais —, com defaults leves, etapas de IA desabilitadas sem provedor, execução na ordem exibida, cancelamento entre etapas e recarga dos painéis afetados.
- **Atualização em segundo plano:** carregamentos longos mostram progresso e podem ser cancelados; o que já foi baixado é preservado no cache.
- **Uso offline:** os painéis leem primeiro o cache local; a rede só é acessada nas ações de atualização.
- **Automação e integração:** exportação de dados em CSV/JSON pela interface ou CLI, comandos headless para agendar atualizações e servidor MCP local (stdio) para chats e modelos externos.
- **Painel de orientação:** ao lado direito da janela, um texto explica a aba ou sub-aba ativa e ajuda a interpretar o que está na tela.

Para detalhes de cada tela, veja [Painéis](docs/misc/panels.md) e [Indicadores](docs/misc/indicators.md).

---

## 🧑‍💻 Para Usuários

### Como Instalar

Baixe o binário da plataforma desejada na [página de releases](https://github.com/amaurycarvalho/flowscope/releases):

| Plataforma | Arquivo                 |
| ---------- | ----------------------- |
| Linux      | `flowscope-linux`       |
| Windows    | `flowscope-windows.exe` |
| macOS      | `flowscope-macos`       |

### Como Usar

Substitua `flowscope-linux` pelo nome do arquivo da sua plataforma.

```bash
./flowscope-linux                        # interface gráfica
./flowscope-linux --gui                  # interface gráfica
./flowscope-linux --create-shortcut      # criar atalho no desktop (Linux)
./flowscope-linux mcp                    # servidor MCP (stdio)
./flowscope-linux mcp --watchlist carteira.txt --data 2026-10-14   # preparar e servir
./flowscope-linux nav listar /noticias/grupos   # navegar a árvore de conhecimento
./flowscope-linux nav data-referencia    # ler a data de referência resolvida
./flowscope-linux --help                 # exibir ajuda com todos os parâmetros
./flowscope-linux --version              # exibir versão
```

Leituras de dados: `exportar` materializa dados calculados localmente e
`consultar` busca dados remotos da B3 (a saída é JSON em `stdout`; `--saida`
grava em arquivo):

```bash
./flowscope-linux exportar vwap                                            # grava vwap_<AAAA-MM-DD>.csv
./flowscope-linux exportar vwap --tickers carteira.txt --saida relatorio.csv
./flowscope-linux consultar proventos ALZR11 --data-inicio 2026-01-01 --data-fim 2026-07-29
./flowscope-linux consultar fatos PETR4 --categoria 4
./flowscope-linux consultar noticias --palavra PETROBRAS
./flowscope-linux consultar regulacao --saida regulacao.json
./flowscope-linux consultar feriados --ano 2026
./flowscope-linux exportar feriados --ano 2026 --formato csv
./flowscope-linux exportar feriados --ano 2026 --formato json --saida feriados.json
./flowscope-linux exportar performance --formato json
./flowscope-linux exportar performance --formato csv --benchmark IFIX --saida performance.csv
```

A exportação de Performance lê somente o snapshot local mais recente, sem
recalcular nem consultar a rede. O CSV usa `;` e inclui o contexto do cálculo
(`ref_date`, período, amostragem, base e disponibilidade do índice) e os dados
por ticker. Sem snapshot, o comando devolve `performance_ausente` com a dica de
executar `atualizar performance` ou iniciar o MCP com `--data`.

Ações de atualização headless, para agendamento externo (cron, systemd, CI). A
saída é JSON em `stdout` (`--pretty` formata), o progresso vai para `stderr` e
as escritas ocorrem sob um lock global de ação (`--esperar <s>` aguarda o lock).
As ações `atualizar ...` sem `--data` usam a data de hoje; `--data` tem
precedência:

```bash
./flowscope-linux carregar watchlist carteira.txt
./flowscope-linux atualizar fundamentos          # usa a data de hoje
./flowscope-linux atualizar fundamentos --data 2026-10-14
./flowscope-linux atualizar documentos PETR4
./flowscope-linux atualizar documentos          # itera a watchlist carregada
./flowscope-linux atualizar noticias
./flowscope-linux atualizar performance         # 30 dias, Fibonacci
./flowscope-linux atualizar performance --data 2026-11-07
./flowscope-linux atualizar feriados                 # ano corrente local
./flowscope-linux atualizar feriados --ano 2026 --ano 2027
./flowscope-linux resumir documentos PETR4
./flowscope-linux resumir documentos            # processa toda a watchlist
./flowscope-linux resumir noticias
```

Toda invocação da CLI é registrada no log da aplicação (comando, argumentos
permitidos, duração e código de saída), omitindo segredos e preservando o
`stdout` de cada comando.

### Servidor MCP

O FlowScopeBR expõe a sua árvore de conhecimento local — fundamentos, documentos,
guidance, notícias e o snapshot de Performance em cache — como um servidor
**MCP via stdio**, para chats e modelos externos, sem abrir portas de rede. O
servidor é somente-leitura e opcional: o chat interno não depende dele.

```bash
./flowscope-linux mcp
./flowscope-linux mcp --watchlist carteira.txt --data 2026-10-14
```

Com `--data`, a preparação executa `atualizar fundamentos` e, logo depois,
`atualizar performance` com a data resolvida (30 dias, Fibonacci), de modo que
o ramo `/performance` reflita o cálculo mais recente. Uma falha recuperável da
Performance não impede o servidor de iniciar.

O catálogo de tools `nav_*`, os subcomandos `flowscope nav ...`, a configuração
de clientes e o uso do servidor em um container Docker estão em
[Servidor MCP e subcomandos `nav`](docs/misc/mcp.md). No container, a
inicialização pode executar opcionalmente as etapas de atualização antes de
servir (seção 8 daquele documento).

### Recursos de I.A. (opcional)

Os binários publicados na [página de releases](https://github.com/amaurycarvalho/flowscope/releases) já incluem o liteLLM, então os recursos de I.A. funcionam sem instalação adicional.

Ao instalar a partir do código-fonte, os recursos de I.A. exigem o grupo opcional `[llm]`, que instala o liteLLM:

```bash
pip install flowscope[llm]
```

Nas sub-abas "Documentos" e "Notícias", o seletor de modelo na barra de controles expõe o botão "Configuração", que abre o diálogo do provedor, onde é possível escolher um preset, informar a chave de API, ajustar o RPM e testar a conexão. Na aba "Chat AI", o mesmo diálogo é aberto pelo botão de configuração no seletor de modelo do cabeçalho. Enquanto o provedor for `none`, nenhuma chamada de rede é realizada.

---

## 👨‍💻 Para Desenvolvedores

Quer contribuir com código, documentação ou reportar problemas? Veja o guia [CONTRIBUTING.md](CONTRIBUTING.md), com instruções de ambiente, compilação, testes, quality gate, Conventional Commits, branches, pull requests e processo de release com release-please.

---

## Fontes de Dados

O FlowScopeBR consome dados públicos da B3, da CVM e do Fundamentus, além de APIs opcionais de LLM e da consulta de releases no GitHub. Para cada fonte, o documento [Fontes de Dados](docs/misc/datasources.md) detalha as URLs, os parâmetros/payloads, os formatos de entrada e saída, o cache local e as regras de fallback.

---

## Saiba Mais

- [Guia de contribuição](CONTRIBUTING.md)
- [Painéis da interface](docs/misc/panels.md)
- [Indicadores calculados](docs/misc/indicators.md)
- [Fontes de dados: URLs, payloads e formatos](docs/misc/datasources.md)
- [Repositório do projeto](https://github.com/amaurycarvalho/flowscope)
- [Releases com binários pré-compilados](https://github.com/amaurycarvalho/flowscope/releases)
- [Servidor MCP e subcomandos `nav`](docs/misc/mcp.md)
- [Hub de dados públicos na B3](https://www.b3.com.br/pt_br/dados/hub-de-dados-publicos/)
