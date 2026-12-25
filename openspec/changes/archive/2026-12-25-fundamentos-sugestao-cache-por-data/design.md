# Design

## Context

Ver `proposal.md` para a motivação. O estado atual relevante:

- A leitura read-through de fundamentos fica em `application/fundamental_analysis.py` (`_analisar_ou_cache`) e usa a porta `FundamentalHistoryStore`, implementada pelo store JSON e pelo repositório SQLite atrás de `GatedFundamentalHistoryStore`.
- `fundamento_observacao` já possui PK `(instrumento_id, data)`, colunas `completa`, `schema_version` e `fetched_at` e índices em `data` e `instrumento_id`.
- A aquisição compõe fontes em `application/fundamental_fallback.py`; falhas de fonte são hoje convertidas em ausência de contribuição, sem desfecho classificável.
- A barra de status recebe apenas o desfecho genérico da carga fundamentalista (`presenter.on_fundamental_result`).
- A change depende de `persistencia-consolidacao-legado`, que traz cutover automático e one-way, caches de exibição no SQLite e metadados de frescor em `cache_estado`.

Restrições: fluxo `presentation -> application -> domain` e `infrastructure -> application/domain`; a aplicação não pode importar infraestrutura, então a classificação de erro de rede precisa nascer dos adaptadores como categoria neutra. Testes de lógica pura ficam fora de `presentation`.

## Goals / Non-Goals

**Goals:**

- Decidir de forma pura e testável entre servir cache, recomputar, exibir cache stale com aviso, sugerir data ou apenas errar.
- Expor na porta de histórico a idade (`fetched_at`) e as datas com cache válido para um conjunto de tickers.
- Propagar um desfecho de aquisição que distinga indisponibilidade total de conexão, contribuição parcial e falhas não relacionadas a conexão.
- Exibir erro/aviso/sugestão na barra de status com precedência sobre o desfecho genérico.

**Non-Goals:**

- Implementar migração, cutover, housekeeping ou consolidação de caches (escopo de `persistencia-consolidacao-legado`).
- Alterar a retenção de 365 dias, a versão de schema ou o schema SQLite.
- Criar cache pré-calculado para abas que hoje recalculam (VWAP, Quadrantes, Dominância etc.).
- Trocar a data automaticamente ou criar diálogo/seleção acionável.
- Alterar a ordem de prioridade dos fallbacks ou os critérios de dados parciais existentes.

## Decisions

### 1. Política de cache como módulo puro da aplicação com TTL compartilhado

Criar um módulo de política em `application` (ex.: `fundamental_cache_policy.py`) com:

- a constante do TTL de segurança de 24h (o mesmo valor usado pela política condicional do Fundamentus), importada também pelo provider do Fundamentus para eliminar duplicação;
- uma função pura que recebe data pedida, hoje local, estado da observação (existência, completude, schema, `fetched_at`), desfecho da aquisição e datas válidas disponíveis, e devolve a decisão.

O frescor de 1h e a revalidação de 1h continuam internos ao cache condicional do Fundamentus; o histórico usa apenas o limiar de 24h para considerar o cache de hoje servível sem rede.

Alternativa descartada: duplicar o valor de 24h no histórico e no provider (risco de divergência).

### 2. Extensão da porta `FundamentalHistoryStore`

Adicionar à porta métodos que exponham metadados sem quebrar os métodos atuais:

- leitura da observação com `fetched_at`/completude/versão para a data pedida, tolerando `fetched_at` ausente ou inválido como observação expirada;
- `datas_com_cache_valido(tickers)` retornando as datas que têm cache válido (completa, schema atual, dentro da retenção, `<= hoje`) para **todos** os tickers informados.

Implementações:

- SQLite: consulta agregada em `fundamento_observacao` filtrando `completa = 1`, `schema_version` atual e janela de datas, agrupando por `data` e exigindo `COUNT(DISTINCT instrumento_id) == len(tickers)`; usa a PK e o índice de `data` já existentes.
- JSON (enquanto o gate/legado existir): carrega os mapas por ticker e calcula a interseção de datas válidas. Se a dependência já tiver executado o decommission, manter somente SQLite.

Alternativa descartada: calcular a sugestão na apresentação varrendo arquivos (viola a fronteira e não aproveita o SQLite).

### 3. Desfecho da aquisição com classificação neutra

Os adaptadores de fonte passam a reportar, além dos campos, um desfecho neutro com as fontes tentadas, falhas e categoria (conexão/indisponibilidade, ticker inexistente, layout, outra). O composto agrega os desfechos mantendo a prioridade atual de campos e o comportamento de dados parciais.

Regra de disparo:

- contribuição utilizável = qualquer campo não nulo fornecido por qualquer fonte;
- indisponibilidade total de conexão = nenhuma contribuição utilizável **e** todas as fontes tentadas falharam por conexão/indisponibilidade;
- qualquer contribuição parcial ou falha de causa não conexão impede a sugestão de cache.

O mapeamento de exceções específicas (ex.: `requests.ConnectionError`, timeout, HTTP 5xx/429, circuitos) ocorre na infraestrutura e chega à aplicação apenas como categoria neutra, respeitando as fronteiras de camada.

### 4. Regras de decisão por data

- **Data passada com cache válido**: servir sem rede.
- **Data passada sem cache**: recomputar; em indisponibilidade total de conexão, sugerir a data válida mais próxima por distância absoluta, desempate para a mais antiga, nunca posterior a hoje; sem candidata, apenas erro.
- **Hoje com cache e idade <= 24h**: servir sem rede.
- **Hoje após o TTL**: recomputar; se houver sucesso, registrar com substituição da observação completa existente (bypass explícito `force=True`, pois a imutabilidade atual do mesmo dia impediria a atualização); se falhar por conexão e existir observação completa no schema atual, exibi-la com erro + aviso; se não existir, sugerir a data válida mais recente anterior a hoje ou apenas erro.
- **Hoje**: o dia é determinado pela data local do processo; idades comparam `fetched_at` UTC-aware com o instante atual.

Alternativas descartadas: auto-selecionar a data sugerida (requisito pede seleção manual); usar o frescor de 1h como limiar (não captura o silencioso fallback do Fundamentus entre 1h e 24h).

### 5. Transporte do desfecho e mensagens na barra de status

O caso de uso devolve os resultados por ticker e um desfecho agregado (erro de conexão, aviso de cache existente, data sugerida ou nenhum). O job passa esse desfecho em `Resultado.dados` ao controller, que o entrega ao presenter. O presenter prioriza a mensagem de conexão sobre `"Dados atualizados com mitigação de falhas."`.

A sugestão usa o formato `YYYY-MM-DD`, igual ao `DateEntry`, para seleção manual. A data exibida não é alterada automaticamente.

### 6. Dependência e compatibilidade

A implementação começa após `persistencia-consolidacao-legado` nas partes de SQLite/cutover/caches de exibição. Não há alteração de schema nem nova migração. Enquanto o gate e o store legado coexistirem, a porta estendida é implementada nos dois lados; após o decommission, apenas no SQLite. Testes usam banco/cache temporários.

## Risks / Trade-offs

- [Interseção de datas para todos os tickers pode ficar vazia com watchlists antigas ou tickers novos] → comportamento previsto (apenas erro); consulta eficiente no SQLite e registro em log para diagnóstico.
- [Mudança no composto de fontes pode alterar o fallback] → manter a precedência de campos e cobrir com testes de regressão de contribuição parcial e falha total.
- [Observação completa do mesmo dia é imutável e bloquearia a atualização após o TTL] → usar `force=True` somente na recomputação disparada pelo TTL; testar substituição e preservação nos demais casos.
- [Fuso horário na fronteira de "hoje"] → usar data local para a data pedida e `fetched_at` UTC-aware normalizado; testes próximos da meia-noite.
- [Mensagem de conexão ser sobrescrita pelo desfecho genérico ou por outro job] → transportar o desfecho no evento de resultado e dar precedência no presenter; testes de status.
- [Causas mistas entre fontes] → só classificar indisponibilidade de conexão quando todas as falhas forem de conexão/indisponibilidade; caso contrário, erro específico sem sugestão.

## Migration Plan

Sem migração de dados ou de schema. Implantar após `persistencia-consolidacao-legado`; o rollback consiste em reverter a feature, mantendo o cache e o banco inalterados.
