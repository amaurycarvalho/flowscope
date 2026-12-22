# Design

## Context

Ver `proposal.md` — Why — e as specs da change para os contratos. O estado
atual que condiciona o desenho:

- As Etapas 1 e 2 já entregam a fundação SQLite (`infrastructure/persistence/`),
  o framework de importação (`import_framework.py`), o `CutoverService` por
  domínio, a matriz/inventário decimal central, a identidade de instrumentos
  (`instrumento`/`instrumento_alias` com vigência) e o padrão de gates por
  `cutover_state`.
- `fundamentos/<TICKER>.json` (`JsonFundamentalHistoryStore`) guarda, por
  ticker, um mapa `data -> registro` com `schema_version` (atual 3),
  `completa`, `parser_version` (BDR), `fetched_at` e `analise` serializada por
  `analise_para_dict`, com retenção de 365 dias e escrita atômica.
- `direitos-obrigacoes/<TICKER>.json` (`RepositorioTitulosJson`) guarda um
  snapshot corrente por ticker (`CarteiraTitulos`) com `parser_version`,
  `data_referencia`, `adquirido_em`, assinatura e coleções de obrigações,
  direitos, agregados, ausências e fontes; não há histórico por data.
- Os consumidores usam as portas `FundamentalHistoryStore` e
  `TitulosRepository`; a composição em `presentation/composicao.py`
  (`montar_nucleo`) é compartilhada por GUI, CLI e MCP.
- O domínio `AnaliseFundamental` é uma única dataclass larga para FII, ação,
  ETF e BDR; as particularidades aparecem como campos preenchidos por classe e
  estruturas aninhadas (`metricas.evidence`, `margens`, `short`,
  `ultimo_dividendo`, `indexadores`, `guidance`).
- O inventário em `docs/misc/persistence.md` classifica como DSP da Etapa 3
  `fundamentos/<TICKER>.json` e `direitos-obrigacoes/<TICKER>.json`; deixa
  `informe-mensal/*.html`, `cvm/<DATASET>/<ANO>/` brutos/metadados e
  inferências/ratings/guidance/qualitative/mind-maps fora desta etapa.

## Goals / Non-Goals

**Goals:**

- Persistir a observação derivada `(instrumento, data)` com projeção tipada +
  payload versionado, migrando o legado 1:1 sem recalcular e sem alterar
  cálculos ou consumidores.
- Persistir o snapshot corrente de direitos/obrigações em estrutura própria,
  com gate e ciclo de migração independentes.
- Preservar o histórico no banco além da janela de leitura, mantendo o contrato
  visível de 365 dias e de imutabilidade/parcialidade.
- Reaproveitar o framework de importação, cutover, backup, identidade e
  decimais da fundação.

**Non-Goals:**

- Modelar fatos normalizados das fontes (demonstrativos/indicadores por
  período) como camada separada.
- Manter histórico de snapshots de direitos/obrigações.
- Migrar HTML de informe mensal, catálogo documental, PDFs, brutos/metadados
  CVM, inferências de renda fixa, ratings, guidance, qualitative ou mind-maps.
- Alterar algoritmos, perfis, cálculos, telas ou o contrato de 365 dias.
- Expor superfície ampla de diagnóstico/manutenção (Etapa 8) ou consolidar e
  remover stores legados (Etapa 7).

## Decisions

### 1. Unidade persistida: observação derivada (A) e snapshot de direitos (D1)

A Etapa 3 persiste a observação derivada `(instrumento, data) ->
AnaliseFundamental` como snapshot versionado, não os fatos brutos das fontes.
Motivo: o legado já é uma observação derivada; migrar 1:1 preserva valores,
`schema_version`, `completude` e histórico sem recalcular, e mantém cálculos
intactos. A alternativa de modelar fatos normalizados por período exigiria
reconstruir dados a partir de CVM/informe mensal, invadir a Etapa 5 e perder a
equivalência sem reprocessamento.

Para direitos/obrigações, o snapshot corrente usa cabeçalho tipado + payload
versionado (D1), já que os consumidores sempre leem a `CarteiraTitulos` inteira
e não há histórico no legado. Alternativa descartada: normalizar títulos,
agregados, ausências e fontes em tabelas filhas; expandiria muito a matriz
decimal e a migração sem uso SQL atual.

### 2. Schema de `fundamento_observacao` (S1, núcleo T1)

Tabela única `fundamento_observacao` com chave natural `(instrumento_id, data)`
e projeção tipada apenas do núcleo consultável; `payload_json` guarda a
`AnaliseFundamental` completa versionada.

Chaves/metadados tipados: `instrumento_id` (FK), `data` (ISO, chave solicitada),
`data_referencia` (ISO, separada), `schema_version`, `completa`,
`parser_version` (BDR quando aplicável), `fetched_at`, `tipo_ativo`,
`sub_tipo`, `fonte_classificacao`.

Indicadores promovidos (24): `cotacao`, `vp_cota`, `p_vp`, `p_l`,
`dividendos_12m_por_cota`, `dividend_yield`, `ultimo_dividendo_valor`,
`ffo_yield`, `p_ffo`, `ffo_12m`, `ffo_3m`, `lpa`, `roe`, `roic`, `receita`,
`lucro_liquido`, `ebit`, `patrimonio`, `cotas`, `cotistas`, `cap_rate`,
`vacancia_media`, `qtd_imoveis`, `shorts_pct`.

Permanecem somente no payload: `metricas.evidence[]`, `margens`, `short`
detalhado, `ultimo_dividendo` (datas/tendência/valor anterior), `indexadores{}`,
`classificacao_exibicao`, strings cadastrais, `bdr_*`, `avisos`, `erro` e
`guidance`.

Regras:

- Todas as colunas de indicadores são anuláveis: `NULL` representa ausência e
  `0` representa zero explícito; o mesmo vale no payload.
- Um único codec/escritor produz colunas e payload a partir da mesma observação
  para evitar divergência; a validação de equivalência confere a coerência.
- O payload é a fonte de reconstrução exata; colunas promovidas são projeção
  consultável. Campos novos de classes futuras entram no payload sem exigir
  migração imediata de schema.
- `schema_version`, `completa`, `parser_version` e `fetched_at` são preservados
  como no legado, inclusive para versões antigas.

Alternativa descartada: projeção escalar completa (T2) ou tabelas por classe
(S2), que multiplicariam colunas/matriz decimal e forçariam uma taxonomia que o
domínio não tem. Alternativa descartada: payload-only (S3), que enfraqueceria
consultas e contrariaria a proposta.

### 3. Schema de `direitos_obrigacoes_snapshot` (D1)

Tabela `direitos_obrigacoes_snapshot` com `instrumento_id` único (FK;
snapshot corrente) e cabeçalho tipado: `parser_version`, `data_referencia`,
`adquirido_em`, `assinatura`, `cnpj`, `tipo_ativo` e `payload_json` contendo a
`CarteiraTitulos` completa (incluindo `fontes`, obrigações, direitos, agregados
e ausências).

A gravação substitui o snapshot do instrumento atomicamente; não há append de
histórico nesta etapa. Valores decimais da carteira permanecem no payload em
representação decimal exata pelo componente central, sem `float`.

### 4. Retenção e leituras (R3b)

- Read-through (`obter`) continua exigindo `schema_version` atual e data dentro
  da janela de 365 dias.
- `historico`, `datas` e `obter_em_ou_antes` mantêm a mesma janela de 365 dias
  e a tolerância a versões antigas, preservando o contrato dos consumidores
  (painel de evolução, CLI, fallback).
- Observações fora da janela permanecem arquivadas no SQLite; o repositório
  SQLite não purga no `registrar`. A poda e a exposição explícita do arquivo
  além de 365 dias ficam para evolução posterior.
- Imutabilidade, substituição de parciais, bypass explícito e não registro de
  falha total permanecem idênticos ao legado.

Alternativa descartada: expor o arquivo completo nas consultas existentes
(R3a), que mudaria o comportamento visível do painel de evolução e dos testes;
e expurgo automático como no JSON (R1), que perderia o histórico que o banco
permite preservar.

### 5. Identidade na importação (I1)

Para cada ticker legado, o importador resolve o instrumento por alias ativo de
ticker; se não houver, consulta alias histórico; se ainda não existir, cria um
instrumento mínimo e grava o alias de ticker observado (fonte
`FUNDAMENTOS`/`DIREITOS_OBRIGACOES`), sem inventar CNPJ, ISIN, nome ou outros
aliases. O relatório de importação registra contagens de resolvidos por alias
ativo, resolvidos por alias histórico e instrumentos mínimos criados.

Alternativa descartada: descartar tickers desconhecidos como inconsistência
(I2), perdendo dados; ou guardar ticker como texto sem FK (I3), contrariando a
dependência de identidade da Etapa 2.

### 6. Decimais e inventário

- Estratégias iniciais: derivados/razões (`p_vp`, `p_l`, `dividend_yield`,
  `ffo_yield`, `p_ffo`, `roe`, `roic`, `cap_rate`, `vacancia_media`,
  `shorts_pct`) em `text_canonical`, pois divisão `Decimal` tem precisão
  variável/alta; `cotistas` e `qtd_imoveis` em `INTEGER`; valores de origem
  (`cotacao`, `vp_cota`, `dividendos_12m_por_cota`, `ultimo_dividendo_valor`,
  `lpa`, `ffo_12m`, `ffo_3m`, `receita`, `lucro_liquido`, `ebit`, `patrimonio`,
  `cotas`) só viram `integer_scaled` após medição do legado.
- A matriz/inventário em `docs/misc/persistence.md` deve ser preenchida e
  medida antes de fixar escalas; nenhum repositório converte decimal por conta
  própria; `float` é rejeitado; valores acima da escala falham explicitamente.
- Decimais no payload usam representação de texto canônica pelo componente
  central; a equivalência compara valores `Decimal` decodificados, não a grafia
  com zeros ou expoentes diferentes.
- Alternativa descartada: `REAL` ou escala fixa para derivados, sujeitos a
  arredondamento/overflow silencioso.

### 7. Importação pelo framework existente

- Datasets: `fundamentos` (uma importação lógica de observações por ticker) e
  `direitos_obrigacoes` (uma carteira por ticker).
- Chaves naturais/hashes: `instrumento_id|data` (ou `ticker|data` no ledger)
  por observação e hash do registro normalizado; `instrumento_id` (ou ticker)
  por snapshot de direitos. Reexecução com mesmo hash é ignorada; hash
  divergente é tratado pelo escritor de domínio sem apagar histórico fora da
  janela.
- Lotes transacionais pelo framework, checkpoint por último arquivo/ticker
  confirmado, retomada em falha, contagem de inconsistentes (JSON inválido,
  chave ausente, versão não decodificável) sem interromper o restante.
- A fonte é aberta apenas para leitura; nenhum arquivo legado é escrito, movido
  ou renomeado.
- A importação lê os registros legados e reconstrói o payload a partir do
  conteúdo estruturado, sem chamar os pipelines de aquisição/cálculo.

### 8. Portas, repositórios, gates e consumidores

- `FundamentalHistoryStore` permanece a porta da aplicação. Novo repositório
  SQLite em `infrastructure/persistence/` implementa a porta (obter, histórico,
  datas, obter_em_ou_antes, registrar) usando a unidade de trabalho da
  aplicação e o codec central.
- `TitulosRepository` permanece a porta de renda fixa. Novo repositório SQLite
  implementa `ler`/`gravar` com o snapshot corrente D1.
- Adaptadores gateados na composição (`montar_nucleo`) escolhem legado ou
  SQLite por `CutoverService.active_source("fundamentos")` e
  `active_source("direitos_obrigacoes")`. Antes do cutover, comportamento
  legado inalterado; depois, somente repositórios SQLite.
- Não há dual-write: após o cutover, a aquisição grava só no SQLite e os JSON
  legados permanecem no lugar (consolidação na Etapa 7). A árvore de direitos e
  obrigações continua cache-only, sem downloads durante navegação.
- Alternativa descartada: reescrever casos de uso para conhecer repositórios
  concretos; quebraria as portas/fakes e a fronteira de camadas.

### 9. Equivalência, cutover e operação

- Gates independentes: domínio `fundamentos` e domínio `direitos_obrigacoes`.
- Equivalência de fundamentos: contagens por instrumento/data, conjunto de
  datas, `schema_version`, `completa`, `parser_version`, `fetched_at`,
  igualdade do payload decodificado, coerência entre colunas tipadas e payload
  e presença/ausência de nulos (ausência ≠ zero). Divergência reprova e
  bloqueia o cutover.
- Equivalência de direitos: carteira decodificada campo a campo, cabeçalho
  tipado, contagens de obrigações/direitos/agregados/ausências/fontes,
  `parser_version`, `data_referencia`, `adquirido_em` e assinatura.
- `CutoverService` já fornece validação obrigatória, backup verificado,
  ativação explícita e rollback por domínio; reutilizar o contrato existente.
- Operações explícitas via casos de uso de aplicação e CLI:
  `flowscope persistencia migrar-fundamentos` e
  `flowscope persistencia migrar-direitos-obrigacoes`, seguindo o formato JSON
  e a idempotência de `migrar-mercado`. Nada migra no arranque.
- Alternativa descartada: migração automática no startup ou dual-write; a
  fundação exige importação/cutover explícitos e uma única fonte de verdade.

### 10. Documentação e specs

Atualizar `docs/misc/persistence.md` com: inventário fechado da Etapa 3 (DSP
migrado, ORIG/REV e etapas seguintes), schema das duas tabelas, matriz decimal
medida, decisões de retenção R3b, identidade I1, gates
`fundamentos`/`direitos_obrigacoes` e comandos. Atualizar as specs
`fundamental-history-cache` e `cvm-renda-fixa` nas deltas e manter as specs de
painéis/árvore sem alteração funcional (comportamento preservado).

## Risks / Trade-offs

- **Divergência entre colunas tipadas e payload** → um único codec/escritor
  gera ambos; equivalência verifica coerência; payload é a fonte de
  reconstrução.
- **Payload canônico perder grafia original (zeros/expoente)** → preservar
  valor `Decimal` exato; comparar valores decodificados, não texto; manter
  campos derivados em `text_canonical` sem arredondar.
- **Escala errada em coluna escalada** → medir o legado antes de fixar a
  matriz; falhar explicitamente em overflow/precisão excedida em vez de
  truncar; derivados ficam em texto canônico.
- **Tickers desconhecidos poluindo identidade** → I1 só cria instrumento mínimo
  com alias de ticker observado e registra a contagem; não inventa aliases nem
  sobrescreve identidade existente.
- **Arquivo além de 365 dias crescendo sem poda** → decisão consciente R3b;
  poda explícita fica para etapa futura; leituras continuam limitadas pela
  janela.
- **Arquivos legados divergentes após cutover** → sem dual-write; leitores
  gateados; arquivos intactos até a Etapa 7; rollback restaura backup.
- **Direitos sem histórico de snapshots** → equivalente ao legado; uma futura
  necessidade de histórico exigirá nova migração/desenho, não altera o snapshot
  corrente atual.
- **Versões antigas de schema desconhecidas nos arquivos reais** → a medição
  antes da importação identifica formatos; registros inválidos viram
  inconsistentes sem bloquear o restante nem corromper o banco.
- **Change ampla com dois domínios** → gates, importadores e validadores
  separados; cada domínio pode ser migrado/rollback de forma independente.

## Migration Plan

1. Preencher inventário e matriz decimal da Etapa 3 em
   `docs/misc/persistence.md` após medir os arquivos legados (escalas,
   magnitudes, versões de schema e formatos de registro).
2. Criar migrações SQLite das tabelas `fundamento_observacao` e
   `direitos_obrigacoes_snapshot`, sem dados de domínio ainda.
3. Implementar codecs, repositórios SQLite, portas/adaptadores gateados e
   importadores idempotentes/retomáveis com identidade I1; cobrir fidelidade,
   `NULL` vs zero, imutabilidade/parcialidade, R3b e pontos de corrupção.
4. Implementar validação de equivalência por domínio, operações de cutover/
   rollback e comandos CLI; testar bloqueio por divergência, backup obrigatório,
   reexecução idempotente e rollback.
5. Adaptar a composição/consumidores pelos gates, mantendo o contrato atual e o
   comportamento antes/depois do cutover; cobrir grid, evolução, mapa mental,
   fallback, documentos/chat de direitos e ausência de downloads.
6. Rodar `make lint`, `make complexity` e os testes relacionados/impactados. A
   suíte completa e o quality gate completo ficam em task manual do usuário,
   conforme `CONTRIBUTING.md`, salvo autorização explícita.
7. Rollback: restaurar o backup do cutover e voltar `active_source='legacy'`
   por domínio; arquivos legados permanecem intactos.

## Open Questions

- Os valores definitivos de escala/magnitude dos campos candidatos a
  `integer_scaled` serão confirmados pela medição antes da migração; a matriz
  aceita `text_canonical` se a precisão observada não for fixa.
- A presença real de observações em versões antigas de `schema_version` no
  acervo do usuário será confirmada na medição; o desenho tolera versões
  desconhecidas como campos ausentes e conta registros inválidos, sem mudar a
  abordagem.

## Implementação (Etapa 3)

### Schema implementado

- `0007_fundamental_observations` cria `fundamento_observacao` com chave natural
  `(instrumento_id, data)`, FK para `instrumento`, metadados `data_referencia`,
  `schema_version`, `completa`, `parser_version`, `fetched_at`, `tipo_ativo`,
  `sub_tipo`, `fonte_classificacao`, colunas anuláveis dos 24 indicadores e
  `payload_json` versionado. Índices: PK `(instrumento_id, data)` e
  `ix_fundamento_observacao_data`.
- `0008_direitos_obrigacoes_snapshots` cria `direitos_obrigacoes_snapshot` com
  `instrumento_id` único/PK, cabeçalho tipado (`parser_version`,
  `data_referencia`, `adquirido_em`, `assinatura`, `cnpj`, `tipo_ativo`),
  `payload_json` e `atualizado_em`, além de índice por assinatura.
- A medição do acervo real (225 arquivos/7.345 observações, schema 1/2/3; 44
  arquivos/948 títulos de direitos) fixou as estratégias em
  `docs/misc/persistence.md`: derivados em `text_canonical`; origem com escala
  observada estável em `integer_scaled`; direitos em `text_canonical` no
  payload; tudo pelo codec central, sem `float`.

### Chaves naturais e hashes de importação

- `fundamentos`: dataset `fundamentos`, chave natural `TICKER|data` por
  observação, hash SHA-256 do registro normalizado (`ticker`, `data`,
  `schema_version`, `completa`, `parser_version`, `fetched_at` e análise legada
  bruta); checkpoint no último arquivo confirmado; lotes transacionais pelo
  framework; registros inválidos contam como inconsistentes.
- `direitos_obrigacoes`: dataset `direitos_obrigacoes`, chave natural do ticker
  por snapshot corrente, hash SHA-256 do JSON legado normalizado; checkpoint por
  arquivo; substituição atômica do snapshot no banco.
- Identidade I1: alias de ticker ativo, depois aliases históricos, depois
  instrumento mínimo com alias de ticker observado e fonte
  `FUNDAMENTOS`/`DIREITOS_OBRIGACOES`; o relatório registra as contagens de cada
  desfecho.
- Gates independentes `fundamentos`/`direitos_obrigacoes`; adaptadores gateados
  na composição; comandos explícitos `flowscope persistencia migrar-fundamentos`
  e `migrar-direitos-obrigacoes`; nada ocorre no arranque.
