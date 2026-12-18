# Design

## Context

Ver `proposal.md` — Why e as specs delta para os requisitos. O botão de watchlist é criado em `app_wiring._wire_watchlist_action_buttons` e chama `DocumentosWatchlistActionsMixin._on_atualizar_todos_documentos`, que submete um único job (`documentos_watchlist_job.GRUPO`) cancelável ao `BackgroundManager`. O worker executa documentos por ticker, depois resumos de documentos e mapas mentais. A aquisição/resumo de notícias já existe em `noticias_job.executar_noticias` e no fluxo `ResumosActionsMixin._resumir_noticias_pendentes`/`executar_resumos`, e o watchdog do `BackgroundManager` usa um único limite global de inatividade (`LIMITE_INATIVIDADE_S = 120.0`).

## Goals / Non-Goals

**Goals:**
- Selecionar etapas em diálogo modal antes de qualquer trabalho.
- Executar somente as etapas marcadas, na ordem Documentos → Notícias → Resumos → Mapas mentais, de forma independente e cancelável.
- Fazer "Resumos" abranger documentos pendentes da watchlist e notícias pendentes.
- Dar ao job do lote limite de inatividade próprio de 600 s, sem afetar os demais jobs.
- Preservar progresso, bloqueio global, isolamento de falhas e desfecho agregado.

**Non-Goals:**
- Alterar os fluxos individuais dos botões "Atualizar" de Documentos/Notícias, "Resumir pendentes" ou "Atualizar mapa".
- Alterar regras de detecção/ordem/persistência de resumos ou de mapas mentais.
- Executar notícias quando a watchlist estiver vazia (mantém a guarda atual do botão).
- Mudar o limite global de watchdog.

## Decisions

### 1. Diálogo modal com seleção pura

Criar um diálogo `tk.Toplevel` modal (`transient`, `grab_set`, sem redimensionar), no padrão de `FundamentalFilterDialog`/`LLMConfigDialog`, separado em módulo próprio. A seleção é representada por um modelo simples com quatro booleanos na ordem de exibição (`documentos`, `noticias`, `resumos`, `mapas_mentais`), com defaults `True, True, False, False`.

- Labels incluem custo/resumo: "Documentos — custo leve", "Notícias — custo leve", "Resumos — custo médio (requer IA)", "Mapas mentais — custo alto (requer IA, demorado)".
- A disponibilidade de IA é consultada via callback do host; sem IA, os checkboxes de Resumos e Mapas mentais ficam desabilitados e desmarcados.
- OK só é habilitado com ao menos um item marcado; Cancelar retorna `None`.
- A ação valida watchlist não vazia, ausência de lote ativo e aquisição disponível antes de abrir o diálogo.

Alternativa descartada: usar `messagebox` com opções fixas. Não suporta múltiplos checkboxes nem estado habilitado por disponibilidade de IA.

### 2. Orquestração condicional no job do lote

`executar_atualizacao_watchlist` recebe a seleção (e recursos de notícias além dos atuais). Cada etapa tem execução própria e só ocorre se marcada:

1. **Documentos**: mantém `_executar_atualizacoes` (documentos, renda fixa e deduplicação).
2. **Notícias**: novo `_executar_noticias_watchlist`, que chama `noticias_job.executar_noticias` com `reference_date` e `_deduplicar_noticias`, usando o token do job e o bloqueio de escrita existente.
3. **Resumos**: executa a parte de documentos (`_executar_resumos_watchlist` atual) e, em seguida, a parte de notícias.
4. **Mapas mentais**: mantém `executar_mapas_watchlist`.

Entre etapas e dentro dos laços, o token é verificado; ao cancelar, as etapas seguintes não iniciam e o resultado parcial das anteriores é preservado. Se uma etapa falhar, as demais selecionadas continuam, conforme o isolamento já existente.

Alternativa descartada: submeter quatro jobs separados. Perderia o bloqueio global único, a barra de progresso contínua e o cancelamento coordenado de todo o fluxo.

### 3. Resumos de notícias no worker sem tocar no Tk

O passo de resumos de notícias não pode depender da árvore Tk já remontada: após a aquisição, o painel pode estar desatualizado. O worker deve obter os itens pendentes a partir do cache (catálogo/índices e serviço de resumo), aplicando a mesma regra de pendência e ordenação de `application/noticias/lote.py` (categorias de topo e data decrescente, resumo truncado, ausência definitiva e apontador não resolvido). Em seguida chama `executar_resumos` com o painel de notícias (mesma interface usada pelo lote de "Resumir pendentes", com `persistir_no_lote`), registrando contagem, falhas, não conclusivos, cota esgotada e cancelamento no resultado agregado, sem acionar os diálogos de finalização da ação manual.

Alternativa descartada: ler `NoticiasPanel.pendentes_ordenados()` na thread do Tk antes do job. Ignoraria notícias recém-adquiridas e poderia ficar defasado após a aquisição.

### 4. Resultado e mensagem agregados

Estender `ResultadoLoteDocumentos` com os dados de notícias (adquiridas, falha, cancelamento) e separar os totais de resumos de documentos e de notícias. A mensagem de desfecho só inclui as partes das etapas efetivamente executadas. Ao terminar, recarregar: painel de Documentos (comportamento atual), árvore de Notícias quando a etapa de notícias ou resumos de notícias rodou, e painel de Mapa Mental quando mapas rodaram.

### 5. Limite de inatividade por job

Adicionar `limite_inatividade_s: float | None = None` a `BackgroundManager.submit` e a `JobHandle`. No watchdog, usar `handle.limite_inatividade_s` quando definido; caso contrário, o limite global. O lote de "Atualizar tudo" passa `600.0`, sem chamar `definir_limite_inatividade` nem alterar outros jobs. O progresso continua renovando `ultima_atividade`; `descrever` não renova.

Alternativa descartada: alterar o limite global no início do lote. Afetaria jobs paralelos e exigiria restauração sujeita a corrida.

### 6. Tooltip e textos

Alterar o tooltip em `app_wiring.py` para "Atualizar tudo" e atualizar referências na orientação de Mapa Mental e nas specs/testes que nomeiam o botão.

## Risks / Trade-offs

- **Notícias pendentes no worker** → derivar pendências do cache com as mesmas funções puras da aplicação e cobrir com testes de lote (sem Tk) para evitar leitura de widgets.
- **Custo/complexidade do job** → manter cada etapa em função própria, isolando testes de documento, notícia, resumo e mapa.
- **Cancelamento entre etapas** → verificar o token antes de cada etapa e ao final de cada ticker/item; testes com token solicitado no fim de uma etapa.
- **Diálogo em hosts de teste sem display** → concentrar a lógica de seleção/defaults em modelo testável e testes Tk condicionados a `DISPLAY`, seguindo o padrão da suíte.
- **Timeout de 600 s** → aplicar somente ao handle do lote; testes do watchdog garantem que outro job no mesmo gerenciador continua em 120 s.
