# Fontes de Dados do FlowScopeBR

Este documento reúne todas as fontes de dados consumidas pelo FlowScopeBR:
URLs, parâmetros/payloads de entrada, formatos de saída, normalização aplicada,
cache local e regras de fallback.

As fontes externas são públicas e não exigem cadastro ou chave de API, com
exceção opcional dos provedores de LLM. Nas fontes públicas, a aplicação faz
apenas leituras; as únicas requisições `POST` são a consulta da tabela de
empréstimos da B3 e o download de PDFs do visualizador da CVM.

---

## 1. Visão geral

| Fonte | Uso no FlowScopeBR | Endpoint principal | Entrada | Saída |
| --- | --- | --- | --- | --- |
| B3 — Arquivos | Cotações diárias do pregão | `https://arquivos.b3.com.br/api/download/...` | query string | CSV |
| B3 — Índices | Carteira de IBOV, IDIV e IFIX | `https://sistemaswebb3-listados.b3.com.br/indexProxy/indexCall/...` | JSON em Base64 | CSV em Base64 |
| B3 — Evolução dos índices | Série diária de fechamento de IBOV, IDIV e IFIX | `https://sistemaswebb3-listados.b3.com.br/indexStatisticsProxy/IndexCall/GetPortfolioDay/...` | JSON em Base64 | JSON (grade dia × mês) |
| B3 — BDI | Ações alugadas (_short interest_) | `https://arquivos.b3.com.br/bdi/table/BTBLendingOpenPosition/...` | `POST` com JSON `{}` | JSON tabular |
| B3 — Fundos listados | Identidade de FIIs e relatórios | `https://sistemaswebb3-listados.b3.com.br/fundsListedProxy/Search/...` | JSON em Base64 | JSON |
| B3 — Empresas listadas | `codeCVM` e material facts | `https://sistemaswebb3-listados.b3.com.br/listedCompaniesProxy/CompanyCall/...` | JSON em Base64 | JSON |
| B3 — Programas | Programas de aquisição de ações | `https://sistemaswebb3-listados.b3.com.br/stockProgramProxy/...` | JSON em Base64 | JSON |
| B3 — Plantão de Notícias | Notícias e avisos aos acionistas | `https://sistemasweb.b3.com.br/PlantaoNoticias/Noticias/...` | query string | JSON / HTML |
| B3 — Regulatório | Censuras e condições excepcionais | `https://www.b3.com.br/pt_br/regulacao/...` | — | HTML |
| ANBIMA — Feriados | Calendário anual de dias úteis | `https://www.anbima.com.br/feriados/fer_nacionais/AAAA.asp` | `GET` | HTML |
| FNET | Documentos de fundos | `https://fnet.bmfbovespa.com.br/fnet/publico/...` | query string | HTML / PDF |
| CVM — Dados Abertos | Informes, DFIN, FRE e FCA | `https://dados.cvm.gov.br/dados/...` | `GET`/`HEAD` condicional | ZIP / CSV |
| CVM — RAD | PDFs de documentos regulatórios | `https://www.rad.cvm.gov.br/ENETWEB/...` | `POST` JSON | JSON com PDF em Base64 |
| Fundamentus | Fundamentos, FFO e proventos | `https://fundamentus.com.br/...` | query string | HTML |
| LLM | Resumos e Chat AI (opcional) | endpoints OpenAI-compatible | JSON | JSON |
| GitHub | Verificação de nova versão | `https://github.com/amaurycarvalho/flowscope/releases/latest` | — | redirecionamento/HTML |
| Locais | Watchlist, configuração e cache | sistema de arquivos | texto / JSON | texto / JSON |

### 1.1 Convenções dos endpoints B3 em Base64

Os proxies da B3 recebem o payload como JSON compacto codificado em Base64 no
próprio caminho da URL:

```python
import base64, json

payload = {"language": "pt-br", "typeFund": "FII", "pageNumber": 1, "pageSize": 20}
token = base64.b64encode(json.dumps(payload, separators=(",", ":")).encode()).decode()
url = f"https://sistemaswebb3-listados.b3.com.br/fundsListedProxy/Search/GetListFunds/{token}"
```

O mesmo mecanismo é usado por `fundsListedProxy`, `listedCompaniesProxy`,
`stockProgramProxy` e pela carteira de índices. A decodificação das respostas
também pode vir em Base64 (carteiras de índice).

### 1.2 Tratamento de falhas e cache

- A maioria das fontes é tolerante a falha: indisponibilidade vira lista vazia
  ou campo `N/A`, sem interromper a análise dos demais tickers.
- Há retry com backoff para erros transitórios de rede/HTTP. O FNET trata
  `403` intermitente como repetível; a API de programas da B3 trata `404`
  intermitente como repetível.
- Cache em disco no diretório padrão do sistema:
  - Linux: `~/.cache/flowscope`
  - Windows: `%LOCALAPPDATA%\flowscope\cache`
  - macOS: `~/Library/Caches/flowscope`
- Arquivos CSV da CVM usam `latin1` e delimitador `;`. Os CSVs da B3 usam
  delimitador `;` e codificação detectada pela resposta HTTP.

---

## 2. B3 — dados de mercado

### 2.1 Cotações diárias (`TradeInformationConsolidated`)

**Módulos:** `infrastructure/b3/client.py`, `infrastructure/b3/parser.py`,
`infrastructure/b3/repository.py`

O download é feito em duas etapas:

```text
GET https://arquivos.b3.com.br/api/download/requestname
    ?fileName=TradeInformationConsolidated
    &date=2026-06-25

→ {"token": "<token>"}   (ou {"redirectUrl": "<url>"})

GET https://arquivos.b3.com.br/api/download/
    ?token=<token>

→ CSV
```

**Entrada**

| Parâmetro | Formato | Exemplo |
| --- | --- | --- |
| `fileName` | texto | `TradeInformationConsolidated` |
| `date` | `AAAA-MM-DD` | `2026-06-25` |

Dias não úteis (fim de semana/feriado) não são requisitados e retornam `None`.

**Saída bruta — CSV**

Cabeçalho esperado:

```text
RptDt;TckrSymb;SgmtNm;MinPric;MaxPric;TradAvrgPric;LastPric;TradQty;NtlFinVol;FinInstrmQty
2026-06-25;PETR4;CASH;28,50;29,10;28,80;28,90;15000;432000;15000
```

**Normalização**

Cada linha do segmento `CASH` vira um `TradeDay`:

| Campo | Origem |
| --- | --- |
| `date` | `RptDt` |
| `ticker` | `TckrSymb` |
| `segment` | `SgmtNm` |
| `min_price` | `MinPric` |
| `max_price` | `MaxPric` |
| `avg_price` | `TradAvrgPric` |
| `last_price` | `LastPric` |
| `trades_qty` | `TradQty` |
| `fin_vol` | `NtlFinVol` |
| `fin_instr_qty` | `FinInstrmQty` |

**Cache:** um arquivo por data, `<cache>/AAAA-MM-DD.csv`, mantido como
arquivo original/proveniência enquanto retido pelo housekeeping (após cutover,
importação/equivalência, backup verificado e TTL configurável em
`persistence.raw_ttl_days`). Antes do cutover, as negociações são lidas
desse cache legado; após o cutover (`cutover_state` do domínio `mercado`), as
cotações normalizadas são persistidas em SQLite e o CSV bruto permanece apenas
como origem/hash. Com `cache_only`, a disponibilidade é decidida pelos dados
persistidos após o cutover e os dias ausentes não são baixados. Ver
[`persistence.md`](persistence.md).

### 2.2 Carteiras de índice (IBOV, IDIV, IFIX)

**Módulos:** `infrastructure/b3/client.py`, `infrastructure/b3/parser.py`

```text
GET https://sistemaswebb3-listados.b3.com.br/indexProxy/indexCall/
    GetDownloadPortfolioDay/{BASE64}
```

**Entrada — JSON antes do Base64**

```json
{"index": "IBOV", "language": "pt-br"}
```

Índices aceitos: `IBOV`, `IDIV` e `IFIX`.

**Saída bruta**

A resposta é um CSV em Base64, por exemplo:

```text
IBOV - Carteira do Dia 28/06/26
Código;Ação;Tipo;Qtde. Teórica;Part. (%)
VALE3;VALE;ON      NM;542.345.678;11,432;
PETR4;PETROBRAS;PN      N2;398.765.432;9,876;
Quantidade Teórica Total;;;1.427.530.863;100,000
Redutor;;;0,99999999;
```

**Saída normalizada:** `list[str]` com os tickers válidos da carteira.

**Persistência dos resultados analíticos:** os históricos JSONL
`<cache>/fundamental-ratings/<TICKER>.jsonl` e
`<cache>/fundamental-ratings-simple/<TICKER>.jsonl` são importados pelo domínio
`motores_analiticos` para o repositório SQLite versionado (`analise_resultado`)
e snapshots analíticos imutáveis (`snapshot_analitico`), com cutover explícito
e gate por `cutover_state`; após o cutover os JSONL não são a fonte de verdade.
Ver [`persistence.md`](persistence.md).

**Cache/snapshot:** antes do cutover, chave `portfolio_<ÍNDICE>` em JSON com
TTL de 7 dias (resultados vazios são invalidados). Após o cutover, a carteira
corrente é o snapshot persistido mais recente em SQLite e o cache mantém apenas
o metadado de frescor (TTL de 7 dias), sem payload JSON; a aquisição opcional
captura `Qtde. Teórica` e `Part. (%)`. Ver [`persistence.md`](persistence.md).

### 2.3 Evolução diária dos índices

**Módulos:** `infrastructure/b3/client.py`, `infrastructure/b3/parser.py`,
`infrastructure/b3/repository.py`

```text
GET https://sistemaswebb3-listados.b3.com.br/indexStatisticsProxy/
    IndexCall/GetPortfolioDay/{BASE64}
```

**Entrada — JSON antes do Base64**

```json
{"index": "IBOV", "language": "pt-br", "year": "2026"}
```

Índices aceitos: `IBOV`, `IDIV` e `IFIX`. Uma requisição cobre o ano inteiro.
Índice inexistente retorna `results: []`, tratado como ausência de série.

**Saída bruta — JSON**

A resposta traz uma grade dia × mês em `results`; cada linha tem o dia e as
colunas `rateValue1..rateValue12` com o fechamento de cada mês (decimal
brasileiro). `null` indica dia sem pregão:

```json
{
  "results": [
    {"day": 2, "rateValue1": "125.432,10", "rateValue2": "126.000,00", "rateValue3": null}
  ]
}
```

**Normalização:** pares `(data, fechamento)` (`IndexClose`), ignorando valores
`null` ou inválidos e ordenando por data.

**Cache/série:** antes do cutover, chave `index_history_<ÍNDICE>_<ANO>` em
JSON. Após o cutover, os fechamentos vivem em SQLite por `(índice, data)`,
mantendo-se apenas o metadado de frescor/versão no cache; o ano corrente tem
TTL de 1 dia e anos anteriores são imutáveis. Uma mudança de versão de schema
(`INDEX_HISTORY_SCHEMA_VERSION`) invalida séries geradas por versões anteriores.
Ver [`persistence.md`](persistence.md).

### 2.4 Ações alugadas / _short interest_ (`BTBLendingOpenPosition`)

**Módulo:** `infrastructure/b3/emprestimos.py`

```text
POST https://arquivos.b3.com.br/bdi/table/BTBLendingOpenPosition/
     {AAAA-MM-DD}/{AAAA-MM-DD}/{página}/{take}
Content-Type: application/json

{}
```

- `take` máximo usado: `1000`.
- Headers: `Accept: application/json` e `User-Agent` de navegador.

**Saída bruta — JSON**

```json
{
  "table": {
    "name": "BTBLendingOpenPosition",
    "pageCount": 1,
    "columns": [
      {"name": "RptDt"}, {"name": "DtRef"}, {"name": "TckrSymb"},
      {"name": "ISIN"}, {"name": "Company"}, {"name": "Type"},
      {"name": "Market"}, {"name": "StockBalance"}, {"name": "AvgPric"},
      {"name": "Balance"}
    ],
    "values": [
      ["2026-09-22", "2026-09-22", "PETR4", "BRPETRACNPR6",
       "PETROLEO BRASILEIRO S.A. PETROBRAS", "PN N2",
       "Neg. Eletrônica D+1", 53184474, 30.0, 1595534220.0],
      ["2026-09-22", "2026-09-22", "PETR4", "BRPETRACNPR6",
       "PETROLEO BRASILEIRO S.A. PETROBRAS", "PN N2",
       "Total", 194503553, null, null]
    ]
  },
  "status": 5
}
```

**Normalização:** mapa `ticker → Decimal` com a soma de `StockBalance` das
linhas `Market = "Total"`; na ausência da linha `Total`, soma as demais linhas
do ticker.

**Cache/saldos:** antes do cutover, por data
(`b3_emprestimos_btb-v1_AAAA-MM-DD.json`). Após o cutover, os saldos são
persistidos por instrumento/data em SQLite (com ISIN/empresa/tipo/mercado
opcionais enriquecendo aliases) e o cache guarda apenas frescor; como a B3
publica a posição do pregão anterior, a consulta recua até 7 dias. Cache vazio
é descartado para permitir nova tentativa após a publicação. Ver
[`persistence.md`](persistence.md).

---

## 3. B3 — fundos, empresas e documentos

O cliente `B3FundosClient` organiza as consultas em mixins:
`fundos`, `documentos`, `documentos_relevantes`, `code_cvm`,
`material_facts`, `noticias` e `regulatorio`.

### 3.1 Identidade de fundos e resolução de ticker

**Módulos:** `infrastructure/b3/funds_client/fundos.py`,
`fundos_helpers.py`, `infrastructure/b3/fund_repository.py`

#### `GetListFunds`

```text
GET https://sistemaswebb3-listados.b3.com.br/fundsListedProxy/Search/
    GetListFunds/{BASE64}
```

**Entrada**

```json
{
  "language": "pt-br",
  "typeFund": "FII",
  "pageNumber": 1,
  "pageSize": 120
}
```

`typeFund` é tentado em `FII`, `FIAGRO`, `FIP` e `FIDC`. Para tickers com
sufixo `11`, quando nenhum desses tipos encontra a raiz do ticker, a resolução
itera ainda as seis categorias versionadas de ETF da B3:

| Categoria | Exemplo de CNPJ de classe |
| --- | --- |
| `ETF` | `BOVA11` |
| `ETF-RF` | — |
| `ETF-FII` | — |
| `ETF-CRIPTO` | `HASH11` (`38.314.708/0001-90`), `BITH11` (`41.256.573/0001-68`), `ETHE11` (`41.907.631/0001-76`), `QBTC11` (`39.979.022/0001-80`) |
| `ETF-INT-RF` | — |
| `ETF-MOEDA` | — |

A lista de categorias é versionada em `CATEGORIAS_ETF_VERSAO`
(`infrastructure/b3/funds_client/constants.py`), sem consultar
`assets/funds.json` em runtime. A raiz do ticker é comparada com o `acronym`
da listagem e a classe selecionada é a que possui `idMain` não nulo; o fluxo
ticker → `GetListFunds` → `GetListClassFund` → `idFNET`/CNPJ da classe é o
mesmo dos demais fundos. `pageSize=120` é o maior valor aceito pela API; acima
disso a resposta vem vazia.

**Saída**

```json
{
  "page": {"pageNumber": 1, "pageSize": 120, "totalRecords": 2, "totalPages": 1},
  "results": [
    {"id": "870", "idMain": null, "acronym": "ALZR",
     "fundName": "ALIANZA TRUST RENDA IMOBILIÁRIA - FII",
     "tradingName": "Fundo: 28.737.771/0001-85"}
  ]
}
```

O `acronym` é comparado com a raiz do ticker (sem o sufixo numérico). A coleta
percorre todas as páginas e repete, com backoff, uma página vazia retornada
antes de `totalPages`. A listagem só é gravada no cache (30 dias) quando a
quantidade coletada atinge `totalRecords`: uma coleta parcial mantém a última
listagem completa já armazenada e é sinalizada como incompleta. Listas vazias
(de um tipo sem fundos) não são cacheadas. A chave é versionada
(`fundos_listados_<PARSER_VERSION>_<TIPO>`), de modo que listas gravadas por
versões anteriores são ignoradas.

#### `GetListClassFund`

```text
GET https://sistemaswebb3-listados.b3.com.br/fundsListedProxy/Search/
    GetListClassFund/{BASE64}
```

**Entrada**

```json
{
  "language": "pt-br",
  "idFNET": "870",
  "idCEM": "ALZR",
  "typeFund": "FII"
}
```

**Saída:** lista de classes do fundo:

```json
[
  {"id": "870", "idMain": null, "fundName": "...", "tradingName": "Fundo: 28.737.771/0001-85"},
  {"id": "20294", "idMain": "870", "fundName": "...", "tradingName": "28.737.771/0001-85"}
]
```

A aplicação prefere o registro com `idMain` não nulo. O `id` resultante é o
`idFNET` usado nos relatórios; o `tradingName` é usado para extrair o CNPJ do
fundo quando aplicável. Um corpo de resposta vazio é tratado como conteúdo
inválido transitório e repetido pela política central de retry, sem ser
interpretado como ausência de fundo.

**Saída normalizada:** `B3Fund(ticker, fnet_id, primary_id, name, trading_name)`.

**Cache:** candidatos (`fund_classes_<PARSER_VERSION>_<id>`) e resolução de
ticker (`fund_resolution_<PARSER_VERSION>_<TICKER>`) por 30 dias. As chaves
legadas sem versão (`fundos_listados_<TIPO>`, `fund_resolution_<TICKER>`) não
são mais lidas.

#### Identidade persistida por ticker

Cada resolução bem-sucedida grava, sem expiração, o registro
`<cache>/fund_identity/<TICKER>.json`:

```json
{
  "schema_version": 1,
  "ticker": "ALZR11",
  "id_fnet": "20294",
  "primary_id": "870",
  "name": "ALIANZA TRUST RENDA IMOBILIÁRIA - FII",
  "trading_name": "28.737.771/0001-85",
  "cnpj": "28737771000185",
  "type_fund": "FII",
  "updated_at": "2026-11-11T12:00:00+00:00"
}
```

A escrita é atômica e a leitura tolera arquivo ausente, corrompido ou com
`schema_version` anterior (tratado como ausente). Resultados negativos não são
gravados.

**Fallback:** quando a B3 falha ou a listagem de fundos vem incompleta, o
repositório reconstrói `B3Fund` a partir desse registro (usando o CNPJ
persistido como `trading_name`), permitindo que o fallback CVM Anual resolva os
dados fiscais mesmo sem a B3. Quando a listagem completa é obtida e o ticker
não está presente, a identidade persistida não é usada, para não mascarar
fundos removidos.

### 3.2 `codeCVM` e nome de empresas listadas

**Módulo:** `infrastructure/b3/funds_client/code_cvm.py`

```text
GET https://sistemaswebb3-listados.b3.com.br/listedCompaniesProxy/CompanyCall/
    GetInitialCompanies/{BASE64}
```

**Entrada**

```json
{
  "language": "pt-br",
  "pageNumber": 1,
  "pageSize": 120,
  "company": "PETR"
}
```

**Saída**

```json
{
  "page": {"pageNumber": 1, "pageSize": 120, "totalPages": 1},
  "results": [
    {"issuingCompany": "PETR", "codeCVM": "009512",
     "tradingName": "PETROBRAS", "companyName": "PETROLEO BRASILEIRO S.A. PETROBRAS"}
  ]
}
```

**Normalização:** `codeCVM` sem zeros à esquerda e nome de exibição
(`tradingName`, com fallback para `companyName`). O resultado é cacheado por
30 dias. O mesmo registro expõe ainda `typeBDR`, `cnpj`, `segmento` e `isin`
quando presentes, reutilizados na validação de BDRs.

#### Validação de BDR e fallback heurístico

**Módulos:** `infrastructure/fii/bdr_classification.py`,
`infrastructure/cvm/companhias_estrangeiras.py`

Tickers com sufixo `31..39` são candidatos a BDR. A classificação determinística
valida o candidato com `GetInitialCompanies`/`typeBDR` da B3 (`DR2`, `DR3`,
`DRE`) e com o cadastro CVM de companhias estrangeiras
(`cad_cia_estrang.csv`) pelo CNPJ normalizado. Quando a consulta disponível
identifica um instrumento não-BDR (por exemplo, derivativo com segmento
financeiro e ISIN `BRBMEF...`), o heurístico **não** é aplicado.

Somente quando B3 e CVM falham ou são inconclusivos o sistema cai no
heurístico de sufixo `31..39`, registrando a origem `heuristica`/`sintaxe`;
quando validado, registra a origem `validada`. **Risco aceito:** no modo
heurístico offline, derivativos com sufixo `31..39` podem ser classificados
como BDR; a validação B3/CVM é sempre tentada antes para reduzir falsos
positivos.

### 3.3 Relatórios estruturados (`GetStructuredReports`)

**Módulos:** `infrastructure/b3/funds_client/documentos.py`,
`infrastructure/b3/reports_repository.py`

```text
GET https://sistemaswebb3-listados.b3.com.br/fundsListedProxy/Search/
    GetStructuredReports/{BASE64}
```

**Entrada**

```json
{
  "language": "pt-br",
  "dataInicial": "2026-01-01",
  "dataFinal": "2026-07-29",
  "pageNumber": 1,
  "pageSize": 20,
  "idFNET": "20294",
  "typeFund": "FII",
  "type": 41
}
```

Tipos usados:

| Código | Conteúdo |
| --- | --- |
| `41` | Rendimentos e amortizações |
| `40` | Informe Mensal Estruturado |

**Saída**

```json
{
  "page": {"pageNumber": 1, "pageSize": 20, "totalRecords": 2, "totalPages": 1},
  "results": [
    {
      "urlViewerFundosNet": "https://fnet.bmfbovespa.com.br/fnet/publico/exibirDocumento?id=1252542",
      "referenceDateFormat": "17/07/2026",
      "deliveryDateFormat": "18/07/2026",
      "referenceDate": "2026-07-17T00:00:00-03:00",
      "version": 1,
      "describleType": "Rendimentos e Amortizações",
      "status": "1 (Ativo)"
    }
  ]
}
```

**Normalização**

- Lista de referências `B3ReportReference(document_id, reference_date,
  delivery_date, report_type, status, viewer_url, version)`.
- O HTML do documento é baixado do FNET por `id` e o informe mensal é extraído
  como `B3InformeMensal` (cotistas, patrimônio líquido, cotas emitidas,
  valor patrimonial da cota, CNPJ, administrador e classificação
  autorregulação).
- Proventos são extraídos do HTML como `DocumentoProvento` (entidade,
  provento e metadados).

**Cache:** listagem por 1 dia; HTML do documento por 30 dias; o conteúdo é
compartilhado entre `type=40` e `type=41` pelo `id` do documento.

### 3.4 Documentos relevantes (`GetReportsRelevants`)

**Módulos:** `infrastructure/b3/funds_client/documentos_relevantes.py`,
`infrastructure/b3/documentos_relevantes.py`

```text
GET https://sistemaswebb3-listados.b3.com.br/fundsListedProxy/Search/
    GetReportsRelevants/{BASE64}
```

**Entrada**

```json
{
  "language": "pt-br",
  "dataInicial": "2026-01-01",
  "dataFinal": "2026-12-31",
  "pageNumber": 1,
  "pageSize": 20,
  "idFNET": "20294",
  "typeFund": "FII",
  "category": 7
}
```

Categorias consultadas:

| Código | Categoria | Slug local |
| --- | --- | --- |
| `1` | Fato Relevante | `fato-relevante` |
| `2` | Assembleia | `assembleia` |
| `3` | Comunicado ao Mercado | `comunicado` |
| `7` | Relatorio | `relatorio` |

**Saída**

```json
{
  "page": {"pageNumber": 1, "pageSize": 20, "totalRecords": 2, "totalPages": 1},
  "results": [
    {
      "urlFundosNet": "https://fnet.bmfbovespa.com.br/fnet/publico/visualizarDocumento?id=1252542",
      "urlViewerFundosNet": "https://fnet.bmfbovespa.com.br/fnet/publico/visualizarDocumento?id=1252542",
      "referenceDateFormat": "17/07/2026",
      "deliveryDateFormat": "17/07/2026",
      "referenceDate": "2026-07-17T00:00:00-03:00",
      "version": 1,
      "describleType": "AGE",
      "describleCategory": "Assembleia",
      "describleKind": "Ata de Assembleia Geral Ordinária",
      "subjects": "Aprovação de contas",
      "status": "1 (Ativo)"
    }
  ]
}
```

**Normalização:** `DocumentoRelevante(ticker, id_fnet, id_documento,
categoria, descricao, data_referencia, data_entrega, url, tamanho_bytes,
data_extracao)`.

**Cache:** listagem por 1 dia. Os PDFs são persistidos sem expiração em
`<cache>/documentos-relevantes/<TICKER>/<AAAA>/<MM>/<categoria>/<id>.pdf`.

### 3.5 Material facts (`GetMaterialFacts`)

**Módulos:** `infrastructure/b3/funds_client/material_facts.py`,
`material_facts_convert.py`

```text
GET https://sistemaswebb3-listados.b3.com.br/listedCompaniesProxy/CompanyCall/
    GetMaterialFacts/{BASE64}
```

**Entrada**

```json
{
  "language": "pt-br",
  "codeCVM": "9512",
  "year": 2026,
  "dateInitial": "2026-01-01",
  "dateFinal": "2026-12-31",
  "category": "4",
  "pageNumber": 1,
  "pageSize": 20
}
```

Categorias:

| Código | Categoria |
| --- | --- |
| `1` | Assembleias |
| `3` | Avisos aos acionistas |
| `4` | Fatos relevantes |
| `48` | Avisos aos debenturistas |
| `107` | Relatório de proventos |

**Saída**

```json
{
  "page": {"pageNumber": 1, "pageSize": 20, "totalRecords": 1, "totalPages": 1},
  "results": [
    {
      "company": {
        "codeCVM": "009512",
        "companyName": "PETROLEO BRASILEIRO S.A. PETROBRAS",
        "tradingName": "PETROBRAS"
      },
      "dateReference": "16/04/2026 14:16",
      "deliveryDate": "28/04/2026 19:19:42",
      "status": "Ativo",
      "category": "Fatos Relevantes",
      "type": "",
      "kind": "",
      "version": "1",
      "subject": "Tomada de Contas-Votação do Relatório da Administração",
      "urlSearch": "https://www.rad.cvm.gov.br/ENETWEB/frmExibirArquivoIPEExterno.aspx?ID=1510187",
      "urlDownload": "https://www.rad.cvm.gov.br/ENET/frmDownloadDocumento.aspx?Tela=ext"
    }
  ]
}
```

**Normalização:** `DocumentoMaterialFact` e subtipos `FatoRelevante`,
`Assembleia`, `AvisoAcionista` e `AvisoDebenturista`, escolhidos pela
categoria. O documento pode ser serializado em `to_dict()` e `to_text()`.

**Cache:** 1 dia por `codeCVM`, categoria e período.

### 3.6 Documentos no FNET (HTML e PDF)

**Módulos:** `infrastructure/b3/funds_client/documentos.py`,
`documentos_relevantes.py`

```text
GET https://fnet.bmfbovespa.com.br/fnet/publico/exibirDocumento?id=<id>
GET https://fnet.bmfbovespa.com.br/fnet/publico/visualizarDocumento?id=<id>
```

- `exibirDocumento` é usado para baixar o HTML dos relatórios estruturados
  (`type=40/41`) e os PDFs dos documentos relevantes.
- `visualizarDocumento` aparece nas URLs de listagem retornadas pela B3.
- O conteúdo é validado (HTML não vazio ou assinatura `%PDF`) e o `403`
  intermitente do FNET é tratado como repetível.
- O PDF dos documentos relevantes é salvo no cache sem expiração.

### 3.7 Programas de aquisição de ações

**Módulo:** `infrastructure/b3/funds_client/regulatorio.py`

```text
GET https://sistemaswebb3-listados.b3.com.br/stockProgramProxy/
    StockProgramCall/GetListedCompany/{BASE64}
```

**Entrada**

```json
{
  "keyword": "",
  "date": "2026-10-14",
  "language": "pt-br",
  "pageNumber": 1,
  "pageSize": 60
}
```

**Saída**

```json
{
  "page": {"pageNumber": 1, "pageSize": 60, "totalPages": 1},
  "results": [
    {
      "company": "EMPRESA X S.A.",
      "aprrovedDate": "01/09/2026",
      "startDate": "01/10/2026",
      "endDate": "30/09/2027",
      "quantity": "1.000.000",
      "observation": "BANCO Y"
    }
  ]
}
```

> O nome `aprrovedDate` (com dois `r`) é a grafia retornada pela API e é
> consumido como está.

**Normalização:** `ProgramaAquisicao(empresa, data_aprovacao, data_inicio,
data_fim, quantidade, intermediarios)`.

**Cache:** 7 dias por data de referência.

---

## 4. B3 — notícias e regulatório

### 4.1 Plantão de Notícias

**Módulos:** `infrastructure/b3/funds_client/noticias.py`,
`noticias_convert.py`, `infrastructure/b3/noticias_aquisicao.py`

#### Listagem

```text
GET https://sistemasweb.b3.com.br/PlantaoNoticias/Noticias/ListarTitulosNoticias
    ?agencia=18
    &palavra=<termo>
    &dataInicial=AAAA-MM-DD
    &dataFinal=AAAA-MM-DD
    &pageNumber=<n>
```

**Entrada**

| Parâmetro | Descrição |
| --- | --- |
| `agencia` | Agência fixa `18` |
| `palavra` | Filtro textual opcional |
| `dataInicial` / `dataFinal` | Janela de datas |
| `pageNumber` | Página, quando a resposta informar `totalPages` |

**Saída**

A API retorna uma lista de itens no formato `{"NwsMsg": {...}}` (formatos
legados com `results` ou campos achatados também são aceitos):

```json
[
  {
    "NwsMsg": {
      "IdAgencia": 18,
      "content": null,
      "dateTime": "2026-09-11 15:12:32",
      "headline": "EXXON MOBIL (EXXO) - Aviso aos Acionistas - 11/09/26",
      "id": 3480343
    }
  }
]
```

**Normalização:** `NoticiaB3(titulo, data_publicacao, url, agencia)`. Quando
o item não traz `url`, a aplicação monta a página de detalhe:

```text
GET https://sistemasweb.b3.com.br/PlantaoNoticias/Noticias/Detail
    ?agencia=18
    &idNoticia=<id>
    &dataNoticia=AAAA-MM-DD
```

O HTML do artigo é baixado dessa URL e cacheado em
`<cache>/noticias/<AAAA>/<MM>/<sha1>.html`. Itens sem URL usam o próprio
registro como conteúdo.

**Cache da listagem:** chave por agência, período, palavra e hora; o TTL é de
1 dia, mas a chave horária renova o snapshot a cada hora.

#### Avisos aos acionistas de BDR

**Módulos:** `infrastructure/b3/bdr/`

O mesmo Plantão é consultado mês a mês por até 12 meses, usando a raiz do
ticker como `palavra`. São mantidos títulos com `Aviso`/`Avisos aos
Acionistas` e a raiz entre parênteses com ou sem sufixo numérico
(`(EXXO)` ou `(EXXO34)`), rejeitando raízes embutidas em outra palavra e
deduplicando itens por identificador de notícia. A página `Detail` é baixada e
o link do documento é resolvido para o visualizador da CVM RAD, cujo PDF é
baixado e interpretado.

**Identidade e eventos:** a identidade (depositário, empresa, ISIN, nível do
programa e observação fiscal) é extraída de todo aviso com texto legível,
mesmo sem dividendo reconhecível, preferindo o aviso mais recente com dado
válido sem descartar campos de avisos anteriores. Cada aviso pode produzir
múltiplos eventos de dividendo; o parser reconhece valores por BDR em
variações PT/EN e datas-com/data-pagamento numéricas ou por extenso, incluindo
`record date` e meses em português/inglês. Eventos sem valor ou data-com são
ignorados isoladamente.

**Enriquecimento CVM:** quando o CNPJ do BDR é resolvido pela B3
(`GetInitialCompanies`, inclusive por cache persistido), o cadastro CVM de
companhias estrangeiras (`cad_cia_estrang.csv`) enriquece nome da empresa,
país de origem, setor, situação cadastral e auditor; falhas ou ausências da
CVM preservam depositário, empresa e ISIN extraídos dos avisos e deixam os
campos CVM ausentes como `N/A`.

**Cache:** listagem de avisos por 1 dia, com chave versionada por
`PARSER_VERSION` (`bdr_avisos_<PARSER_VERSION>_...`); PDFs em `<cache>/bdr/`
(conteúdo bruto histórico, não versionado). A observação persistida de BDR no
histórico de fundamentos registra `parser_version`; uma mudança de versão
impede reutilizá-la como definitiva e força o recomputo. O `PARSER_VERSION`
atual é `bdr-2`. O histórico fundamentalista usa a fonte ativa do domínio
`fundamentos`: `<cache>/fundamentos/<TICKER>.json` antes do cutover e a tabela
SQLite `fundamento_observacao` depois, sem dual-write e preservando os JSON
legados no lugar. A leitura visível continua limitada à versão atual e a 365
dias (inclusive no painel de evolução), enquanto o banco arquiva observações
expiradas sem expurgo automático; a observação é chaveada por
`(instrumento_id, data)` e mantém `data_referencia` separada.

**Política de cache e sugestão de data:** é considerada cache válido a
observação completa (com identidade do Fundamentus), na versão de schema atual,
dentro da retenção de 365 dias e com data igual ou anterior à data local de
hoje. Para data passada, o cache válido é servido sem rede; para hoje, o cache
só é servido dentro do TTL de segurança de 24h compartilhado com o provider do
Fundamentus (`application/fundamental_cache_policy.py`), e valores ausentes ou
inválidos de `fetched_at` contam como expirados. Após o TTL, a recomputação de
hoje bem-sucedida substitui a observação completa do mesmo dia; em falha de
conexão com observação completa existente, o cache é exibido com erro e aviso.
Sem cache aplicável, a indisponibilidade total de conexão (sem contribuição
utilizável de nenhuma fonte) sugere a data válida mais próxima — por distância
absoluta e desempate pela mais antiga na data passada, ou a mais recente
anterior a hoje — exibida apenas para seleção manual, sem troca automática; a
sugestão exige cache válido para todos os tickers carregados (interseção) e é
consultada no repositório SQLite por agregação com `COUNT(DISTINCT
instrumento_id)` sobre os índices existentes, mantendo o store JSON enquanto o
gate/legado existir. Sucesso parcial de fallback e falhas de ticker
inexistente/layout não sugerem data.

### 4.2 Censuras públicas e condições excepcionais

**Módulos:** `infrastructure/b3/funds_client/regulatorio.py`,
`infrastructure/b3/structured_parser/`

```text
GET https://www.b3.com.br/pt_br/regulacao/regulacao-de-emissores/censuras-publicas/
GET https://www.b3.com.br/pt_br/regulacao/regulacao-de-emissores/condicoes-excepcionais/
```

**Entrada:** nenhuma.

**Saída:** HTML estático, interpretado com BeautifulSoup.

**Normalização**

- `CensuraPublica(titulo, ticker, data, conteudo)`.
- `CondicaoExcepcional(companhia, segmento, condicao, data_concessao, prazo)`.

**Cache:** 7 dias por página.

### 4.3 Documento vinculado em notícia

**Módulos:** `infrastructure/b3/noticias_vinculo.py`,
`domain/noticias/vinculo.py`

Algumas notícias trazem apenas um apontador para um documento. A aplicação
reconhece URLs dos visualizadores:

| Host | Página | Resolvedor |
| --- | --- | --- |
| `rad.cvm.gov.br` | `frmExibirArquivoIPEExterno.aspx` | CVM RAD |
| `fnet.bmfbovespa.com.br` | `visualizarDocumento` | FNET |

O conteúdo real é baixado sob demanda (ao selecionar a notícia ou ao resumir
pendentes), validado como PDF e extraído com `pypdf`; em falha, o corpo
original é preservado.

---

## 5. CVM — Dados Abertos

**Módulos:** `infrastructure/cvm/`

Todos os arquivos são públicos. A aplicação usa `GET` e revalidação
condicional (`HEAD` com `If-Modified-Since`/`If-None-Match`, com fallback para
`GET`), no máximo a cada 6 horas. Os arquivos brutos são mantidos em
`<cache>/cvm/<DATASET>/<ANO>/` (por exemplo, `cvm/inf_mensal`,
`cvm/FII-INF-ANUAL`, `cvm/FII-INF-TRIMESTRAL`, `cvm/FII-DFIN`, `cvm/fre` e
`cvm/fca`), acompanhados de `SHA256` e `metadata.json`.

### 5.1 Informe Mensal (`INF_MENSAL`)

```text
GET https://dados.cvm.gov.br/dados/FII/DOC/INF_MENSAL/DADOS/
    inf_mensal_fii_{ANO}.zip
```

**Saída:** ZIP com CSVs como `inf_mensal_fii_{ANO}.csv`,
`inf_mensal_fii_geral_{ANO}.csv` e `inf_mensal_fii_complemento_{ANO}.csv`.

Colunas relevantes (o parser aceita aliases atuais e legados):

| Campo canônico | Colunas aceitas |
| --- | --- |
| `cnpj` | `CNPJ_Fundo_Classe`, `CNPJ_Fundo`, `CNPJ_FUNDO` |
| `nome` | `Nome_Fundo_Classe`, `Nome_Fundo` |
| `tipo` | `Tipo_Fundo_Classe`, `Tipo_Fundo` |
| `competencia` | `Data_Referencia`, `DT_COMPTC` |
| `patrimonio` | `VL_PATRIM_LIQ`, `Patrimonio_Liquido` |
| `cotas` | `QT_COTA`, `QUANT_COTA`, `Cotas_Emitidas`, `Quantidade_Cotas_Emitidas` |
| `cotistas` | `NR_COTST`, `Total_Numero_Cotistas` |
| `vp_cota` | `Valor_Patrimonial_Cotas` |
| `versao` | `Versao`, `VERSAO`, `Nu_Versao` |
| `recebimento` | `Data_Recebimento`, `DT_RECEB`, `Data_Entrega` |

**Normalização:** `MonthlyReport(ticker, cnpj_fundo_classe, reference_date,
raw_rows, source_file, source_hash, is_latest)`. É selecionado o registro mais
recente até a data de referência, preferindo a maior `versao`.

**Uso:** patrimônio líquido, cotas, cotistas e VP/Cota (fonte de fallback da
B3); também fornece a identidade CNPJ do fundo.

### 5.2 Informe Anual (`INF_ANUAL`)

```text
GET https://dados.cvm.gov.br/dados/FII/DOC/INF_ANUAL/DADOS/
    inf_anual_fii_{ANO}.zip
```

**Saída:** ZIP com `inf_anual_fii_geral_{ANO}.csv` e
`inf_anual_fii_complemento_{ANO}.csv`.

Colunas relevantes:

- `CNPJ_Fundo_Classe`, `Data_Referencia`, `Versao`
- `Nome_Administrador`, `CNPJ_Administrador`
- `Nome_Gestor`, `CNPJ_Gestor`
- `Nome_Custodiante`, `CNPJ_Custodiante`
- `Nome_Auditor_Independente`, `CNPJ_Auditor_Independente`

**Normalização:** `AnnualReport` com gestor, administrador, custodiante e
auditor, selecionando o registro mais recente até a data de referência.

### 5.3 Informe Trimestral (`INF_TRIMESTRAL`)

```text
GET https://dados.cvm.gov.br/dados/FII/DOC/INF_TRIMESTRAL/DADOS/
    inf_trimestral_fii_{ANO}.zip
```

**Saída:** ZIP com CSVs, incluindo
`inf_trimestral_fii_complemento_{ANO}.csv`.

O parser aceita dois layouts:

- **Longo/legado:** `CNPJ_Fundo_Classe;Data_Referencia;Codigo;Descricao;Valor;Versao;Data_Recebimento`
- **Largo:** uma coluna monetária por componente contábil-financeiro.

**Normalização:** lista de `FFOComponent`, com código, descrição, valor,
versão, proveniência e classificação determinística (recorrente, não
recorrente, valor justo etc.). Reapresentações são resolvidas pela maior
`Versao`.

**Uso:** FFO calculado pelo motor determinístico (fallback do Fundamentus) e
percentuais por indexador (`IGP-M`, `INPC`, `IPCA`, `INCC`) lidos do
complemento.

### 5.4 Demonstrações Financeiras (`DFIN`)

```text
GET https://dados.cvm.gov.br/dados/FII/DOC/DFIN/DADOS/dfin_fii_{ANO}.csv
```

**Saída:** CSV (não ZIP) com:

```text
CNPJ_Fundo_Classe;Data_Referencia;Lucro_Prejuizo
28.737.771/0001-85;2026-06-30;800000,00
```

**Normalização:** `Decimal` com o resultado reportado mais recente até a data
de referência. Usado para reconciliar o FFO calculado.

### 5.5 Formulário Cadastral (`FCA`) e Formulário de Referência (`FRE`)

**Módulo:** `infrastructure/cvm/acionistas.py`

```text
GET https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/FCA/DADOS/
    fca_cia_aberta_{ANO}.zip
GET https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/FRE/DADOS/
    fre_cia_aberta_{ANO}.zip
```

Arquivos internos usados:

- `fca_cia_aberta_valor_mobiliario_{ANO}.csv`
- `fre_cia_aberta_distribuicao_capital_{ANO}.csv`

Colunas relevantes:

| Arquivo | Colunas |
| --- | --- |
| FCA | `Codigo_Negociacao`, `CNPJ_Companhia` |
| FRE | `CNPJ_Companhia`, `Quantidade_Acionistas_PF`, `Quantidade_Acionistas_PJ`, `Quantidade_Acionistas_Investidores_Institucionais`, `Quantidade_Total_Acoes_Circulacao`, `Versao` |

**Normalização**

- Mapa `ticker → CNPJ`.
- Mapa `CNPJ → quantidade de acionistas` (soma PF + PJ + institucionais).
- Mapa `CNPJ → total de ações em circulação` (free float).

**Uso:** número de acionistas de ações, free float e cálculo de métricas de
_short interest_. O mapa normalizado é cacheado por hash do arquivo e versão
do parser.

### 5.6 Registro de fundos e classes (`registro_fundo_classe`)

**Módulo:** `infrastructure/cvm/registro_fundo.py`

```text
GET https://dados.cvm.gov.br/dados/FI/CAD/DADOS/registro_fundo_classe.zip
```

**Saída:** ZIP snapshot corrente com `registro_classe.csv` e
`registro_fundo.csv` (latin1, delimitador `;`). As classes são indexadas pelo
`CNPJ_Classe` normalizado e combinadas com o fundo pelo `ID_Registro_Fundo`
(com fallback por `CNPJ_Fundo`); campos ausentes na classe são completados
pelo registro do fundo. A consulta por ticker lê apenas a linha da classe e a
linha do fundo correspondente, sem parsear o snapshot inteiro.

**Mapeamento de classificação (`Tipo_Classe`):**

| `Tipo_Classe` | Situação | `TipoAtivo` |
| --- | --- | --- |
| `FIIM` | ativa | `ETF` |
| `FII` | ativa | `FII` |
| demais ou cancelada/inativa | — | sem classificação |

Somente classes/fundos em situação ativa classificam; situações canceladas,
inativas, em liquidação ou encerradas não alteram a classificação existente.
O fallback CVM é consultado na classificação determinística de tickers com
sufixo `11` depois da taxonomia de FIIs, da lista estática `ETFS_CONHECIDOS`
e do resolvedor de FIAGRO, e antes de `codeCVM`/`DESCONHECIDO`; a identidade
B3 fornece o CNPJ da classe.

**Enriquecimento de ETF:** o registro fornece nome, CNPJ, administrador,
gestor, patrimônio líquido e `Data_Patrimonio_Liquido`. A precedência é das
fontes primárias (Fundamentus/B3): a CVM preenche apenas campos ausentes na
composição de fundamentos. Quando a data vem somente do registro CVM, a data
de referência do preço de fechamento é mantida se existir. Falhas de download,
parse ou CNPJ ausente resultam em campos `N/A`, sem interromper a watchlist.

**Limitações:** o registro é um snapshot corrente (não histórico) e não
fornece VP/Cota, número de cotas, número de cotistas nem dividendos de ETF;
esses campos continuam `N/A` para ETFs. O cache bruto fica em
`<cache>/cvm/registro_fundo_classe/<ANO>/registro_fundo_classe.zip`, com hash,
metadados e revalidação condicional a cada 6 horas, versionado por
`PARSER_VERSION`.

### 5.7 Visualizador RAD — PDF (`ExibirPDF`)

**Módulo:** `infrastructure/cvm/pdf.py`

O download é feito em duas etapas, porque o `GET` renova a sessão/token:

```text
GET https://www.rad.cvm.gov.br/ENETWEB/frmExibirArquivoIPEExterno.aspx
    ?ID=<numeroProtocolo>

POST https://www.rad.cvm.gov.br/ENETWEB/frmExibirArquivoIPEExterno.aspx/ExibirPDF
Content-Type: application/json

{
  "codigoInstituicao": "2",
  "numeroProtocolo": "<numeroProtocolo>",
  "token": "",
  "versaoCaptcha": ""
}
```

**Saída**

```json
{"d": "<conteúdo do PDF em Base64>"}
```

O conteúdo decodificado precisa começar com `%PDF`; caso contrário é
descartado. É usado para PDFs de material facts e de avisos aos acionistas de
BDR.

---

### 5.8 Títulos de renda fixa (FRE, SECURIT e FII)

**Módulos:** `infrastructure/cvm/renda_fixa_*.py`,
`application/renda_fixa/` e `infrastructure/cvm/renda_fixa_cache.py`

A aquisição é explícita (botão **Atualizar**) e cache-aware. Ela reutiliza os
ZIPs anuais pelo `CvmDatasetDownloader`, com hash, metadados e revalidação
condicional de no máximo 6 horas. A falha de um dataset não interrompe os
demais; o último cache válido por fonte é preservado. FRE, FII trimestral e FII
mensal compartilham os mesmos diretórios de cache já usados pelos fundamentos
(`fre`, `FII-INF-TRIMESTRAL` e `inf_mensal`). O SECURIT só é lido quando há
CRI/CRA no ticker e apenas as linhas ligadas aos códigos/CNPJ de devedor são
materializadas. As flags `renda_fixa.atualizar_titulos` e
`renda_fixa.enriquecer_securit` (ambas padrão `true`) permitem desligar,
respectivamente, a etapa de títulos no "Atualizar" e o enriquecimento SECURIT.

| Dataset | URL | Arquivos usados |
| --- | --- | --- |
| FRE | `https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/FRE/DADOS/fre_cia_aberta_{ANO}.zip` | `fre_cia_aberta_outro_valor_mobiliario_{ANO}.csv` |
| SECURIT CRI | `https://dados.cvm.gov.br/dados/SECURIT/DOC/INF_MENSAL_CRI/DADOS/inf_mensal_cri_{ANO}.zip` | `geral`, `classe`, `cedente_devedor`, `creditos`, `ativo_passivo`, `carteira` |
| SECURIT CRA | `https://dados.cvm.gov.br/dados/SECURIT/DOC/INF_MENSAL_CRA/DADOS/inf_mensal_cra_{ANO}.zip` | `geral`, `classe`, `cedente_devedor`, `direitos_creditorios`, `ativo_passivo` |
| FII trimestral | `https://dados.cvm.gov.br/dados/FII/DOC/INF_TRIMESTRAL/DADOS/inf_trimestral_fii_{ANO}.zip` | `inf_trimestral_fii_ativo_{ANO}.csv` |
| FII mensal | `https://dados.cvm.gov.br/dados/FII/DOC/INF_MENSAL/DADOS/inf_mensal_fii_{ANO}.zip` | `inf_mensal_fii_ativo_passivo_{ANO}.csv` |

**Obrigações (companhias):** o FRE é filtrado por `CNPJ_Companhia` e pelos
`Valor_Mobiliario` de renda fixa (Debêntures, Debêntures Conversíveis, Nota
Comercial, CRI, CRA e Letras Financeiras). Cada série vira um título com
emissão, vencimento, quantidade, valor, saldo devedor, características e
proveniência. A versão mais recente do FRE prevalece. CRI/CRA são vinculados
ao **devedor econômico** (CNPJ da companhia), não ao emissor legal.

**Enriquecimento (SECURIT):** os CSVs são acumulados por código CETIP/ISIN
(com fallback por `CNPJ_Emissora | Codigo_Identificacao_Certificado`). O join
com o FRE e com a carteira do FII usa primeiro o código CETIP/ISIN e, como
fallback, o CNPJ de devedor **válido**. O enriquecimento acrescenta emissor
legal, devedor, garantias, coobrigação, lastro, sobrecolateralização,
subordinação, situação, rating, contingências, impacto, desempenho e LTV
(`Indice_LTV`/`Data_LTV`). CRA e debêntures não recebem LTV inventado; sem
fonte, o campo é exibido como "não informado".

**Direitos (FII):** o informe trimestral fornece posições individuais de
CRI/CRA e LCI/LCA do CNPJ do fundo, na maior `Data_Referencia`/`Versao`. O
informe mensal fornece somente os totais por ticker das colunas `Debentures` e
`Certificados_Deposito_Valores_Mobiliarios`, que viram nós **agregados** com a
última data/versão (nunca a soma de meses).

**Cache por ticker:** antes do cutover do domínio `direitos_obrigacoes`, o
snapshot fica em `<cache>/direitos-obrigacoes/<TICKER>.json`, escrito
atomicamente, com `ticker`, `cnpj`, `tipo_ativo`, `assinatura`, `parser_version`,
`adquirido_em`, `data_referencia`, `fontes` e as listas normalizadas. Depois do
cutover, a fonte ativa passa a ser exclusivamente o snapshot corrente da tabela
SQLite `direitos_obrigacoes_snapshot` (um registro por `instrumento_id`, com
cabeçalho tipado e payload completo), sem dual-write; o arquivo legado
permanece no lugar. Se a assinatura do conteúdo não mudou, o armazenamento
ativo é reutilizado sem reescrita. Antes de reparsear os datasets, a aquisição
compara o hash dos arquivos anuais com o registrado em `fontes` no snapshot
anterior; quando todos os datasets necessários estão inalterados, o resultado
normalizado é reutilizado diretamente, sem reextrair ou reinterpretar FRE, FII
e, principalmente, SECURIT CRI/CRA. A navegação da árvore/Chat é cache-only,
sem downloads, e usa a mesma porta gateada (`TitulosRepository`).

**Inferência a partir de resumos (opcional):** quando a flag
`renda_fixa.inferir_no_resumo` está ligada (padrão `false`), há LLM configurada
e a cobertura oficial do ticker está vazia ou parcial, o lote "Resumir
pendentes" e `flowscope resumir documentos` executam uma fase extra depois dos
resumos. A entrada são somente os resumos longos já persistidos de Relatórios
Gerenciais e Informes Mensais de FII; nenhum PDF é reaberto, baixado ou
reextraído. A resposta da LLM é validada como JSON estrito (`tipo`, `papel`,
`descricao`, `documento`, `trecho` e `confianca`); tipos desconhecidos e itens
sem documento ou evidência são descartados.

As inferências ficam em
`<cache>/direitos-obrigacoes/inferencias/<TICKER>.json`, separadas do cache
oficial, com `parser_version` (versão do prompt), `adquirido_em` e, por item,
documento de origem, chave/hash do resumo, trecho, confiança, data de referência
e `fonte=LLM`. A chave de idempotência é `(chave_documento, hash_resumo,
parser_version)`; um resumo alterado substitui atomicamente apenas os itens
daquele documento e preserva os demais.

**Precedência e proveniência:** o dado oficial é sempre autoritativo. Em
conflito de tipo e identificação, o item oficial prevalece e a duplicata
inferida é omitida; itens apenas inferidos aparecem rotulados como "inferido
pela IA", com documento, data e trecho de evidência. A ausência explícita de
fonte só permanece quando não há dado oficial nem inferência. A árvore do Chat
AI e o manifesto são cache-only e apenas anunciam os itens já persistidos, sem
chamadas de rede.

**Cobertura e limitações:**

- CDB, LCI e LCA **sem fonte pública por emissor** no lado Obrigações viram
  nós `sem-fonte` explícitos; nunca são usados agregados de mercado como se
  fossem do ticker.
- A material fact da categoria 48 (Aviso aos Debenturistas) é listada apenas
  como **link** em "Documentos relacionados", sem baixar PDF.
- O B3 BDI `InstrumentRegistration` não é usado nesta fase.
- O Chat AI e a sub-aba Documentos são **cache-only**: abrir ou navegar não
  baixa, extrai, resume nem consulta CVM/B3.

## 6. Fundamentus

**Módulos:** `infrastructure/fii/fundamentus/`,
`infrastructure/fii/ffo_provider.py`

### 6.1 Página de detalhes

```text
GET https://fundamentus.com.br/detalhes.php?papel={TICKER}
```

Headers: `User-Agent: FlowScope/1.0`. Quando há cache condicional, envia
`If-None-Match` e `If-Modified-Since`. O acesso respeita `robots.txt` e um
rate-limit padrão de 1 segundo entre requisições.

**Saída:** HTML com tabelas de rótulo/valor.

**Normalização:** `AtivoFundamental`, com:

- identidade: ticker, tipo, espécie, setor, subsetor, segmento, gestão, nome;
- cotação: `cotacao`, `data_ultima_cotacao`, mínima/máxima de 52 semanas,
  volume médio de 2 meses, cotas/ações emitidas;
- `oscilacoes`: dia, mês, 30 dias, 12 meses e anos;
- `indicadores`: P/L, P/VP, P/EBIT, PSR, P/Ativos, P/Cap. Giro,
  P/Ativ Circ Liq, Div. Yield, EV/EBITDA, EV/EBIT, LPA, VPA, margens, ROIC,
  ROE, liquidez, dívida líquida/patrimônio, FFO Yield, FFO/Cota,
  Dividendo/cota, VP/Cota etc.;
- `balanco`, `demonstrativos_12m`, `demonstrativos_3m`,
  `composicao_ativos`, `imoveis` e `raw` (rótulo → valor original).

**Cache:** condicional com frescor de 1 hora, revalidação a cada 1 hora,
TTL de segurança de 24 horas e retenção de 30 dias. O validador primário é a
`Data últ cot`; os HTTP (`ETag`/`Last-Modified`) são secundários. O TTL de
segurança é a constante compartilhada
`TTL_SEGURANCA_FUNDAMENTOS` de `application/fundamental_cache_policy.py`, também
usada pelo histórico de fundamentos para decidir se a observação de hoje pode
ser servida sem rede.

### 6.2 Proventos de ações e FIIs

```text
GET https://fundamentus.com.br/proventos.php?papel={TICKER}
GET https://fundamentus.com.br/fii_proventos.php?papel={TICKER}
GET https://fundamentus.com.br/robots.txt
```

A página de ações é consultada primeiro; se não houver proventos, a página de
FII/FIAGRO é consultada.

**Saída:** HTML.

**Normalização:** `list[DividendoConsolidado]` com data-base, valor e fonte
`FUNDAMENTUS`, filtrada até a data de referência.

**Cache:** 1 dia por ticker e tipo de página.

### 6.3 FFO reportado

O FFO de 12 e 3 meses é extraído das linhas `FFO` da página de detalhes
(`metodologia = SOURCE_REPORTED`). Quando indisponível, o fallback é o motor
determinístico da CVM (`INF_TRIMESTRAL`, `metodologia = FLOWSCOPE_DERIVED`).

---

## 7. LLM (opcional)

**Módulos:** `infrastructure/llm/`, `application/resumo_documento.py`,
`application/chat/`

As chamadas usam `litellm.completion` com o formato de mensagens
`{"role": "user" | "assistant" | "system", "content": str}`. O adaptador envia:

```json
{
  "model": "<modelo configurado>",
  "messages": [{"role": "system", "content": "..."}, {"role": "user", "content": "..."}],
  "api_key": "<chave configurada>",
  "api_base": "<opcional>",
  "custom_llm_provider": "openai"
}
```

`api_base` e `custom_llm_provider` só são enviados quando há uma API URL
configurada.

**Saída:** `choices[0].message.content` e o bloco `usage` (tokens de entrada,
saída e cache), normalizados em `LLMResposta`/`LLMUsage`.

Presets e endpoints padrão:

| Provedor | API URL |
| --- | --- |
| `openai` | `https://api.openai.com/v1` |
| `gemini` | `https://generativelanguage.googleapis.com/v1beta/openai/` |
| `copilot` | `https://models.inference.ai.azure.com` |
| `claude` | `https://api.anthropic.com/v1` |
| `deepseek` | `https://api.deepseek.com/v1` |
| `ollama` | `http://localhost:11434/v1` |
| `custom` | preenchido pelo usuário |

Enquanto o provedor for `none`, nenhuma chamada de rede é feita. Os payloads
detalhados de resumo de documentos, resumo de notícias, avaliação de guidance
e Chat AI estão em [llm-payloads.md](llm-payloads.md).

---

## 8. GitHub Releases

**Módulo:** `infrastructure/releases/client.py`

```text
GET https://github.com/amaurycarvalho/flowscope/releases/latest
```

Segue o redirecionamento até `.../releases/tag/<tag>`. A tag é validada e
normalizada para `(versao, url)`; falha de rede, timeout ou tag inválida
resultam em `None` (a aplicação continua funcionando sem aviso de nova
versão).

---

## 9. Fontes locais

### 9.1 Arquivo de watchlist

**Módulos:** `presentation/cli_acoes.py`,
`presentation/gui/widgets/ticker_list_utils.py`

Formato: texto simples, um ticker por linha. Linhas vazias são ignoradas e os
tickers são normalizados para maiúsculas.

```text
PETR4
VALE3
HGLG11
```

O comando `flowscope carregar watchlist <arquivo>` persiste a lista em
`~/.flowscope/config.json` (`last_tickers` e `last_ticker_file`).

### 9.2 `~/.flowscope/config.json`

Arquivo de configuração do usuário. Chaves relevantes:

| Chave | Conteúdo |
| --- | --- |
| `last_tickers` | Lista de tickers da última watchlist carregada |
| `last_ticker_file` | Caminho do arquivo da watchlist |
| `last_date` | Última data de referência usada |
| `last_fundamentals` | `{data, fetched_at}` da última carga de fundamentos |
| `llm.chat` | Provedor ativo, presets, modelos, URLs, chaves e RPM |
| `llm.embedding` | Configuração reservada para indexação vetorial |

### 9.3 Cache local

Além dos caches por data, a aplicação mantém:

| Caminho | Conteúdo |
| --- | --- |
| `<cache>/AAAA-MM-DD.csv` | Cotações diárias da B3 |
| `<cache>/portfolio_<ÍNDICE>.json` | Carteiras de índice |
| `<cache>/fundos_listados_<TIPO>.json` | Listagem de fundos |
| `<cache>/documentos-relevantes/...` | PDFs de documentos relevantes |
| `<cache>/noticias/...` | HTML e índice de notícias |
| `<cache>/bdr/...` | PDFs de avisos de BDR |
| `<cache>/document-summaries/...` | Resumos de documentos/notícias (legado somente leitura após o cutover; fonte passa a ser o SQLite) |
| `<cache>/document-texts/...` | Textos extraídos de documentos/notícias (legado somente leitura após o cutover; fonte passa a ser o SQLite) |
| `<cache>/guidance/...` | Guidance de distribuição por FII (legado somente leitura após o cutover; fonte passa a ser o SQLite) |
| `<cache>/cvm/<DATASET>/<ANO>/` | ZIPs/CSVs brutos, hash e metadados da CVM (inclui `registro_fundo_classe` e `cad_cia_estrang`) |
| `<cache>/fundamentos/<TICKER>.json` | Observações fundamentalistas legadas (origem somente leitura; após o cutover a fonte é o SQLite) |
| `<cache>/direitos-obrigacoes/<TICKER>.json` | Títulos de renda fixa normalizados, com assinatura e proveniência (origem somente leitura; após o cutover a fonte é o snapshot SQLite) |
| `<cache>/direitos-obrigacoes/inferencias/<TICKER>.json` | Direitos e obrigações inferidos dos resumos, com proveniência e versão do prompt (legado somente leitura após o cutover) |
| `<cache>/calendar/holidays/<ANO>.json` | Feriados anuais normalizados, TTL e metadados de origem |
| `<cache>/calendar/locks/calendar.lock` | Lock dedicado da gravação do calendário |

### 9.4 Fronteira entre fontes/cache e dados persistidos

As fontes externas continuam sendo baixadas para o cache local acima e os
arquivos originais (CSV, JSON, PDF, HTML, ZIP) permanecem no filesystem. A
fundação de persistência SQLite fica em um diretório de dados persistente
próprio (`<data_dir>/flowscope.db`), separado do cache e da configuração:
metadados estruturados migrados dos stores legados passam a residir no banco,
enquanto arquivos brutos/revalidáveis permanecem referenciados por caminho
relativo à raiz lógica do acervo. O `config.json` continua em
`~/.flowscope/config.json`.

A arquitetura da base, a segurança, os limites, as migrações, o backup, a
matriz decimal, o framework de importação legada (incluindo fundamentos e
direitos/obrigações), os gates por domínio e o inventário classificado de todos
os stores estão documentados em [Persistência local em SQLite](persistence.md).
Na Etapa 3, `fundamentos/<TICKER>.json` e `direitos-obrigacoes/<TICKER>.json`
são os DSP migrados; na Etapa 5, resumos, textos, índice de notícias, hashes,
URLs, `guidance` e inferências de direitos/obrigações passam ao banco central
sob o domínio `documentos_noticias`, com FTS5 e gate de fonte ativa. Na Etapa
6, `mind-maps/<TICKER>.json` e `fundamental-qualitative/<TICKER>.json` passam
aos domínios `mapa_mental` e `avaliacoes_qualitativas` (payload canônico,
projeções, gate de fonte ativa, importação/equivalência e cutover próprios),
com token de estado do mapa incorporado à assinatura do Chat. PDFs e HTML
originais, `informe-mensal`, brutos/metadados CVM e ratings permanecem no
cache/filesystem.

O catálogo de notícias e a árvore de conhecimento do Chat AI/MCP leem apenas
esse cache local; a atualização de novos itens acontece por ação explícita de
carregamento.

---

## 10. Prioridade das fontes nos fundamentos

A composição dos fundamentos segue a ordem abaixo; o primeiro valor
disponível para cada campo é usado.

| Dado | Fonte primária | Fallbacks |
| --- | --- | --- |
| Nome, identidade e classificação de FII | Fundamentus | B3 (fundos/informe mensal), CVM (INF_ANUAL) |
| Classificação e identidade de ETF | B3 (categorias de ETF/CNPJ) + CVM (registro de fundos, `FIIM`/`FII`) | `ETFS_CONHECIDOS` (fallback offline) |
| Enriquecimento de ETF (nome, CNPJ, administrador, gestor, patrimônio e data do patrimônio) | Fundamentus/B3 | CVM (registro de fundos); falha vira `N/A` |
| CNPJ de companhia aberta | Fundamentus | B3 (empresas listadas), CVM (FCA) |
| Cotação e preço de fechamento | B3 (dados de negociação) | — |
| Patrimônio, cotas, cotistas e VP/Cota | B3 (informe mensal) | CVM (INF_MENSAL) |
| Proventos e dividendos | B3 (relatórios estruturados) | Fundamentus; BDR para ativos BDR |
| Dividendos e identidade de BDR | B3 (Plantão + CVM RAD), B3 (`GetInitialCompanies`) | CVM (`cad_cia_estrang.csv`) para enriquecimento; avisos para BDRs não registrados |
| FFO | Fundamentus (reportado) | CVM (INF_TRIMESTRAL + motor determinístico) |
| Número de acionistas e free float | CVM (FCA/FRE) | — |
| Ações alugadas (_short interest_) | B3 (BDI) | — |
| Percentuais por indexador | CVM (INF_TRIMESTRAL) | — |
| Documentos e guidance | B3 (FNET), CVM RAD | — |
| Notícias e informações regulatórias | B3 (Plantão e páginas regulatórias) | — |
| Títulos de renda fixa (obrigações) | CVM (FRE + SECURIT CRI/CRA) | — |
| Títulos de renda fixa (direitos de FII) | CVM (INF_TRIMESTRAL + INF_MENSAL) | SECURIT CRI/CRA para enriquecimento |

---

## 11. Mapa de implementação

| Fonte | Principais módulos |
| --- | --- |
| B3 — cotações e índices | `infrastructure/b3/client.py`, `parser.py` |
| B3 — _short interest_ | `infrastructure/b3/emprestimos.py` |
| B3 — fundos e documentos | `infrastructure/b3/funds_client/` |
| B3 — notícias e regulatório | `infrastructure/b3/funds_client/noticias.py`, `regulatorio.py`, `noticias_aquisicao.py` |
| B3 — documentos relevantes | `infrastructure/b3/documentos_relevantes.py`, `documentos_aquisicao.py` |
| B3 — BDR | `infrastructure/b3/bdr/` |
| CVM — dados abertos | `infrastructure/cvm/` |
| CVM — PDF RAD | `infrastructure/cvm/pdf.py` |
| Fundamentus | `infrastructure/fii/fundamentus/` |
| LLM | `infrastructure/llm/` |
| GitHub Releases | `infrastructure/releases/client.py` |
| ANBIMA — feriados | `infrastructure/calendar/` |
| Cache local | `infrastructure/cache.py`, `conditional_cache.py` |


---

## 12. ANBIMA — calendário de feriados

**Módulos:** `infrastructure/calendar/source.py`, `source_parser.py`, `cache.py`,
`storage.py`, `housekeeping.py` e `factory.py`.

```text
GET https://www.anbima.com.br/feriados/fer_nacionais/{AAAA}.asp
```

A página é decodificada em `iso-8859-1` e lida por `HTMLParser`. Cada linha da
tabela deve conter data (`d/m/aa`), dia da semana e nome. O parser:

- normaliza a data para `AAAA-MM-DD`;
- remove tags, entidades HTML e acentos do nome;
- valida o dia da semana declarado contra a data calculada;
- invalida o ano inteiro se qualquer linha for inválida (sem calendário parcial);
- acrescenta 24/12 e 31/12 como recesso local da B3 quando forem dia de semana
  e não constarem da página.

**Cache:** um JSON por ano em `<cache>/calendar/holidays/<ANO>.json`, com
`schema_version`, `year`, `source`, `source_url`, `fetched_at`, `ttl_seconds`,
`published` e a lista de feriados (`date`, `weekday`, `name`, `source`). Anos
passados não expiram automaticamente; o ano corrente e anos futuros usam TTL de
24h; ano futuro ainda não publicado grava marcador negativo de 6h. A escrita é
atômica e usa o lock dedicado `calendar.lock`; leituras somente de cache não
alteram arquivos.

**Fallback:** falha da ANBIMA com cache anterior usa o cache e marca o estado
`defasado`; sem cache, aplica apenas sábado/domingo e expõe
`calendario_indisponivel`, sem bloquear a carga principal. O housekeeping remove
anos fora de `[ano_corrente - 3, ano_corrente + 1]`, preservando o ano da
operação corrente.

**Resolução:** a data de referência retrocede para o dia útil anterior quando
cai em fim de semana ou feriado; a amostragem de mercado continua ajustando cada
alvo para o próximo dia útil. A resolução informa `data_solicitada`,
`data_resolvida`, `ajustada`, `motivo`, `feriado`, `origem` e o estado do
calendário.

**Superfícies:** `flowscope consultar feriados --ano AAAA`, `flowscope exportar
feriados --ano AAAA --formato csv|json`, `flowscope atualizar feriados
[--ano AAAA]...`, as tools MCP `calendario_listar`, `calendario_classificar` e
`calendario_exportar`, e a aba **Feriados** da GUI. As leituras MCP/CLI são
somente-cache; a atualização forçada ocorre na CLI, na GUI ou nas cargas.


## 11. Avaliação fundamentalista Graham e Buffett

- **Ações:** o adaptador da avaliação consome o parser do Fundamentus, incluindo indicadores e campos brutos de margens, liquidez corrente, dívida bruta/líquida, EBIT, lucro líquido, receita, rendimentos e volume médio de 2 meses, sempre registrando fonte (`FUNDAMENTUS`), data de referência e limitações. Esses campos brutos são persistidos em `AnaliseFundamental` (schema 3) e chegam ao pacote de avaliação. Séries históricas anuais de 5–10 anos e fluxo de caixa livre não estão disponíveis nessa fonte: enquanto não houver provedor, os critérios dependentes ficam `SEM_DADOS`; `GB_CRITERIA_V2` pode usar proxies correntes e `GB_VALUATION_V1` capitaliza o LPA corrente, com limitações explícitas, sem simular série histórica.
- **Qualitativos:** o store legado `~/.cache/flowscope/fundamental-qualitative/<TICKER>.json` aceita avaliações estruturadas validadas (moat, gestão, compreensibilidade, previsibilidade e governança); sem evidência rastreável a rubrica é ignorada e o critério permanece `SEM_DADOS`. Após o cutover do domínio `avaliacoes_qualitativas`, a fonte ativa é o repositório SQLite `avaliacao_qualitativa` (ver `persistence.md`), mantendo os mesmos contratos de leitura e escrita única.
- **Units e fallback:** tickers `11` sem classificação determinística (ex.: units) usam o rótulo de exibição (`Papel`/`FII`/`BDR`) para selecionar a classe; a fonte do fallback fica registrada no pacote.
- **BDRs:** usam identidade e dados disponíveis, mas fundamentos da companhia subjacente, exposição cambial, proporção BDR/ativo, spread e governança podem estar ausentes e viram `SEM_DADOS`/`Inconclusivo`.
- **ETFs:** dados de look-through, custos, tracking error/difference, réplica, custódia e spread não são fornecidos pelas fontes atuais; a ausência é registrada como `SEM_DADOS` e impede conclusão enquanto a cobertura não bastar.
- **FIIs de papel, tijolo, FIAGROs e FIINFRAs:** fontes atuais (Fundamentus/B3/CVM) fornecem patrimônio, cotas, FFO quando aplicável, imóveis e indexadores, mas faltam crédito/garantias/LTV/inadimplência, contratos/laudos e composição de FIAGRO. Critérios sem fonte ficam `SEM_DADOS`; o NAV ajustado só é calculado com regras e insumos versionados (`GB_NAV_V1`), nunca equiparado automaticamente ao patrimônio contábil.
- **Cache, proveniência e falha:** os dados já coletados continuam vindo dos caches existentes (Fundamentus condicional, B3/CVM e histórico fundamental); cada critério e bloqueio registra fonte, data de referência, fórmula, valor observado e resultado da regra. Falhas de fonte são isoladas por ticker e degradam apenas os critérios afetados para `SEM_DADOS` (nunca para aprovação ou reprovação implícita), sem interromper a avaliação dos demais tickers.
- **Armazenamento:** os resultados e o histórico ficam em store próprio `~/.cache/flowscope/fundamental-ratings/<TICKER>.jsonl`, separado do cache histórico fundamentalista e do cache de mapas mentais de IA, com escrita serializada/atômica, tolerância a linhas inválidas e retenção/compactação apenas explícita. O schema do histórico fundamentalista foi elevado a 3 para incluir campos brutos, mantendo leitura retrocompatível de observações antigas.
- **Avaliações qualitativas assistidas por IA:** entradas estruturadas com conclusão, evidências, fontes, data, premissas, confiança, limitações e modelo/prompt; sem evidência rastreável são rejeitadas, contradição/desatualização viram `CONFLITANTE`/`DESATUALIZADO`, e qualquer recomendação direta da IA é ignorada (o motor determinístico é a única fonte da recomendação).
- **Perfil simplificado:** possui adaptador próprio em `application/fundamental_simplificado/adapter.py`, que lê `AnaliseFundamental` sem mutá-la e sem alterar `DadosAvaliacao`/codec do motor principal. O adaptador obtém diretamente `metricas.ffo_12m` quando presente, recupera `ffo_12m` da evidência das métricas de FII ou de `margens.ffo_receita_12m × receita` (com aproximação registrada), além de `margens.ffo_receita_12m`, `cap_rate`, `vacancia_media`, `qtd_imoveis`, `lucro_liquido`, dividendos 12m totais e `nav_ajustado` parcial por haircut de vacância. P/VP, DY, P/FFO, valor de mercado e dividendos derivados são marcados como aproximações. O FFO 12m bruto do FII de tijolo continua sendo insumo apenas do pacote simplificado; o `ffo_12m` do pacote principal permanece `None`. O perfil ativo é parâmetro interno de `config.json`, sem exibição na interface.
- **Persistência simplificada:** resultados e histórico ficam em `~/.cache/flowscope/fundamental-ratings-simple/<TICKER>.jsonl` (schema próprio versionado), diretório distinto do histórico principal (`fundamental-ratings`), com escrita atômica, tolerância a linha inválida e compactação somente explícita.


## Persistência consolidada da Etapa 7

- **Performance:** `performance/latest.json` e `performance/<sha256>.json` são
  importados para `performance_snapshot`/`performance_cache` (e tabelas de
  itens por benchmark/ticker) no domínio de cutover `performance`. Retornos,
  retorno do índice e excesso usam `REAL` justificado na matriz decimal;
  observações e flags são inteiros. O cache é reutilizado pela chave lógica
  versionada e todos os consumidores (GUI, headless, chat, CLI, exportação e
  MCP) leem a fonte ativa gateada.
- **Calendário:** `<cache>/calendar/holidays/<ANO>.json` passa ao domínio
  `calendario` (`calendario_ano`/`calendario_feriado`), preservando origem, URL,
  instantes, TTL por recência, `published`/marcador negativo e retenção de anos.
  Consulta/exportação/atualização de feriados usam o serviço da composição.
- **Metadados de frescor:** metadados dos caches condicionais
  (`portfolio_*`, `fundos_listados_*`, `fund_resolution_*`, `fund_classes_*`,
  `codecvm_*`, `fund_identity_fresh_*`, `index_history_*`,
  `b3_emprestimos_*`, `fundamentus_*`, `cvm_*`) vão para `cache_estado` no
  domínio `cache_metadados`, mantendo payloads em arquivo. O `CacheManager`
  gateado centraliza a leitura/gravação de frescor.
- **Automação, backup e housekeeping:** a migração/cutover automáticos one-way
  rodam sob o lock global nos pontos de escrita, com backup verificado antes da
  ativação e retenção configurável; `flowscope persistencia housekeeping
  [--dry-run]` reporta elegíveis, preservados e removidos, preservando
  originais, CVM bruta, caches REV de providers, configuração, logs, locks e
  backups. Ver [`persistence.md`](persistence.md).
- **Operação e diagnóstico (Etapa 8):** `flowscope persistencia diagnostico`,
  `integridade`, `backup`, `restaurar`, `manutencao` e `retencao` operam sobre
  a persistência local com JSON em `stdout`, confirmação explícita nas ações
  destrutivas e sem SQL livre nem carregamento de extensões; a aba "Sobre"
  expõe apenas diagnóstico read-only e ações seguras. Nenhum domínio de negócio
  fora do escopo (como `llm-chat-rag`) é adicionado por essas operações. Ver
  [`persistence.md`](persistence.md).
