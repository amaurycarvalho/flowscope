# conditional-data-cache Specification

## Purpose
Mecanismo genérico de cache condicional que revalida dados de fontes externas por validadores plugáveis, separa as políticas de frescor, revalidação e retenção, e reporta o resultado de cada consulta para as camadas consumidoras.

## Requirements

### Requirement: Revalidação condicional por validador plugável

O sistema DEVE permitir associar a cada chave de cache um validador que decide, contra a fonte remota, se o valor armazenado permanece válido, se foi alterado ou se não pôde ser verificado.

#### Scenario: Valor inalterado na fonte

- **WHEN** o validador indica que o valor remoto é igual ao armazenado
- **THEN** o sistema DEVE servir o valor em cache sem reprocessá-lo e registrar o resultado como "inalterado"

#### Scenario: Valor alterado na fonte

- **WHEN** o validador indica que o valor remoto mudou
- **THEN** o sistema DEVE buscar, processar e substituir o valor em cache

#### Scenario: Verificação indisponível

- **WHEN** o validador não consegue determinar o estado remoto
- **THEN** o sistema DEVE aplicar a política de frescor e, se expirada, realizar a aquisição completa

### Requirement: Separação entre frescor, revalidação e retenção

O sistema DEVE tratar como políticas independentes o frescor (idade máxima para considerar o valor válido sem rede), o intervalo de revalidação (tempo mínimo entre checagens remotas) e a retenção (quando remover o registro do armazenamento).

#### Scenario: Serve sem rede enquanto fresco

- **WHEN** o valor em cache é considerado fresco
- **THEN** o sistema DEVE servi-lo sem realizar requisição à fonte remota

#### Scenario: Coalescência de checagens

- **WHEN** o valor não é fresco, mas o intervalo mínimo entre revalidações ainda não venceu
- **THEN** o sistema DEVE servir o cache sem nova checagem remota

#### Scenario: Retenção vencida

- **WHEN** o prazo de retenção de um registro vence
- **THEN** o sistema DEVE remover o registro do armazenamento

### Requirement: Chave de cache versionada

O sistema DEVE vincular cada registro à versão do parser ou schema que o produziu, de modo que uma mudança de versão invalide valores gerados por versões anteriores.

#### Scenario: Versão do parser alterada

- **WHEN** a versão atual do parser difere da versão registrada no cache
- **THEN** o registro DEVE ser tratado como ausente e a fonte DEVE ser reprocessada

### Requirement: Persistência atômica e tolerância a corrupção

O sistema DEVE gravar payloads de cache em arquivo de forma atômica e metadados de frescor de forma transacional no SQLite, tratando registro ausente, expirado ou corrompido — em qualquer uma das fontes — como ausência de cache.

#### Scenario: Registro corrompido
- **WHEN** o payload em disco ou o metadado de frescor no SQLite não puder ser interpretado
- **THEN** o sistema DEVE tratá-lo como ausente e refazer a aquisição

#### Scenario: Escrita atômica
- **WHEN** um payload de cache em arquivo é gravado
- **THEN** o sistema DEVE escrever em arquivo temporário e renomeá-lo para o destino

#### Scenario: Metadado transacional
- **WHEN** um metadado de frescor é gravado ou atualizado no SQLite
- **THEN** a escrita DEVE ocorrer em transação atômica, sem estado parcial para a chave

### Requirement: Resultado do cache reportado ao chamador

O sistema DEVE devolver, junto ao valor, o resultado da consulta, distinguindo ao menos cache servido, valor revalidado e valor atualizado, para que as camadas consumidoras reajam sem acoplar infraestrutura à apresentação.

#### Scenario: Valor atualizado

- **WHEN** a fonte remota forneceu um valor novo
- **THEN** o resultado reportado DEVE indicar atualização

#### Scenario: Cache servido

- **WHEN** o valor foi servido do armazenamento sem atualização
- **THEN** o resultado reportado DEVE indicar cache

### Requirement: Revalidação tolerante a falha

O sistema DEVE servir o valor armazenado quando a revalidação remota falhar por indisponibilidade, desde que exista um valor em cache.

#### Scenario: Falha de rede na revalidação

- **WHEN** a checagem remota falha e existe valor em cache
- **THEN** o sistema DEVE servir o valor armazenado e registrar o aviso

### Requirement: Metadados de frescor persistidos no SQLite

O sistema DEVE persistir no SQLite os metadados de frescor e revalidação de cada cache: chave versionada, domínio/dataset, versão de parser/schema, instantes de busca/revalidação/coleta, validadores HTTP, política de retenção e referência ao payload; payloads grandes e arquivos originais permanecem no filesystem.

#### Scenario: Frescor consultado no SQLite
- **WHEN** uma chave de cache é consultada para decidir se está fresca
- **THEN** o sistema DEVE ler os metadados do SQLite e aplicar a política de frescor, revalidação e retenção sem abrir o JSON de metadados legado

#### Scenario: Payload e metadado separados
- **WHEN** um payload de cache é armazenado no filesystem
- **THEN** o metadado correspondente DEVE ficar no SQLite e o banco NÃO DEVE armazenar HTML, ZIP, PDF ou outros blobs grandes

#### Scenario: Metadado órfão ou payload ausente
- **WHEN** existe metadado fresco no SQLite mas o payload referenciado está ausente
- **THEN** a chave DEVE ser tratada como ausência de cache e a aquisição DEVE ser refeita

#### Scenario: Retenção vencida
- **WHEN** a retenção de uma chave vence
- **THEN** o metadado e o payload associado DEVEM ser removidos de forma consistente

### Requirement: Migração e gate dos metadados de frescor

Os metadados de frescor legados em JSON DEVEM ser importados de forma idempotente para o SQLite, com validação de equivalência e cutover one-way próprios; antes do cutover o comportamento legado permanece e, após o cutover, a gravação e a leitura de metadados usam somente o SQLite, sem retorno ao metadado JSON legado.

#### Scenario: Migração dos metadados existentes
- **WHEN** a consolidação importa os arquivos de metadados legados
- **THEN** chaves, versões de parser, instantes, validadores e políticas DEVEM ser preservados no SQLite

#### Scenario: Arquivo legado com payload e metadado misturados
- **WHEN** um cache legado contém payload e frescor no mesmo JSON
- **THEN** apenas os campos de metadado DEVEM ser migrados e o payload DEVE permanecer tratado como conteúdo de arquivo

#### Scenario: Escrita única após o cutover
- **WHEN** o domínio de metadados de frescor está com `active_source='sqlite'`
- **THEN** novas gravações e leituras de frescor DEVEM usar somente o SQLite, sem dual-write

#### Scenario: Falha de equivalência
- **WHEN** a equivalência dos metadados legados e do SQLite reprova
- **THEN** o cutover NÃO DEVE ser ativado e os consumidores DEVEM permanecer na fonte legada
