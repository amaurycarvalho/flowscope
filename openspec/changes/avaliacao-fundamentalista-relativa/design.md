# Design

## Context

Ver `proposal.md` para motivação e escopo. O estado atual que condiciona o desenho é:

- O perfil é escolhido em `~/.flowscope/config.json` por `fundamental_profile`, com default `gb_simple_v1`; `normalizar_perfil` hoje conhece apenas simplificado e completo e faz fallback silencioso para valor inválido.
- O perfil simplificado avalia somente os tickers da watchlist, persiste resultados append-only e tem codec e apresentação próprios; seus resultados usam o repositório de motores analíticos reconciliado pela Etapa 4.
- A B3 fornece a carteira corrente de IBOV, IDIV e IFIX com cache de 7 dias; não há composição histórica preservada nem série histórica de constituintes.
- O provedor fundamentalista entrega dados correntes; o histórico local tem retenção de 365 dias. Não é possível reconstruir fundamentos e composição passados a partir dos dados atuais.
- O segmento e a classificação de FII existem nas fontes, mas não são preservados em `AnaliseFundamental`/`DadosSimplificado`; a taxonomia estática cobre poucos tickers.
- A tabela de Fundamentos, o filtro, a ordenação, o CSV e a seção do Mapa Mental assumem hoje os dois núcleos Graham/Buffett e colunas estáticas.
- `B3MarketPricePort` usado pela análise atual é alimentado com dados diários da watchlist; o universo relativo precisa de dados de mercado no escopo de todos os constituintes.

## Persistência reconciliada (Etapa 4)

A persistência desta change foi reconciliada com `persistencia-motores-analiticos`: snapshots de universo usam `snapshot_analitico` (hash imutável, tipo, versão e payload versionado) e avaliações relativas usam o histórico append-only de `analise_resultado` (`tipo_analise='relativa'`, perfil `gb_relative_v1`, versão, data, fingerprint, status e `snapshot_hash` com FK). Não há store nem arquivo próprio de resultados. Critérios, percentis, fórmulas e apresentação permanecem inalterados.

## Goals / Non-Goals

**Goals:**

- Perfil relativo opcional, independente e reproduzível, ativado somente por configuração.
- Snapshots imutáveis de universo com composição, proveniência, indicadores brutos dos pares e hash.
- Motor puro de percentis, validade de indicadores, cobertura, amostra e confiança, com resultados determinísticos.
- Persistência no repositório de motores analíticos com snapshots e histórico próprios por tipo/perfil, sem alterar resultados ou históricos absolutos.
- Apresentação, filtro, ordenação, CSV e Mapa Mental cientes do perfil ativo.
- Testabilidade por snapshot sintético, sem rede.

**Non-Goals:**

- Não calcular valor intrínseco, recomendação absoluta ou combinar pesos com Graham/Buffett.
- Não criar universos para BDR, FII de papel, FIAGRO, FIINFRA, ETF ou setores sem dados compatíveis nesta entrega.
- Não reconstruir composição histórica a partir da composição atual.
- Não adicionar seletor de perfil na interface nem editor visual de parâmetros.
- Não substituir ou alterar motores, resultados ou históricos existentes; generalizar o despacho de perfil usando o repositório comum de motores analíticos.
- Não introduzir dependência obrigatória de dados que o pipeline ainda não coleta; lacunas ficam explícitas.

## Decisions

### 1. Registro genérico de perfis e configuração

Criar um descritor interno de perfil com identificador, tipo de resultado, store, serviço, apresentador e construtor de seção do Mapa Mental. `gb_simple_v1`, `gb_complete_v1` e `gb_relative_v1` passam a ser resolvidos por esse registro, eliminando o despacho binário atual e evitando que um resultado relativo seja lido pelo store simplificado.

- `fundamental_profile` continua sendo a única fonte de verdade para selecionar o perfil; o valor é normalizado sem diferenciar maiúsculas/minúsculas.
- Chave ausente ou vazia -> `gb_simple_v1`, preservando instalações existentes.
- Valor presente e desconhecido -> erro explícito no módulo fundamentalista, sem fallback. O restante da aplicação permanece utilizável.
- Parâmetros opcionais ficam em um bloco separado (`fundamental_relative`), validado e sem capacidade de escolher outro perfil. O bloco não é uma segunda fonte de seleção.

Alternativa descartada: acrescentar mais um `if` no provedor atual. Isso exigiria que filtro, tabela, Mapa Mental e roteamento de store repetissem a mesma decisão e aumentaria o risco de mistura de perfis. Alternativa descartada: falhar a inicialização inteira da aplicação por configuração inválida, o que prejudicaria funções não relacionadas; o erro fica restrito à resolução do perfil fundamentalista.

### 2. Módulos e modelo de domínio próprios

Criar `domain/fundamental_relativo`, `application/fundamental_relativo` e `infrastructure/fundamental_relativo`, com resultado, dimensões, indicadores, codec e parâmetros próprios, persistidos pelo repositório SQLite de motores analíticos. O resultado não usa `Recomendacao`, `Filosofia` nem bloqueios absolutos; usa posição relativa e status próprios.

O adaptador lê `AnaliseFundamental` sem mutá-la. Para preservar o segmento dos FIIs, adicionar campos opcionais e retrocompatíveis à análise e ao seu codec, com `None` para registros antigos, extraindo também o rótulo existente como fallback quando disponível. Os campos novos não participam dos cálculos absolutos já existentes.

Alternativa descartada: reutilizar `DadosSimplificado` como contrato único. Isso acoplaria a evolução dos dois perfis e permitiria que uma mudança de método simplificado alterasse o relativo. A extração de métricas puras pode ser compartilhada apenas onde não houver efeito sobre os resultados existentes.

### 3. Universo efetivo e snapshots imutáveis

O universo efetivo é resolvido em duas etapas: primeiro a participação no universo configurado (IBOV para ações, IFIX para FIIs), depois os filtros de compatibilidade (classe, subtipo/segmento e natureza econômica). A participação é verificada contra o snapshot, não contra a lista corrente do índice.

- Ações: o universo não financeiro exclui bancos e seguradoras das métricas industriais. Bancos e seguradoras só podem ser comparados em conjunto financeiro compatível; sem indicadores regulatórios/setoriais, o resultado fica inconclusivo. O universo efetivo registra os filtros e as contagens.
- FIIs: a comparação preferencial é por segmento (tijolo, papel, híbrido). O perfil desta entrega só pontua tijolo; os demais ficam inconclusivos. Fallback para universo amplo só existe se configurado e se os indicadores forem declarados comparáveis, com limitação registrada; o padrão não mistura segmentos.
- Ativo que não participa do universo selecionado recebe `Fora do universo`; ativo que participa, mas não pode ser comparado por classe/segmento/indicadores, recebe inconclusivo com motivo.

O snapshot é um payload canônico versionado, imutável e endereçado por hash em `snapshot_analitico`, contendo:

```text
snapshot_id/hash
universo_id, classe, segmento, filtros_aplicados
data_referencia, data_captura, fonte, versao_composicao
constituintes[]:
  ticker, classe, subtipo, segmento, natureza_economica
  indicadores_brutos, validade_por_indicador, fontes/limitacoes
cobertura_por_indicador, contagens, limitacoes
```

O snapshot é gravado no repositório de motores analíticos em `snapshot_analitico`, com tipo, `schema_version`, payload versionado e `hash` PK. O registro é idempotente para o mesmo hash e nunca é alterado ou apagado; conteúdo diferente gera novo hash. A avaliação guarda `snapshot_hash` (FK), não uma cópia de todos os pares, e os snapshots não têm expurgo automático, pois avaliações históricas dependem deles.

Alternativa descartada: calcular percentis a partir dos dados disponíveis na watchlist. Isso mudaria o ranking conforme a lista do usuário e não representaria IBOV/IFIX. Alternativa descartada: capturar apenas a composição e reler os fundamentos atuais na consulta; isso quebraria reprodução e permitiria que dados posteriores alterassem avaliações antigas.

### 4. Captura sob demanda dos constituintes

Criar um caso de uso de captura com portas para composição, classificação, fundamentos e dados de mercado. Fluxo:

1. Resolver a composição do universo na data de referência via fonte configurada.
2. Classificar e filtrar constituintes elegíveis, preservando o motivo de exclusão de cada um.
3. Obter fundamentos e dados de mercado (preço, volume e demais insumos de mercado) para todos os constituintes elegíveis, reutilizando provedores, histórico e caches existentes.
4. Montar indicadores relativos por constituinte, calcular contagens e limitações e gravar o snapshot imutável.
5. Persistir a avaliação para o ticker quando houver snapshot compatível; caso contrário, retornar status explícito.

A captura roda em background com progresso e cancelamento quando o perfil relativo está ativo e falta snapshot compatível. Falhas por constituinte ou indicador são isoladas e registradas; não viram zero nem invalidam os demais dados válidos. A watchlist não dispara captura de universo incompleto. Quando a fonte B3 só oferecer carteira corrente, o snapshot registra a data de captura e a limitação; não é rotulado como composição histórica exata.

Alternativa descartada: baixar o universo inteiro na inicialização da aplicação. O custo e a rede seriam desnecessários quando o perfil relativo não está ativo. Alternativa descartada: exigir comando manual oculto para atualizar o universo; o perfil deve funcionar ao ser selecionado, com a operação visível e cancelável em background.

### 5. Catálogo de indicadores e pesos padrão

O catálogo versionado define id, dimensão, indicador, orientação, regra de validade, fórmula e peso atômico. Os blocos de peso são decompostos em pesos atômicos configuráveis, sem repetir indicador na mesma dimensão. O valor de mercado é auxiliar e não recebe peso predefinido em ações.

**Ações — Qualidade Relativa**

| Bloco | Peso | Indicadores e pesos atômicos padrão |
|---|---:|---|
| Rentabilidade | 35% | ROE 17,5; ROIC 17,5 |
| Margens | 25% | Margem operacional 12,5; margem líquida 12,5 |
| Solidez financeira | 25% | Dívida líquida/EBITDA 12,5; dívida/PL 12,5 |
| Condição operacional corrente | 10% | EBIT positivo 5; lucro líquido positivo 5 |
| Liquidez de negociação | 5% | Volume médio 5 |

**Ações — Preço Relativo:** P/L 35; P/VP 25; margem de segurança Graham 30; DY 10.

**FII de tijolo — Qualidade Relativa**

| Bloco | Peso | Indicadores e pesos atômicos padrão |
|---|---:|---|
| Vacância | 25% | Vacância média 25 |
| Cobertura das distribuições | 35% | FFO 12m / distribuições 12m 35 |
| Cap rate | 20% | Cap rate 20 |
| Escala e diversificação aproximada | 10% | Patrimônio 5; quantidade de imóveis 5 |
| Liquidez de negociação | 10% | Volume médio 10 |

**FII de tijolo — Preço Relativo:** P/VP 30; P/FFO 35; desconto sobre NAV ajustado parcial 25; DY 10.

A quantidade de imóveis é explicitamente aproximação de escala/diversificação, não prova de concentração. O NAV usado é parcial (ajuste por vacância), não valor justo completo.

Regras de validade centrais:

- P/L `<= 0` e P/FFO `<= 0`: excluir do ranking, registrar motivo e manter o peso no denominador da cobertura.
- ROE e ROIC negativos: válidos para comparação, preservando o significado econômico.
- ROE/ROIC, margens e demais indicadores ausentes: ausentes, nunca zero.
- P/VP inválido quando o múltiplo ou o VP/patrimônio de referência não são positivos.
- Margem Graham exige LPA, VPA e preço positivos e Graham Number positivo.
- Liquidez corrente deve ser não negativa; dívida/PL exige patrimônio positivo; dívida líquida/EBITDA exige EBITDA positivo, aceitando dívida líquida negativa como caixa líquido.
- DY de ação só é válido com distribuição positiva e cobertura por lucro corrente; DY de FII exige cobertura por FFO acima do limiar configurado (padrão 1). Caso contrário, excluir com motivo.
- Vacância válida no intervalo de 0 a 1; quantidade de imóveis, patrimônio e volume precisam ser não negativos, com ausência tratada como ausência.
- Condições binárias (EBIT/lucro positivos) entram pelo mesmo percentil; empates recebem média de postos, de modo que um grupo inteiro positivo tende ao meio da distribuição, não a 100.

### 6. Percentis, winsorização e agregação

Para cada indicador, considerar somente ativos válidos do universo efetivo e aplicar a orientação:

```text
percentil_base = 100 * (abaixo + 0.5 * empatados) / n
maior-melhor: percentil = percentil_base
menor-melhor: percentil = 100 - percentil_base
```

A fórmula de posto médio é determinística, trata empates de forma explícita e independe da ordem de entrada. Antes do ranking, aplicar winsorização opcional configurável (padrão inicial 5% e 95%, com método de quantil documentado), sempre preservando a exclusão de valores inválidos. A winsorização pode criar empates nos extremos, o que é registrado e testado.

Para cada dimensão:

```text
pontuacao = soma(percentil_i * peso_i) / soma(peso_i)   # somente indicadores válidos
cobertura = soma(peso_i dos indicadores válidos) / soma(peso_i aplicaveis)
```

A pontuação composta É o percentil composto usado nas faixas. Alternativa descartada: ranquear o composto do ativo contra compostos dos pares; isso exigiria recalcular compostos com coberturas desiguais e tornaria a comparação menos estável.

### 7. Amostra, cobertura, confiança e estados

- Amostra por indicador: `< 10` não emite percentil; `10–19` emite com teto de confiança média; `>= 20` permite confiança normal.
- Faixas base de cobertura: `>= 80%` alta; `60–79%` média; `40–59%` baixa; `< 40%` insuficiente/conclusão bloqueada.
- A confiança base global usa a pior cobertura entre Qualidade e Preço, depois sofre tetos por amostra, atualidade, proveniência/composição histórica e limitações de proxy. A confiança global é a pior entre as dimensões.
- Para garantir monotonicidade, o teto de amostra considera o menor `n` entre todos os indicadores aplicáveis da dimensão, inclusive os que não entraram no score por valor inválido/ausência. Assim, excluir um indicador de amostra pequena não eleva a confiança.
- Cada dimensão tem estado próprio (`concluida`, `inconclusiva`, `fora_do_universo`); o resultado global é concluído somente quando ambas as dimensões têm comparação válida, mas mantém os dados da dimensão que pôde ser calculada.
- Faixas de posição: 90–100 muito superior; 75–<90 superior; 40–<75 intermediário; 10–<40 inferior; 0–<10 muito inferior.

### 8. Persistência e reprodução

- Snapshots de universo: `snapshot_analitico` no repositório SQLite de motores analíticos (`hash` PK único por conteúdo canônico, `tipo`, `schema_version`, `payload_json`, `criado_em` e triggers de imutabilidade), sem expurgo automático.
- Avaliações relativas: `analise_resultado` append-only com `tipo_analise='relativa'`, perfil `gb_relative_v1`, versão de algoritmo, data de referência, fingerprint das entradas, status, `schema_version`, `payload_json` versionado pelo codec próprio e `snapshot_hash` opcional com FK para `snapshot_analitico`.
- Cada avaliação registra perfil/versão, parâmetros efetivos e fingerprint, ticker, classe/subtipo/segmento, data de referência, status, universo e filtros, referência/hash do snapshot, indicadores de entrada, percentis individuais, pesos, amostra por indicador, cobertura, confiança, exclusões com motivos e limitações.
- Reprodução usa o snapshot referenciado e os parâmetros registrados; não depende de relógio, ordem de entrada, locale, rede ou composição corrente.
- O histórico e os snapshots são preservados sem remoção automática; o gate de `motores_analiticos` seleciona legado ou SQLite conforme a fonte ativa.

### 9. Integração com interface e Mapa Mental

- O provedor de perfis passa a devolver descritores e tipos distintos. Tabela, filtro, ordenação e CSV recebem a definição de colunas do perfil ativo.
- No perfil relativo, `Graham` e `Buffett` são substituídas pelas colunas `Qualidade Relativa`, `Preço Relativo` e `Confiança Relativa`. As células de dimensão exibem classificação, percentil e universo; estados sem ranking exibem `Fora do universo` ou `Inconclusivo` com motivo curto. `N/A` permanece para ausência de avaliação.
- Por padrão, as colunas de resultado fundamentalista ficam ocultas no grid independentemente do conteúdo: `Graham` e `Buffett` no perfil absoluto, e `Qualidade Relativa`, `Preço Relativo` e `Confiança Relativa` no perfil relativo. O usuário pode torná-las visíveis pela seleção de colunas já existente no diálogo `Filtrar Fundamentos`, com ajustes manuais preservados; a regra de ocultação padrão de colunas inteiramente `N/A` continua valendo para as demais colunas.
- Filtro e seleção de colunas usam as colunas do perfil ativo; ordenação de dimensão relativa usa percentil e ordena estados sem ranking ao final; CSV reflete a tabela ativa.
- O Mapa Mental usa um construtor de seção relativa com dois nós (`Qualidade Relativa`, `Preço Relativo`), sem IA, sem misturar histórico e sem rótulos Graham/Buffett. O detalhamento exibe universo, data, amostra, indicadores, percentis, pesos, cobertura, confiança, exclusões, motivos, limitações e aviso de comparação relativa.
- Nenhum seletor ou identificador de perfil é exibido; a troca ocorre apenas editando `config.json` antes de iniciar a aplicação.

### 10. Configuração ilustrativa

```json
{
  "fundamental_profile": "gb_relative_v1",
  "fundamental_relative": {
    "universos": { "ACAO": "IBOV", "FII": "IFIX" },
    "amostra": { "minima": 10, "confianca_limitada": 20 },
    "cobertura": { "alta": 0.80, "media": 0.60, "baixa": 0.40 },
    "winsorizacao": { "inferior": 0.05, "superior": 0.95 }
  }
}
```

Os defaults versionados ficam no código; o bloco é opcional, tem validação estrita, rejeita chaves e identificadores desconhecidos e não altera o default do perfil. Pesos atômicos podem ser configurados no mesmo bloco quando a implementação expuser o catálogo configurável.

## Risks / Trade-offs

- **Custo e latência da captura do universo** -> captura em background, cache por universo/data, reutilização dos provedores existentes, snapshot parcial com cobertura real e cancelamento; não capturar se o perfil não estiver ativo.
- **Composição histórica indisponível na B3** -> não simular histórico; registrar a fonte e a data de captura, retornar inconclusivo quando não houver snapshot compatível e deixar a porta aberta para provedor histórico futuro.
- **Fundamentos correntes não reconstroem o passado** -> avaliações históricas só são reproduzíveis a partir de snapshots capturados; a documentação deve deixar isso explícito.
- **Cobertura de segmento de FII** -> preservar o campo de origem e a classificação; subtipo/segmento desconhecido não entra em amostra de tijolo/papel; amostra insuficiente fica inconclusiva.
- **Mudança de comportamento para perfil desconhecido** -> erro explícito apenas no módulo fundamentalista, com mensagem de configuração e documentação; chave ausente continua default, sem migração.
- **Complexidade da confiança e risco de exclusão elevar confiança** -> fórmula monotônica documentada e testes específicos para exclusão, amostra e pior dimensão.
- **Impacto transversal na tabela/filtro/ordenação/Mapa Mental** -> descritores de perfil e testes de regressão para o perfil simplificado/completo; nenhuma alteração nos históricos absolutos e o perfil relativo usa o repositório comum.
- **Crescimento do histórico e dos snapshots** -> snapshots são imutáveis por requisito de reprodução no repositório; não há expurgo automático nesta entrega e o crescimento fica monitorável para política futura.
- **Revisão antes de implementar** -> a change permanece em estado de proposta; nenhuma task de código deve ser iniciada antes da aprovação explícita do mantenedor.

## Migration Plan

1. Aprovar proposta, design e specs, confirmando a reconciliação com `persistencia-motores-analiticos` (repositório SQLite de resultados e `snapshot_analitico`); registrar a aprovação antes de iniciar qualquer implementação.
2. Implementar fundação de perfis e motor relativo sem ativar o perfil por padrão; o comportamento de `gb_simple_v1` e `gb_complete_v1` permanece idêntico.
3. Adicionar campos opcionais de segmento/classificação de FII com codec retrocompatível e testes de leitura de históricos antigos.
4. Implementar captura e persistência de snapshots em `snapshot_analitico`, depois ações, FIIs, apresentação e reprodução, conforme as fases das tasks.
5. Rollout: o recurso só é ativado quando `fundamental_profile` for alterado para `gb_relative_v1`; não há migração de dados nem alteração automática de configuração.
6. Rollback: remover o valor do perfil da configuração e restaurar a versão anterior; as avaliações relativas e os snapshots já persistidos permanecem no repositório para consulta futura sem afetar os históricos absolutos.

## Open Questions

Nenhuma pergunta bloqueante para iniciar a implementação após a aprovação. A disponibilidade futura de composição histórica da B3 é uma limitação de fonte já tratada nas specs e no plano de captura.
