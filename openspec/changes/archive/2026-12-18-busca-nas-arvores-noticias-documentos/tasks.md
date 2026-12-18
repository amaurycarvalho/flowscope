# Tasks

## 1. Validação e casamento compartilhados

- [x] 1.1 Implementar em `src/flowscope/application/documentos/busca.py` a validação da consulta e o casamento compartilhados: campo vazio bloqueado em ambos os modos, sem regex mínimo de 3 caracteres contando espaços sem `strip`, case-insensitive via `casefold`, regex compilada com `BuscaRegex` (case preservado, proteção contra padrões catastróficos e timeout) e mapeamento de falhas para mensagens; verificar com testes unitários em `tests/test_application/test_busca_documentos.py` cobrindo vazio, curta, três espaços, casefold, regex válida/inválida/insegura, case-sensitive e timeout

## 2. Modelo headless da árvore e busca em cache

- [x] 2.1 Implementar em `src/flowscope/presentation/gui/charts/busca_arvore.py` o snapshot `NoBusca` a partir das linhas e mapas da árvore (pai, ordem, rótulo, textos inline e referência de arquivo/escopo/chave) e o cálculo puro de nós visíveis: folhas correspondentes com ancestrais, rótulo de agrupamento correspondente mantendo a subárvore e nenhum nó quando não há correspondência; verificar com testes headless em `tests/test_presentation/test_busca_arvore.py` cobrindo rótulos, agrupamentos e ancestrais

- [x] 2.2 Implementar o worker headless de busca que lê o texto extraído em cache por `textos(escopo)` com fallback para `obter`, casa rótulo, resumo curto, resumo longo, texto extraído e textos inline (Guidance/Direitos/títulos), respeita cancelamento e nunca chama extração, download ou resumo; verificar com testes headless com store falso cobrindo cache em massa, fallback, texto ausente sem extração, cancelamento e timeout de regex

## 3. Controles e aplicação do filtro na árvore

- [x] 3.1 Criar `src/flowscope/presentation/gui/widgets/busca_toolbar.py` com o cluster reutilizável alinhado à direita (campo de texto, checkbox `Regex` default falso e botão de busca com `edit-find.png`, sem botão de limpeza), busca disparada apenas pelo botão, esvaziar o campo por completo acionando a limpeza, botão desabilitado com campo vazio, fallback textual sem `icon_loader` e decisão de estado testável sem Tk; verificar com testes headless em `tests/test_presentation/test_busca_toolbar.py` e manter o orçamento de UI em `142`

- [x] 3.2 Criar `src/flowscope/presentation/gui/charts/busca_arvore_mixin.py` com submissão em background (`LATEST_WINS`), captura de estrutura/expansão original, aplicação por `detach` e restauração por `move` em ordem top-down, preservação ou limpeza de seleção/preview, estado vazio de “Nenhum resultado”, descarte por geração e cancelamento em remontagem/troca de ticker; verificar com testes headless usando árvore/view falsa em `tests/test_presentation/test_busca_arvore_mixin.py` cobrindo aplicar, limpar, seleção visível/oculta, resultado obsoleto e restauração de ordem/expansão

## 4. Integração na sub-aba Notícias

- [x] 4.1 Injetar `icon_loader` em `NoticiasPanel` e em `app_tab_layout.py`, adicionar o cluster de busca alinhado à direita após "Resumir pendentes" e integrar o mixin de busca; verificar com testes existentes de `tests/test_presentation/test_noticias_panel.py` e novos testes headless de integração/wiring sem aumentar o orçamento de UI

- [x] 4.2 Conectar a busca da sub-aba Notícias ao snapshot das notícias (`itens`/`grupos`), ao cache de textos (`NOTICIAS`), à limpeza/restauração e ao descarte do filtro na remontagem; verificar com testes headless cobrindo correspondência por resumo/texto, estado sem resultados, limpeza, preservação de seleção e remontagem durante busca

## 5. Integração na sub-aba Documentos

- [x] 5.1 Injetar `icon_loader` em `DocumentTreePanel` e em `app_tab_layout.py`, adicionar o cluster de busca ao `DocumentPanelBuildMixin` após "Resumir pendentes" e integrar o mixin de busca; verificar com testes existentes de `tests/test_presentation/test_document_tree_panel.py` e novos testes headless de toolbar/wiring sem aumentar o orçamento de UI

- [x] 5.2 Conectar a busca de Documentos ao snapshot completo (arquivos, Guidance, Direitos e obrigações e títulos), ao cache de textos do ticker atual e à troca de ticker/remontagem; verificar com testes headless cobrindo texto de guidance/título, resumo/texto de arquivo, troca de ticker descartando busca obsoleta, limpeza e preservação de seleção/preview

## 6. Orientação e documentação das sub-abas

- [x] 6.1 Atualizar em `src/flowscope/presentation/gui/app_tabs.py` os textos de orientação de "Notícias" e "Documentos" para mencionar campo de busca, checkbox `Regex`, botão `edit-find.png`, acionamento somente pelo botão, busca apenas em cache e restauração ao esvaziar completamente o campo, sem mencionar botão de limpeza; verificar com testes de conteúdo de orientação cobrindo as menções obrigatórias nas duas sub-abas

## 7. Verificação integrada

- [x] 7.1 Executar `make lint` e verificar que o comando termina sem erros
- [x] 7.2 Executar `make complexity` e verificar que o comando termina sem erros
- [x] 7.3 Executar os testes relacionados/impactados (`tests/test_application/test_busca_documentos.py`, `tests/test_presentation/test_busca_arvore.py`, `tests/test_presentation/test_busca_toolbar.py`, `tests/test_presentation/test_busca_arvore_mixin.py`, `tests/test_presentation/test_noticias_panel.py`, `tests/test_presentation/test_document_tree_panel.py`, `tests/architecture/test_ui_test_budget.py` e testes de orientação) e verificar que todos passam
- [x] 7.4 Executar `openspec validate "busca-nas-arvores-noticias-documentos"` e verificar que a change está válida
- [x] 7.5 Revisar o diff e confirmar que o orçamento de UI permanece em `142`, sem alterações fora do escopo ou novas extrações/downloads durante a busca

## Workflow follow-up

- Iniciar a implementação somente quando o usuário solicitar o fluxo de apply.
- Arquivar a change após revisão e verificações aprovadas.
