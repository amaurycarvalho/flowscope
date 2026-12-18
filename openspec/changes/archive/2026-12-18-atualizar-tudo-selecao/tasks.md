# Tasks

## 1. Diálogo e modelo de seleção

- [x] 1.1 Criar o modelo de seleção das etapas de "Atualizar tudo" (quatro booleanos na ordem Documentos, Notícias, Resumos, Mapas mentais, defaults leves) e o diálogo modal OK/Cancelar com checkboxes, custo/resumo nas labels, OK desabilitado sem seleção, desabilitação de Resumos/Mapas sem IA e Cancelar sem efeito, verificando com testes de modelo e diálogo Tk
- [x] 1.2 Atualizar os testes de wiring/tooltip (`tests/test_presentation/test_documentos_watchlist_actions.py` e `tests/test_presentation/test_ticker_list.py`) e a orientação da sub-aba Mapa Mental para o nome/tooltip "Atualizar tudo", verificando os textos atualizados

## 2. Orquestração do lote seletivo e notícias

- [x] 2.1 Estender `src/flowscope/presentation/gui/documentos_watchlist_job.py` para receber a seleção de etapas e suas dependências de notícias, executando somente Documentos, Notícias, Resumos e Mapas mentais marcados na ordem de exibição, com verificação de cancelamento entre etapas e isolamento de falhas
- [x] 2.2 Implementar a etapa de aquisição de notícias no lote reutilizando `executar_noticias` e o housekeeping de deduplicação para a data de referência, com resultado de adquiridos/falha/cancelamento, verificando em `tests/test_presentation/test_documentos_watchlist_job.py`
- [x] 2.3 Implementar no worker a detecção de notícias pendentes a partir do cache e o resumo em lote de notícias com `executar_resumos`, reutilizando a regra/ordem de `application/noticias/lote.py`, sem diálogo de finalização e após os resumos de documentos, verificando cenários de ordem, cota, cancelamento e persistência nos testes de job
- [x] 2.4 Estender `ResultadoLoteDocumentos` e a mensagem agregada para notícias e resumos de documentos/notícias, incluindo somente etapas executadas e distinguindo sucesso, novidades, falhas e cancelamento, verificando em `tests/test_presentation/test_documentos_watchlist_job.py` e testes de resultado/mensagem

## 3. Integração GUI, background e cancelamento

- [x] 3.1 Adicionar limite de inatividade opcional por job em `BackgroundManager`/`JobHandle` (`submit(..., limite_inatividade_s=...)`), usando-o no watchdog quando presente e mantendo o limite global nos demais jobs, verificando em `tests/test_presentation/test_background_manager.py`
- [x] 3.2 Atualizar `DocumentosWatchlistActionsMixin` para validar as guardas, abrir o diálogo, submeter o lote apenas após OK com a seleção e `limite_inatividade_s=600.0`, preservando cancelamento e recarga dos painéis afetados (Documentos, Notícias e Mapa Mental), verificando em `tests/test_presentation/test_documentos_watchlist_actions.py`
- [x] 3.3 Atualizar os textos/documentação que citam o botão antigo (orientação, `README.md` ou docs afetados) e os testes de apresentação impactados, verificando que não restam referências ao tooltip antigo como ação ativa
- [x] 3.4 Garantir que o resumo de notícias executado pelo lote "Atualizar tudo" não exponha confirmação de finalização, verificando os testes do lote e de `tests/test_presentation/test_noticias_panel.py` impactados

## 4. Verificação de integração e qualidade

- [x] 4.1 Executar os testes direcionados do diálogo, actions, job, resultado/mensagem, background manager, wiring/tooltip e notícias impactados e corrigir regressões
- [x] 4.2 Executar `make lint`, `make complexity` e `openspec validate atualizar-tudo-selecao` e corrigir os alertas introduzidos pela mudança
