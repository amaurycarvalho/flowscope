# Tasks

## 0. Reavaliação obrigatória antes da implementação

- [ ] 0.1 Confirmar a revisão de persistência já reconciliada com `persistencia-motores-analiticos` (repositório SQLite `analise_resultado`, tipo `tecnica`, read-through por fingerprint), sem alterar critérios, fórmulas ou o cache de mercado

## 1. Configuração, perfis e contrato-base

- [ ] 1.1 Criar o leitor validado do bloco `technical_analysis` do `config.json` com defaults formais (`enabled=true`, `calculation_profile=standard_v1`), rejeição explícita de perfil presente inválido e estado desabilitado; verificar com testes de bloco ausente, válido, desabilitado, perfil desconhecido e JSON malformado
- [ ] 1.2 Criar o registro de perfis técnicos com `standard_v1`, parâmetros iniciais (SMA 20/50/200, RSI 14, MACD 12/26/9, ATR 14, volume médio 20), limiares, pesos e precedências, e constantes de `calculation_version` e `cache_schema_version`; verificar com testes de identidade, parâmetros e rejeição de perfil desconhecido
- [ ] 1.3 Criar os modelos do contrato de resultado (status, sinal consolidado, movimento predominante, secundários, indicadores, cobertura, limitações, versões, data de referência, fingerprint e cálculo), codec JSON round-trip e movimento extensível; verificar com testes de round-trip, campos obrigatórios, confiança qualitativa e inclusão de novo movimento sem mudança estrutural
- [ ] 1.4 Documentar a seção `technical_analysis`, o default formal, o perfil `standard_v1` e o erro de configuração em documentação do projeto; verificar que os trechos documentados correspondem ao leitor e aos testes

## 2. Motor de indicadores e dimensões

- [ ] 2.1 Implementar o modelo de série diária (data + OHLCV/volume) e os indicadores puros em `Decimal` com precisão/arredondamento documentados: SMA 20/50/200, RSI 14, MACD 12/26/9, ATR 14 e volume médio 20, cada um com mínimo próprio; verificar com testes de valores conhecidos, janela exata, dados insuficientes e ausência de `float`
- [ ] 2.2 Implementar as quatro dimensões (tendência, momentum, estrutura de preços, volatilidade e risco) com indicadores disponíveis, evidências, cobertura e estado `avaliada`/`parcial`/`indisponivel`; verificar com testes de série completa, série curta e dimensão sem pré-requisitos
- [ ] 2.3 Implementar os classificadores dos doze movimentos técnicos com pré-requisitos e predicados quantitativos reproduzíveis e não mutuamente exclusivos, incluindo divergências com critério objetivo e exaustão; verificar com testes de cada movimento, ausência de dados mínimos e coexistência de movimentos
- [ ] 2.4 Implementar a seleção do movimento predominante por precedência e o sinal consolidado por dimensões, pesos, precedência e conflitos explícitos, sem média aritmética simples, com evidências e confiança qualitativa; verificar com testes de conflitos, precedência, cobertura e `insufficient_data` que não vira `neutral`
- [ ] 2.5 Implementar a avaliação de ressalvas de FIIs (volume ausente/baixo, descontinuidade por proventos/rendimentos, histórico curto bloqueando longo prazo e ausência de recomendação individual); verificar com testes de FII sem volume, salto anômalo, histórico curto e linguagem não prescritiva
- [ ] 2.6 Documentar as fórmulas dos indicadores, requisitos mínimos, critérios e limiares dos movimentos e as regras de consolidação/conflito; verificar que a documentação cobre todos os movimentos e indicadores implementados
- [ ] 2.7 Adicionar testes de determinismo do motor (mesmas entradas/perfil/versão produzem resultado idêntico; ordem de entrada irrelevante quando aplicável; series vazia/degenerada; pontos inválidos ignorados); verificar repetição, permutação e casos-limite

## 3. Série real em cache e identidade

- [ ] 3.1 Implementar a porta de série de mercado e o provedor de infraestrutura que lê os CSVs diários reais do cache B3 até a data de referência, filtra o ticker, remove pontos inválidos e ordena por data, sem rede, amostragem ou interpolação; verificar com testes de cache com múltiplos dias, datas fora da referência, linha inválida e ausência de dados
- [ ] 3.2 Implementar o `input_fingerprint` canônico (SHA-256 dos pontos efetivamente usados + parâmetros + versões) e `data_as_of` do último ponto válido; verificar com testes de sensibilidade a correção retroativa, novo pregão, mudança de perfil/versão e data de referência distinta
- [ ] 3.3 Integrar o motor ao provedor de série como caso de uso de análise que devolve `insufficient_data` apenas sem ponto válido e resultado parcial com cobertura/limitações quando faltam pontos para indicadores longos; verificar com testes de 0, 1, poucos e muitos pontos reais
- [ ] 3.4 Verificar a independência da fonte: testes devem confirmar que alterações ou ausência do cache histórico de fundamentos não alteram a série nem o resultado técnico, e que o motor não importa módulos fundamentalistas

## 4. Cache persistente, serviço e concorrência

- [ ] 4.1 Implementar o adaptador/codec da análise técnica sobre o repositório SQLite de motores analíticos (`analise_resultado`, `tipo_analise='tecnica'`) e as portas de resultados/snapshots do domínio, com payload versionado, status e rejeição de versão incompatível; verificar com testes de round-trip, payload inválido como ausência, schema antigo e persistência entre instâncias
- [ ] 4.2 Mapear a chave lógica completa (ticker, tipo `tecnica`, perfil, versão de cálculo, schema, data de referência, fingerprint) para a identidade do repositório e selecionar o resultado válido mais recente compatível, sem reutilizar resultados incompatíveis e sem substituir resultado recente por antigo; verificar com testes de cache hit, miss, invalidação por fingerprint/perfil/versão e isolamento entre tickers
- [ ] 4.3 Integrar o serviço de read-through por fingerprint do repositório com lock de cálculo por identidade (single-flight), anexando resultado somente após sucesso e tratando falha sem registro parcial nem classificação inventada; verificar com testes de primeira solicitação, reutilização, divergência, falha de cálculo, falha de persistência, nova tentativa e solicitações concorrentes
- [ ] 4.4 Integrar o cálculo ao job de background da carga (sem cálculo na thread da UI) e expor leitura do resultado persistido pelo read-model do repositório para as superfícies; verificar com testes de que a leitura não recalcula nem valida fingerprint na renderização, que o resultado é reutilizado após reiniciar a aplicação e que o disparo ocorre apenas com a análise habilitada
- [ ] 4.5 Documentar o esquema no repositório (`analise_resultado`, tipo `tecnica`), a identidade lógica, a política de invalidação por fingerprint, a concorrência e a limitação de resultado desatualizado em `docs/misc/persistence.md`; verificar que a documentação descreve o comportamento testado

## 5. View-models e integração nas interfaces

- [ ] 5.1 Implementar o view-model compartilhado na aplicação a partir do resultado persistido para o texto do grid, o texto da evolução e o nó/folhas/Markdown do Mapa Mental, sem cálculo nem interpretação independente; verificar com testes de consistência entre as três saídas e de resultado `insufficient_data`/ausente/desabilitado
- [ ] 5.2 Adicionar a coluna `Análise técnica` imediatamente após `Buffett` em `_COLUNAS` e no montador de linhas, com resolução do texto pelo resultado persistido sem cálculo na renderização, `N/A` quando ausente/desabilitado e `Indisponível`/`N/A` para `insufficient_data`; verificar com testes de posição, conteúdo da célula, ocultação padrão das colunas de resultado, CSV e renderização sem cálculo
- [ ] 5.3 Implementar a ordenação semântica da coluna `Análise técnica` (`Desfavorável` a `Favorável`, com `Indisponível`/`N/A` ao final em ambas as direções e empates estáveis) e a compatibilidade com o filtro de texto existente; verificar com testes de ordenação crescente/decrescente, grupo não ordenável, empate, filtro pela coluna e CSV inalterado
- [ ] 5.4 Adicionar o painel de texto da análise técnica abaixo da figura em `Evolução > Fundamentos`, alimentado pelo view-model persistido em background e independente de período/amostragem, com classificação, movimento, descrição, evidências, secundários, ressalvas e data de referência; verificar com testes de view-model, estado ausente/insuficiente/desabilitado, ausência de cálculo/rede e um teste mínimo de wiring do painel
- [ ] 5.5 Adicionar o nó `Análise técnica` imediatamente após `Análise fundamentalista` no Mapa Mental (perfis completo e simplificado), com uma folha por movimento (predominante primeiro) contendo nome, descrição, racional/evidências, sinal, significado e confiança, e seção `## Análise técnica` no Markdown copiado; verificar com testes de árvore, ordem, conteúdo das folhas, estados sem resultado/`insufficient_data`/desabilitado, cópia e consistência com o grid/evolução
- [ ] 5.6 Atualizar a orientação da sub-aba Fundamentos e a mensagem de erro de configuração para explicar a análise técnica sem seletor/perfil visível; verificar com testes de texto/orientação e que nenhum controle de perfil aparece na interface
- [ ] 5.7 Garantir que `Graham`, `Buffett` e `Análise técnica` fiquem ocultas por padrão mesmo com conteúdo, possam ser reexibidas pela seleção de colunas do diálogo `Filtrar Fundamentos` e preservem ajustes manuais; verificar com testes de visibilidade padrão, reexibição, regra de coluna toda `N/A` e persistência de ajuste manual

## 6. Integração, regressão e verificação

- [ ] 6.1 Coordenar com a change `avaliacao-fundamentalista-relativa`: garantir que a inserção de `Análise técnica` após `Buffett` coexista com a substituição de colunas do perfil relativo e que filtro, ordenação e Mapa Mental permaneçam coerentes nos perfis simplificado, completo e relativo; verificar com testes de regressão dos três perfis
- [ ] 6.2 Adicionar testes arquiteturais de fronteira e de independência confirmando que os novos módulos respeitam `domain/application/infrastructure/presentation`, usam o repositório comum de motores analíticos, não importam fundamentos e não alteram resultados/históricos de Graham/Buffett; verificar execução dos testes de arquitetura e de regressão
- [ ] 6.3 Executar os testes relacionados/impactados pela mudança, `make lint` e `make complexity`, corrigindo falhas sem ampliar o escopo; verificar saída limpa antes de encerrar a implementação
- [ ] 6.4 (Manual, usuário) Executar a suíte completa (`make test`) ou o quality gate completo (`make quality-gate`) somente se desejar ou se considerar a mudança ampla; registrar o resultado sem torná-lo pré-requisito automático

## Workflow follow-up

- A implementação somente deve começar após revisão e aprovação explícita desta change.
- Ao iniciar a implementação, usar o fluxo de apply da change; não implementar código durante a etapa de planejamento.
- Arquivar a change somente após a implementação aprovada e as verificações exigidas serem concluídas.
