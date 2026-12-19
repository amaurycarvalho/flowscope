# Spec Delta

## ADDED Requirements

### Requirement: Nova tentativa final dos documentos que falharam

A aquisição de documentos DEVE isolar a falha de cada documento sem interromper os demais e, após percorrer todos os documentos do ticker — material facts, documentos relevantes e informe mensal —, fazer uma única nova passada pelos documentos que falharam, na ordem original, com as mesmas regras de cache e deduplicação. A contagem de falhas DEVE refletir o desfecho final por documento, e o cancelamento NÃO DEVE iniciar a nova passada.

#### Scenario: Falha não interrompe os documentos seguintes
- **WHEN** a aquisição de um ticker percorre três documentos e o primeiro falha no download
- **THEN** os dois documentos seguintes DEVEM ser tentados na primeira passada antes de qualquer retentativa do que falhou

#### Scenario: Documento que falha na primeira passada e sucede na tentativa final
- **WHEN** um documento falha na primeira passada e o download sucede na nova passada ao final
- **THEN** o documento DEVE ser contabilizado como novo ou reutilizado, a URL e o arquivo DEVEM ser registrados normalmente e ele NÃO DEVE ser contado como falha

#### Scenario: Documento que falha nas duas passadas conta uma falha
- **WHEN** um documento falha na primeira passada e também na tentativa final
- **THEN** o desfecho DEVE contabilizar uma única falha para esse documento e nenhum arquivo inválido DEVE ser criado

#### Scenario: Nova passada acontece uma única vez
- **WHEN** a tentativa final de um documento falha novamente
- **THEN** o sistema NÃO DEVE iniciar uma terceira tentativa para esse documento na mesma aquisição

#### Scenario: Cancelamento durante a tentativa final
- **WHEN** o cancelamento é solicitado antes ou durante a nova passada
- **THEN** a nova passada NÃO DEVE continuar, os documentos já adquiridos DEVEM ser preservados e as falhas da primeira passada DEVEM permanecer contabilizadas sem novo aviso de falha pelo cancelamento

#### Scenario: Regra vale também para documentos de FII
- **WHEN** a aquisição de um FII tem falha em um documento relevante ou no informe mensal
- **THEN** os demais documentos DEVEM prosseguir e o item que falhou DEVE ser tentado uma única vez ao final da aquisição do ticker
