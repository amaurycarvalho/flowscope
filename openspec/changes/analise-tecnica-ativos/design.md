# Design

## Context

Ver `proposal.md` para motivação e escopo, e as specs da change para o comportamento exigido. O estado atual que condiciona o desenho é:

- Não existe motor de indicadores técnicos no projeto. O domínio usa `Decimal` em todo lugar; `domain/` não importa `application`, `infrastructure` ou `presentation`; `presentation` só fala com `application`, salvo allowlist de composição.
- O cache de mercado diário fica em `~/.cache/flowscope/YYYY-MM-DD.csv`, com colunas `MinPric`, `MaxPric`, `TradAvrgPric`, `LastPric`, `TradQty`, `FinInstrmQty` e `NtlFinVol`, parseado por `infrastructure/b3/parser.py` para `TradeDay`. Os arquivos são baixados por data e contêm todos os ativos do pregão. A carga principal usa datas amostradas; o cache pode ter mais ou menos pregões reais.
- O cache histórico de fundamentos (`fundamentos/<TICKER>.json`) tem retenção de 365 dias, observações esparsas e schema próprio; não é fonte adequada nem deve ser acoplado à análise técnica.
- A persistência existente usa arquivos JSON/JSONL sob o diretório do `CacheManager`, com escrita atômica via `_atomic_write_bytes` e locks por arquivo em processo (`infrastructure/fundamental/rating_store.py`, `infrastructure/fii/fundamental_history_store.py`).
- A tabela de Fundamentos monta linhas posicionais a partir de `_COLUNAS` em `application/fundamental/linhas.py`; ordenação (`ordenacao.py`), filtro (`filtros.py`), seleção de colunas (`colunas.py`) e CSV derivam dessa lista. A tabela é `ttk.Treeview`, sem cor por célula (tags coloririam a linha inteira).
- O painel de evolução (`presentation/gui/charts/fundamental_evolution_panel.py`) é uma figura de small multiples embutida em um frame Tk, atualizada em `app_actions.py:226` com leitura do cache histórico em background.
- O Mapa Mental recebe a seção determinística por `presentation/gui/charts/mapa_mental_carregamento.py`, que chama os construtores de `application/fundamental/mapa_mental.py` (perfil completo) e `application/fundamental_simplificado/mapa_mental.py` (simplificado); o Markdown copiado é composto pelas mesmas funções.
- `config.json` é lido por módulos distintos (`presentation/gui/app.py` para preferências, `infrastructure/referencia.py` para data de referência, `infrastructure/feature_flags.py` para flags pontuadas, `infrastructure/llm/config.py` para LLM). Não há validação centralizada de perfil técnico.
- A change `avaliacao-fundamentalista-relativa` está ativa na mesma branch e também altera colunas, filtro, ordenação e Mapa Mental.

## Reavaliação obrigatória de persistência

Esta change DEVE ser reavaliada e adaptada à arquitetura central de persistência em SQLite (a ser proposta em change própria) antes de qualquer implementação. Em particular, a persistência em JSONL sob `~/.cache/flowscope/technical-analysis/`, a alternativa de SQLite descartada na seção 7, a localização dos dados, o schema/versionamento, a migração, a retenção, a concorrência e a relação com o cache de mercado precisam ser reconciliados com a fundação central de persistência. A seção 7 permanece provisória até essa revisão aprovada.

## Goals / Non-Goals

**Goals:**

- Motor puro, determinístico e explicável em domínio próprio, sem acoplamento com fundamentos ou UI.
- Resultado para qualquer série não vazia de pontos reais em cache, com degradação explícita por cobertura de histórico.
- Contrato estruturado versionado e cache persistente que é a única fonte das três apresentações.
- Configuração estrita por `config.json`, sem seletor de perfil na GUI.
- Integração mínima e simétrica nas três superfícies, sem cálculo na apresentação.

**Non-Goals:**

- Completar/baixar histórico automaticamente, exigir janela fixa ou interpolar pontos.
- Ajustar preços por proventos na v1; a série é bruta e descontinuidades são sinalizadas.
- Recalculo incremental; a v1 recalcula do zero a partir da série efetiva.
- Combinação/síntese entre análise técnica e fundamentalista.
- Novos gráficos de indicadores técnicos na sub-aba de evolução.
- Seletor de perfil, editor de parâmetros ou cálculo sob demanda na thread da UI.
- Alterar motores, stores, resultados ou históricos de Graham/Buffett.

## Decisions

### 1. Módulos e fronteiras próprios

Criar `domain/analise_tecnica`, `application/analise_tecnica` e `infrastructure/analise_tecnica`, sem imports de `domain/fundamental*` ou `application/fundamental*`.

- `domain/analise_tecnica`: modelos do resultado, perfis/parâmetros versionados, cálculo puro de indicadores, classificadores de movimento, consolidação de sinal, templates de texto determinísticos e codec de domínio.
- `application/analise_tecnica`: montagem da série a partir de porta de mercado, serviço de cache/read-through, fingerprints, view-models para grid/evolução/mapa mental e orquestração em background.
- `infrastructure/analise_tecnica`: leitura da série diária real do cache B3, store JSONL persistente, leitura de configuração e adaptador concreto de eventos/gaps de proventos quando aplicável.

Alternativa descartada: colocar indicadores/cálculos em `application/fundamental` ou na apresentação. Isso violaria `layer-boundaries` e misturaria duas dimensões independentes. Alternativa descartada: reutilizar o store histórico de fundamentos; ele tem retenção, schema e propósito diferentes e não possui OHLCV contínuo.

### 2. Série real em cache, sem janela mínima global

A fonte é a série diária de mercado em cache da B3, filtrada por `data <= data de referência`, ordenada por data, sem duplicatas e apenas com pontos válidos (preço > 0, datas válidas). Os campos usados são OHLCV/turnover disponíveis (`MinPric`, `MaxPric`, `LastPric`, `TradQty`, `FinInstrmQty`, `NtlFinVol`; `TradAvrgPric` se necessário). A amostragem do painel de evolução não se aplica.

- A montagem lê os arquivos diários do cache, extrai apenas as linhas do ticker e não faz rede.
- Se houver 0 pontos válidos: `status = insufficient_data`, sem movimentos nem sinal consolidado. Com 1 ponto válido: não há movimento suficiente; o resultado existe com `insufficient_data` para dimensões/movimentos que dependem de mínimo próprio, declarando a cobertura. Com ≥ 2 pontos: dimensões e movimentos são avaliados pelos próprios pré-requisitos.
- Cada indicador tem mínimo próprio (SMA 20/50/200, RSI 14, MACD 12/26/9, ATR 14, volume médio 20). Indicadores indisponíveis não são produzidos nem usados; o resultado lista a cobertura e a limitação.
- `data_as_of` é a data do último ponto válido efetivamente usado.

Alternativa descartada: exigir 200 pregões antes de produzir qualquer resultado. Isso bloquearia a funcionalidade com o cache típico e contraria o escopo. Alternativa descartada: baixar histórico no cálculo; contraria o princípio de não introduzir aquisição nova e a independência do fluxo de carga.

### 3. Determinismo numérico e regras versionadas

Todo cálculo no domínio usa `Decimal` (sem `float`), com precisão e arredondamento documentados (`ROUND_HALF_EVEN`, quantização em pontos definidos) e operações independentes de ordem quando aplicável. EMA/RSI/ATR usam sementes e fórmulas explícitas documentadas no módulo de indicadores.

- Perfil `standard_v1` registra parâmetros (períodos, limiares, pesos, regras de precedência) em estrutura versionada; alterar parâmetros ou regras que mudem resultado exige nova identidade/versão do perfil.
- `CALCULATION_VERSION` (ex.: `"1.0.0"`) é constante de código e sobe quando a matemática, classificação, interpretação ou templates mudam o resultado.
- `CACHE_SCHEMA_VERSION` (ex.: `1`) sobe em mudança incompatível do registro persistido.
- Regras de indicadores, limiares de movimento, pesos, precedência e resolução de conflitos são documentadas no próprio domínio e no README/docs da implementação.

Alternativa descartada: usar `float` de bibliotecas numéricas. Introduz variação de plataforma e dificulta reprodução exata. Alternativa descartada: escolher parâmetros em tempo de execução; impede determinismo e auditoria.

### 4. Dimensões, movimentos e sinal consolidado

Cada dimensão (tendência, momentum, estrutura de preços, volatilidade/risco) é avaliada separadamente em um objeto de avaliação com indicadores disponíveis, evidências, cobertura e estado (`avaliada`, `parcial`, `indisponivel`).

- Cada movimento técnico é um classificador independente com pré-requisitos próprios e predicados quantitativos; classificações não são mutuamente exclusivas. O resultado guarda quantas/quais evidências cada movimento usou.
- O movimento predominante segue uma ordem de precedência explícita do perfil (por exemplo, reversão/rompimento qualificado antes de tendência, tendência antes de correção/pullback, exaustão/divergência como condições adicionais). Os demais movimentos identificados entram como secundários.
- O sinal consolidado não é média aritmética. A consolidação parte de evidências por dimensão, aplica pesos e regras de precedência do perfil, trata conflitos explicitamente (por exemplo, tendência favorável com momentum desfavorável reduz a classificação em função do peso/regra vigente) e registra a justificativa. `insufficient_data` nunca é convertido em `neutral`.
- Sinais de movimento usam vocabulário fechado: `favorable`, `attention`, `neutral`, `unfavorable`, `insufficient_data`. O sinal consolidado usa as cinco categorias da spec mais `insufficient_data`.
- Confiança (`alta`, `media`, `baixa`, `insuficiente`) é qualitativa, derivada de cobertura de dimensões/indicadores, quantidade de pontos disponíveis, consistência das evidências e limitações (liquidez/volume, descontinuidades). Não é probabilidade.

Alternativa descartada: pontuação única somando indicadores; não trata conflitos nem dimensões independentes. Alternativa descartada: LLM para interpretar; viola determinismo e a restrição explícita.

### 5. Configuração e validação estrita

Adicionar ao `config.json` o bloco `technical_analysis`:

```json
{
  "technical_analysis": {
    "enabled": true,
    "calculation_profile": "standard_v1"
  }
}
```

- Default formal quando o bloco estiver ausente: `enabled = true`, `calculation_profile = "standard_v1"` (comportamento documentado e testado; a funcionalidade nasce disponível e pode ser desligada).
- `enabled = false`: não calcula, não persiste novo resultado e remove as apresentações técnicas (coluna some pela regra de coluna toda `N/A`; nó não aparece; texto da evolução informa ausência/desabilitação).
- `enabled = true` e `calculation_profile` presente e desconhecido/inválido: erro explícito de configuração, sem fallback silencioso; a análise técnica fica indisponível na sessão com mensagem clara (log e superfície), sem derrubar funções não relacionadas do app.
- Sem seletor/edição de perfil na GUI e sem segunda fonte de configuração.

Alternativa descartada: reutilizar `normalizar_perfil` (fallback silencioso). Viola o requisito de erro explícito. Alternativa descartada: falhar a inicialização inteira por perfil técnico inválido; prejudicaria abas independentes.

### 6. Contrato de dados e view-models

O resultado persistido é um documento JSON com estrutura estável e extensível: `ticker`, `status` (`available`/`insufficient_data`), `overall_signal`, `primary_movement`, `secondary_movements`, `indicators`, `coverage`/`limitations`, `profile`, `calculation_version`, `cache_schema_version`, `data_as_of`, `input_fingerprint`, `calculated_at`.

Cada movimento contém: `id`/`name`, `description`, `rationale`, `evidence[]`, `signal`, `significance`, `confidence`, `dimension`. O contrato é uma lista extensível de movimentos, então novos movimentos não exigem mudança estrutural nas três superfícies.

A `application` monta view-models prontos:

- célula do grid: texto da classificação consolidada;
- painel de evolução: texto estruturado (classificação, movimento predominante, descrição, evidências, secundários, ressalvas, data de referência);
- seção do Mapa Mental: nó e folhas com os campos do movimento.

As superfícies apenas renderizam esses view-models; nenhum formatter de apresentação resume sinal ou interpreta indicadores por conta própria. `calculated_at` é metadado e não participa do fingerprint.

### 7. Identidade, fingerprint e cache persistente

O store fica em `~/.cache/flowscope/technical-analysis/<TICKER>.jsonl` (namespace próprio), seguindo o padrão append-only dos stores de avaliação existentes.

- Chave lógica: `(ticker, profile, calculation_version, cache_schema_version, data_as_of, input_fingerprint)`.
- `input_fingerprint`: SHA-256 de JSON canônico contendo os pontos efetivamente usados (data + campos OHLCV/volume com valores canônicos em `Decimal`/string), parâmetros efetivos do perfil e versões relevantes. Qualquer correção retroativa altera o hash.
- Registro inclui `calculated_at` em UTC e o resultado completo. Leitura tolera linha inválida parcialmente (como os stores existentes) e ignora registro com schema/versão incompatível.
- Para a UI, a leitura busca o resultado mais recente válido do ticker compatível com a data de referência e o perfil/versão configurados, sem recalcular. A validação de fingerprint e eventual novo cálculo ocorrem em background no job de carga (quando os CSVs já são lidos) e em pedidos de atualização; o read-model nunca calcula na renderização.
- Obsoleto não é substituído no mesmo lugar: novo registro é acrescentado; a seleção usa a chave/versão/data mais recente compatível e nunca promove um `data_as_of` mais antigo sobre um mais novo. Resultados de outros tickers ficam isolados em seus arquivos.
- Escrita: lock por arquivo em processo + `_atomic_write_bytes` (append montando o novo conteúdo completo, como nos stores atuais); falha não altera o arquivo. Um lock/registro de in-flight por identidade evita cálculo redundante simultâneo no processo. Não há cálculo incremental na v1; recálculo completo é barato para séries de centenas de pontos e garante consistência.
- Política de resultado antigo: não exibir como válido; se uma tela exibir último resultado conhecido enquanto o recomputo ocorre, ele deve vir marcado com `data_as_of` claramente identificado como desatualizado.

Alternativa descartada: arquivo JSON único sobrescrito por ticker. Perde histórico/auditoria e permite que uma escrita antiga apague a recente. Alternativa descartada: SQLite. Introduziria segunda infraestrutura de armazenamento sem justificativa, contrariando a spec. **Reavaliação obrigatória:** essa rejeição de SQLite e a decisão por JSONL ficam suspensas até a revisão da arquitetura central de persistência descrita no início deste design; a decisão final deve ser registrada antes de implementar.

### 8. Integração na apresentação

- **Grid**: adicionar `("analise_tecnica", "Análise técnica")` imediatamente após `buffett` em `_COLUNAS`. `_linha_analise`/`_linha_sintetica` recebem o texto da coluna via resolvedor espelhando o padrão de `recomendacoes_tabela.py`, mas em módulo próprio. Ordenação ganha ordem semântica (`Desfavorável`…`Favorável`) com `Indisponível`/`N/A` ao final e empates estáveis; filtro e CSV herdam a coluna de `_COLUNAS`/comparação por texto exibido. Sem cor por célula (limitação do `ttk.Treeview`): classificação é textual, alinhada à esquerda.
- **Evolução > Fundamentos**: o frame Tk do painel passa a ter, abaixo do canvas/figura, um widget somente leitura com o texto do view-model técnico. `_update_fundamental_evolution` carrega séries e resultado técnico em background (leitura persistida, sem cálculo), aplicando ambos por evento; a troca de período/amostragem atualiza apenas os gráficos, mantendo o texto técnico. Sem novos gráficos.
- **Mapa Mental**: criar construtor de seção técnica na `application/analise_tecnica` que devolve `NoMapa` e Markdown a partir do resultado persistido. `mapa_mental_carregamento.carregar_conteudo_mapa` compõe a seção técnica depois da seção fundamentalista, tanto no perfil completo quanto no simplificado; o nó `Análise técnica` fica após `Análise fundamentalista` na raiz e as folhas são os movimentos (predominante primeiro). Sem resultado ou desabilitado: nó ausente; `insufficient_data`: nó informativo sem folhas inventadas. O Markdown copiado inclui `## Análise técnica` após a seção fundamentalista.

Alternativa descartada: calcular no callback de renderização da tabela/evolução/mapa. Viola a fonte única e pode travar a UI.

### 9. Particularidades de FIIs e eventos corporativos

A v1 usa preço bruto do cache B3. Para reduzir leitura enganosa de descontinuidades:

- detectar saltos anômalos entre fechamentos (por exemplo, além de múltiplos do ATR/perfil ou compatíveis com proventos conhecidos em cache) e registrar ressalva/limitação, sem tratar o salto como rompimento orgânico automático;
- volume ausente/baixo (quando o campo não existe ou a liquidez é baixa pelo perfil) gera ressalva e reduz confiança de classificações que dependem de volume;
- histórico curto bloqueia classificações de longo prazo e reduz confiança; sobrecompra não gera venda automática; tendência positiva não é tratada como desconto; o texto nunca é redigido como recomendação individual.

Ajuste por proventos fica para entrega futura (série ajustada), preservando o contrato atual.

### 10. Verificação e qualidade

Testes de lógica pura em `tests/test_domain` e `tests/test_application`, headless: indicadores com valores conhecidos, caudas/degenerações, degradação por histórico, determinismo, conflitos/precedência, fingerprint, configuração inválida, cache read-through, persistência/atomicidade/concorrência, view-models das três superfícies. Em `tests/test_infrastructure`, round-trip do codec/store, linha corrompida, schema incompatível, reinício (nova instância do store lendo o mesmo diretório). Em apresentação, apenas wiring/posição/empty-state mínimos, respeitando o teto de testes de UI; testes arquiteturais de fronteira devem passar. Verificação automática: `make lint`, `make complexity` e testes relacionados/impactados; suíte completa/quality gate completo apenas como task manual do usuário, conforme `engineering-standards`.

## Risks / Trade-offs

- **Histórico curto no cache típico** → o resultado sai com cobertura parcial, indicadores longos omitidos e confiança menor; a UI declara a limitação em vez de esperar/baixar dados.
- **Preço bruto e proventos** → ressalva explícita de descontinuidade; série ajustada fica registrada como evolução futura. Risco de falso positivo/negativo na detecção de salto é aceito como limitação declarada.
- **Custo de leitura dos CSVs diários** → validar/calcular só em background no job de carga, filtrar linhas por ticker e usar cache persistente; a renderização lê apenas o resultado persistido.
- **Crescimento do JSONL** → um registro por cálculo; compactação explícita futura, como nos stores existentes, sem expurgo silencioso.
- **Mudança de limiares afeta classificações** → perfis e versão de cálculo versionados; qualquer mudança de regra gera nova versão e invalida cache antigo sem ler registro incompatível.
- **Conflito com `avaliacao-fundamentalista-relativa`** → ambas tocam colunas/filtro/ordenação/mapa; implementar/arquivar a relativa primeiro e reaplicar a inserção de `Análise técnica` após Buffett, verificando a regra de substituição no perfil relativo por testes de regressão.
- **Sem cor por célula** → decisão explícita de usar só texto para não alterar a linha inteira no `ttk.Treeview`; se o produto exigir cor, será necessário redesenho do widget em mudança própria.
- **Concorrência multi-processo** → locks em processo cobrem o uso normal do app; escrita atômica evita corrupção; se houver múltiplas instâncias simultâneas no futuro, adicionar lock de arquivo entre processos sem mudar o contrato.

## Migration Plan

- Mudança aditiva: novos módulos, novo diretório de cache e nova seção opcional em `config.json`. Sem migração de dados existentes.
- Sem bloco `technical_analysis`, aplica-se o default formal (`enabled=true`, `standard_v1`); instalações que precisarem desligar usam `enabled=false`.
- Resultados antigos de perfis/versões/schema incompatíveis são ignorados e substituídos por novos registros; não há leitura cruzada.
- Rollback: remover a integração de apresentação e o bloco de configuração desativa a funcionalidade; o diretório `technical-analysis` pode ser descartado com segurança e nenhum store fundamentalista é afetado.
