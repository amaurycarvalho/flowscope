# Tasks

## 1. Identidade de ETF na B3

- [x] 1.1 Adicionar lista versionada das categorias de ETF (`ETF`, `ETF-RF`, `ETF-FII`, `ETF-CRIPTO`, `ETF-INT-RF`, `ETF-MOEDA`) em `infrastructure/b3/funds_client/constants.py` e teste cobrindo as categorias; verificar com o novo teste unitário passando.
- [x] 1.2 Estender a resolução de identidade de fundos para iterar as categorias de ETF, casar a raiz do ticker com `acronym`, selecionar a classe com `idMain` não nulo e persistir `idFNET`, `type_fund` e CNPJ em `fund_identity`; verificar com testes para `HASH11`, `BITH11`, `ETHE11`, `QBTC11` e `BOVA11`, incluindo cache persistido e falha de B3.
- [x] 1.3 Atualizar `docs/misc/datasources.md` com as categorias de ETF da B3 e o fluxo ticker -> idFNET/CNPJ; verificar que a seção documenta as seis categorias e os CNPJs de exemplo.

## 2. Registro CVM para classificação e enriquecimento de ETF

- [x] 2.1 Criar o repositório CVM do registro de fundos (`registro_fundo_classe.zip`) usando `CvmDatasetDownloader`, com cache/revalidação condicional, parse de `registro_classe.csv`/`registro_fundo.csv` e índice por `CNPJ_Classe` normalizado; verificar com testes de leitura, normalização de CNPJ e tolerância a falha.
- [x] 2.2 Implementar a classificação CVM por CNPJ (`FIIM` -> `TipoAtivo.ETF`, `FII` -> `TipoAtivo.FII`, somente classes ativas) e a integração na classificação determinística antes de `codeCVM`/`DESCONHECIDO`; verificar com testes para `BITH11`, `ETHE11`, classe cancelada e CVM indisponível.
- [x] 2.3 Implementar o enriquecimento de ETF com nome, CNPJ, administrador, gestor, patrimônio e data do patrimônio da CVM, preservando precedência das fontes primárias e isolando falhas por ticker; verificar com testes de linha/análise para dado preenchido, fonte primária prevalecendo e dado ausente em `N/A`.
- [x] 2.4 Manter `ETFS_CONHECIDOS` como fallback offline e testar que B3/CVM podem classificar ETF ausente da lista estática enquanto indisponibilidade total preserva a lista; verificar com testes de classificação cobrindo os dois cenários.
- [x] 2.5 Atualizar `docs/misc/datasources.md` com o registro CVM de fundos, mapeamento `FIIM`/`FII` e campos enriquecidos; verificar que a documentação descreve a precedência e as limitações (sem VP/Cota, cotas, cotistas ou dividendos).

## 3. Classificação de BDR com validação B3/CVM e heurístico

- [x] 3.1 Criar a fonte CVM de companhias estrangeiras (`cad_cia_estrang.csv`) por CNPJ normalizado e usar `GetInitialCompanies`/`typeBDR` da B3 para validar BDRs registrados; verificar com testes para `AURA33`, `G2DI33` e `JBSS32` e tolerância a falha das fontes.
- [x] 3.2 Ajustar a classificação determinística de BDR para usar B3/CVM quando disponíveis e cair no heurístico de sufixo `31..39` somente em falha/inconclusão; verificar com testes para `EVEB31` (BDR sufixo 31), `DAPK35` (derivativo não-BDR com fonte disponível) e `EXXO34`/`GROP31` em falha total de B3/CVM.
- [x] 3.3 Registrar a origem da classificação de BDR (validada ou heurística) e documentar em `docs/misc/datasources.md` o risco de falsos positivos do heurístico offline; verificar com teste de origem e revisão da documentação.

## 4. Enriquecimento e leitura robusta de BDR

- [x] 4.1 Enriquecer BDRs registrados com dados CVM por CNPJ (nome da empresa, país de origem, setor, situação cadastral e auditor) sem remover depositário, empresa ou ISIN dos avisos; verificar com testes de linha/análise e tolerância a falha CVM.
- [x] 4.2 Separar a extração de identidade da extração de dividendos no parser/provider de BDR, preferindo o aviso mais recente com dado válido e mantendo a identidade mesmo sem dividendo; verificar com testes de aviso só de identidade e de dois avisos com níveis diferentes.
- [x] 4.3 Ampliar o parser de BDR para múltiplos eventos por aviso e variantes de valor/data em PT/EN (incluindo mês por extenso e rótulos de data-com/record date); verificar com testes de dois eventos, evento inválido ignorado e datas por extenso.
- [x] 4.4 Ampliar o filtro de avisos de BDR para aceitar `(RAIZ<dígitos>)` e singular/plural de `Aviso aos Acionistas`, mantendo rejeição de raiz embutida em outra palavra e deduplicação por id; verificar com testes de título com ticker completo, raiz diferente e duplicata.
- [x] 4.5 Versionar a chave de cache de avisos e a observação persistida de BDR com a versão do parser/aquisição e incrementar `PARSER_VERSION`; verificar com teste que observação de versão anterior não é reutilizada como definitiva.
- [x] 4.6 Atualizar `docs/misc/datasources.md` com o enriquecimento CVM de BDR, o parser robusto e o versionamento de cache; verificar que a documentação reflete o comportamento implementado.

## 5. Integração e verificação

- [x] 5.1 Adicionar teste de integração do caso de uso cobrindo ETF de cripto resolvido por B3/CVM, BDR registrado enriquecido pela CVM e BDR não patrocinado sem fonte CVM; verificar com o teste de integração passando.
- [x] 5.2 Executar `make lint`, `make complexity` e os testes relacionados/impactados pela mudança; verificar que os comandos terminam sem falhas.

## Workflow follow-up

- Verificação manual opcional do usuário: executar `make test` e `make quality-gate` antes do merge, se desejar a suíte completa.
- Arquivar a change após aprovação e merge.
