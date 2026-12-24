# Design

## Context

Ver `proposal.md` para motivação e escopo. O estado atual relevante:

- A fundação SQLite, o domínio de mercado e o domínio de fundamentos já usam o framework de importação, inventário decimal, validação de equivalência, gate por `cutover_state` e operação explícita de migração.
- As avaliações completa (`ResultadoAvaliacao`) e simplificada (`AvaliacaoSimplificada`) são gravadas em JSONL append-only por ticker (`fundamental-ratings`, `fundamental-ratings-simple`) e já carregam campos de versão/fingerprint (`schema_version`, `hash_entradas`, `config_fingerprint`, `execution_id`, `created_at` e, no completo, versões de critérios/parâmetros/valuation/engine).
- A detecção de causa (`domain/fundamental/causa.py` e `domain/fundamental_simplificado/causa.py`) relê avaliações persistidas e compara `preco_referencia`, entradas, versões, classificação e recomendações.
- `analise-tecnica-ativos` e `avaliacao-fundamentalista-relativa` são changes ativas com designs provisórios em JSON/JSONL marcados como "Reavaliação obrigatória de persistência".
- `guidance` e inferências de direitos/obrigações são ledgers por documento (chave hash/caminho do RG), ainda sem identidade canônica de documento, que chega na Etapa 5.

## Goals / Non-Goals

**Goals:**

- Um contrato persistente único para resultados de motores determinísticos, com histórico, identidade, versão, fingerprint e status.
- Leitura/read-through e invalidação de cache previsíveis, sem cálculo na renderização.
- Importação legada fiel e idempotente, cutover/rollback explícitos e consumidores equivalentes.
- Representação decimal exata classificada por uso real do campo.
- Base persistente para análise técnica e avaliação relativa sem lógica de negócio nova.

**Non-Goals:**

- Migrar ou remodelar `guidance`, inferências de direitos/obrigações, qualitativa, mind-maps ou `llm-chat-rag`.
- Definir fórmulas, limiares, perfis, critérios ou apresentação dos motores.
- Prover consulta SQL arbitrária, banco vetorial, embeddings ou inferência.
- Remover arquivos legados ou unificar stores de outras etapas.

## Decisions

### 1. Modelo híbrido genérico, append-only, uma linha por execução

Tabela `analise_resultado` com colunas tipadas de identidade/consulta e payload versionado:

```
analise_resultado
  id
  instrumento_id        FK instrumentos (resolvido por I1 na importação)
  ticker_observado      alias textual preservado para auditoria
  tipo_analise          'graham_buffett' | 'gb_simple' | 'tecnica' | 'relativa'
  perfil                ex.: 'gb_complete_v1', 'GB_SIMPLE_V1', perfil técnico
  versao_algoritmo      identidade de versão do motor/perfil
  data_referencia       date, nullable quando o motor não tiver
  fingerprint_entradas  SHA-256 das entradas; NULL quando ausente no legado
  status                'available' | 'insufficient_data' | ...
  schema_version        versão do payload/codec daquele tipo
  origem                'calculo' | 'importado'
  payload_json          resultado completo versionado
  executado_em / created_at
```

- Cada execução concluída anexa uma linha; nada é sobrescrito. O histórico e a evolução leem todas as linhas; a leitura corrente seleciona a mais recente compatível com `(instrumento, tipo, perfil, versão, data)`.
- Alternativa descartada: tabela por motor. Multiplicaria migrações, repositórios e codecs de infraestrutura sem ganho, já que o conjunto de campos consultáveis é pequeno e os modelos variam muito.
- Alternativa descartada: uma linha "corrente" mutável por identidade. Perderia auditoria e evolução e impediria comparar versões; o requisito de histórico append-only já existe nos dois motores legados.

### 2. Fingerprint, leitura corrente e invalidação

- O cache hit exige match de tipo, perfil, versão do algoritmo, data de referência e `fingerprint_entradas` corrente.
- Divergência de dados/algoritmo/perfil simplesmente deixa de casar na consulta; nenhum `DELETE`/`UPDATE` é necessário. O job de background calcula e anexa novo resultado.
- Alternativa descartada: invalidar/remover linhas antigas. Contraria histórico e evolução e impede reproduzir recomendações passadas.
- A validação de fingerprint e o cálculo acontecem em serviços de background/read-through; grade, evolução e mapa mental só leem o read-model do resultado persistido.
- Resultado importado sem fingerprint (`origem='importado'`, `fingerprint_entradas` nulo) é servido como último conhecido para exibição/evolução, mas nunca satisfaz o cache hit.

### 3. Adaptadores e codecs por motor

- A persistência não conhece regras de negócio. Cada motor tem um adaptador/codec que extrai `perfil`, `versao_algoritmo`, `data_referencia`, `fingerprint_entradas`, `status` e `schema_version` do modelo de domínio e serializa/reconstrói o payload.
- Os codecs atuais (`domain/fundamental/codec.py`, `domain/fundamental_simplificado/codec.py`) permanecem a fonte de reconstrução fiel; versões antigas continuam legíveis conforme a política de leitura adotada em fundamentos (tolerância a schema antigo no histórico).
- `versao_algoritmo` é uma string composta determinística definida pelo adaptador; no completo agrega as versões de critérios/parâmetros/valuation/engine; no simplificado usa perfil/versão/schema e `config_fingerprint` conforme o motor já registra. Não se altera a semântica desses campos.
- Alternativa descartada: mover a composição de versão/fingerprint para a infraestrutura. Duplicaria conhecimento de domínio e divergiria dos hashes usados hoje.

### 4. Matriz decimal classificada por uso

- Cada campo dos resultados é classificado na matriz/inventário de `docs/misc/persistence.md`:
  - **Usado a jusante em cálculo, comparação, ordenação ou agregação** (por exemplo `preco_referencia`, usado na detecção de causa, e pontuação/cobertura/pesos/percentis ou indicadores que alimentem ranking, hash ou comparação) → coluna `INTEGER` escalada, com unidade, escala e limites medidos no legado antes do schema.
  - **Somente apresentação/metadado/decisão textual** (`justificativa`, `interpretacao`, `recomendacao`, `motivo_inconclusivo`, `fontes`, `limitacoes`, `execution_id`) → permanece no payload JSON versionado.
  - **Exceção de precisão variável sem escala segura** → TEXT decimal canônico exato documentado, sem arredondamento silencioso.
- Toda conversão passa pelo componente central de decimais, rejeitando `float`.
- Alternativa descartada: escalar todos os decimais do payload. Exigiria escala artificial para campos derivados e arredondaria apresentação sem regra de negócio.
- Alternativa descartada: manter tudo em payload. Impediria comparação/agregação fiel em SQL para campos que alimentam cálculo a jusante.

### 5. Snapshot analítico imutável

Tabela `snapshot_analitico` com `hash` (PK), `tipo`, `schema_version` e `payload_json` imutável; `analise_resultado` pode ter `snapshot_hash` opcional com FK. A avaliação relativa grava a composição do universo/filtros como snapshot endereçado pelo hash canônico e referencia o hash nos resultados; a análise técnica não usa o campo.

Alternativa descartada: embutir o universo em cada resultado. Duplicaria payloads grandes e impediria identificar o mesmo universo entre tickers. Alternativa descartada: schema específico de snapshot de universo nesta etapa. A tabela genérica atende outros insumos compartilhados futuros sem acoplar o núcleo ao domínio relativo.

### 6. Fronteira de documento e IA

`guidance` e inferências de direitos/obrigações ficam fora desta etapa: sua identidade é o documento (`documento_chave` hash/caminho hoje, documento canônico na Etapa 5), são mutáveis por chave e têm natureza de avaliação (IA ou determinística por documento), não de cache determinístico por ativo/data. A qualitativa continua na Etapa 6 e `llm-chat-rag` fora da iniciativa.

Alternativa descartada: migrar ambos agora com chave textual provisória. Criaria FK impossível, modelo mutável divergente do append-only e migração corretiva na Etapa 5. Alternativa descartada: movê-los para a Etapa 6 como conhecimento. A Etapa 5 é onde a identidade documental existe e o ledger precisa continuar alimentando a análise fundamentalista antes disso.

### 7. Importação, equivalência e cutover

- Novo domínio `motores_analiticos` em `cutover_state`, independente de fundamentos/mercado.
- Importadores por formato legado (`fundamental-ratings` e `fundamental-ratings-simple`) usam o framework existente: lotes transacionais, hash de item, checkpoint, retomada, idempotência e fonte intacta. Tickers resolvidos por I1 (alias ativo, histórico ou instrumento mínimo) como em fundamentos.
- Resultado importado preserva `schema_version`, perfil, versões, `hash_entradas`/`config_fingerprint` existentes, `execution_id`, `created_at` e payload; linhas corrompidas são tratadas conforme a tolerância legada e reportadas no importador, sem inventar dados.
- Equivalência compara contagens, instrumentos/tickers, históricos, perfis/versões, fingerprints existentes, conteúdo decodificado e ausência vs zero; aprovação + backup verificado antecedem o cutover explícito.
- Gate `GatedAnaliseResultadoStore` (ou equivalentes por porta de leitura/escrita dos consumidores) seleciona legado ou SQLite por fonte ativa; depois do cutover não há dual-write. Rollback restaura backup e volta `active_source='legacy'`.
- Operação explícita `flowscope persistencia migrar-motores-analiticos` executa importar → validar → backup → cutover, com relatório JSON estruturado; nada acontece no arranque.
- Alternativa descartada: cutover por motor. Os consumidores e o schema são compartilhados; um único domínio reduz estados incoerentes. Técnica e relativa nascem apenas SQLite e não precisam de importador/cutover.

### 8. Reconciliação das changes ativas

Antes de implementar `analise-tecnica-ativos` e `avaliacao-fundamentalista-relativa`, seus designs/specs/tasks devem substituir JSONL/arquivos próprios pelo repositório de motores analíticos e, na relativa, pelo snapshot analítico. Critérios, perfis, fórmulas, view-models e saídas dessas changes permanecem inalterados; a persistência de payloads, fingerprints, perfis e invalidação segue este design. Essas edições são tarefa documental desta change e pré-requisito das implementações futuras.

## Risks / Trade-offs

- **Volume do legado e histórico longo** → importação em lotes com checkpoint, backup prévio e retomada; nenhuma remoção automática de histórico.
- **Legado sem fingerprint** → distinção explícita por `origem`/nulo; exibição pode mostrar último conhecido, mas o cache hit só ocorre após novo cálculo; relatório de importação conta ausências.
- **Payload grande e consultas limitadas** → só promover a coluna escalada campos com uso de consulta/cálculo comprovado; o restante fica no payload, com a matriz como gate de schema.
- **Conflito com deltas das changes ativas nos mesmos specs** → reconciliar os designs ativos antes de implementá-los e coordenar a ordem de arquivamento; os cenários existentes de negócio não são alterados.
- **Hash de snapshot divergente entre execuções** → usar serialização canônica já existente (`fingerprint.py`) antes de definir hash; teste de determinismo entre processos.
- **Rollback parcial ou leitura dupla** → gate único por domínio, backup verificado e proibição de dual-write; testes de equivalência antes/depois do cutover.

## Migration Plan

1. Migração de schema cria `snapshot_analitico` e `analise_resultado`, além dos índices de consulta por identidade/data/perfil/versão.
2. Implementar codecs/adaptadores e repositório SQLite com read-through/fingerprint; não alterar motores.
3. Implementar importadores legados pelo framework, validação de equivalência e gateway do domínio.
4. Expor a operação `migrar-motores-analiticos` na CLI e atualizar composição/consumidores com o gate; manter comportamento legado antes do cutover.
5. Atualizar designs/specs/tasks de `analise-tecnica-ativos` e `avaliacao-fundamentalista-relativa` para o contrato SQLite.
6. Atualizar `docs/misc/persistence.md` (matriz decimal por uso, domínio, importação/cutover, inventário movendo `guidance` e inferências para a Etapa 5) e referências correlatas.

Rollback: restaurar o backup gerado no cutover e retornar `motores_analiticos` para `active_source='legacy'`; os JSONL legados permanecem intactos no lugar até a Etapa 7.
