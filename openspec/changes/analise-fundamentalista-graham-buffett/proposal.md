# Proposal

## Why

O FlowScope já consolida dados fundamentalistas de ações, FIIs, ETFs e BDRs, mas não oferece uma avaliação explícita, determinística e auditável sob as filosofias de Benjamin Graham e Warren Buffett. O objetivo é avaliar cada ativo separadamente nessas duas filosofias, explicar por que determinada recomendação foi atribuída e expor o resultado na tabela de Fundamentos e no Mapa Mental, sem transformar ausência de dados em nota ou em aprovação implícita.

A base atual também impõe limites materiais: não há série histórica plurianual de demonstrações de ações, não há dados de crédito e contratos para FIIs de papel e tijolo, não há *look-through* de ETFs e os BDRs não têm fundamentos da empresa subjacente. Por isso a especificação deve distinguir critérios avaliados, não aplicáveis, sem dados, desatualizados e conflitantes, e permitir o resultado `Inconclusivo` em vez de fabricar precisão.

## What Changes

- Especificar um motor determinístico e versionado de avaliação fundamentalista com duas filosofias independentes: **Graham** e **Buffett**.
- Definir, para cada filosofia, dimensões independentes de **Qualidade** e **Preço** (escala 0–100), critérios, fórmulas, unidades, aplicabilidade, regras de bloqueio, matrizes de decisão e as cinco recomendações padronizadas: `Excelente oportunidade`, `Oportunidade`, `Aguardar preço`, `Evitar` e `Inconclusivo`.
- Definir critérios por classe e subtipo (`ACAO`, `BDR`, `ETF`, `FII` nos subtipos `Tijolo`, `Papel`, `Híbrido`, `FIAGRO`, `FIINFRA` e `Desconhecido`), com classificação setorial para ações, incluindo tratamento específico para instituições financeiras e seguradoras.
- Definir um modelo de dados estruturado e versionado para o resultado da avaliação, com rastreabilidade das entradas, fontes, versões, parâmetros, evidências, bloqueios, limitações e histórico append-only com a causa das mudanças de recomendação.
- Definir a entrada estruturada de avaliações qualitativas auxiliadas por IA, sem permitir que o LLM substitua o motor determinístico ou produza a recomendação final.
- Adicionar as colunas `Graham` e `Buffett` à tabela de Fundamentos imediatamente após `P / PT` e antes de `VP (VP/Cota)`, com ordenação semântica e filtragem pelas mesmas regras das demais colunas. As duas colunas DEVEM seguir as mesmas regras de visibilidade das demais: ficam ocultas por padrão quando todas as células exibidas forem `N/A`, podem ser reexibidas manualmente pelo diálogo de filtro e continuam presentes no CSV completo.
- Adicionar ao Mapa Mental a seção determinística `## Avaliação fundamentalista — Graham & Buffett`, com dois núcleos independentes, disponível inclusive sem mapa gerado por IA, preservando a separação entre fatos determinísticos, evidências e inferências.
- Não alterar a classificação existente de tipo/subtipo como requisito desta mudança; a composição predominante de FIAGROs e a classificação setorial detalhada entram como dados e critérios da nova capacidade.
- Não iniciar a implementação do motor nesta etapa: a mudança entrega especificação funcional, matemática e técnica, inventário de lacunas e plano incremental faseado.

## Capabilities

### New Capabilities

- `analise-fundamentalista`: motor determinístico Graham/Buffett, dimensões Qualidade e Preço, critérios por classe e subtipo, matrizes de decisão, regras de bloqueio, recomendações, tratamento de dados ausentes, normalização, versionamento, resultado auditável, histórico e entrada estruturada de avaliações qualitativas.

### Modified Capabilities

- `gui-interface`: a tabela fundamentalista passa a incluir as colunas `Graham` e `Buffett` entre `P / PT` e `VP (VP/Cota)`, alinhadas à esquerda como recomendações textuais, com orientação atualizada e preservação das demais colunas e da cópia CSV completa.
- `fundamental-table-filter`: o filtro global passa a operar sobre 36 colunas, incluindo `Graham` e `Buffett`, e a seleção de colunas visíveis inclui ambas com o mesmo padrão automático de ocultação para colunas inteiramente `N/A`.
- `ordenar-fundamentos`: a ordenação por `Graham` e `Buffett` usa ordem semântica das recomendações, mantendo `N/A` ao final e a estabilidade em empates.
- `mapa-mental-ticker`: o Mapa Mental passa a compor uma seção determinística de avaliação fundamentalista, com dois núcleos independentes, evidências, bloqueios, cobertura, limitações e evolução histórica, disponível sem IA e sem alterar o mapa gerado por IA.

## Impact

- **Domínio:** novo contexto de análise fundamentalista com modelos de avaliação, critérios, pontuações, bloqueios, evidências, recomendação e histórico; o motor reutiliza dados normalizados existentes sem acoplar regras de Graham/Buffett ao domínio de FII.
- **Aplicação:** orquestração da avaliação por ticker, portas de dados/normalização, persistência, avaliações qualitativas e view-models para tabela e Mapa Mental.
- **Infraestrutura:** adaptação dos dados já obtidos (Fundamentus, B3, CVM, histórico fundamental) e criação de store versionado separado do cache histórico de fundamentos; fontes ausentes ficam como lacunas explícitas, sem novas dependências obrigatórias nesta etapa.
- **Apresentação:** duas novas colunas na tabela, alteração de ordenação/filtro/visibilidade e nova seção no Mapa Mental. O CSV da tabela continua completo e independente da visibilidade das colunas.
- **Compatibilidade:** preservar colunas, textos, filtros, ordenação, Mapa Mental e fluxos offline/cache existentes; sem mudanças de esquema do cache de mapas mentais gerados por IA.
- **Testes e documentação:** casos de referência por classe, testes de determinismo, matrizes, bloqueios, dados ausentes, normalização, histórico, tabela, filtro, ordenação, Mapa Mental e atualização da orientação/documentação da tabela; `make lint`, `make complexity` e testes impactados quando da implementação, com suíte completa apenas mediante autorização explícita.
