# Spec Delta

## MODIFIED Requirements

### Requirement: Cache local de CSVs

O sistema DEVE manter o CSV bruto baixado no diretório de cache da plataforma, nomeado `YYYY-MM-DD.csv`, como origem/proveniência enquanto retido pelo housekeeping, e DEVE persistir as cotações normalizadas. Após o cutover, a disponibilidade local é decidida pelos dados persistidos e o CSV bruto PODE ser removido após o TTL com importação, equivalência, backup e hash validados.

#### Scenario: Cache hit — arquivo já existe
- **WHEN** o sistema precisa das cotações de `2026-06-25` e os dados persistidos ou o CSV bruto já existem
- **THEN** o sistema DEVE usar os dados locais sem fazer nova requisição HTTP

#### Scenario: Cache miss — data de referência mudou
- **WHEN** a data de referência é alterada e arquivos de novas datas são necessários
- **THEN** o sistema DEVE baixar apenas os arquivos faltantes, mantendo os já existentes no cache e persistindo as novas cotações

#### Scenario: CSV bruto removido após o TTL
- **WHEN** o cutover de mercado está ativo, a importação foi validada, há backup verificado e o TTL venceu
- **THEN** o housekeeping PODE remover o CSV bruto sem afetar a leitura das cotações persistidas

#### Scenario: CSV bruto dentro do TTL
- **WHEN** o CSV bruto de uma data foi importado mas o TTL ainda não venceu
- **THEN** o housekeeping DEVE preservar o arquivo
