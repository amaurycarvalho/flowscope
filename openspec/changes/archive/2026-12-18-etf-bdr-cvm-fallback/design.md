# Design

## Context

Ver `proposal.md` para motivação. Hoje a classificação de sufixo `11` usa taxonomia de FIIs, `ETFS_CONHECIDOS` estática, FIAGRO e `codeCVM`, enquanto BDRs usam apenas a faixa de sufixo `32..39`. A investigação confirmou que a B3 expõe ETFs em categorias separadas (`ETF`, `ETF-RF`, `ETF-FII`, `ETF-CRIPTO`, `ETF-INT-RF`, `ETF-MOEDA`), que o registro CVM `registro_fundo_classe.zip` traz a classe `FIIM` com nome/patrimônio/administrador/gestor/CNPJ e que `cad_cia_estrang.csv` cobre companhias estrangeiras registradas. Os providers atuais não consultam essas fontes.

## Goals / Non-Goals

**Goals:**
- Resolver ticker -> CNPJ de todas as categorias de ETF na B3, incluindo `ETF-CRIPTO`.
- Classificar ETFs e enriquecer nome, patrimônio, dados fiscais e administração via registro CVM.
- Enriquecer BDRs registrados com dados CVM por CNPJ e tornar a leitura de avisos independente da extração de dividendo.
- Validar BDR com B3/CVM e usar heurístico `31..39` somente como fallback em falha/indisponibilidade.

**Non-Goals:**
- Popular VP/Cota, Nº de cotas, Nº de cotistas, Dividend Yield, P/L ou dividendos de ETF (fontes atuais não os fornecem).
- Alterar regras de anualização de BDR (`×4`) ou de FII (`×12`).
- Remover a taxonomia estática de FIIs/ETFs; ela continua como fallback offline.
- Implementar uma nova fonte externa para ticker -> CNPJ.

## Decisions

### Resolução de ETF pelas categorias da B3

- Adicionar uma lista versionada de categorias de ETF em `infrastructure/b3/funds_client/constants.py` (sem consultar `assets/funds.json` em runtime) e iterar essas categorias na resolução de identidade quando o ticker tem sufixo `11` e não foi resolvido como FII/FIAGRO.
- Reutilizar o contrato existente de `GetListFunds`/`GetListClassFund`, selecionando a classe com `idMain` não nulo e persistindo `idFNET`, `type_fund` e `cnpj` no `fund_identity/<TICKER>.json`.
- Manter `TIPOS_FUNDO` atual para os fluxos FII/FIAGRO/FIP/FIDC, evitando que `B3FundamentalDataProvider` trate ETF como FII. A resolução de ETF terá um caminho próprio ou um parâmetro de tipos explícito.
- Alternativa descartada: manter lista estática de ETFs. `HASH11`, `BITH11`, `ETHE11` e `QBTC11` são cobertos pela B3 via `ETF-CRIPTO` (CNPJs `38314708000190`, `41256573000168`, `41907631000176`, `39979022000180`).

### Registro CVM como fallback de classificação e enriquecimento de ETF

- Criar repositório CVM baseado no `CvmDatasetDownloader` para `registro_fundo_classe.zip`, com cache versionado e revalidação condicional; parsear `registro_classe.csv` e `registro_fundo.csv` e indexar por `CNPJ_Classe` normalizado.
- Mapear `Tipo_Classe`: classes ativas com `FIIM` -> `TipoAtivo.ETF`; classes ativas com `FII` -> `TipoAtivo.FII`; demais ou canceladas -> sem classificação.
- Precedência: fontes primárias (Fundamentus/B3) prevalecem para nome/patrimônio/fiscal; CVM preenche apenas campos ausentes. A classificação determinística usa a identidade B3 -> fallback CVM antes de `codeCVM`/`DESCONHECIDO`.
- Enriquecer `Nome`, `CNPJ`, `Administrador`, `Gestor`, `Patrimônio` e `Data de referência` do patrimônio com os dados da classe/fundo CVM, mantendo a `Data de referência` de preço quando já existir.
- Alternativa descartada: inferir ETF pelo nome do fundo; a spec proíbe inferência por nome e a classificação usa `Tipo_Classe` estruturado.

### CVM para BDR e heurístico em falha

- Validar BDR candidato com B3 `GetInitialCompanies` quando o emissor estrangeiro for registrado (`typeBDR` `DR2`/`DR3`/`DRE` e CNPJ), e com `cad_cia_estrang.csv` por CNPJ como validação/enriquecimento CVM.
- Para BDRs registrados, enriquecer identidade com razão social, país de origem, setor, situação e auditor do cadastro CVM, sem suprimir depositário/empresa/ISIN dos avisos.
- Para BDRs não patrocinados (`EXXO34`, `AAPL34` etc.) a B3 `GetInitialCompanies` e o cadastro CVM não retornam registro; a identidade continua vindo dos avisos do RAD e o dividendo do Plantão B3.
- Precedência de classificação de BDR: B3/CVM disponíveis decidem; se ambos falham ou são inconclusivos, usar heurístico de sufixo `31..39`. Se B3/CVM identificarem instrumento não-BDR (ex.: derivativo com ISIN `BRBMEF...`), NÃO usar o heurístico.
- Risco aceito: no modo heurístico offline, derivativos com sufixo `31..39` podem ser classificados como BDR. A classificação deve registrar a fonte/origem e a limitação deve ficar documentada em `docs/misc/datasources.md`.

### Leitura de BDR

- Separar extração de identidade de extração de eventos de dividendo: todo aviso legível tem identidade extraída; eventos são retornados em lista (compatibilidade com API atual preservada por wrapper).
- Funcionalidade de itens: aceitar `(RAIZ)` e `(RAIZ<dígitos>)`, singular/plural de `Aviso aos Acionistas`, mantendo rejeição de raiz embutida em outra palavra e deduplicação por id.
- Parser: ampliar padrões de valor por BDR, data-com/data-pagamento em PT/EN (inclusive mês por extenso), ISIN ancorado em “código ISIN”, depositário/empresa, nível e observação fiscal; manter tolerância a avisos sem valor/data.
- Provider: ordenar avisos por data de publicação para preferir identidade mais recente; manter isolamento por aviso/ticker; versionar chave de cache com `PARSER_VERSION` e incrementar a versão do parser para invalidar observações persistidas antigas.

### Isolamento e falhas

- Todas as novas fontes são consultadas de forma tolerante por ticker; falha de rede, arquivo ausente ou layout inesperado resulta em ausência de dado, nunca interrupção da watchlist.
- Caches: identidade B3 com o TTL existente (30 dias); registro CVM com revalidação condicional (6 horas); cadastro CVM com o mesmo padrão; PDFs de BDR continuam no cache persistente já existente.

## Risks / Trade-offs

- [Cobertura CVM de BDR limitada] `cad_cia_estrang.csv` tem 29 registros (9 ativos) e não cobre BDRs não patrocinados -> Mitigação: usar apenas como enriquecimento por CNPJ; manter RAD/aviso como fonte de identidade e o heurístico como fallback.
- [Falsos positivos do heurístico de BDR] Derivativos com sufixo `31..39` podem virar BDR em indisponibilidade total de B3/CVM -> Mitigação: validar sempre que B3/CVM responderem; documentar o risco; registrar fonte heurística.
- [Snapshot CVM sem histórico] Registro de fundos reflete a situação atual, não a data de referência histórica -> Mitigação: usar `Data_Patrimonio_Liquido` no campo correspondente e manter a data de preço; documentar que é snapshot corrente.
- [Lista de categorias B3 muda] Novas categorias podem surgir -> Mitigação: lista versionada em constantes e teste que itera as categorias conhecidas; falha de categoria não impede as demais.
- [Tamanho/indisponibilidade do ZIP CVM] Download de ~6,9 MB e revalidação -> Mitigação: reutilizar `CvmDatasetDownloader` com cache e revalidação condicional; tolerar falha retornando ausência.

## Migration Plan

- Sem migração de dados persistidos de usuário; apenas novas pastas de cache CVM e uma nova versão de cache/observação de BDR.
- Após implantação, executar `make lint`, `make complexity` e os testes relacionados; a suíte completa/quality gate fica como task manual do usuário, conforme `openspec/config.yaml`.
- Rollback: reverter a branch/PR; caches novos podem ser removidos sem perda funcional e os dados antigos de BDR serão recomputados a partir das fontes.

## Open Questions

- Fonte futura para VP/Cota, cotas, cotistas e dividendos de ETF permanece fora deste escopo e pode ser investigada em change separada.
