# Tasks

## 0. Revisão e aprovação

- [ ] 0.1 Revisar `proposal.md`, `design.md` e as specs desta change com o mantenedor, confirmando snapshots imutáveis obrigatórios, histórico estrito, captura sob demanda, erro explícito para perfil desconhecido e pontuação composta como percentil composto; verificar que a aprovação está registrada antes de qualquer alteração de código
- [ ] 0.2 Confirmar que `GB_SIMPLE_V1` continua sendo o padrão e que nenhum resultado ou histórico absoluto será alterado; verificar que a decisão de aprovação não inclui implementação automática nesta etapa
- [ ] 0.3 Confirmar a revisão de persistência já reconciliada com `persistencia-motores-analiticos`: snapshots em `snapshot_analitico`, avaliações em `analise_resultado` (`tipo_analise='relativa'`, perfil `gb_relative_v1`) e reprodução por `snapshot_hash`

## 1. Fundação de perfis e configuração

- [ ] 1.1 Generalizar o registro de perfis fundamentalistas para descritores de perfil, preservando `gb_simple_v1` e `gb_complete_v1`; verificar com testes de normalização, resolução de store e regressão dos perfis existentes
- [ ] 1.2 Adicionar `gb_relative_v1` como perfil reconhecido, mantendo default `gb_simple_v1` e rejeitando valor presente desconhecido no módulo fundamentalista; verificar com testes de configuração ausente, vazia, válida e inválida e com atualização da documentação de configuração
- [ ] 1.3 Adicionar leitura validada do bloco opcional `fundamental_relative` com defaults versionados, rejeição de chaves/identificadores desconhecidos e registro dos parâmetros efetivos; verificar com testes de configuração válida e inválida e com documentação do bloco
- [ ] 1.4 Criar os módulos, modelos, versionamento e codec próprios do perfil relativo, persistidos pelo repositório de motores analíticos, sem reutilizar tipos de recomendação absoluta; verificar com testes de round-trip, histórico separado e payload inválido como ausência

## 2. Motor de percentis e metodologia

- [ ] 2.1 Implementar o catálogo versionado de indicadores, orientação maior/menor-melhor, pesos atômicos padrão de ações e FII de tijolo e validação de pesos; verificar com testes de soma dos blocos, indicador duplicado e configuração inválida
- [ ] 2.2 Implementar o cálculo de percentis com média de postos para empates, inversão de orientação e independência da ordem de entrada; verificar com testes de maior-melhor, menor-melhor, empates e permutação dos ativos
- [ ] 2.3 Implementar a winsorização configurável e as regras de validade e exclusão por indicador, incluindo P/L e P/FFO não positivos, ROE/ROIC negativos, DY sem cobertura, Graham Number impossível e dados ausentes; verificar com testes de outliers, negativos, nulos e motivos de exclusão
- [ ] 2.4 Implementar pontuação composta, cobertura, amostra mínima por indicador e consolidada, faixas de posição relativa e estados de dimensão/resultado; verificar com testes de cobertura parcial, amostra 9/10/19/20, faixas 0/10/40/75/90/100 e resultado inconclusivo
- [ ] 2.5 Implementar a confiança global pela pior dimensão com tetos de cobertura, amostra, atualidade e proveniência, garantindo que exclusão de indicador não eleve a confiança; verificar com testes específicos de monotonicidade, pior cobertura e confiança insuficiente
- [ ] 2.6 Registrar parâmetros efetivos e fingerprint em cada avaliação e testar reprodução determinística com os mesmos dados, snapshot e configuração; verificar que mudança de parâmetros não altera avaliações anteriores

## 3. Universos e snapshots

- [ ] 3.1 Implementar o modelo e a persistência imutável de snapshots de universo em `snapshot_analitico` pelo repositório de motores analíticos, com identificador/hash de conteúdo, tipo, versão e leitura para auditoria; verificar com testes de hash, imutabilidade, idempotência, novo hash em conteúdo diferente e ausência de expurgo automático
- [ ] 3.2 Preservar de forma retrocompatível o segmento e a classificação de FII na análise fundamentalista e no codec, usando fallback pelo rótulo existente quando necessário; verificar com testes de leitura de histórico antigo sem os novos campos e de novos registros com segmento
- [ ] 3.3 Implementar o catálogo de universos configuráveis, resolução de participação e filtros de classe, segmento e natureza econômica, incluindo `Fora do universo`, universos financeiro/não financeiro e ausência de mistura papel/tijolo/híbrido; verificar com testes de IBOV, IFIX, fora do universo, segmento insuficiente e classes sem comparação
- [ ] 3.4 Implementar a captura do universo com portas para composição, classificação, fundamentos e dados de mercado no escopo de todos os constituintes, reutilizando caches e registrando cobertura, fontes e limitações; verificar com testes de snapshot completo, falha parcial, indicador ausente e dados de mercado de pares
- [ ] 3.5 Integrar a captura sob demanda em background somente quando `gb_relative_v1` estiver ativo e faltar snapshot compatível, com progresso, cancelamento e limitação de composição corrente; verificar com testes de disparo, não disparo nos demais perfis, cancelamento e registro de proveniência histórica
- [ ] 3.6 Implementar a regra de composição histórica: usar somente snapshot compatível com a data de referência e retornar inconclusivo quando não houver snapshot histórico; verificar com testes de data passada sem snapshot, data da fonte divergente e separação entre captura corrente e avaliação histórica

## 4. Avaliação relativa de ações

- [ ] 4.1 Implementar o adaptador de ações do perfil relativo com os indicadores disponíveis, regras de validade, Graham Number, DY com cobertura, valor de mercado auxiliar e separação de instituições financeiras; verificar com testes de ação não financeira, banco/seguradora e indicadores ausentes ou inválidos
- [ ] 4.2 Implementar o motor de avaliação relativa de ações contra o snapshot do universo, incluindo pesos, cobertura, amostra, confiança, posição, exclusões e status; verificar com testes de ação dentro/fora do IBOV, amostra insuficiente, cobertura parcial, ordenação independente e reprodução
- [ ] 4.3 Validar o tratamento de bancos e seguradoras sem universo e indicadores regulatórios compatíveis; verificar que o resultado é inconclusivo e não usa métricas industriais como substitutas

## 5. Avaliação relativa de FIIs

- [ ] 5.1 Implementar o adaptador de FII de tijolo com segmento, vacância, cobertura por FFO, cap rate, escala/diversificação aproximada, liquidez, P/VP, P/FFO, NAV ajustado parcial e DY condicionado à cobertura; verificar com testes de FII de tijolo, NAV parcial, FFO negativo e DY sem cobertura
- [ ] 5.2 Implementar o motor relativo de FII de tijolo contra o snapshot do IFIX por segmento, com pesos, cobertura, amostra, confiança e limitações; verificar com testes de IFIX, segmento insuficiente, fallback permitido com limitação e reprovação de mistura de segmentos
- [ ] 5.3 Garantir que FII de papel, híbrido sem composição, FIAGRO, FIINFRA, ETF, BDR e classe desconhecida permaneçam inconclusivos ou fora do universo sem reutilizar critérios incompatíveis; verificar com testes de cada classe e de comparação indevida papel × tijolo

## 6. Apresentação e integração na interface

- [ ] 6.1 Generalizar o provedor de perfis e o despacho de resultado para os três perfis, sem fallback entre perfis e sem misturar históricos; verificar com testes de seleção de perfil/tipo, leitura de resultado e compatibilidade com perfis existentes
- [ ] 6.2 Adaptar a tabela de Fundamentos para exibir, no perfil relativo, `Qualidade Relativa`, `Preço Relativo` e `Confiança Relativa` no lugar de `Graham`/`Buffett`, com classificação, percentil, universo, estados sem ranking e `N/A`, e manter essas colunas relativas ocultas por padrão; verificar com testes de células, cabeçalhos, CSV, visibilidade padrão e regressão do perfil simplificado
- [ ] 6.3 Adaptar filtro, seleção de colunas e ordenação ao conjunto de colunas do perfil ativo, incluindo filtro por texto/confiança relativa e ordenação semântica com estados sem ranking ao final; verificar com testes de regras, seleção, empates, CSV e regressão do perfil absoluto
- [ ] 6.4 Adaptar o Mapa Mental e o detalhamento à seção relativa com Qualidade/Preço Relativos, universo, data, amostra, indicadores, percentis, pesos, cobertura, confiança, exclusões e limitações, sem Graham/Buffett nem recomendação absoluta; verificar com testes de árvore, conteúdo Markdown, cópia e histórico separado
- [ ] 6.5 Atualizar a orientação da sub-aba Fundamentos e a documentação para explicar o perfil relativo, seus rótulos, percentis, cobertura, confiança, universo e limitações, sem seletor nem identificador de perfil; verificar que os textos exibidos correspondem ao perfil ativo
- [ ] 6.6 Garantir que as colunas de resultado fundamentalista fiquem ocultas por padrão mesmo com conteúdo (`Graham`/`Buffett` no perfil absoluto e `Qualidade Relativa`/`Preço Relativo`/`Confiança Relativa` no perfil relativo), possam ser reexibidas pela seleção de colunas do diálogo `Filtrar Fundamentos` e preservem ajustes manuais; verificar com testes de visibilidade padrão, diálogo, reexibição, regra de coluna toda `N/A` e preservação de ajuste manual

## 7. Persistência, reprodução e integração

- [ ] 7.1 Persistir a avaliação relativa no repositório de motores analíticos (`analise_resultado`, `tipo_analise='relativa'`) com `snapshot_hash`, parâmetros efetivos, entradas, percentis, pesos, cobertura, amostra, confiança, exclusões e limitações; verificar auditoria, histórico append-only e recuperação por ticker/data
- [ ] 7.2 Implementar testes de reprodução histórica contra `snapshot_analitico` imutável e verificar que nova captura ou mudança da composição corrente não altera avaliações anteriores
- [ ] 7.3 Implementar testes de integração de ponta a ponta com snapshots sintéticos para ações e FIIs, cobrindo empates, negativos, nulos, outliers, amostra insuficiente, cobertura parcial, fora do universo, segmentos e ordem de entrada
- [ ] 7.4 Verificar em testes de regressão que nenhuma avaliação relativa altera resultados, históricos ou o conteúdo de Graham/Buffett no perfil simplificado (fora a ocultação padrão definida nesta change) e que o perfil simplificado continua padrão sem configuração
- [ ] 7.5 Executar os testes relacionados/impactados, `make lint` e `make complexity`, corrigindo falhas sem alterar escopo; verificar saída limpa antes de encerrar a implementação
- [ ] 7.6 (Manual, usuário) Executar a suíte completa ou quality gate apenas se desejar ou se a mudança for considerada ampla o suficiente; registrar o resultado sem torná-lo pré-requisito automático

## Workflow follow-up

- A implementação somente deve começar após a revisão e aprovação explícita desta change.
- Ao iniciar a implementação, usar o fluxo de apply da change; não implementar código durante a etapa de planejamento.
- Arquivar a change somente após a implementação aprovada e as verificações exigidas serem concluídas.
