# etf-fundamentals Specification

## Purpose
Resolver a identidade de ETFs na B3 e classificar e enriquecer ETFs, inclusive ETFs de cripto, com o registro de fundos da CVM e fallbacks tolerantes a falhas.

## Requirements

### Requirement: Resolução de identidade de ETF na B3 por categoria

O sistema DEVE resolver tickers de ETF consultando todas as categorias de ETF da B3 (`ETF`, `ETF-RF`, `ETF-FII`, `ETF-CRIPTO`, `ETF-INT-RF` e `ETF-MOEDA`), casando a raiz do ticker com o `acronym`, selecionando a classe cujo `idMain` não é nulo e persistindo `idFNET`, `type_fund` e CNPJ da classe na identidade do fundo.

#### Scenario: ETF de cripto resolvido pela categoria específica
- **WHEN** a resolução de identidade é solicitada para `HASH11` e a B3 retorna `idMain` para a categoria `ETF-CRIPTO`
- **THEN** a identidade DEVE conter o `idFNET` da classe, o tipo `ETF-CRIPTO` e o CNPJ da classe correspondente

#### Scenario: Resolução positiva aproveita a identidade persistida
- **WHEN** o ticker `BOVA11` já foi resolvido em menos de 30 dias
- **THEN** uma nova resolução DEVE reutilizar a identidade persistida sem consultar a B3 novamente

#### Scenario: Falha da B3 não lança exceção
- **WHEN** a B3 está indisponível durante a resolução de identidade de um ETF e não há identidade persistida
- **THEN** a resolução DEVE retornar ausência sem lançar exceção

### Requirement: Classificação de ETF pelo registro de fundos da CVM

O sistema DEVE usar o registro de fundos da CVM como fallback de classificação para tickers de fundo com CNPJ conhecido, consultando a classe pelo CNPJ normalizado; classes ativas com `Tipo_Classe` de fundos de índice de mercado (`FIIM`) DEVEM ser classificadas como ETF e classes de FII como FII.

#### Scenario: Classe FIIM classificada como ETF
- **WHEN** o ticker `BITH11` tem identidade B3 resolvida para o CNPJ `41.256.573/0001-68` e o registro CVM indica `Tipo_Classe` de fundos `FIIM`
- **THEN** o ticker DEVE ser classificado como `TipoAtivo.ETF`

#### Scenario: Classe FII classificada como FII
- **WHEN** a classificação determinística de um ticker com CNPJ conhecido não foi resolvida por taxonomia e o registro CVM indica `Tipo_Classe` de fundos `FII`
- **THEN** o ticker DEVE ser classificado como `TipoAtivo.FII`

#### Scenario: Classe cancelada ou ausente não classifica
- **WHEN** o CNPJ da classe não existe no registro CVM ou está com situação de cancelamento
- **THEN** o fallback CVM DEVE retornar ausência sem alterar a classificação existente

#### Scenario: Registro CVM indisponível é tolerado
- **WHEN** o download ou o parse do registro de fundos da CVM falha
- **THEN** a classificação DEVE preservar o resultado das fontes anteriores ou o fallback sintático, sem interromper a análise

### Requirement: Enriquecimento de ETF com dados da CVM

O sistema DEVE enriquecer a linha de um ETF com dados do registro de fundos da CVM quando o campo estiver ausente nas fontes primárias: nome, CNPJ, administrador, gestor, patrimônio líquido e data do patrimônio; falhas da fonte DEVEM resultar em campos ausentes sem interromper a análise.

#### Scenario: Patrimônio e identidade fiscal preenchidos pela CVM
- **WHEN** um ETF tem CNPJ resolvido e o registro CVM contém nome, patrimônio, administrador e gestor
- **THEN** a linha DEVE exibir esses dados nas colunas correspondentes quando não houver valor de fonte primária

#### Scenario: Fonte primária prevalece sobre a CVM
- **WHEN** o Fundamentus ou a B3 já fornecem nome ou patrimônio para o ETF
- **THEN** o valor da fonte primária DEVE ser mantido e o dado CVM correlato não DEVE sobrescrevê-lo

#### Scenario: Dados CVM ausentes não viram erro
- **WHEN** o ETF não tem registro CVM ou o registro está incompleto
- **THEN** os campos não preenchidos DEVEM permanecer `N/A` sem erro para o ticker

### Requirement: Cobertura de ETF por categoria e fallback offline

O sistema DEVE cobrir ETFs de cripto e demais categorias de ETF pelas categorias da B3, mantendo a lista estática `ETFS_CONHECIDOS` apenas como fallback quando B3 e CVM não resolverem a classificação.

#### Scenario: ETF de cripto reconhecido mesmo sem lista estática
- **WHEN** `ETHE11` não consta em `ETFS_CONHECIDOS` e a B3 o resolve na categoria `ETF-CRIPTO` com classe validada pela CVM
- **THEN** o ticker DEVE ser classificado como `TipoAtivo.ETF`

#### Scenario: Fallback estático preservado em indisponibilidade total
- **WHEN** B3 e CVM estão indisponíveis e o ticker está em `ETFS_CONHECIDOS`
- **THEN** o ticker DEVE permanecer classificado como `TipoAtivo.ETF`

### Requirement: Precedência e isolamento do fallback CVM

A classificação e o enriquecimento CVM DEVEM ocorrer após as fontes primárias e permanecer isolados por ticker; uma falha de CVM para um ativo NÃO DEVE impedir a análise dos demais ativos da watchlist.

#### Scenario: Falha isolada de um ETF não interrompe a watchlist
- **WHEN** a consulta ao registro CVM falha para `HASH11` durante a análise de uma watchlist com outros tickers
- **THEN** os demais tickers DEVEM continuar sendo analisados normalmente e `HASH11` DEVE preservar a classificação determinística aplicável
