# Spec Delta

## MODIFIED Requirements

### Requirement: Catálogo de tools `nav_*`

O servidor DEVE expor as operações de navegação como tools MCP independentes — `nav_listar`, `nav_obter`, `nav_contar`, `nav_existe`, `nav_buscar`, `nav_buscar_semantico`, `nav_buscar_textual`, `nav_data_referencia` e `nav_manifesto` — descobertas por `tools/list` e invocadas por `tools/call`. `tools/list` DEVE devolver todas as tools em ordem alfabética estável. Cada tool DEVE trazer `title` e as anotações `readOnlyHint`, `destructiveHint`, `idempotentHint` e `openWorldHint`, conforme a tabela:

| Tool                   | `readOnlyHint` | `destructiveHint` | `idempotentHint` | `openWorldHint` |
| ---------------------- | -------------- | ----------------- | ---------------- | --------------- |
| `nav_listar`           | true           | false             | true             | false           |
| `nav_obter`            | true           | false             | true             | false           |
| `nav_contar`           | true           | false             | true             | false           |
| `nav_existe`           | true           | false             | true             | false           |
| `nav_buscar`           | true           | false             | true             | false           |
| `nav_buscar_semantico` | true           | false             | true             | false           |
| `nav_buscar_textual`   | true           | false             | true             | false           |
| `nav_data_referencia`  | true           | false             | true             | false           |
| `nav_manifesto`        | true           | false             | true             | false           |

O servidor NÃO DEVE expor tools de reset de navegação nem de execução em lote. As tools do grupo `calendario_*` são definidas em requisito próprio e NÃO DEVEM alterar o conjunto das nove tools `nav_*`.

#### Scenario: Listagem determinística
- **WHEN** o cliente envia `tools/list`
- **THEN** o servidor DEVE devolver as nove tools `nav_*` e as tools `calendario_*` em ordem alfabética, cada uma com `title` e anotações completas

#### Scenario: Tool desconhecida
- **WHEN** o cliente invoca `tools/call` com um nome de tool inexistente
- **THEN** o servidor DEVE devolver erro JSON-RPC de tool não encontrada, sem encerrar

### Requirement: Schemas de entrada das tools

As tools DEVEM declarar schemas de entrada estritos e validados. `nav_listar`, `nav_contar` e `nav_existe` DEVEM exigir `caminho`. `nav_obter` DEVE exigir `caminho` e aceitar `offset` (inteiro, mínimo 0, padrão 0) e `limite` (inteiro, mínimo 1, máximo 12.000, padrão 12.000). `nav_buscar` DEVE exigir `caminho` e `regex` e aceitar `em` (lista de nomes de campos) e `max` (inteiro, mínimo 1, máximo 50, padrão 50). `nav_buscar_semantico` DEVE exigir `caminho` e `consulta` e aceitar `max` (inteiro, mínimo 1, máximo 20, padrão 10). `nav_buscar_textual` DEVE exigir `caminho` e `consulta` e aceitar `max` (inteiro, mínimo 1, máximo 20, padrão 10). As tools com paginação (`nav_listar`, `nav_buscar`, `nav_buscar_semantico`, `nav_buscar_textual`) DEVEM aceitar um `cursor` opcional (texto). `nav_manifesto` NÃO DEVE exigir argumentos.

#### Scenario: Schema inválido é recusado

- **WHEN** o cliente envia argumentos que violam o schema de uma tool (ex.: `max` acima de 50 ou `caminho` ausente)
- **THEN** o servidor DEVE devolver erro estruturado de validação, sem executar a operação

#### Scenario: Cursor aceito nas tools de listagem

- **WHEN** o cliente envia `cursor` para `nav_listar`, `nav_buscar`, `nav_buscar_semantico` ou `nav_buscar_textual`
- **THEN** o servidor DEVE continuar a paginação a partir do cursor informado

#### Scenario: Schema da busca textual
- **WHEN** o cliente invoca `nav_buscar_textual` sem `consulta` ou com `max` acima de 20
- **THEN** o servidor DEVE devolver erro estruturado de validação, sem executar a busca
