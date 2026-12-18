# Proposal

## Why

ETFs e BDRs ainda dependem de classificação sintática ou de listas estáticas incompletas para preencher identidade, patrimônio, dados fiscais e dividendos na tabela de Fundamentos. A B3 expõe categorias de ETF separadas (incluindo `ETF-CRIPTO`) e a CVM mantém registros estruturados de fundos e de companhias estrangeiras que permitem classificar e enriquecer esses ativos de forma determinística; sem aproveitá-los, ETFs de cripto ficam `Desconhecido` ou caem em `N/A`, BDRs podem ser confundidos com derivativos por sufixo e identidades de BDR se perdem quando um aviso não traz dividendo extraível.

## What Changes

- Resolver ETFs na B3 iterando todas as categorias (`ETF`, `ETF-RF`, `ETF-FII`, `ETF-CRIPTO`, `ETF-INT-RF`, `ETF-MOEDA`), persistindo `idFNET` e CNPJ da classe na identidade do fundo.
- Usar o registro de fundos da CVM (`registro_fundo_classe.zip`) como fallback de classificação e enriquecimento de ETFs: `Classes de Cotas de Fundos FIIM` identifica ETF; o registro fornece nome, patrimônio, data de patrimônio, administrador, gestor e CNPJ.
- Incluir a CVM como fallback e enriquecimento de BDRs: identidade de companhias estrangeiras registradas (`cad_cia_estrang.csv`) por CNPJ e extração de identidade/dividendos via avisos do RAD; BDRs não cobertos por essas fontes continuam usando os avisos aos acionistas.
- Fortalecer a leitura dos BDRs: filtro de avisos mais tolerante, parser com múltiplos eventos por documento, datas e valores em variantes PT/EN, identidade extraída mesmo de avisos sem dividendo e cache versionado.
- Validar a classificação de BDR com B3/CVM quando disponível e, em falha dessas fontes, cair no heurístico de sufixo ampliado para `31..39`, aceitando e documentando o risco de falsos positivos em derivativos.
- Manter `ETFS_CONHECIDOS` apenas como fallback offline; a ponte ticker -> CNPJ dos ETFs de cripto (`HASH11`, `BITH11`, `ETHE11`, `QBTC11`) passa a vir da B3 (`ETF-CRIPTO`) e é validada pela CVM.

## Capabilities

### New Capabilities

- `etf-fundamentals`: resolução de identidade de ETFs na B3 por categoria, classificação e enriquecimento via registro de fundos da CVM, incluindo ETFs de cripto, com precedência, cache e tolerância a falhas.

### Modified Capabilities

- `fii-classification`: classificação determinística de ETF e BDR passa a consultar B3/CVM antes do fallback sintático; BDR usa heurístico de sufixo `31..39` apenas em falha de B3/CVM.
- `bdr-dividend-fallback`: CVM como fallback de identidade e enriquecimento de BDR, parser/filtro de avisos mais robustos, identidade independente de dividendo e cache versionado.

## Impact

Afeta `infrastructure/b3/funds_client/` (categorias de ETF e resolução), `infrastructure/cvm/` (novo repositório do registro de fundos e fonte de companhias estrangeiras), `domain/fii/classification.py` (classificação e fallback de BDR), `infrastructure/b3/bdr/` (filtro, parser e provider), `application/fundamental_analysis.py` e `application/fundamental_providers.py` (composição e precedência). Novos caches CVM (`registro_fundo_classe.zip`, `cad_cia_estrang.csv`) e invalidação versionada de observações de BDR/ETF. Não altera dependências externas.
