# Spec Delta

## MODIFIED Requirements

### Requirement: Cache-only para períodos acima de 30 dias

O sistema DEVE, quando o período selecionado for maior que 30 dias, utilizar apenas dados disponíveis localmente (cache legado antes do cutover ou dados persistidos em SQLite após o cutover) para todas as datas, sem realizar requisições HTTP à B3.

#### Scenario: Período 60 dias sem cache não baixa dados
- **WHEN** período=60 e os dados locais não contêm dados para as datas calculadas
- **THEN** o sistema DEVE pular as datas sem dados e retornar apenas os dados disponíveis, sem fazer download

### Requirement: Ajuste de data para cache disponível

O sistema DEVE, para cada data calculada em modo cache-only (período > 30), buscar nos dados locais a data mais próxima dentro de uma margem de ±7 dias corridos. Se uma data alternativa for encontrada, deve substituir a data original. Se nenhuma data for encontrada dentro da margem, a data DEVE ser pulada.

#### Scenario: Data exata encontrada no cache
- **WHEN** a data calculada ref_date - 55 está presente nos dados locais
- **THEN** o sistema DEVE usar ref_date - 55 sem ajustes

#### Scenario: Data aproximada encontrada no cache
- **WHEN** ref_date - 55 não está nos dados locais, mas ref_date - 52 está (dentro de ±7 dias)
- **THEN** o sistema DEVE usar ref_date - 52 como substituta

#### Scenario: Nenhuma data próxima no cache
- **WHEN** ref_date - 55 não está nos dados locais e nenhuma data dentro de ±7 dias está disponível
- **THEN** o sistema DEVE pular esta data e continuar com as demais

### Requirement: Cache local de CSVs

O sistema DEVE manter o CSV bruto baixado no diretório apropriado da plataforma — `~/.cache/flowscope/` (Linux), `%LOCALAPPDATA%/flowscope/cache/` (Windows), `~/Library/Caches/flowscope/` (macOS) — nomeado como `YYYY-MM-DD.csv` como arquivo original e de proveniência, e DEVE persistir as cotações normalizadas. Após o cutover, a existência de dados locais para uma data DEVE ser decidida pelos dados persistidos.

#### Scenario: Cache hit — arquivo já existe
- **WHEN** o sistema precisa das cotações de `2026-06-25` e os dados persistidos ou o CSV bruto já existem
- **THEN** o sistema DEVE usar os dados locais sem fazer nova requisição HTTP

#### Scenario: Cache miss — data de referência mudou
- **WHEN** a data de referência é alterada e arquivos de novas datas são necessários
- **THEN** o sistema DEVE baixar apenas os arquivos faltantes, mantendo os já existentes no cache e persistindo as novas cotações

### Requirement: Cache da carteira por índice com TTL (substitui "Cache da carteira IDIV com TTL")

O sistema DEVE manter, por índice (IBOV, IDIV, IFIX, etc.), um snapshot observado da carteira persistido em SQLite e um metadado de frescor com TTL de 7 dias. Cada índice DEVE ter seu próprio timestamp de revalidação. Após o cutover, a carteira corrente DEVE ser o snapshot persistido mais recente e uma nova requisição só DEVE ocorrer quando o frescor expirar.

#### Scenario: Cache válido para IBOV
- **WHEN** a carteira IBOV foi persistida há menos de 7 dias
- **THEN** o sistema DEVE retornar os tickers do snapshot persistido sem fazer nova requisição HTTP

#### Scenario: Cache expirado para IFIX (mas IDIV ainda válido)
- **WHEN** a carteira IFIX foi atualizada há mais de 7 dias, mas IDIV há 2 dias
- **THEN** o sistema DEVE buscar IFIX novamente da API, persistir novo snapshot quando o conteúdo mudar e usar o snapshot persistido de IDIV

### Requirement: Cache da série diária por índice e ano

O sistema DEVE persistir a série diária de fechamento dos índices por (índice, data), mantendo metadado de frescor por ano: o ano corrente DEVE ser revalidado em 1 dia; anos anteriores DEVEM ser tratados como imutáveis. Uma mudança de versão de schema DEVE invalidar séries geradas por versões anteriores.

#### Scenario: Ano corrente expira em um dia
- **WHEN** a série do ano corrente foi obtida há menos de 1 dia
- **THEN** o sistema DEVE usar os fechamentos persistidos sem nova requisição

#### Scenario: Ano anterior imutável
- **WHEN** a série de um ano anterior já está persistida
- **THEN** o sistema DEVE reutilizá-la sem nova requisição

#### Scenario: Mudança de schema invalida
- **WHEN** a versão do parser ou schema muda
- **THEN** as séries geradas pela versão anterior NÃO DEVEM ser reutilizadas

## ADDED Requirements

### Requirement: Leitura de negociações a partir dos dados persistidos

Após o cutover do domínio de mercado, o sistema DEVE obter as negociações (`TradeDay`) e decidir a disponibilidade local das datas a partir dos dados persistidos, mantendo o CSV bruto apenas como arquivo de origem e proveniência.

#### Scenario: Negociações lidas do banco
- **WHEN** o consumidor solicita negociações de um intervalo após o cutover
- **THEN** o sistema DEVE reconstruir os modelos a partir das cotações persistidas, sem reparsear os CSVs

#### Scenario: CSV bruto ausente com dados persistidos
- **WHEN** o CSV bruto de uma data foi removido do cache, mas as cotações normalizadas estão persistidas
- **THEN** o sistema DEVE continuar servindo as negociações daquela data

#### Scenario: Antes do cutover comportamento legado preservado
- **WHEN** a fonte ativa do domínio de mercado ainda é o legado
- **THEN** o sistema DEVE manter a leitura pelos arquivos de cache existentes
