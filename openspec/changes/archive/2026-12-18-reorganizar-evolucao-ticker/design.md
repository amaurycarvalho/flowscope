# Design

## Context

Ver `proposal.md` — Why e as specs delta para os requisitos. A GUI usa `ttk.Notebook` em dois níveis (`_main_notebook` → `_general_notebook`/`_ticker_notebook`) e concentra o roteamento da aba ativa em `TabActionsMixin._current_tabs`, `_resolve_current_chart` e no layout de `app_layout.py`. As preferências persistem `last_tab` e `last_subtab` como nomes de texto e a restauração atual percorre apenas as abas diretas do notebook de segundo nível.

## Goals / Non-Goals

**Goals:**
- Introduzir um terceiro nível apenas para os quatro painéis de evolução, sob a sub-aba "Evolução".
- Manter o contrato interno de aba ativa como `(aba_principal, sub_aba_folha)`, resolvendo a folha do notebook interno quando "Evolução" estiver selecionada.
- Preservar orientação, atualização, cópia, troca de ticker e restauração para todos os painéis.
- Aceitar preferências salvas com os nomes antigos.

**Non-Goals:**
- Alterar títulos internos de gráficos e textos explicativos além das chaves/rótulos necessários.
- Alterar cálculos, caches, `TAB_CONFIGS` de indicadores ou o comportamento dos painéis.
- Exibir as sub-abas ocultas ("Participação Institucional", "Eficiência do Movimento", "Resumo Geral").
- Introduzir um novo formato de preferências persistidas.

## Decisions

### 1. Hierarquia declarada em `app_tabs.py`

Centralizar a hierarquia em constantes de `app_tabs.py`:

- Sub-abas de primeiro nível de "Análise do Ticker": "Evolução", "Documentos", "Mapa Mental".
- Sub-abas internas de "Evolução": "Fundamentos", "Dominância", "Amplitude de Preço", "Fluxo Financeiro".

Os rótulos de painel passam a ser "Fundamentos" e "Dominância"; os títulos descritivos internos dos gráficos e da orientação permanecem os atuais. `TAB_CONFIGS` e `ENABLED_TABS` refletem os novos rótulos de folha. `_build_ticker_tabs` cria um `_evolution_notebook` dentro do frame de "Evolução" e registra as sub-abas internas nele; "Documentos" e "Mapa Mental" continuam no `_ticker_notebook`.

Alternativa descartada: duplicar os painéis sem aninhamento. Isso não atenderia à organização pedida e manteria a lista de abas de primeiro nível longa.

### 2. Contrato de aba ativa com folha resolvida

`_current_tabs` continua retornando `(main_tab, sub_tab)` (dois elementos), onde `sub_tab` é a folha ativa:

- em "Análise Geral", a aba selecionada do `_general_notebook`;
- em "Análise do Ticker", se a aba selecionada for "Evolução", a aba selecionada do `_evolution_notebook`; caso contrário, a própria aba de primeiro nível.

O mesmo auxiliar de resolução de folha é usado por `_current_tabs`, `_resolve_current_chart` e pela restauração. Assim os consumidores existentes (`app_csv`, `_show_summary`, `_sync_copy_button_for_tab`, `_resolve_chart`, `_deve_atualizar`) continuam operando com nomes de folha, e "Fundamentos" permanece desambiguado pela aba principal. O auxiliar tolera hosts de teste sem `_evolution_notebook` (fallback para a seleção direta do `_ticker_notebook`).

Alternativa descartada: retornar triplas `(main, "Evolução", folha)`. Isso exigiria alterar chaves de `TAB_CONTENT`, todos os chamadores de `_current_tabs` e testes de cópia/orientação sem ganho funcional.

### 3. Eventos e atualização

O `_evolution_notebook` recebe o mesmo binding `<<NotebookTabChanged>>` de `_on_tab_changed`. A resolução defensiva ignora seleções durante a construção e eventos sem notebook pronto; como atualização de painel e orientação é idempotente, o disparo em cascata (troca de nível superior e interna) converge para o mesmo estado.

`_deve_atualizar` mantém a exceção para o painel de evolução dos fundamentos, agora identificado pela folha "Fundamentos". `_atualizar_evolucao_se_visivel` compara `_current_tabs()` com `("Análise do Ticker", "Fundamentos")`. O mapeamento `_TICKER` passa a usar as chaves "Fundamentos", "Dominância", "Amplitude de Preço", "Fluxo Financeiro", "Documentos" e "Mapa Mental".

### 4. Persistência e compatibilidade

`_prefs["last_tab"]` e `_prefs["last_subtab"]` continuam armazenando texto; para abas internas, `last_subtab` guarda o rótulo da folha. Na restauração:

1. Seleciona a aba principal persistida.
2. Se "Análise do Ticker", procura a folha nas abas diretas do `_ticker_notebook`; se não encontrar, procura no `_evolution_notebook` e, ao encontrá-la, seleciona "Evolução" e a folha.
3. Mapeia nomes legados antes da busca: "Evolução dos Fundamentos" → "Fundamentos", "Evolução da Dominância" → "Dominância"; "Amplitude de Preço" e "Fluxo Financeiro" já são folhas de "Evolução".
4. Se a preferência antiga for "Evolução" ou não existir mais, mantém a restauração da aba principal e a primeira sub-aba interna sem lançar erro.

Alternativa descartada: criar uma chave separada `last_evolution_subtab`. Aumentaria o estado persistido e exigiria migração sem benefício, já que os nomes de folha são únicos dentro da "Análise do Ticker".

## Risks / Trade-offs

- **Eventos duplicados do notebook aninhado** → resolução de folha tolerante a widgets ainda não prontos, `_on_tab_changed` idempotente e testes de troca/reentrada.
- **Preferências antigas de usuários** → mapeamento explícito dos quatro nomes movidos/renomeados e fallback silencioso para abas inexistentes.
- **Hosts de teste e mocks com apenas dois níveis** → o auxiliar de resolução usa `getattr` e cai no comportamento anterior quando não há `_evolution_notebook`.
- **Divergência de nomes em textos, testes e docs** → atualização conjunta de `TAB_CONTENT`, testes de apresentação e documentos que citam as sub-abas antigas.
