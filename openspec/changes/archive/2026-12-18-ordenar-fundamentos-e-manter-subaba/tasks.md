# Tasks

## 1. Lógica pura de ordenação

- [x] 1.1 Criar `src/flowscope/application/fundamental/ordenacao.py` com metadados de tipo por coluna, chave numérica reutilizando `interpretar_numero`, chave de data `DD/MM/AAAA`, ordem semântica para classificações ordinais, texto com `casefold` e tratamento de `N/A` sempre ao final; verificar com `pytest tests/test_application/test_fundamental_ordenacao.py -q`
- [x] 1.2 Implementar a ordenação estável crescente/decrescente sobre as linhas exibidas, retornando a ordem dos tickers sem mutar os dados de entrada; verificar com testes cobrindo empates e ambas as direções
- [x] 1.3 Criar `tests/test_application/test_fundamental_ordenacao.py` cobrindo percentuais, valores com `R$`/milhar/`mi`/`bi`, razões, dias, datas, classificações ordinais, textos com caixa diferente, `N/A` ao final em crescente e decrescente, empates estáveis e todas as colunas de `_COLUNAS`; verificar com `pytest tests/test_application/test_fundamental_ordenacao.py -q`

## 2. Ordenação no painel da tabela de Fundamentos

- [x] 2.1 Associar `command` aos títulos de todas as colunas nos dois `Treeview` do `FundamentalTablePanel`, guardar coluna e direção ativas, alternar crescente/decrescente na mesma coluna e iniciar crescente em outra coluna; verificar com `pytest tests/test_presentation/test_fundamental_table.py -q`
- [x] 2.2 Reordenar os dois `Treeview` com o mesmo critério usando `tree.move`, atualizar o indicador `▲`/`▼` apenas no título ativo e restaurar o texto do título anterior; verificar com testes de apresentação dos headings e da ordem das linhas nos dois painéis
- [x] 2.3 Preservar a seleção espelhada e o ticker apresentado ao reordenar, reaplicar a ordenação ativa em `update()` após recarga/filtro e manter o comportamento de `reset()`, sem alterar dados, filtro ou CSV; verificar com `pytest tests/test_presentation/test_fundamental_table.py tests/test_presentation/test_app_csv.py -q`
- [x] 2.4 Estender os testes `@needs_display` existentes de `tests/test_presentation/test_fundamental_table.py` para cobrir ordenação, indicador e preservação de seleção sem aumentar o teto de UI; verificar com `pytest tests/test_presentation/test_fundamental_table.py tests/architecture/test_ui_test_budget.py -q`

## 3. Duplo clique e navegação

- [x] 3.1 Alterar `_on_fundamental_row_activated` em `src/flowscope/presentation/gui/app_tab_actions.py` para fixar o ticker e selecionar apenas a aba `Análise do Ticker`, sem forçar sub-aba no `_ticker_notebook`; verificar com `pytest tests/test_presentation/test_fundamental_evolution_integration.py -q`
- [x] 3.2 Ajustar `_on_row_double_click` para ignorar cliques na região de título quando o evento tiver coordenadas, mantendo aceitação de eventos sintéticos sem coordenadas; verificar com testes de duplo clique em célula e em heading
- [x] 3.3 Atualizar os testes existentes de `tests/test_presentation/test_fundamental_evolution_integration.py` para cobrir preservação da sub-aba ativa, ticker clicado no painel ativo, sub-aba padrão sem visita prévia, estado vazio da evolução sem histórico e duplo clique em título sem navegação; verificar com `pytest tests/test_presentation/test_fundamental_evolution_integration.py -q`

## 4. Verificação da change

- [x] 4.1 Executar `make lint` e corrigir erros ou warnings introduzidos
- [x] 4.2 Executar `make complexity` e garantir CC <= 10 e MI >= 30 nos arquivos alterados
- [x] 4.3 Executar os testes relacionados/impactados (`pytest tests/test_application/test_fundamental_ordenacao.py tests/test_presentation/test_fundamental_table.py tests/test_presentation/test_fundamental_evolution_integration.py tests/test_presentation/test_app_csv.py tests/architecture/test_ui_test_budget.py -q`) e corrigir falhas

## Workflow follow-up

- Execução manual opcional do usuário: `make test` e/ou `make quality-gate` caso deseje validação completa por precaução; não executar automaticamente sem autorização explícita.
- Smoke manual opcional na GUI: ordenar por colunas numéricas, datas, ordinais e texto; verificar `N/A` ao final, seleção preservada, persistência em recarga/filtro e duplo clique abrindo a Análise do Ticker na sub-aba já ativa.
- Validar a change com `openspec validate ordenar-fundamentos-e-manter-subaba --strict` (warning RFC 2119 por usar `DEVE` é aceito pelo projeto).
- Arquivar a change após a implementação e revisão atenderem aos requisitos do projeto.
- Commit e push somente quando explicitamente solicitados pelo usuário.
