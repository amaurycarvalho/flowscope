# busca-textual-fts5 Specification

## Purpose

Manter um índice lexical FTS5 sincronizado com os textos e metadados persistidos de documentos e notícias, com consulta sanitizada, ranking, snippets e uma operação de busca compartilhada pelo Chat AI, CLI, MCP e mapa mental.

## Requirements

### Requirement: Índice lexical sincronizado com o conteúdo persistido

O sistema DEVE manter um índice FTS5 de conteúdo externo sobre os campos pesquisáveis persistidos (`titulo`, `resumo` e `texto`) de documentos e notícias. Inclusão, atualização e remoção de conteúdo DEVEM sincronizar o índice na mesma transação da escrita persistida; o índice é derivado e reconstruível a partir do conteúdo persistido, nunca fonte de verdade.

#### Scenario: Indexação na gravação
- **WHEN** o texto ou resumo de um documento é gravado com sucesso
- **THEN** o índice DEVE refletir o novo conteúdo na mesma transação

#### Scenario: Remoção sincronizada
- **WHEN** um documento ou notícia é removido por deduplicação ou poda
- **THEN** suas entradas DEVEM deixar de casar na busca lexical

#### Scenario: Rebuild repara divergência
- **WHEN** o índice está ausente ou divergente do conteúdo persistido
- **THEN** a reconstrução DEVE regenerá-lo fielmente a partir do conteúdo persistido

#### Scenario: Falha de gravação não deixa índice parcial
- **WHEN** a gravação transacional falha após atualizar o índice
- **THEN** o índice e o conteúdo DEVEM ser revertidos juntos

### Requirement: Tokenização e normalização lexical em português

A busca lexical DEVE tratar palavras do português sem diferenciar maiúsculas/minúsculas nem acentos, tokenizando o texto por palavras e preservando números e tokens alfanuméricos como identificadores de ticker. A normalização DEVE ser uniforme entre indexação e consulta.

#### Scenario: Consulta sem acento encontra texto acentuado
- **WHEN** a consulta usa `informacao` e o texto contém `informação`
- **THEN** o documento DEVE casar na busca lexical

#### Scenario: Caixa indiferente
- **WHEN** a consulta usa `PETR4` e o texto contém `petr4`
- **THEN** o documento DEVE casar na busca lexical

#### Scenario: Ticker preservado como token
- **WHEN** a consulta é o ticker `PETR4` e o texto menciona `PETR4` como palavra isolada
- **THEN** o documento DEVE casar sem exigir correspondência dentro de outro token alfanumérico

### Requirement: Sanitização e segurança da consulta lexical

A consulta do usuário DEVE ser tratada como dado e convertida em termos sanitizados/escapados antes de qualquer `MATCH`, sem interpretar operadores nativos do FTS5 vindos do usuário. As consultas DEVEM usar parâmetros, ser somente leitura e converter erro de sintaxe ou consulta inválida em erro estruturado recuperável, sem executar SQL arbitrário.

#### Scenario: Operador FTS tratado como texto
- **WHEN** a consulta contém operadores como `NEAR`, `OR`, `*` ou aspas
- **THEN** eles DEVEM ser escapados como termos comuns e NÃO DEVEM alterar a semântica da busca

#### Scenario: Consulta vazia ou inválida
- **WHEN** a consulta está vazia, excede o tamanho máximo ou não tem termo válido
- **THEN** o sistema DEVE devolver erro estruturado `consulta_invalida` com dica

#### Scenario: Indexação não injeta SQL
- **WHEN** o texto indexado contém sintaxe SQL ou de busca
- **THEN** ele DEVE permanecer como conteúdo comum e a consulta DEVE usar parâmetros

### Requirement: Ranking, snippets e determinismo da busca

Os resultados da busca lexical DEVEM ser ordenados por relevância decrescente com desempate determinístico pelo caminho canônico. Cada resultado DEVE conter caminho, campo correspondente e trecho textual de no máximo 200 caracteres, com paginação estável por cursor e sinalização de truncamento quando exceder o limite.

#### Scenario: Relevância com desempate estável
- **WHEN** duas consultas iguais são executadas sem mudança de estado
- **THEN** os resultados DEVEM aparecer na mesma ordem, com relevância decrescente e caminho como desempate

#### Scenario: Trecho limitado
- **WHEN** um casamento ocorre em um texto muito longo
- **THEN** o trecho retornado DEVE ter no máximo 200 caracteres e apontar o caminho do nó correspondente

#### Scenario: Resultados truncados
- **WHEN** a busca excede o limite de 20 resultados
- **THEN** a resposta DEVE ser truncada em 20 e sinalizar truncamento

### Requirement: Operação canônica `buscar_textual`

O núcleo de navegação DEVE suportar a operação `buscar_textual(caminho, consulta, max, cursor)`, com `caminho` obrigatório e restrito aos prefixos `/`, `/documentos`, `/documentos/<ticker>`, `/noticias` e `/noticias/<grupo>`. Os resultados DEVEM usar o mesmo formato de `buscar` com caminhos canônicos existentes na árvore; hits sem nó correspondente DEVEM ser omitidos. Sem fonte SQLite/FTS ativa, a operação DEVE responder `indice_indisponivel` com dica de fallback.

#### Scenario: Busca no escopo de documentos
- **WHEN** a operação é chamada com caminho `/documentos` ou `/documentos/PETR4`
- **THEN** apenas documentos do escopo DEVEM casar, retornando caminhos `/documentos/<ticker>/<chave>/...` existentes na árvore

#### Scenario: Busca no escopo de notícias
- **WHEN** a operação é chamada com caminho `/noticias` ou `/noticias/<grupo>`
- **THEN** apenas notícias do escopo DEVEM casar, retornando caminhos `/noticias/<grupo>/<chave>/...` existentes na árvore

#### Scenario: Escopo inválido
- **WHEN** o caminho informado não existe ou não é um prefixo de busca suportado
- **THEN** o núcleo DEVE devolver erro estruturado de caminho inválido com dica

#### Scenario: Índice indisponível
- **WHEN** a fonte ativa ainda é o legado ou o índice não está disponível
- **THEN** a operação DEVE responder `indice_indisponivel` com dica de usar `buscar(caminho, regex, em=[...])` ou `obter(caminho)`

#### Scenario: Resultado sem nó na árvore
- **WHEN** um hit do índice não corresponde a um nó existente na árvore corrente
- **THEN** ele NÃO DEVE ser retornado com caminho inválido

### Requirement: Exposição da busca textual no MCP e na CLI

O servidor MCP DEVE expor a operação como tool somente-leitura `nav_buscar_textual`, com schema estrito aceitando `caminho`, `consulta`, `max` e `cursor`, e a CLI DEVE oferecer o subcomando equivalente `nav buscar-textual`, ambos reusando o mesmo núcleo e produzindo os mesmos resultados, limites, paginação e erros.

#### Scenario: Tool MCP listada e invocada
- **WHEN** o cliente envia `tools/list` e depois `tools/call` para `nav_buscar_textual`
- **THEN** a tool DEVE constar em ordem alfabética com anotações somente-leitura e devolver o resultado estruturado do núcleo

#### Scenario: Paridade CLI e MCP
- **WHEN** a mesma busca textual é executada pela CLI e pelo MCP
- **THEN** o resultado estruturado DEVE ser o mesmo

#### Scenario: Schema inválido no MCP
- **WHEN** o cliente omite `caminho` ou `consulta`, ou envia `max` acima de 20
- **THEN** o servidor DEVE devolver erro estruturado de validação sem executar a busca

### Requirement: Integração da busca textual ao protocolo do Chat AI

O protocolo da árvore de conhecimento DEVE aceitar a operação `buscar_textual`, listá-la no manifesto e orientar o fallback quando ela responder `indice_indisponivel`. Os resultados bem-sucedidos DEVEM gerar fontes consultadas como as operações de busca existentes, sem alterar `buscar` (regex) nem `buscar_semantico` (vetorial).

#### Scenario: LLM executa busca textual
- **WHEN** o Chat AI emite `buscar_textual` com caminho e consulta válidos
- **THEN** o núcleo DEVE executar a busca e agregar os resultados ao bloco do turno

#### Scenario: Fallback orientado
- **WHEN** o Chat AI recebe `indice_indisponivel` ao usar `buscar_textual`
- **THEN** o manifesto e o erro DEVEM orientar a usar `buscar(caminho, regex, em=[...])` ou `obter(caminho)`

#### Scenario: Resultados geram fontes
- **WHEN** `buscar_textual` retorna resultados com sucesso
- **THEN** os caminhos retornados DEVEM integrar as fontes consultadas, deduplicados e em ordem determinística

### Requirement: Pré-filtro lexical de notícias no mapa mental

Quando a fonte persistida e o FTS5 estiverem ativos, a coleta de notícias candidatas do mapa mental DEVE usar o índice lexical para localizar notícias que mencionam o ticker em título, resumo ou texto, preservando a ordem determinística, os tetos atuais e a validação exata da menção ao ticker. Apenas os candidatos DEVEM ter o texto carregado do repositório; sem índice ativo, a coleta DEVE usar o caminho legado.

#### Scenario: Candidatos vêm do índice lexical
- **WHEN** o mapa mental coleta notícias de um ticker com o FTS5 ativo
- **THEN** as notícias candidatas DEVEM ser obtidas pelo índice, ordenadas como no catálogo, dentro do teto atual e validadas pela menção exata ao ticker

#### Scenario: Notícia que não menciona o ticker não entra
- **WHEN** o índice retorna falso positivo que não contém o ticker como token isolado
- **THEN** a validação exata DEVE descartar a notícia

#### Scenario: Fallback sem índice
- **WHEN** a fonte ativa é o legado ou o índice está indisponível
- **THEN** a coleta DEVE usar a varredura legada sem interromper a geração do mapa

#### Scenario: Equivalência de candidatos na importação
- **WHEN** a equivalência do domínio `documentos_noticias` é validada
- **THEN** os candidatos de notícias por ticker obtidos pelo índice DEVEM coincidir com a varredura legada no corpus importado

#### Scenario: Evidências permanecem nas fontes coletadas
- **WHEN** o ciclo investigativo do mapa mental recupera evidências entre fontes
- **THEN** ele DEVE continuar usando apenas as fontes coletadas e triadas, sem buscar trechos fora desse conjunto

### Requirement: Disponibilidade, falha e reconstrução do índice

A busca textual e o pré-filtro do mapa mental DEVEM degradar de forma explícita e sem erro fatal quando o índice não estiver disponível ou falhar. Falhas de consulta DEVEM ser registradas em log; o mapa mental DEVE recorrer ao caminho legado e o núcleo DEVE devolver erro estruturado recuperável.

#### Scenario: Falha na consulta lexical
- **WHEN** o índice lança erro durante uma busca textual
- **THEN** o núcleo DEVE devolver erro estruturado recuperável e continuar apto a novas operações

#### Scenario: Falha no pré-filtro do mapa
- **WHEN** a consulta lexical falha durante a coleta de notícias do mapa
- **THEN** a falha DEVE ser registrada e a coleta DEVE usar o caminho legado
