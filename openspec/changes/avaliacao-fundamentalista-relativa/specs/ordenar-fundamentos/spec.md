# Spec Delta

## ADDED Requirements

### Requirement: Ordenação semântica das colunas relativas
No perfil relativo, `Qualidade Relativa` e `Preço Relativo` DEVEM ser ordenadas pelo percentil composto, preservando a coerência com a classificação exibida, e estados sem ranking DEVEM permanecer ao final. `Confiança Relativa` DEVE usar ordem semântica de insuficiente a alta, sem alterar dados, cálculos ou CSV.

#### Scenario: Ordenação por percentil relativo
- **WHEN** o usuário ordena por `Qualidade Relativa` em ordem crescente ou decrescente
- **THEN** as linhas DEVEM ser ordenadas pelo percentil composto, na direção escolhida, com a classificação exibida coerente com o percentil

#### Scenario: Estados sem ranking ao final
- **WHEN** existem células `Fora do universo`, `Inconclusivo` e `N/A` nas colunas relativas
- **THEN** elas DEVEM permanecer ao final em ordem crescente e decrescente, com `Inconclusivo` antes de `N/A` e sem inverter o grupo na ordem decrescente

#### Scenario: Empates preservam ordem relativa
- **WHEN** duas linhas possuem o mesmo percentil ou a mesma classificação relativa
- **THEN** a ordem relativa anterior entre elas DEVE ser preservada

#### Scenario: Ordenação da confiança relativa
- **WHEN** o usuário ordena por `Confiança Relativa`
- **THEN** a ordem semântica DEVE ser `insuficiente`, `baixa`, `média` e `alta` na crescente, ou a inversa na decrescente

#### Scenario: Ordenação relativa não altera CSV
- **WHEN** o usuário ordena a tabela em qualquer coluna relativa
- **THEN** a ordem e o conteúdo do CSV copiado e dos dados armazenados NÃO DEVEM ser alterados
