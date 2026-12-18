# Design

## Context

Ver `proposal.md` — Why. As sub-abas "Notícias" e "Documentos" usam `DocumentTreeView` como base da árvore, com mapas de folhas de arquivo (`itens`), agrupamentos (`grupos`), folhas de guidance (`guidances`) e títulos. Os resumos curto/longo já chegam em `DocumentoArquivo`; o texto extraído fica no `DocumentTextStore`, por escopo/chave, e pode ser lido em massa por `textos(escopo)` no armazenamento concreto (em Notícias, mesclando os shards). Os painéis já criam `BackgroundManager` próprio para trabalhos de preview e o app injeta os ícones via `icon_loader` em painéis que os usam.

## Goals / Non-Goals

**Goals:**
- Reutilizar uma única validação/casamento e um único cluster de busca entre os dois painéis.
- Manter a árvore completa em memória e apenas ocultar/restaurar linhas, preservando mapas, seleção e expansão.
- Executar leitura de cache e casamento fora da thread do Tk, descartando resultados obsoletos.

**Non-Goals:**
- Extrair ou baixar conteúdo ausente durante a busca.
- Buscar em arquivos que não estejam no cache local ou alterar resumos/cache.
- Introduzir busca incremental por digitação, destaque de trechos ou navegação entre ocorrências.

## Decisions

### 1. Separar regra pura, modelo de árvore e integração Tk

Criar:
- `application/documentos/busca.py`: validação da consulta (`vazia`, `curta`, `regex inválida/insegura`), compilação via `BuscaRegex` existente e função de casamento. A consulta não-regex usa `casefold()` sobre `len(texto) >= 3` sem `strip`; regex mantém o case e usa timeout/proteção contra ReDoS.
- `presentation/gui/charts/busca_arvore.py`: snapshot headless (`NoBusca` com iid, pai, rótulo, textos inline e referência de texto em cache), leitura em massa/fallback do `DocumentTextStore`, casamento e cálculo do conjunto de nós visíveis (folhas correspondentes + ancestrais; agrupamento correspondente inclui sua subárvore).
- `presentation/gui/widgets/busca_toolbar.py`: cluster visual reutilizável (campo, checkbox `Regex`, botão `edit-find.png`, tooltips e estado habilitado por campo vazio); o esvaziamento completo do campo aciona a limpeza.
- `presentation/gui/charts/busca_arvore_mixin.py`: orquestração na thread do Tk, submissão do job e aplicação/restauração por `detach`/`move` na `Treeview`.

Alternativa considerada: reconstruir a árvore filtrada a partir do catálogo. Foi descartada porque exigiria recriar iids/mapas e perderia seleção/expansão; filtrar as linhas existentes mantém o modelo intacto.

### 2. Capturar snapshot e preservar estrutura original

Antes do primeiro filtro, capturar por nó o pai, a ordem entre irmãos e o estado `open`, além de rótulos e conteúdos pesquisáveis. Para aplicar, ocultar apenas subárvores sem correspondência com `tree.detach` e abrir os ancestrais dos resultados; para limpar, reinserir em ordem top-down com `tree.move`, restaurando o estado `open` capturado. A seleção é preservada se o nó continuar visível; caso contrário, é removida e a pré-visualização é limpa. Ao remontar a árvore (atualização, novo ticker ou lote), o filtro é descartado e a busca em andamento é invalidada por geração.

Alternativa considerada: manter listas separadas de visíveis e reconstruir o widget. Foi descartada para evitar corromper os mapas iid → arquivo/grupo usados pela pré-visualização e pelas ações.

### 3. Busca em background com `LATEST_WINS`

Submeter a leitura/casamento a um `BackgroundManager` do painel, em grupo próprio de busca e política `LATEST_WINS`, com token de cancelamento verificado entre nós e durante a varredura de textos. O worker recebe apenas dados simples (sem widgets), retorna os iids correspondentes; a aplicação do filtro ocorre no callback da thread do Tk. Além do cancelamento do gerenciador, um contador de geração garante que resultado de busca antiga ou de outro ticker não altere a árvore atual.

Alternativa considerada: busca síncrona na thread do Tk. Foi descartada porque Notícias pode ter muitos itens e textos grandes, além de a leitura dos shards bloquear a interface.

### 4. Conteúdo pesquisável e sem efeitos colaterais

Para folhas de notícia/documento, o snapshot leva rótulo, `short_summary` e `long_summary`; o worker lê o texto extraído do cache por escopo/chave, usando `textos(escopo)` quando disponível e `obter` como fallback. Para agrupamentos, títulos e folhas de guidance, o snapshot leva o rótulo e os textos já disponíveis em `Agrupamento.texto`/`EntradaGuidanceArvore.texto`. A busca nunca chama extração, download, resumo ou resolução de vínculo. A ausência de texto em cache apenas não contribui para o casamento daquela folha.

### 5. Interface e feedback

O cluster é empacotado com `side=tk.RIGHT` na mesma barra, logo após "Resumir pendentes"; a ordem interna é campo, checkbox `Regex` e botão de busca, sem botão de limpeza. O botão de busca fica desabilitado quando o campo está vazio. Digitar texto não vazio não filtra; ao apagar todo o conteúdo do campo, o callback de limpeza restaura a árvore e cancela busca em andamento. Erros de validação, regex e timeout são exibidos via `status_callback` já existente, sem modal e sem tocar na árvore. Quando não há resultados, exibe-se o estado vazio do painel com mensagem própria, mantendo a árvore oculta até o campo ser esvaziado. Os painéis recebem `icon_loader` opcional por injeção em `app_tab_layout.py`, com fallback textual quando ausente em testes.

## Risks / Trade-offs

- [Leitura de todos os shards de Notícias pode consumir memória/tempo] → leitura fora da thread do Tk, `LATEST_WINS`, cancelamento entre itens e cache em massa por escopo em vez de abrir o JSON por item.
- [Detach/move pode alterar ordem ou estado de expansão ao restaurar] → capturar pai, ordem e `open` antes do primeiro filtro e restaurar top-down; cobrir com teste headless de estrutura usando árvore falsa.
- [Regex do usuário pode causar backtracking catastrófico] → reutilizar `BuscaRegex` com bloqueio heurístico e timeout, convertendo falhas em mensagem de status sem alterar a árvore.
- [Muitos nós ocultos podem deixar seleção apontando para item invisível] → validar visibilidade da seleção após aplicar e limpar seleção/preview quando oculta.
- [Alteração da árvore durante busca pode aplicar resultado obsoleto] → incrementar geração em toda remontagem/troca de ticker e descartar callbacks de geração antiga.

## Migration Plan

Mudança aditiva, sem migração de dados ou cache. Rollback consiste em remover os controles de busca, o mixin e os módulos novos, mantendo intactos os formatos de catálogo, resumos e textos.

## Open Questions

Nenhuma.
