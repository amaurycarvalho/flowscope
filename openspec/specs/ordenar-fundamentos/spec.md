# ordenar-fundamentos Specification

## Purpose

Permite ao usuário ordenar as linhas da tabela da sub-aba Fundamentos por qualquer coluna exibida, alternando crescente e decrescente, mantendo os painéis sincronizados, a seleção e a ordenação durante a sessão.

## Requirements

### Requirement: Ordenação interativa por clique no título da coluna

O sistema DEVE ordenar as linhas da tabela de Fundamentos ao clicar no título de uma coluna. O primeiro clique em uma coluna DEVE ordenar em ordem crescente; cliques seguintes na mesma coluna DEVEM alternar entre crescente e decrescente; clicar em outra coluna DEVE iniciar uma nova ordenação crescente. A mesma ordem DEVE ser aplicada aos painéis congelado e rolável.

#### Scenario: Primeiro clique ordena em ordem crescente

- **WHEN** o usuário clica uma vez no título de uma coluna ainda não ordenada
- **THEN** as linhas da tabela DEVEM ser exibidas em ordem crescente pela chave daquela coluna

#### Scenario: Cliques seguintes na mesma coluna alternam a direção

- **WHEN** o usuário clica novamente no título da mesma coluna
- **THEN** as linhas DEVEM ser exibidas em ordem decrescente e, no clique seguinte, voltar a ordem crescente

#### Scenario: Clique em outra coluna inicia ordenação crescente

- **WHEN** uma coluna está ordenada em ordem decrescente e o usuário clica no título de outra coluna
- **THEN** a tabela DEVE ser reordenada em ordem crescente pela nova coluna

#### Scenario: Painéis congelado e rolável permanecem sincronizados

- **WHEN** a tabela é ordenada por uma coluna de qualquer um dos painéis
- **THEN** as linhas do painel congelado e do painel rolável DEVEM permanecer na mesma ordem, com o mesmo ticker alinhado nas duas árvores

### Requirement: Indicador visual da ordenação ativa

O título da coluna ativa DEVE exibir um indicador de direção: `▲` para crescente e `▼` para decrescente. Ao trocar de coluna, o indicador DEVE ser removido do título anterior e exibido apenas no título da nova coluna ativa.

#### Scenario: Indicador de ordem crescente

- **WHEN** a tabela é ordenada em ordem crescente por uma coluna
- **THEN** o título dessa coluna DEVE exibir `▲`

#### Scenario: Indicador de ordem decrescente

- **WHEN** a tabela é ordenada em ordem decrescente por uma coluna
- **THEN** o título dessa coluna DEVE exibir `▼`

#### Scenario: Troca de coluna remove o indicador anterior

- **WHEN** o usuário ordena por outra coluna
- **THEN** o título da coluna anterior DEVE voltar ao texto original e somente o novo título ativo DEVE exibir o indicador de direção

### Requirement: Chaves de ordenação por tipo de coluna

A ordenação DEVE usar chave adequada ao tipo da coluna: numérica para valores formatados em pt-BR (incluindo unidades, moeda, separador de milhar e sufixos de escala), cronológica para datas `DD/MM/AAAA`, ordem semântica do domínio para classificações ordinais e texto sem diferenciar maiúsculas/minúsculas para as demais colunas.

#### Scenario: Ordenação numérica de percentual formatado

- **WHEN** a coluna `Dividend Yield` possui os valores exibidos `10,00%` e `8,16%`
- **THEN** a ordenação crescente DEVE posicionar `8,16%` antes de `10,00%`

#### Scenario: Ordenação numérica com sufixo de escala

- **WHEN** a coluna `Patrimônio` possui os valores exibidos `R$ 2,94 bi` e `R$ 150,00 mi`
- **THEN** a ordenação crescente DEVE posicionar `R$ 150,00 mi` antes de `R$ 2,94 bi`

#### Scenario: Ordenação numérica de razão e prazo

- **WHEN** a coluna `P/VP` possui `12,25x` e `9,50x`, ou a coluna `Fechamento Shorts` possui `5,0d` e `12,0d`
- **THEN** a ordenação crescente DEVE posicionar o menor valor numérico antes do maior

#### Scenario: Ordenação cronológica de datas

- **WHEN** uma coluna de data possui os valores exibidos `10/07/2026` e `02/01/2026`
- **THEN** a ordenação crescente DEVE posicionar `02/01/2026` antes de `10/07/2026`

#### Scenario: Ordenação semântica de classificação ordinal

- **WHEN** a coluna `Volume de Shorts` possui os valores exibidos `Alto` e `Muito Baixo`, ou a coluna `Classe de cotistas` possui `Pequeno` e `Micro`
- **THEN** a ordenação crescente DEVE posicionar `Muito Baixo` antes de `Alto` e `Micro` antes de `Pequeno`

#### Scenario: Ordenação textual sem diferenciar maiúsculas

- **WHEN** uma coluna textual possui valores que diferem apenas por maiúsculas/minúsculas
- **THEN** a comparação DEVE tratá-los como equivalentes, mantendo a ordenação estável entre eles

### Requirement: Células N/A e empates na ordenação

Células com `N/A` DEVEM ficar ao final da tabela tanto em ordem crescente quanto em ordem decrescente. Empates na chave de ordenação DEVEM preservar a ordem relativa anterior das linhas.

#### Scenario: N/A ao final em ordem crescente

- **WHEN** a coluna ordenada possui células numéricas e células `N/A` e a ordem é crescente
- **THEN** as linhas com `N/A` DEVEM aparecer após todas as linhas com valor numérico

#### Scenario: N/A ao final em ordem decrescente

- **WHEN** a coluna ordenada possui células numéricas e células `N/A` e a ordem é decrescente
- **THEN** as linhas com `N/A` DEVEM continuar após todas as linhas com valor numérico

#### Scenario: Empates preservam a ordem relativa

- **WHEN** duas linhas possuem o mesmo valor na coluna ordenada
- **THEN** elas DEVEM manter a mesma ordem relativa que tinham antes da ordenação

### Requirement: Preservação da seleção ao reordenar

A ordenação DEVE preservar o ticker selecionado e a seleção espelhada entre os painéis congelado e rolável, sem alterar o ticker apresentado nas sub-abas da Análise do Ticker nem disparar nova notificação de seleção indevida.

#### Scenario: Ticker selecionado permanece selecionado

- **WHEN** há um ticker selecionado na tabela e o usuário ordena por qualquer coluna
- **THEN** o mesmo ticker DEVE permanecer selecionado nos dois painéis

#### Scenario: Ordenação não altera o ticker apresentado

- **WHEN** o usuário ordena a tabela
- **THEN** o ticker usado pela Análise do Ticker NÃO DEVE ser alterado pela ordenação

### Requirement: Manutenção da ordenação durante a sessão

A coluna e a direção ativas DEVEM persistir quando a tabela é atualizada por recarga, filtro ou mudança de dados, sendo reaplicadas às novas linhas. A ordenação NÃO DEVE ser persistida entre execuções da aplicação; ao reabrir, a tabela DEVE iniciar na ordem original.

#### Scenario: Ordenação mantida após atualização

- **WHEN** a tabela está ordenada por uma coluna e os dados são recarregados ou filtrados
- **THEN** as novas linhas DEVEM continuar exibidas segundo a coluna e a direção ativas

#### Scenario: Ordenação não persiste entre execuções

- **WHEN** o usuário fecha e reabre a aplicação
- **THEN** a tabela DEVE iniciar na ordem original, sem restaurar a coluna ou direção da sessão anterior

### Requirement: Escopo da ordenação

A ordenação DEVE afetar apenas a ordem de exibição das linhas na tabela de Fundamentos. NÃO DEVE alterar os dados armazenados, os cálculos, o filtro global de Fundamentos nem o conteúdo ou a ordem do CSV copiado pela ação de copiar dados.

#### Scenario: Dados e cálculos permanecem inalterados

- **WHEN** o usuário ordena a tabela
- **THEN** os dados fundamentalistas armazenados, os valores exibidos e o resultado do filtro global NÃO DEVEM ser alterados

#### Scenario: Cópia CSV mantém a ordem da watchlist

- **WHEN** o usuário copia os dados da tabela com uma ordenação aplicada
- **THEN** o CSV copiado DEVE manter a ordem da watchlist, e não a ordem visual ordenada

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
