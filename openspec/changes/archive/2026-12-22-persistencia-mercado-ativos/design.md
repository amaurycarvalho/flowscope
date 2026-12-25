# Design

## Context

Ver `proposal.md` — Why — e `specs/persistencia-mercado-ativos/spec.md` para os
contratos. O estado atual que condiciona o desenho:

- A fundação em `infrastructure/persistence/` já entrega `DataPaths`,
  `DatabaseManager`/`UnitOfWork`, `security`, `sql`, `migrations`, `backup`,
  `integrity`, `decimals`/`DecimalInventory`, `import_framework`/`import_control`,
  `cutover`, `diagnostics` e `bootstrap`; as portas transversais estão em
  `application/persistence_ports.py` e a inicialização em
  `presentation/composicao.py` (`montar_nucleo`).
- Os dados de mercado/identidade vivem em arquivos sob o cache: CSVs diários
  `AAAA-MM-DD.csv` (`parse_csv` → `TradeDay`), `fund_identity/<TICKER>.json`
  (`JsonFundIdentityStore`), `portfolio_<ÍNDICE>.json` (TTL 7 dias),
  `fundos_listados_<TIPO>.json`, `fund_classes_*`, `fund_resolution_*`,
  `codecvm_*`, `index_history_<ÍNDICE>_<ANO>.json`, `b3_emprestimos_btb-v1_<DATA>.json`
  e caches HTML de proventos do Fundamentus.
- Consumidores atuais: `B3DataRepository` (`DataRepository`,
  `IndexHistoryRepository`), `B3Client`, `B3FundosClient`/`B3FundRepository`,
  `JsonFundIdentityStore`, `B3ShortInterestSource`,
  `FundamentusDividendHistoryProvider`, `LoadIndexPortfolioUseCase` e a
  análise fundamentalista/performance que consome proventos e séries.
- O CSV consolidado da B3 não tem `open`; tem `MinPric`, `MaxPric`,
  `TradAvrgPric`, `LastPric`, `TradQty`, `NtlFinVol` e `FinInstrmQty`. O
  domínio usa `last_price` como fechamento em `flow.py` e
  `_build_daily_data` expõe exatamente esses nomes.
- Medição no cache local (140 CSVs `CASH`, ~147k linhas; 56.993 registros de
  short interest; 3 arquivos de histórico de índice): preços e fechamentos de
  índice têm no máximo 2 casas (0,01 a 208.639,00); `NtlFinVol` tem até 2 casas
  e máximo ~37,9 bilhões; quantidades são inteiras; short interest é inteiro;
  valor de provento aparece com até 5 casas nos fixtures (`0.08355`).
- `informe-mensal/*.html` e PDFs de avisos BDR são documentos originais já
  varridos pelo `DocumentCatalog`; catálogo/metadados/texto pertencem à Etapa 5
  e valores fundamentalistas à Etapa 3.
- `cutover_state` e o framework de importação da fundação existem, mas não há
  importadores nem consumidores de domínio usando SQLite ainda.

## Goals / Non-Goals

**Goals:**

- Um registro geral de instrumentos com chave substituta e aliases, substituindo
  `fund_identity` como fonte de identidade sem quebrar resolução, fallback e
  nomes de exibição.
- Modelo de mercado fiel à fonte (campos reais da B3, sem OHLCV inventado), com
  proveniência dos arquivos brutos e semântica explícita de datas.
- Importação idempotente/retomável do legado, validação de equivalência,
  backup, cutover explícito e rollback por `cutover_state`.
- Consumidores lendo SQLite após o cutover, com os mesmos modelos/valores e sem
  alterar cálculos, telas ou resultados.
- Matriz decimal e inventário atualizados antes de fixar escalas, usando o
  conversor central e sem `float`.

**Non-Goals:**

- Fundamentos, resultados analíticos, documentos/notícias, mapa mental, Chat AI,
  `llm-chat-rag` e banco vetorial/FTS5.
- Catálogo de documentos, resumos/textos, HTML de informe mensal e extração de
  valores fundamentalistas.
- Eventos societários sem fonte (split, grupamento, bonificação).
- Remover/consolidar definitivamente os stores legados (Etapa 7) e superfícies
  amplas de diagnóstico/manutenção (Etapa 8).
- Alterar regras de negócio, perfis, cálculos ou apresentação.

## Decisions

### 1. Registro de instrumentos e aliases

Criar `instrumento` (chave substituta inteira, `categoria`, `mercado`,
`criado_em`, `atualizado_em`) e `instrumento_alias` (`instrumento_id`, `tipo`,
`valor`, `fonte`, `observado_em`, `vigente_desde`, `vigente_ate`). Tipos
previstos: `ticker`, `id_fnet`, `cnpj`, `isin`, `code_cvm`, `tipo_bdr` e
`nome_exibicao` (ou tabela de nomes com a mesma proveniência). A chave primária
nunca é o ticker; aliases ativos são únicos por `(tipo, valor)` e o histórico de
um ticker alterado permanece consultável. Aliases ausentes no legado ficam
ausentes; a nova aquisição grava ISIN/empresa/tipo/mercado quando a fonte os
trouxer.

Alternativa descartada: manter uma tabela por categoria (fundos, ações, ETFs).
Isso duplicaria resolução e impediria que um instrumento mude de categoria ou
tenha aliases compartilhados.

### 2. Modelo de mercado, datas e proveniência

| Tabela | Conteúdo / chave natural |
| --- | --- |
| `arquivo_mercado_b3` | `data_pregao`, `caminho_relativo`, `hash_sha256`, `import_run_id`, `processado_em`; único por `(data_pregao, hash)` |
| `cotacao_diaria` | `instrumento_id`, `data_pregao`, `segmento`, preços escalados, `qtd_negocios`, `volume_financeiro_escalado`, `qtd_instrumentos`; único por `(instrumento_id, data_pregao, segmento)` |
| `indice_carteira_snapshot` / `indice_carteira_item` | índice, `observado_em`, `data_referencia` nula quando desconhecida, hash do conteúdo, instrumentos e `qtd_teorica`/`participacao` opcionais |
| `listagem_fundos_snapshot` / `listagem_fundos_item` | tipo de fundo, `total_records`, `completa`, `observado_em`, membros; só snapshot completo é vigente |
| `indice_fechamento` | `indice`, `data`, `fechamento` escalado; único por `(indice, data)` |
| `short_interest` | `instrumento_id`, `data_referencia`, `acoes_alugadas` inteiro, campos opcionais de ISIN/empresa/tipo/mercado; único por `(instrumento_id, data_referencia)` |
| `provento` / `provento_evidencia` | provento lógico tipado com chave natural normalizada e evidências de fonte/documento (B3, Fundamentus, BDR) |

Datas: `data_pregao` vem de `RptDt`; `data_referencia` é a data declarada pela
fonte (nula se o legado não traz); `observado_em`/`cached_at` registra quando o
snapshot foi visto; `processado_em`/timestamps de `import_runs` registram o
processamento. Nenhuma dessas datas é inferida uma da outra.

O `trade date` é sempre a chave temporal das cotações e fechamentos. O ano
corrente do índice pode ser completado/atualizado; anos anteriores não são
sobrescritos. O short interest usa a data efetivamente publicada/consultada,
não a data de referência do pedido.

Proventos: valor em `TEXT` canônico (provisoriamente, até medição), campos
tipados para tipo/datas/período/isenção, e evidências com fonte e documento
relativo (PDF/HTML/URL). Eventos BDR de dividendo entram como provento; não há
tabela de split/grupamento até existir fonte.

### 3. Estratégias decimais

A matriz em `docs/misc/persistence.md` será completada antes da migração com as
medições acima. Proposta inicial:

| Campo | Estratégia | Escala/unidade |
| --- | --- | --- |
| preços de `cotacao_diaria` e `indice_fechamento` | `integer_scaled` | 2, BRL/índice |
| `NtlFinVol` | `integer_scaled` | 2, BRL |
| `TradQty`, `FinInstrmQty`, short interest, `qtd_teorica` | inteiro | 0, quantidade |
| `valor_por_unidade` de provento | `text_canonical` até medir; escalado se a precisão for fixa | valor por unidade |
| participação opcional de carteira | `text_canonical` até medir | percentual |

Conversão sempre por `decimals.py`; nenhum repositório/importador converte
decimal por conta própria e `float` é proibido em valores financeiros.

### 4. Portas, repositórios e adaptação dos consumidores

Portas orientadas ao domínio em `application/` (sem SQLite): identidade
(`resolver instrumento/aliases`, salvar identidade), mercado
(`obter cotações`, disponibilidade de datas), índices (`carteira corrente`,
`fechamentos`), short interest e proventos. Implementações SQLite ficam em
`infrastructure/persistence/` (repositórios + codecs), com transações
controladas pela unidade de trabalho da aplicação; mapeamento linha/modelo e
conversão decimal ficam na persistência.

Os contratos existentes (`DataRepository`, `IndexHistoryRepository`,
`DividendHistoryProvider`, `ShortInterestProvider`, ports de identidade) são
preservados. Adaptadores reconstroem `TradeDay` e `IndexClose` a partir do
banco; a seleção da fonte ativa usa `cutover_state` (`legacy` antes do cutover,
`sqlite` depois). Após o cutover, a aquisição grava no banco e mantém no cache
somente originais (CSV/HTML/PDF) e metadados de revalidação/frescor (REV).

Alternativa descartada: reescrever casos de uso para conhecer repositórios
concretos. Isso quebraria as fronteiras de camada e os fakes dos testes atuais.

### 5. Importação, validação e cutover

Importadores de domínio usam o framework existente: lotes transacionais,
chaves naturais/hashes, `import_runs`/`import_items`, checkpoint e retomada. A
fonte é somente leitura e nenhum arquivo é movido/renomeado. A importação cobre
identidades (fundos/listagens/classes/resolução/codeCVM), carteiras, listagens,
CSVs diários normalizados, séries de índice e short interest; proventos
estruturados não têm store legado próprio e passam a ser gravados pela extração
nova (o HTML do Fundamentus permanece cache de revalidação/origem).

`CutoverService.validate_domain` consolida verificações de equivalência:
contagens, conjuntos de tickers, intervalos de datas, valores representativos,
hash/valor de fechamentos, mapas de short interest, aliases de identidade e
carteiras. Somente após validação aprovada o cutover gera backup obrigatório e
ativa `active_source='sqlite'`; rollback restaura o backup e volta a `legacy`.

O disparo é explícito via caso de uso de aplicação e
`flowscope persistencia migrar-mercado`, fora do arranque. Reexecuções são
idempotentes. Não há dual-write de payload estruturado; os stores JSON legados
deixam de ser lidos/escritos após o cutover e ficam no lugar até a Etapa 7.

Alternativa descartada: migrar automaticamente no startup. A fundação define
importação/cutover explícitos e o arranque não deve alterar dados nem a fonte
ativa.

### 6. Inventário e fronteira documental

Atualizar `docs/misc/persistence.md`:

- DSP/Etapa 2: `fund_identity`, `portfolio_*`, `fundos_listados_*`,
  `fund_classes_*`, `fund_resolution_*`, `codecvm_*`, `index_history_*`,
  `b3_emprestimos_*`, CSVs diários (normalizados; bruto como original) e caches
  HTML de proventos do Fundamentus (REV/origem; provento estruturado no banco).
- ORIG/Etapa 5: `informe-mensal/*.html`, `bdr/**/*.pdf`,
  `documentos-relevantes/` e catálogo documental; nenhum catálogo/HTML é
  importado na Etapa 2.
- Etapa 3: valores extraídos de fundamentos (incluindo informe mensal).
- REV/TRANS: metadados de revalidação e locks permanecem fora do banco.

### 7. Enriquecimento pela nova aquisição

Os parsers atuais continuam com o mesmo contrato. Novos parsers/campos
opcionais capturam `Qtde. Teórica`/`Part. (%)` da carteira e ISIN/empresa/tipo/
mercado do short interest; a importação legada não reconstrói o que o cache
antigo descartou. O enriquecimento não altera cálculos nem apresentação atual.

## Risks / Trade-offs

- **Volume de importação (~140 CSVs, ~147k linhas)** → lotes transacionais e
  checkpoint do framework; validar tempo/memória em teste com amostras e
  registrar contagens.
- **Cutover parcialmente aplicado** → validação de equivalência bloqueia,
  backup verificado antes da ativação, rollback restaura o backup e
  `active_source` é explícito.
- **Store legado divergente do banco após o cutover** → sem dual-write; leitores
  gateados por `cutover_state`; arquivos antigos ficam intactos e só são
  consolidados na Etapa 7.
- **Chave natural de provento com datas nulas** → chave normalizada/hash por
  fonte+instrumento+tipo+datas+valor e evidências separadas, sem perder o
  literal.
- **Aliases ambíguos/históricos de ticker** → chave substituta + vigência; não
  há sobrescrita destrutiva do alias anterior.
- **Precisão de provento variável** → `TEXT` canônico+literal até medir; nunca
  arredondar silenciosamente.
- **Regra de negócio acoplada a cache** → adaptadores preservam os contratos e
  testes de equivalência comparam modelos/valores antes/depois do cutover.
- **Changes ativas dependentes** → `analise-tecnica-ativos` e
  `avaliacao-fundamentalista-relativa` ficam registradas como follow-up para
  reavaliação antes de suas implementações; não são alteradas nesta etapa.

## Migration Plan

1. Atualizar inventário e matriz decimal em `docs/misc/persistence.md`; criar as
   migrações de schema do domínio de mercado (sem dados de domínio ainda).
2. Implementar codecs, repositórios, portas e importadores idempotentes; cobrir
   idempotência, retomada, fidelidade e referências relativas.
3. Adaptar aquisição e consumidores para ler/escrever via portas, mantendo o
   gate `legacy`/`sqlite`; cobrir equivalência de `TradeDay`, `IndexClose`,
   carteiras, identidades, short interest e proventos.
4. Implementar operação/CLI de migração (importar → validar → backup → cutover)
   e rollback testável; executar em cópia temporária nos testes, nunca no banco
   real.
5. Rodar testes relacionados/impactados, `make lint` e `make complexity`;
   registrar suíte completa/quality gate como task manual do usuário, conforme
   `CONTRIBUTING.md`.
6. Rollback: restaurar o backup do cutover e manter `active_source='legacy'`;
   arquivos legados permanecem intactos.

## Open Questions

- A precisão definitiva de `valor_por_unidade` de provento será confirmada antes
  da migração correspondente; `TEXT` canônico atende qualquer precisão e só
  será trocado por escalado se a medição comprovar escala fixa.
