# Proposal

**Estado de planejamento:** esta change é uma proposta e REQUER revisão e aprovação explícita antes de qualquer implementação.

**Persistência reconciliada pela Etapa 4:** esta change usa o repositório SQLite de motores analíticos (`persistencia-motores-analiticos`). Os snapshots de universo são persistidos como `snapshot_analitico` imutáveis endereçados por hash e as avaliações relativas em `analise_resultado` (`tipo_analise='relativa'`, perfil `gb_relative_v1`, versão, data, fingerprint, status e `snapshot_hash` com integridade referencial), sem store nem arquivo próprio de resultados.

## Why

O FlowScope já avalia ativos em termos absolutos por Graham e Buffett, mas não responde como um ativo se posiciona em relação aos seus pares de mercado. Um perfil relativo permite comparar ações e FIIs de tijolo dentro de universos compatíveis, sem transformar posição relativa em recomendação absoluta e sem expor avaliações históricas a viés de sobrevivência.

A entrega é necessária agora porque o mecanismo de perfis, o adaptador de métricas e os históricos separados já existem, mas o pipeline atual só analisa a watchlist e a B3 só fornece a composição corrente dos índices. O perfil relativo exige uma base própria de snapshots imutáveis de universo e um motor de percentis independente dos perfis absolutos.

## What Changes

- Adicionar o perfil opcional `GB_RELATIVE_V1`, selecionável apenas por `config.json` no campo `fundamental_profile` com valor normalizado `gb_relative_v1`; `GB_SIMPLE_V1` (`gb_simple_v1`) permanece o padrão e instalações existentes não mudam automaticamente.
- Rejeitar explicitamente valor presente e desconhecido de `fundamental_profile` no módulo fundamentalista, sem fallback silencioso para outro perfil; chave ausente ou vazia continua usando o padrão.
- Criar domínio, aplicação, adaptador, resultado e codec próprios do perfil relativo, persistidos pelo repositório de motores analíticos, sem reutilizar `Recomendacao`, `Filosofia` nem alterar critérios, resultados ou históricos de Graham/Buffett.
- Implementar universos configuráveis iniciais para ações (IBOV) e FIIs (IFIX), com compatibilidade de classe, segmento e natureza econômica, status explícito para ativo fora do universo e tratamento inconclusivo das classes sem indicadores comparáveis.
- Capturar snapshots imutáveis de composição e métricas dos constituintes em `snapshot_analitico`, com data de referência, fonte, versão da composição e hash; avaliações referenciam `snapshot_hash` e não podem ser alteradas por mudanças posteriores do índice.
- Implementar motor de percentis determinístico com orientação por indicador, tratamento de empates, winsorização configurável, regras de validade, exclusões registradas, cobertura separada da pontuação, amostra mínima por indicador e confiança global.
- Produzir Qualidade Relativa e Preço Relativo em escala 0 a 100 com faixas de posição relativa, cobertura, confiança, universo, data de referência, amostra e limitações, sem produzir `Oportunidade`, `Evitar` ou outra recomendação absoluta.
- Adaptar tabela de Fundamentos, filtro, ordenação, CSV, detalhamento e seção do Mapa Mental ao perfil ativo, usando rótulos relativos no perfil relativo e preservando a apresentação Graham/Buffett nos demais perfis, sem seletor de perfil na interface.
- Persistir avaliações relativas no histórico append-only do repositório de motores analíticos com parâmetros efetivos, indicadores, pesos, percentis, cobertura, confiança, exclusões e referência ao snapshot, permitindo reprodução histórica.
- Exigir revisão e aprovação desta proposta, do design e das specs antes de iniciar a implementação.

## Capabilities

### New Capabilities
- `avaliacao-fundamentalista-relativa`: perfil relativo versionado, configuração, independência dos perfis absolutos, metodologia de indicadores e pesos, percentis, cobertura, amostra, confiança, resultado, persistência e reprodução.
- `universo-comparacao-relativa`: definição de universos e segmentos, elegibilidade e compatibilidade, snapshots imutáveis de composição e métricas dos pares, proveniência histórica e status fora do universo.

### Modified Capabilities
- `analise-fundamentalista-simplificada`: registrar que o perfil simplificado permanece padrão e que seus critérios, resultados, exibição e histórico não são alterados pela existência do perfil relativo.
- `gui-interface`: tornar as colunas, orientação e detalhamento da avaliação fundamentalista dependentes do perfil ativo, com rótulos relativos no perfil relativo e sem seletor de perfil.
- `fundamental-table-filter`: adaptar o conjunto de colunas filtráveis e o texto comparado ao perfil ativo, incluindo as colunas relativas quando esse perfil estiver selecionado.
- `ordenar-fundamentos`: definir ordenação semântica das colunas relativas por percentil/posição e confiança, mantendo estados inconclusivos e ausentes ao final.
- `mapa-mental-ticker`: adaptar a seção determinística do Mapa Mental ao perfil ativo, exibindo Qualidade Relativa e Preço Relativo no lugar de Graham/Buffett quando o perfil relativo estiver selecionado.

## Impact

- Novo domínio, aplicação, infraestrutura e apresentação do perfil relativo, usando o repositório SQLite de motores analíticos; generalização do registro de perfis e do despacho de resultado.
- Novo subsistema de captura e persistência imutável de snapshots de universo em `snapshot_analitico`, com ingestão em background dos constituintes e dados de mercado no escopo do universo.
- Extração/preservação de segmento e subtipo de FII para classificação compatível.
- Adaptação da tabela de Fundamentos, filtro global, ordenação, CSV, orientação, detalhamento e Mapa Mental ao perfil ativo.
- Documentação de configuração, metodologia, limitações históricas e operação; testes unitários, de integração e de apresentação.
- Nenhuma migração automática de configuração, nenhum seletor de perfil na interface e nenhuma alteração nos resultados ou históricos dos perfis existentes.
