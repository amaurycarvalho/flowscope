# Spec Delta

## MODIFIED Requirements

### Requirement: Revisão de protocolo e negociação por requisição

O servidor DEVE implementar a revisão moderna `2026-07-28` como padrão, com versão e capacidades declaradas em `_meta` por requisição, sem handshake `initialize`. DEVE implementar `server/discover` retornando as versões modernas suportadas, as capacidades e a identidade. Requisições modernas exigem `_meta.protocolVersion`: ausente gera `-32602`; versão não suportada gera `-32022` com `data.supported` e `data.requested`.

#### Scenario: `server/discover` responde

- **WHEN** o cliente envia `server/discover`
- **THEN** o servidor DEVE devolver as versões modernas de protocolo suportadas, incluindo `2026-07-28`, as capacidades e a identidade

#### Scenario: Requisição moderna sem metadados

- **WHEN** o cliente envia uma requisição no modo moderno sem `_meta.protocolVersion`
- **THEN** o servidor DEVE responder com erro JSON-RPC `-32602`, sem executar a operação

#### Scenario: Versão não suportada

- **WHEN** o cliente requisita uma versão de protocolo não suportada em `_meta.protocolVersion`
- **THEN** o servidor DEVE responder com erro JSON-RPC `-32022` (`UnsupportedProtocolVersionError`), com `data.supported` e `data.requested`

#### Scenario: Cliente legado recebe diagnóstico

- **WHEN** o cliente envia um `initialize` legado
- **THEN** o servidor DEVE responder com `result` contendo a `protocolVersion` negociada suportada, sem erro JSON-RPC

### Requirement: Execução de `tools/call` e envelopes de resultado

`tools/call` DEVE executar a operação no núcleo e devolver JSON estruturado; tools de listagem DEVEM incluir `nextCursor` quando houver continuação. Erros recuperáveis — inclusive validação de schema e semântica — DEVEM ser devolvidos com `motivo`, `detalhe` e `dica`, sem `isError`. Falhas internas não tratadas DEVEM usar `isError`, mantendo o servidor atendendo novas chamadas.

#### Scenario: Resultado determinístico

- **WHEN** `tools/call` é executado com argumentos válidos
- **THEN** o resultado DEVE ser o mesmo produzido pelo núcleo de navegação para aquela operação

#### Scenario: Erro recuperável não é falha interna

- **WHEN** a operação devolve um erro de domínio recuperável (ex.: `caminho_invalido`)
- **THEN** a resposta DEVE conter o erro estruturado sem `isError`, e o servidor DEVE continuar atendendo

#### Scenario: Validação de argumentos é recuperável

- **WHEN** os argumentos violam o schema ou a validação semântica de uma tool
- **THEN** a resposta DEVE conter `motivo`, `detalhe` e `dica` sem `isError`, e o servidor DEVE continuar atendendo

#### Scenario: Falha interna preserva o servidor

- **WHEN** ocorre uma falha interna não tratada durante uma tool
- **THEN** a resposta DEVE marcar `isError` e o servidor DEVE continuar atendendo novas mensagens

## ADDED Requirements

### Requirement: Bridge legado selecionado por conexão

O servidor DEVE selecionar o modo dual-era pelo início da conexão: requisições modernas com `_meta` continuam no protocolo moderno sem handshake, enquanto um `initialize` legado em conexão nova ativa o bridge legado restrito ao processo stdio, sem estado global. Após a conexão ter usado protocolo moderno, `initialize` DEVE retornar JSON-RPC `-32601` nomeando `2026-07-28`. `notifications/initialized` DEVE ser aceito sem resposta.

#### Scenario: `initialize` legado ativa o bridge

- **WHEN** uma conexão nova envia `initialize` legado suportado
- **THEN** o servidor DEVE ativar o modo legado nessa conexão e responder conforme a negociação de versão legada

#### Scenario: Notificação `initialized`

- **WHEN** o cliente envia `notifications/initialized` no modo legado
- **THEN** o servidor NÃO DEVE responder e DEVE continuar atendendo

#### Scenario: `initialize` após requisição moderna

- **WHEN** a conexão já usou uma requisição moderna e recebe `initialize`
- **THEN** o servidor DEVE responder com erro JSON-RPC `-32601` cuja mensagem nomeia `2026-07-28`

#### Scenario: Conexão moderna sem handshake

- **WHEN** o cliente inicia com `server/discover` ou outra requisição moderna
- **THEN** o servidor DEVE permanecer no modo moderno, sem exigir `initialize`

### Requirement: Negociação de versões no `initialize` legado

As versões legadas suportadas DEVEM ser `2024-11-05`, `2025-03-26`, `2025-06-18` e `2025-11-25`. Quando a versão solicitada for suportada, o servidor DEVE responder `result` válido com a mesma `protocolVersion`, `serverInfo` e `capabilities.tools`. Quando não suportada, DEVE responder `result` válido com `2025-11-25`, sem `-32022` nem `-32601`, sem encerrar o processo; o cliente decide se desconecta.

#### Scenario: Versão legada suportada

- **WHEN** o `initialize` solicita uma das versões legadas suportadas
- **THEN** o servidor DEVE devolver a mesma `protocolVersion`, com `serverInfo` e `capabilities.tools`

#### Scenario: Versão legada não suportada

- **WHEN** o `initialize` solicita uma versão fora da allowlist legada
- **THEN** o servidor DEVE devolver `result` válido com `protocolVersion` `2025-11-25`, sem erro JSON-RPC

#### Scenario: Servidor sobrevive à versão não suportada

- **WHEN** o cliente envia `initialize` com versão não suportada e depois uma requisição válida
- **THEN** o servidor DEVE continuar atendendo a requisição seguinte sem encerrar

### Requirement: Shim de métodos legados

No modo legado, o servidor DEVE traduzir `ping`, `tools/list` e `tools/call` para o mesmo núcleo e catálogo do modo moderno, suprindo internamente `_meta` com a versão negociada e as capacidades capturadas do cliente. As respostas DEVEM preservar `content`, `structuredContent` e erros recuperáveis sem `isError`, omitindo campos exclusivos de `2026-07-28`. Métodos desconhecidos DEVEM retornar `-32601` sem encerrar.

#### Scenario: `tools/list` legado

- **WHEN** o cliente legado envia `tools/list`
- **THEN** o servidor DEVE devolver o mesmo catálogo de tools do modo moderno em ordem alfabética

#### Scenario: `tools/call` legado

- **WHEN** o cliente legado envia `tools/call` com argumentos válidos
- **THEN** o servidor DEVE executar a tool no núcleo e devolver `content` e `structuredContent`, sem campos exclusivos de `2026-07-28`

#### Scenario: Erro recuperável no modo legado

- **WHEN** uma tool legada devolve erro de domínio ou de validação
- **THEN** a resposta DEVE conter o erro estruturado sem `isError`

#### Scenario: Falha interna no modo legado

- **WHEN** ocorre falha interna não tratada em uma tool legada
- **THEN** a resposta DEVE marcar `isError` e o servidor DEVE continuar atendendo

#### Scenario: Método legado desconhecido

- **WHEN** o cliente legado envia um método não suportado
- **THEN** o servidor DEVE responder com erro JSON-RPC `-32601`, sem encerrar
