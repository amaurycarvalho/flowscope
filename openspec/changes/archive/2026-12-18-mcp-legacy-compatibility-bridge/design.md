# Design

## Context

Ver `proposal.md` para motivação e `specs/mcp-server/spec.md` para o contrato observável. O estado atual está concentrado em `src/flowscope/presentation/navegacao.py`: `ServidorMCP` lê JSON-RPC por newline, valida `_meta.protocolVersion` apenas quando presente e despacha `server/discover`, `ping`, `tools/list`, `tools/call` e `initialize` (hoje sempre `-32601`). Os testes de apresentação exercitam o servidor via `StringIO`, sem transporte de rede.

O contrato moderno existente usa `_meta.protocolVersion` e `server/discover.result.protocolVersions`. A especificação draft usa chaves prefixadas (`io.modelcontextprotocol/...`) e outros campos; migrar toda a forma moderna está fora do escopo desta change. O design preserva o contrato atual do FlowScope e acrescenta apenas a obrigatoriedade de `_meta`, o código `-32022` e o modo legado.

## Goals / Non-Goals

**Goals:**
- Selecionar modo moderno ou legado por conexão stdio, sem estado global.
- Negociar as quatro revisões legadas suportadas e traduzir `ping`, `tools/list` e `tools/call`.
- Fazer o modo moderno cumprir a negociação por requisição (`-32602` sem metadados, `-32022` para versão não suportada).
- Reutilizar o mesmo catálogo, núcleo de navegação e envelopes de resultado/erro.

**Non-Goals:**
- Implementar `resources/*`, `prompts/*`, sampling ou transporte HTTP.
- Adicionar tools, alterar schemas de tools ou modificar o núcleo de navegação.
- Migrar o modo moderno para as chaves prefixadas de `_meta` ou para `resultType`/`supportedVersions`.
- Tratar `search_source`, `scannedFiles`, caminhos de workspace, caracteres de controle em caminhos ou envelope `ok: false`.

## Decisions

### 1. Máquina de estados por conexão em `ServidorMCP`

`ServidorMCP` mantém campos de instância: modo inicial (`None`), modo legado (`protocolo_negociado`, `capacidades_cliente`, `client_info`) e modo moderno. Numa conexão nova, `initialize` é tratado antes de qualquer validação moderna de `_meta` e ativa o modo legado. Qualquer requisição moderna válida (com `_meta`) mantém o modo moderno. Depois de a conexão ter usado o modo moderno, `initialize` retorna `-32601` nomeando `2026-07-28`.

Notificações nunca respondem e não ativam modo por si sós. `notifications/initialized` é aceita em silêncio; `notifications/cancelled` continua apenas registrada em log.

Alternativa considerada: detectar modo apenas pelo formato de cada requisição, sem estado. Rejeitada porque `initialize` e métodos legados sem `_meta` precisam de contexto de sessão para o shim, e porque a spec de compatibilidade escopa o modo legado à conexão/processo.

### 2. Duas allowlists explícitas

Definir constantes:
- `REVISOES_MODERNAS = ("2026-07-28",)` (e manter `REVISAO_PROTOCOLO = "2026-07-28"` e `REVISOES_SUPORTADAS` coerentes para compatibilidade de importação/testes);
- `REVISOES_LEGADAS = ("2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25")`;
- `REVISAO_LEGADA_MAIS_RECENTE = "2025-11-25"`.

`server/discover.protocolVersions` e `data.supported` de `-32022` listam as versões modernas, pois são usados por clientes modernos em negociação por requisição. A allowlist legada é usada apenas no `initialize`.

Alternativa considerada: devolver `2026-07-28` no fallback do `initialize` legado. Rejeitada porque `2026-07-28` é stateless e não negocia handshake; responder `2025-11-25` mantém semântica legada e cumpre a regra de responder outra versão suportada.

### 3. Negociação do `initialize` legado

- `protocolVersion` em `REVISOES_LEGADAS`: responder `result` com a mesma versão, `serverInfo`, `capabilities: {"tools": {"listChanged": False}}` e `instructions` opcional.
- `protocolVersion` string fora da allowlist: responder o mesmo `result` com `protocolVersion = "2025-11-25"`, sem erro JSON-RPC e sem encerrar.
- `protocolVersion` ausente ou não textual: responder `-32602` (requisição malformada), mantendo o servidor ativo.

Capturar `capabilities` (objeto, ou `{}` se ausente) e `clientInfo` dos params para o shim.

### 4. Shim reutilizando o despacho existente

Extrair o despacho de métodos de tool (`tools/list`, `tools/call`, `ping`) para um caminho comum, chamado tanto pelo modo moderno quanto pelo legado. No modo legado, antes de despachar, montar params internos com `_meta` contendo `protocolVersion` negociada e as capacidades capturadas; essa `_meta` não é exposta na resposta. Métodos desconhecidos no modo legado retornam `-32601`.

Os envelopes compartilhados atuais já contêm apenas `content`, `structuredContent` e opcional `isError`. O adaptador legado remove/omite campos exclusivos de `2026-07-28` (ex.: `resultType`, `_meta`) caso venham a existir, preservando o restante.

Alternativa considerada: duplicar o catálogo e os handlers para o modo legado. Rejeitada por risco de divergência entre superfícies.

### 5. Validação moderna de `_meta`

No modo moderno (e em conexão nova sem `initialize`), toda requisição com `id` exige `params._meta.protocolVersion`:

- ausente ou params não-objeto: `-32602`;
- versão não suportada: `-32022`, `message = "UnsupportedProtocolVersionError"`, `data = {"error": "UnsupportedProtocolVersionError", "supported": list(REVISOES_MODERNAS), "requested": versao}`.

Isso inclui `server/discover`. Notificações continuam isentas de resposta e validação de versão.

### 6. Erros recuperáveis

Manter o envelope atual de erro recuperável (`{"erro": {"motivo", "detalhe", "dica"}}` em `structuredContent`, sem `isError`), inclusive para `schema_invalido`. Reservar `isError: True` para `Resultado.falha_interna` e exceções não tratadas no caminho de tool. Não alterar o núcleo de navegação.

## Risks / Trade-offs

- [Clientes modernos/testes atuais enviam requisições sem `_meta`] → Atualizar testes e documentação; o retorno `-32602` é o comportamento normativo do modo moderno.
- [Fallback `2025-11-25` pode não ser aceito pelo cliente legado] → É a regra da spec: o cliente decide desconectar; o servidor permanece ativo e registra log em `stderr`.
- [Campos extras em `tools/list` (`title`, `annotations`) em versões muito antigas] → Manter o catálogo compartilhado; o campo `content` textual segue compatível e clientes JSON-RPC ignoram campos extras.
- [Crescimento de `navegacao.py`] → Isolar o estado legado e helpers de negociação/adaptação em classes/funções pequenas no mesmo módulo, observando `make complexity`.

## Migration Plan

Sem migração de dados. Implantação: alterar servidor, atualizar spec/docs/testes e validar com `make lint`, `make complexity` e os testes de apresentação impactados. Rollback é reverter os arquivos de código/docs/spec desta change; clientes modernos voltam ao comportamento anterior e clientes legados voltam a receber `-32601`.

## Open Questions

Nenhuma.
