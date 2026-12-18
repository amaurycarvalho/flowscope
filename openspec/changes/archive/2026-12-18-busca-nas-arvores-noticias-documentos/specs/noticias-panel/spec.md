# Spec Delta

## ADDED Requirements

### Requirement: Filtro de busca na árvore de notícias

A sub-aba "Notícias" DEVE filtrar a árvore sob demanda quando a busca for acionada, considerando o rótulo de cada nó e folha, o resumo curto, o resumo longo e o texto extraído já disponível no cache local de notícias. Folhas correspondentes DEVEM permanecer visíveis com seus ancestrais como caminho; rótulo de agrupamento correspondente DEVE manter a subárvore. A busca NÃO DEVE baixar, resolver vínculo nem extrair texto; esvaziar o campo DEVE limpar o filtro.

#### Scenario: Correspondência no rótulo da folha
- **WHEN** a consulta corresponde ao título exibido de uma notícia
- **THEN** a notícia e os nós ancestrais necessários DEVEM ser exibidos, e as demais folhas NÃO correspondentes DEVEM ficar ocultas

#### Scenario: Correspondência no resumo curto
- **WHEN** a consulta corresponde apenas ao `short_summary` de uma notícia
- **THEN** a notícia DEVE ser exibida com seus ancestrais

#### Scenario: Correspondência no resumo longo
- **WHEN** a consulta corresponde apenas ao `long_summary` de uma notícia
- **THEN** a notícia DEVE ser exibida com seus ancestrais

#### Scenario: Correspondência no texto extraído em cache
- **WHEN** a consulta corresponde apenas ao texto extraído persistido no cache de textos de uma notícia
- **THEN** a notícia DEVE ser exibida com seus ancestrais

#### Scenario: Texto extraído ausente não é gerado pela busca
- **WHEN** uma notícia não possui texto extraído em cache e o rótulo e os resumos não correspondem à consulta
- **THEN** o sistema NÃO DEVE extrair nem baixar o texto durante a busca e a notícia NÃO DEVE ser exibida por esse critério

#### Scenario: Rótulo de agrupamento corresponde
- **WHEN** a consulta corresponde ao rótulo de uma categoria, ano, mês ou tipo da árvore
- **THEN** o agrupamento correspondente e seus descendentes DEVEM permanecer visíveis

#### Scenario: Sem resultados
- **WHEN** nenhum nó, folha, resumo ou texto em cache corresponde à consulta
- **THEN** o sistema DEVE informar que não há resultados e NÃO DEVE exibir folhas não correspondentes

#### Scenario: Esvaziar campo restaura a árvore completa
- **WHEN** o filtro está aplicado e o usuário apaga todo o conteúdo do campo de busca
- **THEN** a árvore completa DEVE ser restaurada, com os nós e a expansão anteriores à filtragem

#### Scenario: Seleção preservada ou limpa
- **WHEN** o filtro é aplicado e a notícia selecionada continua visível
- **THEN** a seleção e a pré-visualização DEVEM ser preservadas; se ela ficar oculta, a seleção e a pré-visualização DEVEM ser limpas

#### Scenario: Busca em segundo plano
- **WHEN** a busca percorre os textos em cache de muitas notícias
- **THEN** a leitura e o casamento DEVEM ocorrer fora da thread do Tk, a interface DEVE permanecer responsiva e um resultado de busca obsoleta NÃO DEVE sobrescrever o filtro mais recente

#### Scenario: Atualização ou nova carga descarta filtro obsoleto
- **WHEN** a árvore é remontada após atualização ou recarga de notícias enquanto uma busca está em andamento
- **THEN** o resultado da busca anterior NÃO DEVE ser aplicado à nova árvore
