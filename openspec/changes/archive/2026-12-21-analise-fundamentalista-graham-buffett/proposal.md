# Proposal

## Why

O FlowScope já consolida dados fundamentalistas de ações, FIIs, ETFs e BDRs, mas não oferece uma avaliação explícita, determinística e auditável sob as filosofias de Benjamin Graham e Warren Buffett. O objetivo é avaliar cada ativo separadamente nessas duas filosofias, explicar por que determinada recomendação foi atribuída e expor o resultado na tabela de Fundamentos e no Mapa Mental, sem transformar ausência de dados em nota ou em aprovação implícita.

A base atual também impõe limites materiais: não há série histórica plurianual de demonstrações de ações, não há dados de crédito e contratos para FIIs de papel e tijolo, não há *look-through* de ETFs e os BDRs não têm fundamentos da empresa subjacente. Por isso a especificação deve distinguir critérios avaliados, não aplicáveis, sem dados, desatualizados e conflitantes, e permitir o resultado `Inconclusivo` em vez de fabricar precisão.

Além do motor fundamentalista principal, o projeto deve oferecer uma segunda modalidade independente — **Graham/Buffett Simplificados** — que utilize somente os indicadores efetivamente disponibilizados pelo pipeline atual e produza avaliações úteis para ações e FIIs de tijolo sem simular a profundidade do modelo principal. Nessa modalidade, pontuação, cobertura e confiança são conceitos distintos; aproximações e riscos essenciais pendentes são explícitos; e ausência de dado nunca é convertida em nota zero nem em aprovação implícita.

## What Changes

- Especificar um motor determinístico e versionado de avaliação fundamentalista com duas filosofias independentes: **Graham** e **Buffett**.
- Definir, para cada filosofia, dimensões independentes de **Qualidade** e **Preço** (escala 0–100), critérios, fórmulas, unidades, aplicabilidade, regras de bloqueio, matrizes de decisão e as cinco recomendações padronizadas: `Excelente oportunidade`, `Oportunidade`, `Aguardar preço`, `Evitar` e `Inconclusivo`.
- Definir critérios por classe e subtipo (`ACAO`, `BDR`, `ETF`, `FII` nos subtipos `Tijolo`, `Papel`, `Híbrido`, `FIAGRO`, `FIINFRA` e `Desconhecido`), com classificação setorial para ações, incluindo tratamento específico para instituições financeiras e seguradoras.
- Definir um modelo de dados estruturado e versionado para o resultado da avaliação, com rastreabilidade das entradas, fontes, versões, parâmetros, evidências, bloqueios, limitações e histórico append-only com a causa das mudanças de recomendação.
- Definir a entrada estruturada de avaliações qualitativas auxiliadas por IA, sem permitir que o LLM substitua o motor determinístico ou produza a recomendação final.
- Adicionar as colunas `Graham` e `Buffett` à tabela de Fundamentos imediatamente após `P / PT` e antes de `VP (VP/Cota)`, com ordenação semântica e filtragem pelas mesmas regras das demais colunas. As duas colunas DEVEM seguir as mesmas regras de visibilidade das demais: ficam ocultas por padrão quando todas as células exibidas forem `N/A`, podem ser reexibidas manualmente pelo diálogo de filtro e continuam presentes no CSV completo.
- Adicionar ao Mapa Mental a seção determinística `## Análise fundamentalista`, com dois núcleos independentes, disponível inclusive sem mapa gerado por IA, preservando a separação entre fatos determinísticos, evidências e inferências.
- Não alterar a classificação existente de tipo/subtipo como requisito desta mudança; a composição predominante de FIAGROs e a classificação setorial detalhada entram como dados e critérios da nova capacidade.
- Adicionar a modalidade independente **Graham/Buffett Simplificados**, com motor, configuração de pesos/limiares, adaptador de entrada, modelo de resultado, codec e histórico próprios, sem modificar critérios, pesos, limiares, resultados ou histórico do motor fundamentalista principal.
- Definir no perfil simplificado: critérios atômicos e pesos versionados por filosofia/classe; cobertura, confiança em quatro faixas (`>=80%` alta, `60–79%` média, `40–59%` baixa, `<40%` insuficiente) e tetos determinísticos por limitações; riscos essenciais por classe; regras de pontuação, matrizes de decisão e precedência próprias.
- Definir o escopo do perfil simplificado: ações não financeiras e FIIs de tijolo com avaliação parcial; BDRs, bancos/seguradoras, FIIs de papel/híbridos, FIAGROs, FIINFRAs, ETFs e ativos de classe desconhecida permanecem `Inconclusivo` enquanto faltarem indicadores essenciais de risco ou setoriais.
- Explicitar aproximações e limitações no perfil simplificado, incluindo `LPA / 0,12` como proxy de capitalização configurável e versionada, condição operacional corrente, cobertura de DY pelo lucro corrente, referência de ROIC em 12% e NAV ajustado parcial apenas com vacância.
- Exibir a modalidade simplificada como padrão das colunas `Graham` e `Buffett` e da seção do Mapa Mental, formatando recomendações conclusivas como `Recomendação · confiança <nível>` e inconclusivas com motivo curto, preservando `N/A` sem avaliação; a escolha do perfil é um parâmetro interno da aplicação (`config.json`), não exibida ao usuário final, e os históricos permanecem separados.
- Não implementar nesta modalidade ranking relativo de IBOV, IFIX ou outros índices; essa funcionalidade permanece proposta independente.
- Não iniciar a implementação do motor nesta etapa: a mudança entrega especificação funcional, matemática e técnica, inventário de lacunas e plano incremental faseado.

## Capabilities

### New Capabilities

- `analise-fundamentalista`: motor determinístico Graham/Buffett, dimensões Qualidade e Preço, critérios por classe e subtipo, matrizes de decisão, regras de bloqueio, recomendações, tratamento de dados ausentes, normalização, versionamento, resultado auditável, histórico e entrada estruturada de avaliações qualitativas.
- `analise-fundamentalista-simplificada`: modalidade independente versionada, com perfil interno próprio, critérios atômicos e pesos para ações não financeiras e FIIs de tijolo, tratamento de riscos essenciais e aproximações explícitas, confiança independente da pontuação, regras de recomendação e persistência/auditoria separadas do motor principal.

### Modified Capabilities

- `gui-interface`: a tabela fundamentalista exibe as colunas `Graham` e `Buffett` entre `P / PT` e `VP (VP/Cota)`, alinhadas à esquerda, com a recomendação acompanhada de confiança ou motivo curto de inconclusão; a orientação e o detalhamento descrevem o resultado sem exibir o identificador ou seletor do perfil, cuja escolha fica em `config.json`.
- `fundamental-table-filter`: o filtro global passa a operar sobre 36 colunas, incluindo `Graham` e `Buffett`, comparando pelo texto exibido completo (inclusive confiança/motivo), e a seleção de colunas visíveis inclui ambas com o mesmo padrão automático de ocultação para colunas inteiramente `N/A`.
- `ordenar-fundamentos`: a ordenação por `Graham` e `Buffett` usa ordem semântica da recomendação, com desempate por confiança, mantendo `Inconclusivo` e `N/A` ao final em ambas as direções.
- `mapa-mental-ticker`: o Mapa Mental passa a compor uma seção determinística de avaliação fundamentalista com dois núcleos independentes, confiança, cobertura, evidências, bloqueios, aproximações, pendências essenciais, limitações e evolução histórica do perfil configurado internamente, disponível sem IA, sem exibir identificador/seletor de perfil e sem alterar o mapa gerado por IA.

## Impact

- **Domínio:** novo contexto de análise fundamentalista com modelos de avaliação, critérios, pontuações, bloqueios, evidências, recomendação e histórico; o motor reutiliza dados normalizados existentes sem acoplar regras de Graham/Buffett ao domínio de FII.
- **Aplicação:** orquestração da avaliação por ticker, portas de dados/normalização, persistência, avaliações qualitativas e view-models para tabela e Mapa Mental.
- **Infraestrutura:** adaptação dos dados já obtidos (Fundamentus, B3, CVM, histórico fundamental) e criação de store versionado separado do cache histórico de fundamentos; fontes ausentes ficam como lacunas explícitas, sem novas dependências obrigatórias nesta etapa.
- **Apresentação:** duas novas colunas na tabela, alteração de ordenação/filtro/visibilidade e nova seção no Mapa Mental. O CSV da tabela continua completo e independente da visibilidade das colunas.
- **Compatibilidade:** preservar colunas, textos, filtros, ordenação, Mapa Mental e fluxos offline/cache existentes; sem mudanças de esquema do cache de mapas mentais gerados por IA.
- **Testes e documentação:** casos de referência por classe, testes de determinismo, matrizes, bloqueios, dados ausentes, normalização, histórico, tabela, filtro, ordenação, Mapa Mental e atualização da orientação/documentação da tabela; `make lint`, `make complexity` e testes impactados quando da implementação, com suíte completa apenas mediante autorização explícita.
- **Modalidade simplificada:** adaptador de entrada isolado para evitar alterar o pacote consumido pelo motor principal (em especial `ffo_12m` e o bloqueio de distribuição); store/codec próprios em namespace por perfil; testes obrigatórios de dados ausentes, aproximações, cobertura/confiança, classes inconclusivas, FIIs de tijolo, instituições financeiras, BDRs e preservação de resultados do motor principal; documentação da modalidade e da parametrização em `config.json`.
