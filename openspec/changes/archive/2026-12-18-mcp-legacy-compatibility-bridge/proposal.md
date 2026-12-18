# Proposal

## Why

O servidor MCP do FlowScope implementa apenas a revisão moderna `2026-07-28`, que não usa handshake `initialize`, e rejeita clientes MCP legados (como o opencode) com `-32601`, impedindo o uso das tools mesmo quando o protocolo moderno funciona via chamadas diretas com `_meta`. Além disso, o modo moderno ainda diverge da especificação ao aceitar requisições sem `_meta` e ao responder `-32602` em vez de `-32022` para versões não suportadas.

## What Changes

- Adicionar um bridge de compatibilidade legada, restrito à conexão stdio, ativado por um `initialize` legado, mantendo o protocolo moderno `2026-07-28` como padrão e inalterado para requisições com metadados modernos.
- Suportar todas as revisões legadas da história do MCP: `2024-11-05`, `2025-03-26`, `2025-06-18` e `2025-11-25`.
- No `initialize` legado:
  - versão suportada retorna `result` válido com a mesma `protocolVersion`, `serverInfo` e `capabilities.tools`;
  - versão não suportada retorna `result` válido com a versão legada mais recente suportada (`2025-11-25`), sem `-32022`/`-32601` e sem encerrar o processo, deixando a decisão de desconexão para o cliente.
- Aceitar `notifications/initialized` sem resposta e traduzir métodos legados suportados (`ping`, `tools/list`, `tools/call`) para o núcleo e catálogo atuais, injetando internamente `_meta` com a versão negociada e as capacidades capturadas do cliente.
- Emitir envelopes legados compatíveis, preservando `content`, `structuredContent` e erros recuperáveis sem `isError`, omitindo campos exclusivos de `2026-07-28`.
- **BREAKING** no modo moderno: exigir `_meta.protocolVersion` nas requisições modernas, retornando `-32602` quando ausente, e retornar JSON-RPC `-32022` (`UnsupportedProtocolVersionError`) com `data.supported` e `data.requested` para versão não suportada.
- Após a conexão ter usado protocolo moderno, `initialize` retorna `-32601` nomeando `2026-07-28`.
- Manter os erros de validação de schema como erros recuperáveis (`schema_invalido`, sem `isError`) e reservar `isError` para falhas internas não tratadas.
- Explicitamente fora do escopo: `search_source`, `scannedFiles`, E5 de diretório vazio, 28 tools, caminhos de workspace, `invalid_path` e envelope `ok: false`, pois não existem no FlowScope atual.

## Capabilities

### New Capabilities

Nenhuma.

### Modified Capabilities

- `mcp-server`: negociação dual-era com bridge legado por conexão, shim de tradução das versões legadas suportadas, diagnósticos e códigos de erro do modo moderno conformes à especificação, e esclarecimento do contrato de erros recuperáveis.

## Impact

- Código: `src/flowscope/presentation/navegacao.py`, `tests/test_presentation/test_mcp.py`.
- Documentação: `docs/misc/mcp.md`.
- Especificação: `openspec/specs/mcp-server/spec.md` (via delta desta change).
- Sem novas dependências, sem transporte de rede e sem alteração do catálogo de tools.
