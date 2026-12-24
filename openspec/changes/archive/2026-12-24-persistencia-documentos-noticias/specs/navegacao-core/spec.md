# Spec Delta

## MODIFIED Requirements

### Requirement: Operações canônicas do núcleo

O núcleo DEVE suportar exatamente as operações `listar`, `obter`, `contar`, `existe`, `buscar`, `buscar_semantico`, `buscar_textual`, `data_referencia` e o manifesto de navegação. A operação `data_referencia` NÃO DEVE exigir campos e DEVE devolver a data de referência resolvida da última carga de fundamentos. O núcleo NÃO DEVE expor operações de reset de navegação nem de execução em lote. Operações DEVEM ser executadas na ordem em que são submetidas, com resultado por operação e sem timestamps.

#### Scenario: Operação desconhecida é recusada

- **WHEN** uma operação fora do conjunto canônico é submetida
- **THEN** o núcleo DEVE devolver erro estruturado com motivo de operação desconhecida e a lista de operações válidas

#### Scenario: Reset e lote não existem no núcleo

- **WHEN** o catálogo de operações do núcleo é enumerado
- **THEN** ele NÃO DEVE conter operações de reset de navegação nem de execução em lote

#### Scenario: Data de referência resolvida

- **WHEN** a operação `data_referencia` é executada sem campos
- **THEN** o núcleo DEVE devolver a data de referência resolvida (marcador `last_fundamentals` ou fallback `last_date`), sem consultar a rede

#### Scenario: Busca textual é operação canônica

- **WHEN** o catálogo de operações do núcleo é enumerado
- **THEN** ele DEVE conter `buscar_textual` além das demais operações canônicas

### Requirement: Ordenação determinística das listagens

As operações que devolvem conjuntos (`listar`, `buscar`, `buscar_semantico`, `buscar_textual`) DEVEM devolver os itens em ordem determinística e estável, para que a paginação por cursor seja reproduzível. `listar`, `buscar` e `buscar_semantico` DEVEM ordenar pelo caminho canônico; `buscar_textual` DEVE ordenar por relevância decrescente com desempate pelo caminho canônico e, em seguida, pelo campo.

#### Scenario: Ordem estável entre chamadas

- **WHEN** a mesma listagem é solicitada duas vezes sem mudança de estado
- **THEN** a ordem dos itens DEVE ser idêntica

#### Scenario: Ordem da busca textual é estável
- **WHEN** a mesma busca textual é solicitada duas vezes sem mudança de estado
- **THEN** os resultados DEVEM ter a mesma ordem por relevância e o mesmo desempate por caminho e campo

### Requirement: Paginação por cursor opaco

As operações `listar`, `buscar`, `buscar_semantico` e `buscar_textual` DEVEM aceitar um argumento opcional `cursor` e DEVEM devolver `nextCursor` apenas quando houver mais resultados; a ausência de `nextCursor` DEVE significar fim dos resultados. O cursor DEVE ser um token opaco para o cliente, codificado de forma determinística e autocontida, contendo a versão, a operação, o caminho e a posição; ele NÃO DEVE depender de estado de sessão do servidor. Um cursor malformado, de versão desconhecida ou originado de outra operação ou caminho DEVE ser recusado com erro estruturado recuperável `cursor_invalido`. `listar` DEVE aplicar tamanho de página padrão de 100 itens, `buscar` DEVE manter o limite de 50 resultados, `buscar_semantico` DEVE manter o limite de 20 resultados e `buscar_textual` DEVE manter o limite de 20 resultados.

#### Scenario: Continuação por cursor

- **WHEN** uma listagem devolve `nextCursor` e o cliente repete a operação com esse cursor
- **THEN** o núcleo DEVE devolver a página seguinte e omitir `nextCursor` quando a listagem terminar

#### Scenario: Fim dos resultados

- **WHEN** todos os itens disponíveis já foram devolvidos
- **THEN** a resposta NÃO DEVE conter `nextCursor`

#### Scenario: Cursor inválido

- **WHEN** o cliente envia um cursor malformado, de versão desconhecida ou pertencente a outra operação ou caminho
- **THEN** o núcleo DEVE devolver erro estruturado com motivo `cursor_invalido` e uma dica de recuperação, sem encerrar o fluxo

#### Scenario: Paginação é sensível a mudança de estado

- **WHEN** o estado local muda entre duas páginas
- **THEN** a paginação DEVE ser tratada como melhor esforço, podendo deslocar itens, e o cliente DEVE poder refazer a operação para uma nova visão

#### Scenario: Cursor na busca textual
- **WHEN** o cliente repete `buscar_textual` com o `cursor` devolvido
- **THEN** o núcleo DEVE devolver a página seguinte sem repetir resultados já entregues

### Requirement: Limites canônicos da navegação

O núcleo DEVE aplicar os limites canônicos da navegação de forma centralizada: no máximo 50 resultados por `buscar`, no máximo 20 resultados por `buscar_textual`, trecho de no máximo 200 caracteres por resultado de busca, consulta textual de no máximo 500 caracteres, página de até 12.000 caracteres por `obter` de conteúdo pesado, timeout de 100 ms por regex, bloqueio de padrões regulares catastróficos e teto de 4.000 tokens do manifesto. As superfícies DEVEM consumir esses limites do núcleo, sem redefini-los.

#### Scenario: Busca truncada sinaliza

- **WHEN** `buscar` casa mais de 50 nós
- **THEN** o resultado DEVE ser truncado em 50 e sinalizado como truncado

#### Scenario: Timeout de regex

- **WHEN** uma busca excede 100 ms
- **THEN** o núcleo DEVE abortar a busca e devolver erro estruturado com motivo de timeout de regex

#### Scenario: Busca textual truncada sinaliza
- **WHEN** `buscar_textual` excede 20 resultados
- **THEN** o resultado DEVE ser truncado em 20 e sinalizado como truncado

#### Scenario: Consulta textual longa é recusada
- **WHEN** a consulta de `buscar_textual` excede 500 caracteres
- **THEN** o núcleo DEVE devolver erro estruturado `consulta_invalida` com dica, sem consultar o índice
