# Proposal

**Persistência reconciliada pela Etapa 4:** esta change usa o repositório SQLite de motores analíticos (`persistencia-motores-analiticos`), com o resultado técnico persistido em `analise_resultado` (`tipo_analise='tecnica'`, perfil, versão de cálculo, data de referência, fingerprint, status e payload versionado), sem store próprio nem arquivo de resultados. A leitura/read-through e a invalidação por fingerprint ficam no repositório e no serviço de background; snapshots analíticos não são usados pela análise técnica.

## Why

O FlowScope já reúne fundamentos, evolução histórica e um mapa mental determinístico do ticker, mas não responde como o ativo se comporta tecnicamente no mercado de forma reproduzível e auditável. A análise técnica precisa existir como dimensão independente, alimentada pela série real já disponível no cache de mercado, sem se confundir com Graham/Buffett nem depender de IA ou de aquisição nova de dados.

## What Changes

- Criar o motor `TechnicalAnalysisEngine` no domínio, puro e determinístico, com quatro dimensões (tendência, momentum, estrutura de preços, volatilidade e risco) e indicadores SMA 20/50/200, RSI 14, MACD 12/26/9, ATR 14 e volume médio 20, cada um com seus próprios requisitos mínimos de dados.
- Calcular sempre a partir da série real de cotações em cache (OHLCV diário da B3) disponível até a data de referência, sem exigir janela mínima global, sem backfill, sem ampliação de aquisição e sem interpolar ou inventar pontos; quando não houver nenhum dado utilizável, retornar `insufficient_data`.
- Classificar movimentos técnicos por regras quantitativas versionadas e não mutuamente exclusivas (tendência de alta/baixa, lateralização, rompimentos, pullback, correção, reversão, exaustão, divergências), distinguindo movimento predominante, movimentos secundários e sinal consolidado em cinco categorias (`favorable`, `moderately_favorable`, `neutral`, `moderately_unfavorable`, `unfavorable`) sem média aritmética simples.
- Adicionar configuração exclusiva em `config.json` no bloco `technical_analysis` (`enabled` e `calculation_profile`), sem seletor na interface, com validação estrita e erro explícito para perfil inválido.
- Separar identidades de versionamento: perfil de cálculo (`standard_v1`), versão de cálculo controlada pelo código, versão do schema de cache e fingerprint canônico das entradas efetivamente usadas.
- Persistir o resultado estruturado no repositório SQLite de motores analíticos com chave lógica por ticker, tipo `tecnica`, perfil, versão de cálculo, versão de schema, data de referência e fingerprint, escrita transacional/append-only, proteção contra cálculo redundante concorrente e invalidação por mudança de dados.
- Exibir a coluna `Análise técnica` imediatamente após `Buffett` no grid de Fundamentos, com apenas a classificação consolidada, sem cálculo na renderização.
- Exibir o resultado textual da análise técnica abaixo da figura da sub-aba `Evolução > Fundamentos`, com classificação, movimento predominante, descrição, evidências, movimentos secundários, ressalvas e data de referência.
- Adicionar o nó `Análise técnica` imediatamente após `Análise fundamentalista` no Mapa Mental, com uma folha por movimento técnico relevante contendo nome, descrição, racional, sinal, significado e confiança.
- Manter a análise técnica independente dos perfis Graham e Buffett e dos históricos fundamentalistas, sem combinar indicadores técnicos com scores fundamentalistas nesta entrega.
- Considerar explicitamente as particularidades de FIIs: baixa liquidez, descontinuidades por rendimentos, ausência de volume e ausência de histórico suficiente, sem transformar a análise em recomendação de compra ou venda.

## Capabilities

### New Capabilities
- `analise-tecnica-ativos`: motor determinístico de análise técnica, configuração e versionamento, contrato de dados, persistência/read-through no repositório de motores analíticos e validação de independência em relação à análise fundamentalista.

### Modified Capabilities
- `gui-interface`: incluir a coluna `Análise técnica` após `Buffett` e o estado de apresentação associado na tabela de Fundamentos.
- `fundamental-evolution-panel`: apresentar o resultado textual da análise técnica abaixo da figura da sub-aba `Evolução > Fundamentos`.
- `fundamental-table-filter`: incluir a coluna `Análise técnica` nas colunas filtráveis e na seleção de colunas.
- `ordenar-fundamentos`: definir a ordenação semântica da coluna `Análise técnica`, mantendo `insufficient_data` e `N/A` ao final.
- `mapa-mental-ticker`: incluir o nó `Análise técnica` após `Análise fundamentalista`, suas folhas por movimento e a seção correspondente no Markdown copiado.

## Impact

- Novo domínio, aplicação e codec próprios de análise técnica, persistidos pelo repositório SQLite de motores analíticos; nenhuma alteração nos cálculos ou históricos de Graham/Buffett.
- Leitura da série diária de mercado já disponível no cache da B3, sem nova fonte nem serviço externo.
- Nova seção `technical_analysis` no `config.json` e validação no carregamento.
- Integração de leitura nos três pontos de apresentação (grid, evolução e mapa mental), todos consumindo o mesmo resultado persistido.
- Novos testes de domínio, aplicação, persistência, concorrência, configuração e apresentação, respeitando o orçamento de testes de UI.
- Coordenação de ordem de colunas e deltas de spec com a change `avaliacao-fundamentalista-relativa` na mesma branch.
