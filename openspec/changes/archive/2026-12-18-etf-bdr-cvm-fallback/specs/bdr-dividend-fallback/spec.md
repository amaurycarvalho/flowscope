# Spec Delta

## ADDED Requirements

### Requirement: Enriquecimento de BDR com cadastro CVM de companhias estrangeiras

Quando o CNPJ de um BDR for resolvido pela B3 ou por cache persistido, o sistema DEVE consultar o cadastro CVM de companhias estrangeiras por CNPJ para enriquecer nome da empresa, país de origem, setor, situação cadastral e auditor. Dados ausentes ou falha da consulta CVM DEVEM ser tolerados sem remover depositário, empresa ou ISIN extraídos dos avisos.

#### Scenario: BDR registrado enriquecido pela CVM
- **WHEN** `AURA33` tem CNPJ resolvido pela B3 e o cadastro CVM retorna país de origem, setor e situação para esse CNPJ
- **THEN** a linha do BDR DEVE exibir os dados CVM disponíveis sem remover depositário, empresa ou ISIN já extraídos dos avisos

#### Scenario: Cadastro CVM indisponível não remove identidade dos avisos
- **WHEN** a consulta ao cadastro CVM falha para um BDR que possui depositário, empresa e ISIN nos avisos
- **THEN** esses itens dos avisos DEVEM permanecer exibidos e os campos CVM ausentes DEVEM permanecer `N/A`

### Requirement: Identidade de BDR independente da extração de dividendo

O sistema DEVE extrair depositário, empresa, ISIN, nível do programa e observação fiscal de todo aviso de BDR com texto legível, mesmo quando não houver valor ou data-com extraíveis; a identidade consolidada DEVE preferir o aviso mais recente com dado válido sem descartar a identidade de avisos anteriores.

#### Scenario: Aviso de identidade sem dividendo preenche a identidade
- **WHEN** um aviso de BDR informa depositário, empresa e ISIN, mas não contém valor por BDR ou data-com reconhecíveis
- **THEN** a identidade do BDR DEVE ser preenchida e a lista de dividendos DEVE permanecer vazia para esse aviso

#### Scenario: Identidade mais recente prevalece
- **WHEN** dois avisos válidos informam níveis de programa diferentes
- **THEN** a identidade consolidada DEVE usar o dado do aviso com data de publicação mais recente

### Requirement: Múltiplos eventos de dividendo por aviso de BDR

O sistema DEVE extrair todos os eventos de dividendo reconhecíveis no texto de um único aviso de BDR, normalizando cada um com valor por unidade, data-com e origem BDR, sem descartar eventos adicionais quando houver mais de um no mesmo documento.

#### Scenario: Aviso com dois eventos de dividendo
- **WHEN** um aviso de BDR contém dois pares de valor por BDR e data-com reconhecíveis
- **THEN** o sistema DEVE retornar dois dividendos normalizados com fonte BDR

#### Scenario: Evento sem valor ou data-com é ignorado
- **WHEN** um dos eventos do aviso não permite reconhecer valor ou data-com
- **THEN** os demais eventos reconhecíveis DEVEM ser preservados

### Requirement: Variantes de valor e data em avisos de BDR

O parser de avisos de BDR DEVE reconhecer valores por BDR em diferentes variações de redação e datas em português e inglês, incluindo mês por extenso e rótulos de data-com/record date.

#### Scenario: Data em inglês com mês por extenso
- **WHEN** o aviso informa `record date February 10, 2026` e valor `R$ 0,455484428 por BDR`
- **THEN** o sistema DEVE extrair data-com `10/02/2026` e valor `0,455484428`

#### Scenario: Data em português por extenso
- **WHEN** o aviso informa data-com `10 de fevereiro de 2026` e valor reconhecível por BDR
- **THEN** o sistema DEVE extrair a data-com correspondente

### Requirement: Filtro de avisos de BDR tolerante a variações de título

O sistema DEVE aceitar como aviso de BDR itens cujo título contenha a raiz do ticker entre parênteses com ou sem sufixo numérico e o termo `Aviso aos Acionistas` no singular ou plural, mantendo a rejeição de itens de outra empresa com raiz diferente e a deduplicação por identificador de notícia.

#### Scenario: Título com ticker completo
- **WHEN** o Plantão retorna `EXXON MOBIL (EXXO34) - Avisos aos Acionistas`
- **THEN** o item DEVE ser aceito como aviso do BDR `EXXO34`

#### Scenario: Título com raiz embutida em outra palavra
- **WHEN** o Plantão retorna `DEXXOS PAR (DEXP-N1) - Aviso aos Acionistas`
- **THEN** o item NÃO DEVE ser aceito como aviso do BDR `EXXO34`

### Requirement: Versionamento do cache e invalidação de leitura de BDR

O sistema DEVE versionar as chaves de cache e as observações persistidas de BDR pela versão do parser/aquisição, de modo que uma mudança de versão impeça a reutilização de dados extraídos por uma versão anterior.

#### Scenario: Nova versão recomputa a leitura do BDR
- **WHEN** a versão do parser de BDR é incrementada e existe observação persistida da versão anterior
- **THEN** o sistema NÃO DEVE reutilizar a observação antiga como definitiva e DEVE recomputar a leitura
