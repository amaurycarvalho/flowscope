# Proposal

## Why

A aba "Análise do Ticker" acumula sub-abas de natureza distinta no mesmo nível: três painéis de evolução temporal (fundamentos, dominância e amplitude/fluxo) convivem com Documentos e Mapa Mental. Agrupar os painéis de evolução em uma sub-aba "Evolução" como primeira opção organiza a navegação sem alterar os painéis nem os cálculos.

## What Changes

- Criar a sub-aba **"Evolução"** como a primeira sub-aba de "Análise do Ticker".
- Mover para dentro de "Evolução", nesta ordem, as sub-abas:
  - **"Fundamentos"** (renomeada de "Evolução dos Fundamentos");
  - **"Dominância"** (renomeada de "Evolução da Dominância");
  - **"Amplitude de Preço"** (mantida);
  - **"Fluxo Financeiro"** (mantido).
- Manter em "Análise do Ticker", após "Evolução", as sub-abas **"Documentos"** e **"Mapa Mental"**.
- Atualizar o roteamento da aba ativa para três níveis (Análise do Ticker → Evolução → painel), incluindo orientação, atualização de painéis, cópia CSV, troca de ticker e restauração da última sub-aba persistida.
- Manter compatibilidade com preferências salvas antigas: os nomes antigos e as sub-abas movidas passam a restaurar a aba correspondente dentro de "Evolução".
- Atualizar testes de apresentação, documentação e specs afetadas.

## Capabilities

### New Capabilities

- Nenhuma.

### Modified Capabilities

- `gui-interface`: nova hierarquia de sub-abas de "Análise do Ticker" com "Evolução" em primeiro lugar, rótulos renomeados, orientação/atualização/cópia pela aba interna ativa e restauração de preferências de três níveis.
- `ticker-analysis`: ordem das sub-abas de "Análise do Ticker" (Evolução, Documentos, Mapa Mental) e ordem interna de Evolução; referências renomeadas.
- `fundamental-evolution-panel`: localização e referências da sub-aba "Fundamentos" dentro de "Evolução".
- `price-range-panel`: integração do painel na sub-aba "Amplitude de Preço" dentro de "Evolução".
- `documentos-ticker-panel`: sincronização do ticker referenciada à sub-aba "Evolução → Fundamentos".
- `documentos-aquisicao-painel`: referência ao mesmo catálogo da sub-aba "Evolução → Fundamentos".

## Impact

- **Apresentação**: `app_tabs.py`, `app_tab_layout.py`, `app_layout.py`, `app_tab_actions.py` e `app_actions.py` passam a reconhecer o notebook interno de "Evolução", o caminho de três níveis e os novos rótulos.
- **Preferências**: `last_subtab` continua persistido, com mapeamento dos nomes legados para a nova hierarquia e restauração da seleção interna de "Evolução".
- **Testes**: testes de apresentação que enumeram sub-abas, simulam notebooks, verificam orientação, cópia CSV e restauração precisam refletir a nova hierarquia.
- **Documentação**: `README.md`, `docs/PRD.md`, `docs/misc/panels.md` e `docs/misc/indicators.md` atualizam a localização e os nomes das sub-abas.
- **Sem alteração**: cálculos, caches, painéis/gráficos existentes, títulos internos dos gráficos, sub-abas ocultas e comportamento funcional de cada análise.
