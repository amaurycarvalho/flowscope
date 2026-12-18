# Design

## Context

Ver `proposal.md` — Why. O projeto separa `domain`, `application`, `infrastructure` e `presentation`, com o grafo de dependências neutro em `presentation/composicao.py`. A geração de IA existente usa `LLMPort` via `create_llm_provider(load_llm_config())`, caches JSON atômicos por ticker (ex.: `document-summaries/<TICKER>.json`, `guidance/<TICKER>.json`) e `BackgroundManager` com `Politica.LATEST_WINS` para trabalhos longos. O Chat AI e o MCP compartilham a montagem da árvore de conhecimento em `application/chat/montar.py`; o Chat panel e `presentation/cli.montar_core_navegacao` instanciam fontes distintas. O painel de Documentos é acoplado a resumo, preview, busca e guidance, por isso o mapa mental será uma sub-aba e um painel dedicados.

## Goals / Non-Goals

**Goals:**
- Persistir um mapa mental estruturado, incremental e rastreável por ticker.
- Gerar/atualizar somente por ação explícita, em background e com proteção contra concorrência e troca de escopo.
- Expor o mapa em uma treeview única e em Markdown copiável.
- Navegar o mapa pelo Chat AI e pelo MCP usando o ramo cache-only `/mapa-mental`.
- Manter o custo de IA limitado por orçamentos de fontes, perguntas e rodadas.

**Non-Goals:**
- Geração automática por duplo clique, por `Resumir pendentes` ou por alteração de configuração de IA. A atualização em lote ocorre apenas ao final de `Atualizar todos os documentos`, quando a IA está configurada.
- Alterar `DocumentTreePanel`, o fluxo de resumos de documentos/notícias ou criar item no treeview de Documentos.
- Baixar/adquirir documentos ou notícias durante a geração do mapa; a geração lê apenas caches locais.
- Criar novas tools MCP; a exposição usa as tools `nav_*` existentes.
- Recarregar dinamicamente o ramo do mapa em um servidor MCP já em execução.
- Gerar mapa por Chat AI, CLI `nav` ou MCP.

## Decisions

### 1. Domínio do mapa e classificação epistemológica

Criar `src/flowscope/domain/mapa_mental/` com dataclasses imutáveis e enums:

- `GrupoMapa`: `empresa_e_contexto`, `fatos_relevantes`, `fatos_acessorios`, `oportunidades`, `riscos_e_ameacas`, `relacoes_com_entidades`, `questoes_em_aberto`, `perspectivas_futuras`, `analise_swot`.
- `Classificacao`: `fato_documentado`, `declaracao`, `interpretacao`, `inferencia`, `hipotese`, `expectativa`, `nao_confirmado`.
- `Certeza`: `confirmada`, `provavel`, `hipotetica`; `Materialidade`: `alta`, `media`, `baixa`; `Horizonte`: `imediato`, `medio_prazo`, `estrutural`.
- `Evidencia`: `id_fonte`, `tipo_fonte`, `titulo`, `caminho_ou_url`, `data`, `trecho` opcional.
- `ElementoMapa`: `id` estável, `grupo`, `subgrupo`, `titulo`, `texto`, `classificacao`, `confianca`, `materialidade`, `horizonte`, `evidencias`, `premissas`, `condicoes_invalidacao`, `tags`, `atualizado_em`.
- `RelacaoMapa`: `id`, `origem_id`, `destino_id`, `tipo` (`causal`, `influencia`, `dependencia`, `contradicao`, `correlacao`, `associacao`), `sentido`, `descricao`, `certeza`, `evidencias`.
- `MapaMental`: `ticker`, `schema_version`, `prompt_version`, `modelo`, `criado_em`, `atualizado_em`, `fontes`, `investigacao`, `triagem_noticias`, `elementos`, `relacoes`, `questoes_abertas`, `evolucao`.
- `UnidadeInvestigacao`: `id_fonte`, `hash_fonte`, `pergunta`, `resposta`, `classificacao`, `certeza`, `evidencias`, `lacunas`, `novas_perguntas`, `rodada`.

O domínio também fornece funções puras de ordenação determinística, validação estrutural e serialização Markdown hierárquica. A árvore da GUI e o ramo `/mapa-mental` são derivados deterministicamente do mesmo modelo, garantindo paridade GUI/Chat/MCP.

Alternativa descartada: usar JSON livre por prompt. Isso dificultaria validação, caching incremental, cópia Markdown e navegação por caminhos.

### 2. Store JSON atômico por ticker

Criar a porta `MindMapStore` em `application/mapa_mental/portas.py` e o adaptador `JsonMindMapStore` em `infrastructure/mind_map_store.py`:

- Diretório `~/.cache/flowscope/mind-maps/`; arquivo `<TICKER>.json` (ticker normalizado em maiúsculas).
- Estrutura raiz: `schema_version`, `prompt_version`, `modelo`, `ticker`, `criado_em`, `atualizado_em`, `fontes` (mapa `chave_fonte -> {tipo, titulo, caminho, data, hash, processado_em}`), `triagem_noticias` (mapa `hash_noticia -> {relevante, motivo, triado_em, prompt_version, modelo}`), `investigacao` (unidades por fonte e rodada), `mapa` (elementos, relações, questões em aberto, evolução).
- Escrita atômica (arquivo temporário único + `os.replace`) sob `threading.Lock` por processo, seguindo `JsonDocumentSummaryStore`/`JsonGuidanceStore`.
- Leitura tolerante: ausente → `None`; JSON inválido, schema desconhecido ou campos essenciais inválidos → log de aviso e `None`. Nunca lançar exceção para a GUI/chat/MCP.
- O store expõe leitura por ticker e listagem de tickers com mapa válido; não lê `config.json` de LLM nem um modelo específico para decidir validade — mudança de IA não invalida nem apaga o cache.
- Hash de fonte: SHA-256 do conteúdo normalizado disponível (resumo longo+curto ou texto extraído) + metadados estáveis (título, data, categoria). Chave da fonte reutiliza `chave_documento` para documentos e a chave relativa/hash para notícias.
- `paths()` devolve os caminhos dos arquivos de mapa para inclusão na assinatura de estado do Chat AI.

### 3. Coleta de fontes e seleção de notícias

Criar `application/mapa_mental/fontes.py` com protocolos de leitura e um coletor de aplicação:

- Documentos: obtém o catálogo do ticker (cache-only) e usa `short_summary`, `long_summary` e/ou texto extraído em cache; documentos sem conteúdo utilizável são omitidos. Fonte identificada por `chave_documento`.
- Notícias: lê o catálogo global de notícias em cache e aplica pré-filtro determinístico por menção ao ticker no título, resumo ou texto (comparação case-insensitive com limite de token de ticker). Candidatas passam por triagem LLM em lote/individual, com resposta estruturada `{relevante: bool, motivo: str}`; o resultado fica em `triagem_noticias` do mapa do ticker, chaveado pelo hash do conteúdo da notícia. Triagem de um hash já cacheado é reutilizada. Falha de triagem loga aviso e exclui a candidata daquela execução (não inventa relevância).
- Limites padrão configuráveis por constantes: máximo de fontes por execução (ex.: 40), máximo de caracteres por fonte enviado ao analista (ex.: 8.000, priorizando resumo longo, depois curto, depois trecho do texto) e máximo de candidatas de notícia triadas por execução (ex.: 30).
- A coleta nunca baixa, extrai nem resume conteúdo; apenas lê caches existentes.

Alternativa descartada: usar todas as notícias em cache. O volume e a falta de vínculo por ticker tornariam a análise ruidosa e cara.

### 4. Pipeline dos três analistas e limites

Criar `application/mapa_mental/` com construtor de prompts, parsers/validadores JSON e caso de uso `AtualizarMapaMentalUseCase`:

1. **Planejamento incremental**: coleta fontes atuais, calcula hashes e compara com `MapaMental.fontes`. Se `prompt_version` ou `modelo` diferem do cache em uma atualização explícita, todas as fontes são reprocessadas; caso contrário, apenas novas/alteradas. Se nada mudou, retorna `ja_atualizado` sem chamar IA.
2. **Questionador (lotes de fontes)**: fontes pendentes são agrupadas em lotes de até 6 fontes / 18.000 caracteres; o Questionador recebe o conteúdo do lote, ticker e instruções de investigação; devolve JSON estrito com perguntas por fonte e por dimensão (fatos, impacto, oportunidade/risco, relações, contexto/evolução, perspectivas/incertezas, materialidade) e gatilhos causais (RCA/5 Whys/Ishikawa) quando aplicáveis. Máximo de perguntas por fonte (padrão 8); excesso é truncado com log.
3. **Respondedor (lotes de perguntas)**: recebe itens fonte+perguntas agrupados em lotes de até 6 fontes, 18.000 caracteres e 24 perguntas, além de trechos de evidência recuperados por busca lexical local nas demais fontes (índice em memória; sem embeddings). Devolve respostas estruturadas com classificação, evidências por `id_fonte` + trecho, confiança, lacunas e novas perguntas (limitadas). Quando não houver evidência, registra lacuna e questão em aberto; nunca completa com suposição. Resposta inválida de um lote com múltiplas fontes é dividida recursivamente antes de registrar lacuna.
4. **Consolidador**: recebe o mapa anterior (quando existir), até 40 unidades de investigação selecionadas em rodízio por fonte (máximo de 200 unidades persistidas no histórico), com respostas/perguntas e evidências compactadas (até 2 evidências e trecho de 160 caracteres por unidade). Produz o mapa consolidado completo em JSON estrito, preservando evolução: elementos anteriores são atualizados, complementados, marcados como contraditos/substituídos ou mantidos, com registro em `evolucao` (interpretação anterior, nova evidência, motivo da mudança). O prompt limita a saída a no máximo 20 elementos e 10 relações, textos concisos e listas opcionais curtas, para caber no limite de tokens de saída do provedor. O Consolidador integra RCA, 5 Whys e Ishikawa como relações/agrupamentos de causas e consequências, e organiza dimensões A3 dentro dos agrupamentos existentes. Relações sem evidência suficiente ficam como hipótese com premissas/condições de invalidação.
5. **Rodadas adicionais**: novas perguntas relevantes retornam ao Respondedor em follow-up por até `MAX_RODADAS` (padrão 2) e `MAX_PERGUNTAS_EXTRAS` (padrão 8), priorizando potencial de mudar a compreensão. Perguntas já respondidas no cache são reaproveitadas e não repetidas.
6. **Validação**: parsers aceitam JSON cercado ou cru (mesmo padrão tolerante de `aplicar_guidance`/protocolo do chat), validam schema, descartam referências a fontes inexistentes e normalizam IDs. Resposta inválida tenta uma correção uma vez; persistindo, a fonte é registrada como lacuna. Se a resposta do Consolidador vier truncada, objetos completos das listas `elementos`/`relacoes` são recuperados incrementalmente por `extrair_lista_parcial`. Se nenhuma consolidação válida for produzida, a atualização falha, registra aviso no log e o cache anterior é preservado.
7. **Persistência**: só o resultado consolidado válido é gravado ao final, de forma atômica; interrupção/cancelamento não grava parcialmente.

Os prompts são funções puras versionadas por `PROMPT_VERSION = "3"` e armazenados em `application/mapa_mental/prompts.py`; o chat/MCP não geram conteúdo. Incrementos de versão de prompt (ou troca de modelo) fazem uma atualização explícita reprocessar todas as fontes. Todas as chamadas usam `LLMPort.complete(...)`, tolerando `LLMRateLimitError` e demais `LLMError` conforme `mensagem_erro_llm` na apresentação.

### 5. Apresentação da sub-aba "Mapa Mental"

Criar `presentation/gui/charts/mapa_mental_panel.py` (painel e treeview, ou separar `mapa_mental_tree_view.py`) e `presentation/gui/app_mapa_mental_actions.py`:

- Registro: `TAB_CONFIGS` e `ENABLED_TABS` ganham `("Mapa Mental", None)` após `Documentos`; `TAB_CONTENT[("Análise do Ticker", "Mapa Mental")]` descreve objetivo e interpretação; `_build_ticker_tabs` cria o painel; `app_layout._TICKER` inclui `"Mapa Mental"`; `_deve_atualizar` inclui o painel (cache-only); `_sync_copy_button_for_tab` e `app_csv._texto_para_copiar` desabilitam/ignoram a cópia global na sub-aba; `_on_provider_changed` e restauração de sub-aba são compatíveis.
- Toolbar: `Atualizar mapa` (delegado a callback do app; habilitado apenas se `llm_configurada()`/`summary_service.disponivel()` e sem job ativo), `Copiar mapa`, `SeletorModelo` e botão de configuração com `config_port` e callbacks já usados em Documentos. `Copiar mapa` usa serializador Markdown determinístico do modelo em cache (sem IA); cópia via callback do app com o mesmo mecanismo `pyxclip`/fallback de `app_csv`.
- Treeview e detalhes: `ttk.Treeview(show="tree")` com raiz no ticker, rolagem vertical/horizontal e largura automática da coluna `#0`; grupos fixos e elementos como folhas sob o agrupamento, sem nós filhos `Descrição`/`Premissas`/`Evidências`/`Conexões`. Cada `NoMapa` carrega `detalhe` em Markdown: o elemento traz as seções Descrição, Premissas, Evidências e Conexões; grupos e raiz trazem o Markdown de todos os descendentes. Um painel lateral em `tk.PanedWindow` com `ReadonlyText(wrap=tk.WORD)` exibe o Markdown do nó selecionado e de toda a sua subárvore, com placeholder quando não há seleção. Tags visuais distintas para classificação (fato/declaração/interpretação/inferência/hipótese), risco, oportunidade e alta materialidade; expandir/recolher.
- Sem mapa: raiz do ticker com filho de orientação informando como gerar via `Atualizar mapa`. Troca de ticker carrega apenas cache do ticker corrente.
- Atualização: callback submete job em `BackgroundManager` com `grupo="mapa-mental"`, `Politica.LATEST_WINS`, `cancelavel=True`, sob `bloqueio_de_escrita()` do `ActionLock`; progresso numérico `0–100` propagado por coleta, triagem (por candidata), investigação (por lote/fase), follow-up e consolidação, com compatibilidade para callbacks legados que só recebem o detalhe; guarda de escopo (ticker + geração) descarta resultado obsoleto; botão desabilitado durante job; sucesso recarrega a treeview; falha/cancelamento mantém cache e exibe mensagem.
- `app_status.py` e wiring de botões devem considerar o novo painel quando aplicável.

### 6. Integração ao lote `Atualizar todos os documentos` da watchlist

Em `presentation/gui/documentos_watchlist_job.py` e `presentation/gui/app_documentos_watchlist_actions.py`:

- Após as fases existentes de aquisição/atualização e resumo automático dos documentos, quando `RecursosResumoWatchlist.disponivel()` indicar IA configurada, executar uma fase de mapas mentais para os tickers do lote na ordem recebida.
- Para cada ticker, chamar `AtualizarMapaMentalUseCase` (reaproveitando store/coletor/fábrica LLM da composição): gerar o mapa se ausente ou atualizar incrementalmente se houver fonte nova/alterada; retornar `ja_atualizado` sem IA quando nada mudou; ignorar tickers sem fontes elegíveis.
- Isolar falhas por ticker: uma falha preserva o mapa anterior daquele ticker e não interrompe os demais; cancelamento do job ou `LLMRateLimitError` interrompe cooperativamente a fase sem sobrescrever caches. Sem IA configurada, a fase é pulada. O job continua usando o mesmo `GRUPO`/`LATEST_WINS` e o bloqueio de escrita corrente.
- Estender `ResultadoLoteDocumentos`/`ResultadoResumoTicker`-like com desfecho por ticker da fase de mapas (atualizados, já atualizados, sem fonte, falhas, cota/cancelado) e compor a mensagem final `mensagem_lote_documentos`; publicar progresso `Atualizando mapas mentais (i/n): TICKER` com o progresso interno do ticker escalado para a faixa global do lote (ex.: ticker 2 de 3 em 50/100 → 150/300).
- Ao finalizar o lote, recarregar também o `MindMapPanel` (leitura de cache do ticker apresentado), se existir. O botão `Atualizar mapa` individual permanece independente; `Resumir pendentes` de Documentos continua sem gatilho de mapa.
- Testes: estender `tests/test_presentation/test_documentos_watchlist_job.py`, `test_documentos_watchlist_actions.py` e testes de resultado/mensagem cobrindo IA ativa, IA inativa, incremental, falha isolada, cota/cancelamento e recarga do painel.

### 7. Ramo `/mapa-mental` no Chat AI e no MCP

Criar `application/chat/mapa_mental.py` (`FonteMapaMental`) recebendo a porta `MindMapStore` e construindo o ramo somente-leitura:

- `/mapa-mental` com um filho por ticker que tenha mapa válido.
- `/mapa-mental/<ticker>/meta` (atualizado_em, modelo, prompt_version, fontes processadas), `/mapa-mental/<ticker>/indice` (índice compacto), `/mapa-mental/<ticker>/grupos/<slug>` → `/elementos/<id>` com folhas `conteudo`, `evidencias`, `relacoes` (e `premissas` quando houver), `/mapa-mental/<ticker>/relacoes` e `/mapa-mental/<ticker>/questoes-em-aberto`.
- Campos estruturados (`titulo`, `texto`, `classificacao`, `confianca`, `materialidade`, `grupo`, `evidencias`, `premissas`, `origem`) para `buscar` determinístico; conteúdo de texto em folhas leves, sem pré-injetar todo o mapa no manifesto.
- Cache ausente/corrompido omite o ticker; nenhuma geração é disparada. A fonte é plugada em `ChatPanel.montar_arvore` e em `presentation/cli.montar_core_navegacao` (usado pelo MCP), com `MindMapStore`/paths disponibilizados pelos adaptadores de composição (`montar_nucleo`/`AdaptadoresDocumentos` ou novo `AdaptadoresMapaMental`).
- Manifesto: `_RAMOS_CANONICOS` ganha `/mapa-mental` com formatos de caminho; `_RAIZES_DESCRICAO` inclui o ramo; `_playbook` orienta consulta ao mapa e reforça distinção fato/inferência/hipótese; `_RAMOS_CHAVES` lista tickers de mapas (quando presente); `_metadados` exclui caminhos sob `/mapa-mental/` para não inflar o teto de 4.000 tokens; `_mapa_arvore` só anuncia quando `existe("/mapa-mental")`.
- Assinatura: `caminhos` passados a `MontarArvore.montar` em `ChatPanel` e no `montar_core_navegacao` incluem os arquivos de `mind-maps` (mtime/hash existente em `assinatura_estado`), invalidando navegação quando um mapa é criado/atualizado.
- MCP: sem alteração no catálogo `CATALOGO_NAV`; a árvore compartilhada expõe o ramo a `nav_manifesto`, `nav_listar`, `nav_obter`, `nav_contar`, `nav_existe`, `nav_buscar` e `nav_buscar_semantico`. O servidor lê o cache ao iniciar; atualizações posteriores aparecem em nova instância.
- Atualizar `TAB_CONTENT` do Chat AI para mencionar o ramo `/mapa-mental` (também alimenta `FonteConhecimento`).

### 8. Composição e arquitetura

- `presentation/composicao.py`: montar `JsonMindMapStore` e adaptadores do mapa; injetar `MindMapStore` no `Nucleo` e no wiring da GUI/Chat/CLI/MCP; manter `application` livre de imports de infraestrutura (portas para store e coletores).
- `presentation/gui/app_wiring.py`/`app_layout.py`: expor adaptadores e paths para o painel e para o Chat.
- Testes: seguir padrão de fakes headless para painel, LLM e store; testes de aplicação com `tmp_path`, LLM fake sequencial e fixtures de documentos/notícias; testes de domínio para serialização/validação/Markdown; testes de chat/MCP para presença/omissão do ramo, manifesto, busca e assinatura.

## Risks / Trade-offs

- [Custo e latência de 3 analistas por fonte, especialmente em lote da watchlist] → Orçamentos de fontes/perguntas/rodadas, processamento incremental, triagem cacheada, `LATEST_WINS` e cancelamento; disparos apenas por ações explícitas (`Atualizar mapa` ou final de `Atualizar todos os documentos` com IA configurada).
- [Aleatoriedade da LLM gerar JSON inválido ou relações sem evidência] → Parser estrito + retry uma vez, validação de referências, descarte de elemento sem origem, classificação explícita de hipótese/inferência; falha preserva o mapa anterior.
- [Notícias globais sem vínculo por ticker] → Pré-filtro determinístico + triagem LLM cacheada por hash e limite de candidatas; falso positivo permanece rastreável pela evidência.
- [Manifesto estourar 4.000 tokens com mapas extensos] → Excluir `/mapa-mental/` dos metadados automáticos, anunciar apenas formatos e tickers, usar nó `indice` compacto e degradação existente do manifesto.
- [Cache mudar entre turnos do chat sem invalidar navegação] → Incluir arquivos de mapa na assinatura de estado (mesmo mecanismo de mtime).
- [Servidor MCP em execução não ver mapa recém-gerado] → Comportamento cache-only na inicialização, documentado nos specs; reiniciar o servidor para nova árvore.
- [Complexidade da implementação do domínio/UI] → Reutilizar padrões existentes de store atômico, `SeletorModelo`, `BackgroundManager`, `Fonte*` e helpers de árvore do chat; manter UI livre de lógica de pipeline.
- [Crescimento do orçamento de testes Tk] → Priorizar testes headless de painel/wiring e lógica de renderização pura; atualizar `ui_test_budget.txt` apenas se inevitável e conforme guardrail.

## Migration Plan

- Sem migração de dados: novo diretório `mind-maps/` é criado sob demanda; caches existentes não são alterados.
- Implantação: adicionar domínio/portas/store/pipeline, registrar a sub-aba, plugar fontes no Chat/MCP e atualizar manifesto/descrição. Rollback é remover a sub-aba e o ramo `/mapa-mental`; arquivos de cache podem permanecer sem efeito.
- Nenhuma mudança de formato em caches existentes de documentos, notícias, resumos ou guidance.
