# Proposal

## Why

Quando a carga de fundamentos de um ticker falha por indisponibilidade de conexão mesmo após todos os fallbacks, o grid da sub-aba "Fundamentos" não oferece ao usuário uma alternativa de data com cache válido; além disso, a observação de hoje é servida sem TTL e o fallback para cache existente ocorre sem aviso. Isso deixa o usuário sem saída quando está offline, mesmo havendo dados válidos de outra data no cache local.

## What Changes

- Definir "cache válido" de fundamentos como observação completa, no schema atual, dentro da retenção de 365 dias e com `data <= hoje`.
- Para datas anteriores a hoje: exibir o cache válido sem rede; sem cache, tentar baixar e, em indisponibilidade total, sugerir a data válida mais próxima (distância absoluta, desempate para a mais antiga) ou exibir apenas o erro de conexão.
- Para a data de hoje: usar o cache existente somente dentro do TTL de segurança de 24h da política do Fundamentus; após o TTL, tentar atualizar e, em falha de conexão com cache existente, exibir erro + aviso de exibição do cache (e exibi-lo); sem cache, exibir erro + sugestão da data válida mais recente anterior a hoje, ou apenas o erro.
- Disparar erro de conexão e sugestão somente quando a fonte primária e todos os fallbacks falharem por conexão/indisponibilidade e nenhuma fonte entregar contribuição utilizável; sucesso parcial de fallback mantém o comportamento atual sem sugestão, e erros de ticker inexistente/layout não sugerem cache.
- Exigir que a data sugerida tenha cache válido para todos os tickers carregados (interseção) e exibir a sugestão na barra de status, sem troca automática de data.
- Depender de `persistencia-consolidacao-legado` para caches de exibição e metadados de frescor no SQLite, cutover automático e consultas rápidas das datas em cache; esta change não reimplementa migração/cutover.

## Capabilities

### New Capabilities

Nenhuma.

### Modified Capabilities

- `fundamental-history-cache`: política de leitura/fallback por data (passado, hoje com TTL de 24h, cache stale com aviso), critério de cache válido e sugestão de data alternativa apenas em indisponibilidade total.
- `gui-interface`: mensagens na barra de status para erro de conexão, aviso de exibição de cache existente e sugestão de data para seleção manual.

## Impact

- Aplicação: `application/fundamental_analysis.py`, `application/fundamental_ports.py`, `application/fundamental_fallback.py` e `application/fundamental_providers.py` (desfecho da aquisição e política de cache/sugestão).
- Infraestrutura: porta de histórico de fundamentos (idade/`fetched_at` e datas válidas por conjunto de tickers) nos stores JSON e SQLite.
- Apresentação: `presentation/gui/controller_fundamental.py`, `presenter.py` e barra de status.
- Depende de `persistencia-consolidacao-legado` (fontes SQLite ativas, cutover automático, `cache_estado` e caches de exibição consolidados); abas sem cache pré-calculado continuam recalculando a partir das cotações persistidas no SQLite.
- Testes impactados de aplicação, infraestrutura/cache e apresentação; nenhuma alteração de schema ou migração nesta change.
