# Proposal

## Why

Atualizar os documentos de uma watchlist grande exige selecionar cada ticker e acionar o botão "Atualizar" individualmente, além de deixar os resumos pendentes para uma segunda rodada manual. Uma ação única na watchlist reduz essa repetição sem criar um fluxo divergente do atualizar por ticker.

## What Changes

- Inserir um separador antes do grupo de ações da watchlist e trocar o ícone de "Atualizar fundamentos" para `view-refresh-plus.png`.
- Adicionar o botão "Atualizar todos os documentos", com ícone `insert-object.png`, ao lado de "Atualizar fundamentos", visível na watchlist em todas as abas; "Atualizar fundamentos" mantém a visibilidade atual, restrita à sub-aba Fundamentos.
- Atualizar, na ordem da watchlist completa, os documentos de todos os tickers usando o mesmo fluxo do botão "Atualizar" por ticker (documentos, deduplicação e títulos de renda fixa quando habilitados), isolando falhas por ticker e ignorando filtro global e seleção visual.
- Exibir o progresso do lote na barra de status, manter os controles bloqueados durante toda a operação e permitir cancelamento seguro com preservação do que já foi adquirido ou resumido.
- Ao término da atualização, se houver uma IA configurada, executar o mesmo processamento de "Resumir pendentes" para os tickers que ainda tiverem documentos pendentes, também com progresso e cancelamento; sem IA configurada ou sem pendências, encerrar silenciosamente essa fase.
- No fluxo automático de resumo, não abrir diálogo de finalização para extrações não conclusivas: manter os itens pendentes e reportar as contagens; o fluxo manual por ticker mantém o diálogo atual.
- Ao final, remontar o painel de documentos do ticker apresentado, reavaliar o botão "Resumir pendentes" e reportar um desfecho agregado honesto.
- Extrair/reutilizar um núcleo headless de detecção de pendências e resumo em lote compartilhado entre CLI e GUI, sem depender do painel Tk.

## Capabilities

### New Capabilities

- `atualizacao-documentos-watchlist`: atualização em lote dos documentos de todos os tickers da watchlist, incluindo progresso, cancelamento, isolamento de falhas, recarga do painel e resumo automático dos pendentes ao final.

### Modified Capabilities

- `gui-interface`: barra de ações da watchlist com separador, novo ícone de "Atualizar fundamentos" e novo botão "Atualizar todos os documentos".

## Impact

- **Apresentação GUI**: `widgets/ticker_list.py` para o separador e posicionamento/visibilidade dos botões; `app_wiring.py` para o novo botão e callbacks; novo job/mixin de orquestração do lote em `presentation/gui/`; integração com os predicados de atividade existentes para manter "Resumir pendentes" e o painel bloqueados durante o lote.
- **Aplicação/presentação compartilhada**: extração da detecção de pendentes e da fachada headless de resumo hoje em `presentation/cli_resumos.py` para um módulo reutilizável pela GUI e pela CLI, preservando o comportamento atual dos subcomandos.
- **Testes**: toolbar e visibilidade dos botões, lote com múltiplos tickers, falha parcial, cancelamento, progresso, pós-processamento do painel e resumo automático com IA ausente, sem pendências, com pendências e com itens não conclusivos.
- **Sem impacto** em CLI/MCP (exceto reutilização interna sem mudança de contrato), dependências ou assets: os ícones `view-refresh-plus.png` e `insert-object.png` já existem.
