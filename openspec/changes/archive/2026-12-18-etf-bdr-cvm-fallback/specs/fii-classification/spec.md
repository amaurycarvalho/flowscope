# Spec Delta

## ADDED Requirements

### Requirement: Classificação determinística de ETF via B3 e CVM

Quando a classificação determinística de um ticker com sufixo `11` não for resolvida pela taxonomia de FIIs, pela lista estática de ETFs nem pelo resolvedor de FIAGRO, o sistema DEVE consultar a identidade do fundo na B3 e o registro de fundos da CVM pelo CNPJ antes de recorrer ao `codeCVM` e ao resultado `DESCONHECIDO`. Classe CVM de fundo de índice de mercado (`FIIM`) DEVE resultar em `TipoAtivo.ETF`, e classe `FII` em `TipoAtivo.FII`.

#### Scenario: Ticker de ETF ausente da lista estática é classificado pela B3 e CVM
- **WHEN** `BITH11` não está em `ETFS_CONHECIDOS`, a B3 resolve sua categoria `ETF-CRIPTO` com CNPJ de classe e o registro CVM indica `FIIM`
- **THEN** a classificação determinística DEVE retornar `TipoAtivo.ETF`

#### Scenario: Classificação por taxonomia e lista estática prevalece
- **WHEN** o ticker está na taxonomia de FIIs ou em `ETFS_CONHECIDOS`
- **THEN** a classificação DEVE permanecer a da taxonomia ou lista estática, sem acionar a consulta de classificação CVM

#### Scenario: Falha ou ausência nas consultas mantém o fluxo anterior
- **WHEN** a identidade B3 ou o registro CVM não resolvem o ticker com sufixo `11`
- **THEN** a classificação DEVE continuar para `codeCVM` e, se ainda sem resultado, `DESCONHECIDO`

### Requirement: Classificação de BDR validada por B3 e CVM com fallback heurístico

Para tickers candidatos a BDR, o sistema DEVE validar a classificação com dados da B3 e da CVM quando disponíveis; quando B3 e CVM estiverem indisponíveis ou inconclusivos, DEVE cair no heurístico de sufixo `31..39`. A heurística NÃO DEVE ser usada quando a consulta disponível identificar o instrumento como não-BDR.

#### Scenario: BDR registrado confirmado por B3 e CVM
- **WHEN** `AURA33` tem registro BDR na B3 e CNPJ correspondente no cadastro CVM de companhias estrangeiras
- **THEN** a classificação DEVE retornar `TipoAtivo.BDR`

#### Scenario: BDR de sufixo 31 confirmado
- **WHEN** `EVEB31` é confirmado como BDR pela B3 ou pela CVM
- **THEN** a classificação DEVE retornar `TipoAtivo.BDR`

#### Scenario: Derivativo com sufixo de BDR não é classificado como BDR com fonte disponível
- **WHEN** `DAPK35` é identificado pela B3 como instrumento de derivativo, com segmento financeiro e ISIN de derivativo
- **THEN** a classificação NÃO DEVE retornar `TipoAtivo.BDR`

#### Scenario: Falha simultânea de B3 e CVM usa heurístico de sufixo
- **WHEN** as consultas à B3 e à CVM falham ou não retornam dados conclusivos para `EXXO34`
- **THEN** a classificação DEVE retornar `TipoAtivo.BDR` pelo heurístico de sufixo `31..39`

#### Scenario: Heurístico aceita sufixo 31 em falha total
- **WHEN** B3 e CVM estão indisponíveis e o ticker `GROP31` é analisado
- **THEN** a classificação DEVE retornar `TipoAtivo.BDR` pelo heurístico ampliado
