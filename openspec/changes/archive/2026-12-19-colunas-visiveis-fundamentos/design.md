# Design

## Context

Ver `proposal.md - Why`. O estado atual relevante:

- `FundamentalTablePanel` (`presentation/gui/charts/fundamental_table.py`) usa dois `ttk.Treeview`: o congelado com `ticker`/`nome` e o rolável com as demais 32 colunas de `_COLUNAS`, inserindo valores completos nas colunas definidas.
- `FundamentalFilterDialog` (`presentation/gui/charts/fundamental_filter_dialog.py`) configura somente `FiltroFundamental`; o app mantém o filtro em memória em `_filtro_fundamental` e o reaplica via `FilterActionsMixin`.
- As linhas exibidas são montadas por `montar_linhas(dados)` em `application/fundamental/linhas.py`, com `NA = "N/A"` para ausências; o CSV é montado separadamente por `montar_csv` a partir dos dados brutos.

## Goals / Non-Goals

**Goals:**

- Permitir ao usuário escolher as colunas visíveis no grid de Fundamentos pelo diálogo `Filtrar Fundamentos`, mantendo `Ticker` e `Nome` sempre visíveis.
- Ocultar por padrão colunas selecionáveis cujo conteúdo seja `N/A` em todas as linhas exibidas, sem perder a possibilidade de reexibição manual.
- Manter o padrão automático válido entre cargas quando o usuário não fez ajustes manuais de coluna.
- Não alterar o CSV, os dados calculados, a ordenação ou a persistência de larguras.

**Non-Goals:**

- Persistir a seleção de colunas em `config.json`.
- Filtrar quais colunas saem no CSV ou na análise de dados.
- Reordenar colunas ou remover definitivamente colunas da tabela/CSV.
- Ocultar `Ticker` ou `Nome`.

## Decisions

### 1. Modelo puro de preferência com overrides relativos ao padrão

Criar `application/fundamental/colunas.py` com:

- `COLUNAS_FIXAS` (`ticker`, `nome`) e `COLUNAS_SELECIONAVEIS` (pares id/rótulo das 32 demais colunas).
- `colunas_com_conteudo(linhas)`: considera uma coluna selecionável presente quando ao menos uma linha tem valor diferente de `NA`; sem linhas, retorna todas as selecionáveis para não ocultar a tabela vazia.
- `colunas_efetivas(preferencia, linhas)`: sempre inclui as fixas; para cada selecionável aplica override visível, override oculto ou presença em `colunas_com_conteudo`.
- `preferencia_de_selecao(selecionadas, linhas)`: converte a seleção do diálogo em `forcadas_visiveis`/`forcadas_ocultas` relativas ao padrão atual; escolhas iguais ao padrão não criam override.

Motivo: guardar apenas exceções permite que o padrão automático continue se atualizando para colunas não ajustadas (por exemplo, ao aplicar só regras de filtro e depois recarregar dados), enquanto uma coluna toda `N/A` marcada manualmente ou uma coluna com conteúdo desmarcada permanecem controladas pelo usuário. Alternativas descartadas: guardar conjunto fixo de colunas visíveis (perde o padrão automático após o primeiro `Aplicar`) e guardar três estados por coluna no JSON (complexidade sem persistência).

### 2. Diálogo recebe o estado atual e devolve a seleção

`FundamentalFilterDialog` ganha parâmetros opcionais `colunas_disponiveis`, `colunas_visiveis` e `on_apply_colunas`, mantendo `on_apply` para as regras. A lista é exibida em área rolável com `Checkbutton` por coluna selecionável; o diálogo não inclui `ticker`/`nome`. `Aplicar` valida as regras como antes e, se válido, chama primeiro `on_apply_colunas(selecionadas)` e depois `on_apply(filtro)`; `Cancelar` descarta ambos e `Limpar` permanece limpando apenas as regras.

Motivo: reaproveitar o diálogo modal existente e o fluxo de `Aplicar`/`Cancelar` sem criar outro ponto de configuração. O callback de colunas é separado para não ampliar `FiltroFundamental`, cujo contrato e testes atuais permanecem focados em regras.

### 3. App resolve colunas com base nas linhas ativas atuais

`FilterActionsMixin` mantém `_preferencia_colunas_fundamental` em memória (inicializada em `FlowScopeApp`) e calcula as colunas efetivas sobre os dados dos tickers ativos do filtro vigente (`_dados_fundamental_atuais`). Ao abrir, passa `colunas_visiveis=colunas_efetivas(...)`. Ao aplicar, converte a seleção em preferência usando as mesmas linhas. Ao atualizar o painel de Fundamentos, `_update_especial` chama `set_visible_columns` com as colunas efetivas dos dados filtrados antes de `update`.

Motivo: o padrão "todas as linhas em `N/A`" refere-se ao que está visível no grid; o cálculo sobre tickers ativos evita ocultar uma coluna por causa de linhas que o filtro já escondeu. Como o estado vive no app, o painel permanece reutilizável e testável isoladamente.

### 4. Painel aplica visibilidade com `displaycolumns`

`FundamentalTablePanel` mantém `_visible_columns: frozenset[str] | None`; `set_visible_columns(colunas)` normaliza a interseção com `_columns_rolantes` e chama `tree_rolavel.configure(displaycolumns=...)`, preservando as 32 colunas definidas e os valores completos nas linhas. Com `None`, o painel recalcula o padrão automático em cada `update`; sem chamada explícita, o `update` também aplica o padrão automático. Lista vazia de roláveis é aceita pelo Tk (apenas `Ticker`/`Nome` aparecem).

Motivo: `displaycolumns` oculta sem remover colunas da definição, mantendo ordenação, larguras persistidas, inserção de valores e alinhamento intactos. Alternativa descartada: recriar o `Treeview` a cada mudança de colunas, mais custoso e sujeito a perder seleção/rolagem.

## Risks / Trade-offs

- [Seleção de colunas presa apenas à memória] → segue o mesmo critério do filtro global; a cada sessão o padrão automático volta a ocultar colunas todas `N/A` e o usuário pode reconfigurar pelo diálogo.
- [Usuário pode ocultar todas as colunas roláveis] → `Ticker`/`Nome` continuam visíveis e a seleção pode ser alterada novamente; o comportamento é intencional.
- [Coluna toda `N/A` marcada manualmente deixa de ocultar se os dados mudarem] → é uma decisão explícita do usuário; ele pode desmarcá-la pelo diálogo.
- [Padrão calculado sobre tickers ativos muda ao alterar regras do filtro] → overrides são relativos ao padrão da abertura; aplicar apenas regras sem mexer nas colunas preserva o padrão automático para os novos dados.
- [Diálogo com muitas colunas] → a lista usa canvas com barra de rolagem e duas colunas de checkboxes para não expandir o modal além da tela.

## Migration Plan

Sem migração de dados, cache ou preferências: nenhuma chave nova em `config.json` e o CSV permanece completo. A mudança é reversível removendo o modelo/estado de seleção e o seletor do diálogo. Testes existentes de tabela e filtro permanecem aplicáveis, com novos testes para o modelo, o painel e a integração.
