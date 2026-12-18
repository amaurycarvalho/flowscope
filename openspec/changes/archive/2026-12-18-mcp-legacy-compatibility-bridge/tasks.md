# Tasks

## 1. Modo moderno e estado dual-era

- [x] 1.1 Separar em `src/flowscope/presentation/navegacao.py` as allowlists `REVISOES_MODERNAS`, `REVISOES_LEGADAS` e `REVISAO_LEGADA_MAIS_RECENTE`, mantendo `REVISAO_PROTOCOLO = "2026-07-28"` e `REVISOES_SUPORTADAS` coerentes; verificar com `pytest tests/test_presentation/test_mcp.py -k Discover` que `server/discover` continua anunciando `2026-07-28`.
- [x] 1.2 Adicionar estado de conexão em `ServidorMCP` (modo moderno/legado, protocolo e capacidades negociados) e tratar requisições modernas com `_meta.protocolVersion` obrigatório: ausente retorna `-32602`; não suportada retorna `-32022` com `data.supported` e `data.requested`; verificar com novos testes unitários em `tests/test_presentation/test_mcp.py` cobrindo `server/discover` e `ping`/`tools/list`/`tools/call` com e sem `_meta`.
- [x] 1.3 Garantir que uma conexão que usou protocolo moderno permaneça moderna e que `initialize` posterior retorne `-32601` nomeando `2026-07-28`; verificar com teste unitário específico em `tests/test_presentation/test_mcp.py`.

## 2. Bridge legado e shim

- [x] 2.1 Implementar a negociação do `initialize` legado para `2024-11-05`, `2025-03-26`, `2025-06-18` e `2025-11-25`: versão suportada devolve a mesma versão com `serverInfo` e `capabilities.tools`; versão não suportada devolve `result` válido com `2025-11-25` sem `-32022`/`-32601`; `protocolVersion` ausente/não textual devolve `-32602`; verificar com testes unitários em `tests/test_presentation/test_mcp.py` e conferir que o servidor atende uma requisição após versão não suportada.
- [x] 2.2 Aceitar `notifications/initialized` sem resposta e traduzir `ping`, `tools/list` e `tools/call` legados para o despacho compartilhado, suprindo `_meta` interno com versão e capacidades capturadas; método desconhecido retorna `-32601`; verificar com testes unitários cobrindo handshake, listagem, chamada válida, erro recuperável sem `isError`, falha interna com `isError` e notificação `initialized`.
- [x] 2.3 Garantir que envelopes legados omitam campos exclusivos de `2026-07-28` e preservem `content`/`structuredContent` e os demais fluxos (`notifications/cancelled`, `ping`, erros de schema recuperáveis); verificar com testes unitários em `tests/test_presentation/test_mcp.py`.

## 3. Documentação e verificação integrada

- [x] 3.1 Atualizar `docs/misc/mcp.md` com o modo dual-era, a allowlist legada, a regra de negociação do `initialize` (incluindo fallback `2025-11-25`), a validação obrigatória de `_meta`, o `-32022` e os exemplos de resposta; verificar que os exemplos documentados correspondem aos cenários testados.
- [x] 3.2 Executar `make lint`, `make complexity` e `pytest tests/test_presentation/test_mcp.py` e corrigir eventuais falhas de estilo, complexidade ou teste.

## Workflow follow-up

- Execução manual opcional pelo usuário: `make test` e/ou `make quality-gate` caso deseje verificação completa.
- Arquivar a change após revisão e implementação aprovadas.
