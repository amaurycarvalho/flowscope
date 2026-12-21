## ADDED Requirements

### Requirement: Ordenação semântica das recomendações Graham e Buffett

A ordenação das colunas `Graham` e `Buffett` DEVE extrair o prefixo da recomendação exibida (antes de ` · `) e usar ordem semântica crescente de pior para melhor: `Evitar`, `Aguardar preço`, `Oportunidade` e `Excelente oportunidade`. Em empates de recomendação, DEVE desempatar pela confiança exibida (`INSUFICIENTE`, `BAIXA`, `MÉDIA`, `ALTA` em ordem crescente; inversa na decrescente). Os estados `Inconclusivo` e `N/A` NÃO DEVEM ser tratados como pior qualidade: ambos DEVEM permanecer ao final em ordem crescente e decrescente, com `Inconclusivo` antes de `N/A`, sem inverter o grupo na ordem decrescente e preservando a ordem relativa em empates totais.

#### Scenario: Ordem crescente por recomendação
- **WHEN** a tabela é ordenada em ordem crescente por `Graham` e as linhas exibem `Oportunidade · confiança média`, `Evitar · confiança baixa`, `Aguardar preço · confiança média` e `Excelente oportunidade · confiança alta`
- **THEN** a ordem exibida DEVE ser `Evitar`, `Aguardar preço`, `Oportunidade` e `Excelente oportunidade`

#### Scenario: Ordem decrescente por recomendação
- **WHEN** a tabela é ordenada em ordem decrescente por `Buffett` e as linhas exibem `Evitar`, `Aguardar preço`, `Oportunidade` e `Excelente oportunidade`
- **THEN** a ordem exibida DEVE ser `Excelente oportunidade`, `Oportunidade`, `Aguardar preço` e `Evitar`

#### Scenario: Desempate por confiança
- **WHEN** duas linhas exibem a mesma recomendação, como `Oportunidade · confiança baixa` e `Oportunidade · confiança alta`, e a coluna é ordenada
- **THEN** a ordem crescente DEVE colocar a confiança baixa antes da alta e a ordem decrescente DEVE colocar a alta antes da baixa

#### Scenario: Inconclusivo e N/A ficam ao final em ambas as direções
- **WHEN** a coluna `Graham` possui recomendações, `Inconclusivo · dados insuficientes`, `Inconclusivo · dados essenciais ausentes` e `N/A` e a tabela é ordenada em ordem crescente ou decrescente
- **THEN** as recomendações ordenáveis DEVEM vir primeiro, seguidas de `Inconclusivo` e depois de `N/A`, sem inverter o grupo não ordenável na ordem decrescente

#### Scenario: Empates preservam ordem relativa
- **WHEN** duas linhas possuem a mesma recomendação e a mesma confiança na coluna ordenada
- **THEN** elas DEVEM manter a ordem relativa que tinham antes da ordenação

#### Scenario: Ordenação por recomendação não altera CSV
- **WHEN** o usuário ordena a tabela por `Graham` ou `Buffett` e copia os dados CSV
- **THEN** o CSV copiado DEVE manter a ordem da watchlist e todas as colunas, sem refletir a ordem visual da ordenação
