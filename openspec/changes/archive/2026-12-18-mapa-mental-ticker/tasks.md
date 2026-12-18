# Tasks

## 1. Domínio do mapa mental

- [x] 1.1 Criar `src/flowscope/domain/mapa_mental/` com enums e dataclasses imutáveis (grupos, classificação, certeza, materialidade, horizonte, evidência, elemento, relação, unidade de investigação e mapa) e verificar com `pytest tests/test_domain/test_mapa_mental.py`
- [x] 1.2 Implementar validação estrutural pura (IDs estáveis, referências de relação/evidência existentes, grupo válido, descarte de elemento sem origem rastreável) e verificar cenários de válido/inválido nos testes de domínio
- [x] 1.3 Implementar serialização determinística em Markdown (agrupamentos, elementos, classificação, relações e referências de evidência) e verificar com teste de snapshot/ordem determinística
- [x] 1.4 Implementar função pura de derivação da árvore hierárquica do mapa (raiz ticker → grupos → elementos folha, com detalhes Markdown por nó/subárvore) e verificar com teste de estrutura e agrupamentos vazios

## 2. Porta e store JSON do mapa

- [x] 2.1 Criar a porta `MindMapStore` em `src/flowscope/application/mapa_mental/portas.py` (obter, salvar, listar tickers válidos, caminhos) e verificar com fake nos testes de aplicação
- [x] 2.2 Implementar `JsonMindMapStore` em `src/flowscope/infrastructure/mind_map_store.py` em `~/.cache/flowscope/mind-maps/<TICKER>.json` com escrita atômica e lock, e verificar criação/leitura/sobrescrita em `tests/test_infrastructure/test_mind_map_store.py`
- [x] 2.3 Tornar a leitura tolerante a arquivo ausente, JSON inválido, schema desconhecido e campos essenciais inválidos (log de aviso e `None`) e verificar os cenários nos testes de infraestrutura
- [x] 2.4 Expor listagem apenas de tickers com mapa válido e `paths()` dos arquivos de cache e verificar omissão de corrompidos e caminhos retornados nos testes

## 3. Coleta de fontes e triagem de notícias

- [x] 3.1 Criar protocolos/adaptadores de coleta em `src/flowscope/application/mapa_mental/fontes.py` para documentos do ticker (resumo longo/curto/texto em cache, chave estável e hash de conteúdo) e verificar com catálogo fake em `tests/test_application/test_mapa_mental_fontes.py`
- [x] 3.2 Implementar coleta de notícias com pré-filtro determinístico por ticker e limite de candidatas e verificar menção em título/resumo/texto, case-insensitive e itens sem conteúdo nos testes
- [x] 3.3 Implementar triagem LLM de notícias com resposta estruturada, cache por hash em `triagem_noticias` e reutilização sem nova chamada; verificar com LLM fake, cache hit, irrelevante e falha de triagem
- [x] 3.4 Verificar ausência de fontes elegíveis (retorno de estado sem geração) e que a coleta nunca baixa, extrai ou resume conteúdo

## 4. Analistas, prompts e atualização incremental

- [x] 4.1 Criar prompts versionados em `src/flowscope/application/mapa_mental/prompts.py` para Questionador, Respondedor, Consolidador e triagem, com `PROMPT_VERSION = "3"`, limites de saída do Consolidador (máx. 20 elementos/10 relações, campos compactos) e verificar presença das orientações de evidência, classificação, RCA/5 Whys/Ishikawa, A3 e ausência de recomendação de compra/venda
- [x] 4.2 Implementar parser/validador JSON tolerante (bloco cercado/cru, retry único em falha, descarte de fonte inexistente, normalização de IDs e recuperação de objetos completos em listas truncadas) e verificar casos válidos/inválidos em `tests/test_application/test_mapa_mental_parser.py`
- [x] 4.3 Implementar recuperação lexical de evidências entre fontes (índice em memória, trechos limitados) e verificar priorização de trechos relevantes e ausência de fontes fora da coleta
- [x] 4.4 Implementar o pipeline Questionador → Respondedor → Consolidador em lotes de fontes/perguntas, com divisão recursiva em resposta inválida, orçamentos de fontes, perguntas e rodadas, novas perguntas limitadas e preservação de evolução/contradições; verificar com LLM fake sequencial em `tests/test_application/test_mapa_mental_pipeline.py`
- [x] 4.5 Implementar atualização incremental: reaproveitar fontes com hash inalterado, reprocessar novas/alteradas, reprocessar todas quando modelo/prompt mudar em atualização explícita e retornar `ja_atualizado` sem IA quando nada mudou; verificar cada cenário nos testes
- [x] 4.6 Garantir que falha/cancelamento/saída inválida preserve o mapa anterior e que resultado só seja gravado após consolidação válida; verificar com LLM fake que lança erro e com store fake
- [x] 4.7 Verificar que `Mudança de IA não altera cache` (somente leitura do store não modifica arquivo) e que o pipeline rejeita conclusão sem evidência rastreável
- [x] 4.8 Aplicar proteção contra truncamento do Consolidador (até 40 unidades em rodízio por fonte, evidências/trechos compactados, limite de 20 elementos/10 relações) e recuperação de listas JSON parciais com `extrair_lista_parcial`, mantendo falha segura do cache; verificar em testes de parser/pipeline

## 5. Composição e wiring

- [x] 5.1 Criar adaptadores/composição do mapa em `src/flowscope/presentation/composicao.py` (`JsonMindMapStore`, coletor, caso de uso, fábrica LLM, disponibilidade) e verificar com `tests/test_presentation/test_composicao.py`
- [x] 5.2 Expor o store/paths do mapa no `Nucleo` e no wiring da GUI/Chat/CLI/MCP (`app_wiring.py`/`app_layout.py`/`cli.py`) e verificar com testes de wiring existentes/novos
- [x] 5.3 Verificar guardrails de camadas (`tests/architecture/test_layer_boundaries.py`) sem imports de infraestrutura em `application`/`domain`

## 6. Sub-aba "Mapa Mental" na GUI

- [x] 6.1 Registrar `Mapa Mental` após `Documentos` em `app_tabs.py` (`TAB_CONFIGS`, `ENABLED_TABS`, `TAB_CONTENT`) e verificar ordem, texto de orientação e restauração de sub-aba em `tests/test_presentation/test_mapa_mental_panel.py`
- [x] 6.2 Criar `MindMapTreeView`/painel em `src/flowscope/presentation/gui/charts/` com treeview única enraizada no ticker, rolagem horizontal, largura automática, tags visuais, expandir/recolher e elementos como folhas (Descrição/Premissas/Evidências/Conexões no Markdown da folha), além de painel lateral `ReadonlyText(wrap=WORD)` com o Markdown do nó selecionado e de toda a subárvore; verificar renderização headless
- [x] 6.3 Implementar toolbar com `Atualizar mapa` (desabilitado sem IA e durante job), `Copiar mapa`, `SeletorModelo` e configuração reutilizados e verificar estados em testes headless
- [x] 6.4 Implementar estado vazio com orientação para gerar o mapa e troca de ticker carregando apenas cache, e verificar ausência de chamada de IA e limpeza da visualização anterior
- [x] 6.5 Implementar cópia Markdown via callback do app com `pyxclip`/fallback e desabilitar o botão quando não houver mapa; verificar `texto_markdown()` e estado do botão em testes
- [x] 6.6 Integrar o painel na troca de ticker, `_deve_atualizar`, `_TICKER`, `_on_provider_changed`, `app_status.py` e desabilitar/ignorar o botão global de cópia em `app_csv.py`/`app_tab_actions.py`; verificar com `tests/test_presentation/test_app_wiring.py` e `test_app_csv`/testes de aba
- [x] 6.7 Verificar que `DocumentTreePanel`, árvore de Documentos e `Resumir pendentes` não recebem item nem gatilho de mapa mental (testes existentes + novo teste de não regressão)
- [x] 6.8 Garantir que clicar em qualquer nó exiba no painel lateral o Markdown da subárvore e que `Descrição`/`Premissas`/`Evidências`/`Conexões` não sejam nós da treeview; verificar em `tests/test_domain/test_mapa_mental.py` e `tests/test_presentation/test_mapa_mental_panel.py`

## 7. Ação de atualização em background

- [x] 7.1 Criar job `src/flowscope/presentation/gui/mapa_mental_job.py` e mixin `app_mapa_mental_actions.py` submetendo atualização via `BackgroundManager` (`grupo="mapa-mental"`, `LATEST_WINS`, cancelável) sob `bloqueio_de_escrita()` e verificar com background fake em `tests/test_presentation/test_app_mapa_mental_actions.py`
- [x] 7.2 Implementar fases/progresso numérico 0–100 compatível com callbacks legados, guarda de escopo (ticker + geração), descarte de resultado obsoleto, estados de botão e mensagens de sucesso/erro/cota, e verificar cada cenário nos testes
- [x] 7.3 Verificar que sucesso recarrega o painel, que falha/cancelamento preserva o cache e que troca de ticker durante execução não sobrescreve o mapa exibido
- [x] 7.4 Integrar a fase de mapas mentais ao final do job `Atualizar todos os documentos` da watchlist (`documentos_watchlist_job.py`/`app_documentos_watchlist_actions.py`): com IA configurada, gerar ou atualizar incrementalmente os mapas dos tickers do lote após o resumo automático, retornar `ja_atualizado` sem IA quando nada mudou, pular tickers sem fonte e pular a fase inteira sem IA configurada; verificar em `tests/test_presentation/test_documentos_watchlist_job.py`
- [x] 7.5 Estender o progresso (escalando o progresso interno de cada ticker para a faixa global do lote), o resultado e a mensagem agregada do lote (`documentos_watchlist_resultado.py`) com o desfecho dos mapas mentais (atualizado, sem novidade, sem fonte, falha, cota/cancelado) e recarregar o painel "Mapa Mental" ao finalizar; verificar isolamento de falha por ticker, cancelamento/cota esgotada sem sobrescrever cache, IA inativa e recarga do painel em `tests/test_presentation/test_documentos_watchlist_actions.py` e testes de mensagem/resultado
- [x] 7.6 Propagar o progresso numérico 0–100 do caso de uso pelo job manual e pelo lote da watchlist até a barra de status, com escala por ticker e testes de compatibilidade com callbacks antigos

## 8. Ramo `/mapa-mental` no Chat AI

- [x] 8.1 Criar `FonteMapaMental` em `src/flowscope/application/chat/mapa_mental.py` com estrutura `/mapa-mental/<ticker>/{meta,indice,grupos/<slug>/elementos/<id>,relacoes,questoes-em-aberto}`, campos pesquisáveis, classificação/confiança/evidências e omissão de ticker sem cache/corrompido; verificar em `tests/test_application/test_chat_mapa_mental.py`
- [x] 8.2 Atualizar `manifesto.py` (mapa canônico, descrição, playbook, lista de tickers, exclusão de `/mapa-mental/` dos metadados automáticos e anúncio apenas quando presente) e verificar estabilidade do manifesto e teto de tokens em `tests/test_application/test_chat_manifesto.py`
- [x] 8.3 Plugar `FonteMapaMental` em `ChatPanel.montar_arvore` e em `cli.montar_core_navegacao`, incluindo paths de `mind-maps` na assinatura de estado, e atualizar `TAB_CONTENT` do Chat AI; verificar com `tests/test_presentation/test_chat_*`, `test_cli_nav.py` e cenário de cache atualizado invalidando navegação
- [x] 8.4 Verificar que o chat apenas lê o cache, não gera mapa mental e que a busca determinística encontra campos de classificação, texto e evidências

## 9. Exposição no servidor MCP

- [x] 9.1 Verificar que `flowscope mcp` expõe `/mapa-mental` pelas tools existentes `nav_listar`, `nav_obter`, `nav_contar`, `nav_existe`, `nav_buscar`, `nav_buscar_semantico` e `nav_manifesto`, sem novas tools, em testes de `tests/test_presentation/test_mcp*`
- [x] 9.2 Verificar ausência de `/mapa-mental` sem cache, omissão de arquivo corrompido, somente leitura/sem geração e visibilidade em nova instância após atualização do cache

## 10. Verificação da change

- [x] 10.1 Executar testes direcionados de domínio, aplicação, infraestrutura, apresentação, chat e MCP impactados pela change e corrigir falhas (`pytest` dos arquivos criados/alterados)
- [x] 10.2 Executar `make lint` e corrigir apontamentos em `src/`
- [x] 10.3 Executar `make complexity` e corrigir violações de complexidade/tamanho introduzidas
- [x] 10.4 Verificar o orçamento de testes de UI (`tests/architecture/test_ui_test_budget.py`) e manter o teto, preferindo testes headless

## Workflow follow-up

- Manual do usuário (apenas se desejar verificação ampla): executar `make test` e/ou `make quality-gate` antes do release.
- Arquivar a change após revisão e implementação aprovadas.
