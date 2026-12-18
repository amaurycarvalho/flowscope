# Proposal

## Why

O botão "Atualizar todos os documentos" executa sempre todas as etapas possíveis — documentos, resumos com IA e mapas mentais — sem permitir escolher o custo ou excluir etapas demoradas, e não inclui a aquisição de notícias. O fluxo também fica sujeito ao limite padrão de inatividade de 120 s, insuficiente para lotes com resumos e mapas mentais. Um diálogo de seleção organiza o custo e o escopo da operação, e o lote passa a cobrir documentos, notícias, resumos e mapas de forma controlada.

## What Changes

- Ao acionar "Atualizar tudo" (novo tooltip do botão), abrir um diálogo modal OK/Cancelar com checkboxes, nesta ordem:
  1. **Documentos** — custo leve (documentos, renda fixa e deduplicação);
  2. **Notícias** — custo leve (aquisição e deduplicação);
  3. **Resumos** — custo médio, requer IA — processa os documentos pendentes da watchlist e as notícias pendentes em cache;
  4. **Mapas mentais** — custo alto, requer IA, demorado.
- Padrão: somente **Documentos** e **Notícias** marcados. **Resumos** e **Mapas mentais** começam desmarcados e ficam desabilitados sem IA disponível. **OK** fica desabilitado sem nenhum passo marcado; **Cancelar** não inicia nada.
- Executar somente os passos marcados, na ordem de exibição dos checkboxes, preservando isolamento de falhas, progresso por etapa, bloqueio global e cancelamento pelo botão de interromper, inclusive entre etapas.
- Incluir a aquisição de notícias no lote da watchlist, com contagem/desfecho na mensagem agregada e recarga dos painéis afetados ao término.
- Quando **Resumos** for marcado, processar documentos pendentes e notícias pendentes sem diálogo de finalização automática, contabilizando ambos no desfecho.
- Permitir limite de inatividade específico por job e aplicar 10 minutos (600 s) ao lote de "Atualizar tudo", mantendo 120 s para os demais jobs.
- Atualizar tooltip para "Atualizar tudo", além de referências na orientação, specs, testes e documentação.

## Capabilities

### New Capabilities

- Nenhuma.

### Modified Capabilities

- `atualizacao-documentos-watchlist`: diálogo de seleção, execução condicional e ordenada das quatro etapas, inclusão de notícias, resumos de documentos e notícias no lote, cancelamento entre etapas e desfecho agregado.
- `gui-interface`: tooltip do botão de watchlist alterado para "Atualizar tudo" e referências ao novo nome.
- `background-jobs`: suporte a limite de inatividade opcional por job, sem alterar o padrão global.
- `noticias-panel`: resumos de notícias executados pelo lote "Atualizar tudo" reutilizam as regras de pendências/ordem/persistência, mas não exibem a confirmação de finalização da ação "Resumir pendentes".

## Impact

- **Apresentação**: novo diálogo de seleção; `app_documentos_watchlist_actions.py`, `documentos_watchlist_job.py`, `documentos_watchlist_resultado.py`, mensagens e `app_wiring.py`.
- **Notícias no lote**: reuso de `executar_noticias`, deduplicação e `executar_resumos`/`pendentes_ordenados` do painel de notícias, com recarga da árvore ao final.
- **Background**: `BackgroundManager`/`JobHandle` aceitam limite de inatividade por job (opcional) para o lote de 600 s.
- **Testes**: ações e job do lote, diálogo, resultado/mensagem, wiring/tooltip, notícias e watchdog do gerenciador.
- **Documentação**: orientação da sub-aba Mapa Mental e referências ao botão.
- **Sem alteração**: fluxos individuais de Documentos, Notícias, Resumir pendentes e Mapa Mental; cálculos e caches.
