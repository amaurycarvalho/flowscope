# Spec Delta

## ADDED Requirements

### Requirement: Ordenação semântica da coluna Análise técnica

A ordenação da coluna `Análise técnica` DEVE usar ordem semântica crescente de pior para melhor: `Desfavorável`, `Moderadamente desfavorável`, `Neutro`, `Moderadamente favorável` e `Favorável`. Os estados `Indisponível`/`insuficiente_data` e `N/A` NÃO DEVEM ser tratados como pior qualidade: DEVEM ficar ao final em ordem crescente e decrescente, preservando a ordem relativa em empates.

#### Scenario: Ordem crescente por análise técnica
- **WHEN** a tabela é ordenada em ordem crescente por `Análise técnica` com as classificações `Favorável`, `Desfavorável`, `Neutro` e `Moderadamente favorável`
- **THEN** a ordem exibida DEVE ser `Desfavorável`, `Neutro`, `Moderadamente favorável` e `Favorável`

#### Scenario: Ordem decrescente por análise técnica
- **WHEN** a tabela é ordenada em ordem decrescente por `Análise técnica` com as classificações `Favorável`, `Moderadamente desfavorável` e `Desfavorável`
- **THEN** a ordem exibida DEVE ser `Favorável`, `Moderadamente desfavorável` e `Desfavorável`

#### Scenario: Insuficiente e N/A ficam ao final
- **WHEN** a coluna possui classificações, `Indisponível` e `N/A` e a tabela é ordenada em qualquer direção
- **THEN** as classificações ordenáveis DEVEM vir primeiro, seguidas de `Indisponível` e depois de `N/A`, sem inverter esse grupo na ordem decrescente

#### Scenario: Empates preservam ordem relativa
- **WHEN** duas linhas possuem a mesma classificação técnica
- **THEN** elas DEVEM manter a ordem relativa que tinham antes da ordenação

#### Scenario: Ordenação não recalcula nem altera CSV
- **WHEN** o usuário ordena a tabela por `Análise técnica`
- **THEN** nenhum cálculo técnico DEVE ser executado e o CSV copiado DEVE manter a ordem da watchlist
