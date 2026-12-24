# llm-chat-tree Specification

## Purpose

Expor o estado local do FlowScope (conhecimento, fundamentos, documentos e notícias) como uma árvore de conhecimento navegável por caminho, com manifesto estável cacheável e protocolo JSON determinístico orientado pela própria LLM.

## Requirements

### Requirement: Árvore de conhecimento cache-only resolvível por caminho

O sistema DEVE montar a árvore de conhecimento apenas a partir do estado local já em cache, sem resumir, extrair, baixar ou consultar a B3/CVM durante o chat. Todo nó DEVE ser resolvível por um caminho canônico. Nós internos DEVEM retornar os filhos imediatos (nome e metadado curto) e nós folha DEVEM retornar conteúdo. Nós sem dado (pendentes de resumo ou extração) NÃO DEVEM existir e DEVEM ser omitidos em silêncio por `listar`. A árvore NÃO DEVE conter nós internos vazios: um ramo estrutural sem itens (ex.: `/flowscope/abas` ou `/fundamentos/valores`) DEVE ser omitido por completo, em vez de existir como folha vazia. O índice de caminhos DEVE viver em memória e o conteúdo pesado DEVE ser lido do cache de arquivos sob demanda. Documentos e guidance DEVEM expor granularidade por item: `/documentos/<ticker>` DEVE ter um nó de índice e um nó interno por documento, e `/guidance/<ticker>` DEVE ter um nó de índice (ver os requisitos específicos).

#### Scenario: Navegação por caminho
- **WHEN** a LLM solicita um nó interno
- **THEN** o sistema DEVE devolver os filhos imediatos com nome e metadado curto

#### Scenario: Ramos grandes com nó interno por chave
- **WHEN** um ramo expõe itens por ticker ou por grupo (ex.: documentos e notícias)
- **THEN** ele DEVE ter um nó interno por chave (ex.: `/documentos/<ticker>` e `/documentos/<ticker>/<chave>`) cujos filhos são os conteúdos (ex.: `indice`, `curto`, `longo`, `texto`), evitando uma listagem plana de todo o ramo

#### Scenario: Conteúdo de nó folha
- **WHEN** a LLM solicita um nó folha com dado em cache
- **THEN** o sistema DEVE devolver o conteúdo daquele nó

#### Scenario: Nó sem dado é omitido
- **WHEN** um documento ou notícia não tem resumo nem texto em cache
- **THEN** o nó correspondente NÃO DEVE ser listado e NÃO DEVE ser citado

#### Scenario: Sem efeitos colaterais
- **WHEN** o chat navega a árvore
- **THEN** nenhum conteúdo DEVE ser gerado, extraído ou baixado

#### Scenario: Cache frio
- **WHEN** nenhuma fonte tem dado em cache
- **THEN** a árvore DEVE ser montada apenas com os ramos estruturais, sem erro

#### Scenario: Ramo interno vazio é omitido
- **WHEN** um ramo estrutural (ex.: `/flowscope/indicadores` ou `/fundamentos/valores`) não tem itens
- **THEN** ele NÃO DEVE existir como nó folha vazio e `existe(caminho)` DEVE ser falso, sem gerar `nao_interno` ao navegar

### Requirement: Manifesto estável como prefixo cacheável

O sistema DEVE compor um manifesto único enviado como prefixo de sistema, contendo: persona e regras, descrição da árvore, **o mapa dos caminhos canônicos de cada ramo**, metadados curtos de abas/sub-abas/indicadores/campos/grupos, o playbook de intenção→ramo, o protocolo de navegação e as listas de chaves (tickers, campos, abas, **sub-abas**, indicadores, grupos), sem valores pesados. O mapa e a descrição DEVEM listar apenas os ramos efetivamente presentes na árvore corrente, omitindo os caminhos canônicos de ramos ausentes, para não induzir a LLM a navegar caminhos inexistentes. O mapa DEVE anunciar o nó de aba (`/flowscope/abas/<aba>`) e as sub-abas. Metadados iguais ao nome do nó DEVEM ser omitidos por redundantes e metadados longos NÃO DEVEM integrar a seção de metadados (aplicado um teto curto por metadado), para que o conteúdo pesado não seja pré-injetado. O manifesto DEVE ser byte-a-byte idêntico entre turnos enquanto a assinatura do estado não mudar. O manifesto DEVE respeitar um teto de 4.000 tokens; ao estourar, o ramo mais volumoso DEVE degradar para "só chaves". A assinatura do estado DEVE ser derivada do conjunto de arquivos (hash + mtime) e da watchlist.

#### Scenario: Mapa da árvore no manifesto
- **WHEN** o manifesto é montado
- **THEN** ele DEVE descrever os caminhos canônicos de cada ramo presente (ex.: `/documentos/<ticker>/indice`, `/documentos/<ticker>/<chave>/texto`, `/noticias/<grupo>/indice`), para a LLM navegar sem adivinhar

#### Scenario: Ramo ausente não é anunciado
- **WHEN** a árvore corrente não contém um ramo (ex.: `/guidance` sem entradas ou `/flowscope/indicadores` vazio)
- **THEN** o mapa e a descrição NÃO DEVEM citar os caminhos canônicos desse ramo

#### Scenario: Abas e sub-abas anunciadas
- **WHEN** há abas com sub-abas na árvore corrente
- **THEN** o mapa DEVE anunciar `/flowscope/abas/<aba>` e a lista de chaves DEVE nomear as sub-abas de cada aba

#### Scenario: Metadado longo não integra o manifesto
- **WHEN** o metadado de um nó excede o teto curto (ex.: o texto integral de uma sub-aba)
- **THEN** a linha correspondente NÃO DEVE integrar a seção de metadados, preservando os metadados curtos e o teto de tokens

#### Scenario: Metadado redundante é omitido
- **WHEN** o metadado de um nó é igual ao seu nome
- **THEN** a linha correspondente NÃO DEVE integrar a seção de metadados do manifesto

#### Scenario: Manifesto idêntico entre turnos
- **WHEN** duas perguntas consecutivas são feitas sem mudança de estado
- **THEN** o manifesto DEVE ser byte-a-byte idêntico entre os turnos

#### Scenario: Reconstrução por mudança de estado
- **WHEN** fundamentos são recarregados, um resumo é cacheado ou a watchlist muda
- **THEN** a assinatura DEVE mudar, o manifesto DEVE ser recomputado e a navegação acumulada DEVE ser descartada

#### Scenario: Teto do manifesto
- **WHEN** o manifesto excede 4.000 tokens para a watchlist canônica
- **THEN** o ramo mais volumoso DEVE degradar para "só chaves" e um teste de regressão DEVE falhar se o teto for excedido

#### Scenario: Metadado ausente degrada
- **WHEN** não há metadado curado para uma chave
- **THEN** o manifesto DEVE exibir apenas a chave, sem erro

### Requirement: Protocolo de navegação JSON determinístico

O sistema DEVE interpretar a resposta da LLM de forma tolerante (bloco cercado, texto cru ou trecho entre a primeira `{` e a última `}`), aceitando apenas dicionário com a chave `resposta`; sem JSON reconhecido, o texto inteiro DEVE ser tratado como resposta final e o loop DEVE encerrar. O protocolo DEVE aceitar as operações `listar`, `obter`, `contar`, `existe`, `buscar`, `buscar_semantico`, `buscar_textual` e `resetar_navegacao`. Operação desconhecida, caminho inválido, campo obrigatório ausente, campo com tipo inválido, curinga fora de `contar` ou em formato não suportado, campo de busca inexistente, regex inválida ou bloqueada, uso incorreto de `listar`/`obter` e falha inesperada DEVEM ser devolvidos à LLM como erro estruturado, sem encerrar o loop, incluindo uma dica de recuperação sempre que houver uma alternativa. Resultados de busca sem casamento DEVEM trazer dica para ampliar a consulta. Quando `buscar_semantico` responder `indice_indisponivel`, o protocolo DEVE orientar a LLM a usar `buscar(caminho, regex, em=[...])` como busca determinística por campos; quando `buscar_textual` responder `indice_indisponivel`, DEVE orientar a usar `buscar` ou `obter`; o protocolo DEVE orientar a preferir o nó `indice` ou `buscar` a listar um ramo grande por inteiro. O bloco agregado de todo turno DEVE devolver um `foco` com o último caminho cujo conteúdo foi obtido com sucesso (`obter`), para resolver referências do turno seguinte. O manifesto/protocolo DEVEM orientar a LLM a **não prometer navegação futura** ("vou abrir"/"preciso ler"): quando faltarem dados, ela DEVE emitir `solicitacoes` com `resposta` nulo e só finalizar quando o conteúdo necessário já estiver no contexto, reusando o `foco` para o alvo já obtido em vez de reabri-lo. Todo erro estruturado devolvido à LLM DEVE ser registrado em log. As operações de um mesmo turno DEVEM ser executadas na ordem da lista e agregadas em um único bloco determinístico, sem timestamps.

#### Scenario: Resposta estruturada reconhecida
- **WHEN** a LLM devolve `{"resposta": null, "solicitacoes": [{"op": "contar", "caminho": "/documentos/PETR4/*"}]}`
- **THEN** o sistema DEVE executar a operação e agregar o resultado no bloco de navegação

#### Scenario: Formato não reconhecido encerra
- **WHEN** a resposta não contém um JSON com `resposta`
- **THEN** o texto inteiro DEVE ser tratado como resposta final, sem nova rodada

#### Scenario: Operação inválida devolve erro estruturado
- **WHEN** a LLM emite uma operação desconhecida ou um caminho inválido
- **THEN** o sistema DEVE devolver um erro estruturado à LLM e contabilizar a iteração

#### Scenario: Erro de navegação traz dica de recuperação
- **WHEN** a LLM usa `listar` num nó folha, `obter` num nó interno ou um caminho inexistente
- **THEN** o erro estruturado DEVE conter uma dica indicando a operação correta (`obter`, `listar` ou `existe`), permitindo a recuperação no ciclo seguinte

#### Scenario: Foco devolvido após obter
- **WHEN** a LLM executa `obter` com sucesso em um caminho
- **THEN** o bloco do turno DEVE conter `foco` com esse caminho, para o turno seguinte resolver referências como "nesse documento"

#### Scenario: Resposta não promete navegação
- **WHEN** a resposta depende de um documento que ainda não foi obtido
- **THEN** o manifesto/protocolo DEVEM orientar a LLM a emitir `solicitacoes` (com `resposta` nulo) em vez de finalizar prometendo abrir

#### Scenario: Campo com tipo inválido é recusado com dica
- **WHEN** a LLM envia `em` que não é lista, `max` que não é inteiro positivo, ou `caminho`/`regex`/`consulta` que não são texto
- **THEN** o sistema DEVE devolver erro estruturado `tipo_invalido` com a dica do tipo esperado, sem derrubar o loop

#### Scenario: Curinga usado fora de contar
- **WHEN** a LLM usa `*` no caminho de `listar`, `obter`, `existe`, `buscar` ou `buscar_textual`
- **THEN** o erro estruturado DEVE ter motivo `caminho_com_curinga` e dica de que o curinga só é aceito em `contar`

#### Scenario: Curinga em formato não suportado
- **WHEN** a LLM usa um curinga que não é o sufixo `/*` em `contar` (ex.: `/*/x`)
- **THEN** o erro estruturado DEVE ter motivo `curinga_invalido` e dica de usar um único `*` no final do caminho

#### Scenario: Busca com campo inexistente
- **WHEN** a LLM emite `buscar` com `em` nomeando campos que não existem no ramo
- **THEN** o erro estruturado DEVE ter motivo `campo_inexistente` e listar os campos disponíveis

#### Scenario: Busca sem casamento orienta ampliar
- **WHEN** `buscar` é válido mas nenhum nó casa
- **THEN** o resultado DEVE conter uma dica para verificar a grafia, ampliar os termos ou `listar(caminho)`

#### Scenario: Busca textual é aceita no protocolo
- **WHEN** a LLM emite `buscar_textual` com caminho e consulta válidos
- **THEN** o sistema DEVE executar a busca lexical e agregar os resultados ao bloco do turno

#### Scenario: Busca textual sem índice orienta alternativa
- **WHEN** a LLM emite `buscar_textual` e recebe `indice_indisponivel`
- **THEN** o manifesto e o erro DEVEM orientar a usar `buscar(caminho, regex, em=[...])` ou `obter(caminho)` em vez de desistir ou listar o ramo inteiro

#### Scenario: Caminho inexistente sugere o ancestral existente
- **WHEN** um caminho não existe, mesmo que o pai imediato também não exista (ex.: uma chave de notícia errada)
- **THEN** a dica de `caminho_invalido` DEVE indicar `listar(<ancestral>)` com o **ancestral existente mais próximo**, e não um caminho também inválido

#### Scenario: Campo carregado sob demanda não é campo inexistente
- **WHEN** `buscar` usa `em` com um campo cujo valor é carregado sob demanda (ex.: `texto` de documentos e notícias)
- **THEN** o sistema NÃO DEVE acusar `campo_inexistente`; sem casamento, DEVE orientar `obter(caminho)` para ler o conteúdo pesado

#### Scenario: Busca semântica valida o caminho
- **WHEN** a LLM emite `buscar_semantico` com um caminho inexistente
- **THEN** o erro estruturado DEVE ter motivo `caminho_invalido` (não `indice_indisponivel`)

#### Scenario: Regex com sintaxe inválida
- **WHEN** a LLM envia um regex sintaticamente inválido
- **THEN** o erro estruturado DEVE ter motivo `regex_invalida` e dica para corrigir a sintaxe, distinto de `regex_bloqueada`

#### Scenario: Falha inesperada vira erro recuperável
- **WHEN** uma operação falha de forma inesperada
- **THEN** o sistema DEVE devolver erro estruturado `erro_interno` com dica de tentar outra abordagem, sem encerrar o loop

#### Scenario: Busca semântica sem backend orienta alternativa
- **WHEN** a LLM emite `buscar_semantico` sem índice vetorial e recebe `indice_indisponivel`
- **THEN** o manifesto e o prompt DEVEM orientar a usar `buscar(caminho, regex, em=[...])` (determinística por campos) em vez de desistir da busca ou listar o ramo inteiro

#### Scenario: Ramo grande é pesquisado, não listado
- **WHEN** a LLM precisa de um item em um ramo grande (ex.: `/noticias/Geral`)
- **THEN** o manifesto DEVE orientá-la a usar o nó `indice`, `buscar` ou `buscar_textual`, evitando `listar` de todo o ramo

#### Scenario: Erro de navegação é registrado em log
- **WHEN** qualquer erro estruturado é devolvido à LLM
- **THEN** o sistema DEVE registrar em log a operação, o caminho, o motivo e o detalhe do erro

#### Scenario: Agregação determinística
- **WHEN** a LLM emite múltiplas operações no mesmo turno
- **THEN** elas DEVEM ser executadas na ordem da lista e agregadas em um único bloco estável

#### Scenario: Limite de operações por turno
- **WHEN** a LLM emite mais de 8 operações em um turno
- **THEN** o excedente DEVE ser recusado com erro estruturado

### Requirement: Reuso e invalidação da navegação

O sistema DEVE reusar os turnos de navegação de perguntas anteriores no contexto, mantendo-os em cota própria. O descarte por estouro de cota DEVE remover os pares `(assistant, resultado)` mais antigos em conjunto, nunca deixando um assistant órfão. A navegação acumulada DEVE ser descartada automaticamente quando a assinatura do estado mudar, ao acionar "Limpar" e quando a LLM pedir `resetar_navegacao`.

#### Scenario: Reuso entre perguntas
- **WHEN** uma nova pergunta é feita e a navegação anterior ainda está na cota
- **THEN** os turnos de navegação anteriores DEVEM permanecer no contexto e poder responder à nova pergunta

#### Scenario: Descarte em pares
- **WHEN** a cota de navegação estoura
- **THEN** os pares mais antigos DEVEM ser descartados em conjunto, sem assistant órfão

#### Scenario: Invalidação por estado
- **WHEN** a assinatura do estado muda
- **THEN** toda a navegação acumulada DEVE ser descartada

#### Scenario: Reset pedido pela LLM
- **WHEN** a LLM emite `resetar_navegacao`
- **THEN** o sistema DEVE descartar o histórico de navegação e confirmar a operação

### Requirement: Segurança da busca por regex

A operação `buscar` DEVE aplicar expressão regular com timeout de 100 ms, no máximo 50 resultados por busca (truncando com `truncado: true`) e varredura em disco limitada a 500 ms ou 200 arquivos. O sistema DEVE bloquear padrões catastróficos (lookarounds aninhados, `.*` ilimitado e backreferences), devolvendo erro estruturado com motivo. Campos quentes (tickers e títulos) DEVEM ter índice em memória para acelerar a busca sem tocar disco no caso comum.

#### Scenario: Busca com resultado
- **WHEN** a LLM emite `buscar` com um regex válido que casa nós
- **THEN** o sistema DEVE devolver os nós e metadados que casam, respeitando o limite de resultados

#### Scenario: Timeout de regex
- **WHEN** uma busca excede 100 ms
- **THEN** o sistema DEVE abortar a busca e devolver erro estruturado com motivo `timeout_regex`

#### Scenario: Padrão catastrófico bloqueado
- **WHEN** o regex contém lookarounds aninhados, `.*` ilimitado ou backreference
- **THEN** a busca DEVE ser recusada com erro estruturado pedindo regex mais simples

#### Scenario: Resultado truncado
- **WHEN** a busca casa mais de 50 nós
- **THEN** o resultado DEVE ser truncado em 50 e sinalizado com `truncado: true`

### Requirement: Recuperação semântica opcional

A operação `buscar_semantico` DEVE existir no protocolo da árvore, mas o backend vetorial NÃO DEVE ser obrigatório. Quando não houver índice vetorial, a operação DEVE retornar resultado vazio com um motivo estruturado (`indice_indisponivel`) e o chat DEVE seguir na navegação lexical. A presença ou ausência do backend NÃO DEVE alterar o manifesto nem o protocolo.

#### Scenario: Sem backend vetorial
- **WHEN** a LLM emite `buscar_semantico` e não há índice vetorial
- **THEN** a operação DEVE retornar vazio com motivo `indice_indisponivel`, sem erro fatal

#### Scenario: Backend vetorial disponível
- **WHEN** há índice vetorial e a LLM emite `buscar_semantico`
- **THEN** a operação DEVE devolver os nós recuperados, sem alterar o manifesto

#### Scenario: Manifesto independente do backend
- **WHEN** o backend vetorial é adicionado ou removido
- **THEN** o manifesto e a assinatura do estado DEVEM permanecer inalterados

### Requirement: Ramo /guidance da árvore de conhecimento

A árvore de conhecimento DEVE expor um ramo `/guidance` com o guidance avaliado em cache, agrupado por ticker, ano e mês da data do relatório, com uma folha por entrada de guidance que possua valor. Cada folha DEVE ter como conteúdo o texto formatado do guidance e o rótulo curado do Relatório Gerencial associado. O ramo DEVE ser montado apenas a partir do ledger em cache, sem avaliar, alterar ou reextrair nada, e DEVEM ser omitidos os tickers sem entrada de guidance com valor.

#### Scenario: Navegação do guidance
- **WHEN** a LLM lista `/guidance/<ticker>` e obtém uma folha de guidance
- **THEN** o sistema DEVE devolver os anos e meses como nós internos e, na folha, o texto formatado do guidance com o rótulo curado do Relatório Gerencial associado

#### Scenario: Ticker sem guidance com valor é omitido
- **WHEN** um ticker não possui nenhuma entrada de guidance com valor em cache
- **THEN** o nó `/guidance/<ticker>` NÃO DEVE existir na árvore

#### Scenario: Sem efeitos colaterais
- **WHEN** o chat navega o ramo `/guidance`
- **THEN** o ledger DEVE permanecer inalterado e nenhum PDF DEVE ser relido ou reextraído

### Requirement: Índice e granularidade por documento

O ramo `/documentos` DEVE expor, sob cada ticker, um nó folha `indice` e um nó interno por documento recuperável. O `indice` DEVE listar os documentos do mais recente ao mais antigo, uma linha por documento, com categoria, período (`AAAA/MM`) e nome, sinalizando quais têm resumo e/ou texto em cache, respeitando um teto de caracteres. Cada linha DEVE trazer uma **prévia** (trecho curto do resumo, cortado em fim de frase ou palavra, rotulado como tal) e o **tipo do documento** — `RG mensal` quando for um Relatório Gerencial mensal avaliado (obtido do ledger de guidance) e `documento` caso contrário —, para a LLM distinguir um RG de cartas/comunicados sem um segundo salto; quando houver mais de um documento no mesmo mês e categoria, a linha DEVE sinalizar a posição (`posição/total`). A prévia é apenas um indicador de conteúdo: os resumos completos continuam nas folhas `curto` e `longo` de cada documento. Cada nó de documento DEVE ter uma chave curta e estável e expor as folhas `curto` (resumo curto do documento), `longo` (resumo longo do documento) e `texto` (texto integral do documento, carregado sob demanda), omitindo cada folha sem dado. As folhas de conteúdo DEVEM trazer `metadado` legível (`resumo curto`, `resumo longo`, `texto integral`) para serem autoexplicativas em `listar`, e esses metadados de documento NÃO DEVEM integrar a seção de metadados do manifesto. O nó do documento DEVE trazer `metadado` legível (categoria, período e nome) e `campos` pesquisáveis (`categoria`, `periodo`, `nome`). O `texto` DEVE ser do documento-alvo, e não a concatenação do ticker, para que o texto integral do documento escolhido não seja truncado por outros documentos.

#### Scenario: Índice do ticker ordenado por recência
- **WHEN** a LLM lista ou obtém `/documentos/ALZR11/indice`
- **THEN** o conteúdo DEVE começar pelo documento mais recente (ano/mês e nome decrescentes) com categoria, período e nome

#### Scenario: Índice distingue RG mensal de carta
- **WHEN** um mesmo mês tem um RG mensal avaliado e uma carta/comunicado classificados como `Relatorio`
- **THEN** a linha do RG DEVE trazer o tipo `RG mensal` e a do outro `documento`, cada uma com um trecho do resumo que permita distingui-las

#### Scenario: Índice sinaliza documentos repetidos no mês
- **WHEN** há mais de um documento no mesmo mês e categoria
- **THEN** cada linha DEVE sinalizar a posição (`posição/total`)

#### Scenario: Prévia não substitui os resumos
- **WHEN** a pergunta pede o resumo curto (ou longo) de um documento
- **THEN** a LLM DEVE abrir a folha `curto` (ou `longo`) correspondente, e não responder só com a prévia do índice

#### Scenario: Nó por documento com conteúdo próprio
- **WHEN** a LLM pede `/documentos/ALZR11/<chave>` de um relatório
- **THEN** o `texto` DEVE conter o integral daquele documento, e `curto`/`longo` os resumos daquele documento

#### Scenario: Documento sem resumo omite a folha
- **WHEN** um documento só tem texto em cache
- **THEN** as folhas `curto`/`longo` NÃO DEVEM existir para aquele documento, sem erro

#### Scenario: Folhas de conteúdo rotuladas
- **WHEN** a LLM lista um nó de documento
- **THEN** as folhas `curto`/`longo`/`texto` DEVEM trazer `metadado` legível (`resumo curto`/`resumo longo`/`texto integral`)

#### Scenario: Síntese usa os resumos do documento
- **WHEN** a pergunta pede um resumo curto de um ou mais documentos
- **THEN** a LLM DEVE poder obter `curto`/`longo` de cada chave do índice, sem precisar ler o texto integral

#### Scenario: Metadados estruturados do documento
- **WHEN** a LLM `listar` em `/documentos/<ticker>` ou navega um nó de documento
- **THEN** categoria, período e nome DEVEM estar no `metadado` e em `campos` pesquisáveis

#### Scenario: Período responde sem ler o texto
- **WHEN** a pergunta pede o período de um documento
- **THEN** o período DEVE estar acessível pelo `metadado`/`campos` do nó, sem exigir a leitura do `texto`

### Requirement: Índice de guidance por ticker

O ramo `/guidance/<ticker>` DEVE expor um nó folha `indice` que agrega as entradas com guidance em ordem cronológica decrescente, uma linha por entrada com o período (`mmm/aa`) e o valor do guidance, e o rótulo curado do Relatório Gerencial associado. O `indice` NÃO DEVE substituir as folhas por mês: a LLM DEVE poder obter a entrada detalhada em `/guidance/<ticker>/<ano>/<mes>/<guidance>`. As folhas de guidance DEVEM trazer `campos` pesquisáveis com o período, o texto do guidance e o rótulo do RG.

#### Scenario: Evolução temporal em uma navegação
- **WHEN** a pergunta pede a evolução do guidance de um ticker
- **THEN** `obter(/guidance/<ticker>/indice)` DEVE devolver a série por período com o rótulo do RG, sem exigir `obter` de cada folha

#### Scenario: Detalhe de uma entrada
- **WHEN** a LLM abre `/guidance/<ticker>/<ano>/<mes>/<guidance>`
- **THEN** o conteúdo DEVE trazer o texto do guidance e o rótulo do RG associado

### Requirement: Foco de referência entre perguntas

A navegação DEVE manter um `foco` correspondente ao último caminho cujo conteúdo foi obtido com sucesso na sessão de navegação. O `foco` DEVE ser reenviado no bloco do turno e preservado entre perguntas enquanto a assinatura do estado não mudar, de modo que a LLM resolva referências anafóricas ("nesse RG", "esse último") para o referente obtido no turno anterior. O `foco` DEVE ser descartado junto da navegação acumulada (mudança de assinatura, "Limpar" ou `resetar_navegacao`).

#### Scenario: Referência ao documento do turno anterior
- **WHEN** a pergunta anterior obteve um documento e a pergunta atual diz "nesse RG" sem nomear outro
- **THEN** a LLM DEVE utilizar o `foco` para responder sobre o mesmo documento

#### Scenario: Foco descartado com a navegação
- **WHEN** a assinatura do estado muda ou a LLM emite `resetar_navegacao`
- **THEN** o `foco` DEVE ser descartado junto da navegação acumulada

### Requirement: Playbook de navegação por intenção

O manifesto DEVE anunciar um playbook que associe intenções típicas aos ramos da árvore: evolução/histórico de guidance → `/guidance/<ticker>` (começando pelo `indice`); Relatório Gerencial mensal → `/guidance/<ticker>/indice`, que associa cada período ao arquivo do RG, seguido do texto integral do documento correspondente; comentar/analisar um documento específico → o `texto` integral de `/documentos/<ticker>/<chave>/texto`; resumo **curto** de um documento → a folha `curto`; resumo **longo** de um documento → a folha `longo` (o índice traz apenas uma prévia); funcionalidades e objetivo do aplicativo → `/flowscope/abas` e `/flowscope/meta`. O playbook DEVE orientar a decidir pelo conteúdo: como a categoria de cache não distingue um RG mensal de cartas/comunicados, a LLM DEVE confirmar o alvo (pelo resumo ou pelo índice de guidance) antes de concluir; e, ao comentar um documento, DEVE abrir o `texto` integral em vez de responder só com resumos. Cada linha do playbook DEVE ser anunciada apenas quando o ramo correspondente existir.

#### Scenario: Comentar um documento abre o texto integral
- **WHEN** a pergunta pede comentar ou analisar um documento específico
- **THEN** o manifesto DEVE orientar a abrir o `texto` integral do alvo, e não apenas `curto`/`longo`

#### Scenario: Resumo de vários documentos usa os resumos
- **WHEN** a pergunta pede uma lista ou resumo de vários documentos
- **THEN** o manifesto DEVE orientar a obter as folhas `longo`/`curto` das chaves do índice

#### Scenario: RG mensal identificado pelo índice de guidance
- **WHEN** a pergunta pede o Relatório Gerencial de um período
- **THEN** o manifesto DEVE orientar a usar `/guidance/<ticker>/indice` para identificar o arquivo do RG e abrir o seu texto integral

#### Scenario: Pergunta sobre o aplicativo usa os ramos certos
- **WHEN** a pergunta é sobre o objetivo do FlowScope ou o conteúdo de uma sub-aba
- **THEN** o manifesto DEVE orientar a navegar `/flowscope/abas/<aba>`/`/flowscope/meta`, com as sub-abas anunciadas

#### Scenario: Guidance usa o índice
- **WHEN** a pergunta pede a evolução do guidance de um ticker
- **THEN** o manifesto DEVE orientar a começar por `/guidance/<ticker>/indice`

### Requirement: Leitura paginada de texto pesado

A operação `obter` DEVE aceitar os campos opcionais `offset` (inteiro maior ou igual a zero) e `limite` (inteiro maior que zero) para os nós de conteúdo pesado (texto integral de documentos/notícias). Sem os campos, DEVE devolver a página padrão a partir do início. Com os campos, DEVE devolver o trecho `[offset, offset+limite)` e informar na resposta o total de caracteres, o `offset` e o `limite` aplicados e se há continuação. Campo com tipo inválido DEVE devolver erro estruturado `tipo_invalido` com dica, sem encerrar o loop. O manifesto/playbook DEVEM orientar a paginações sucessivas quando o texto exceder o limite.

#### Scenario: Página intermediária
- **WHEN** a LLM emite `obter` com `offset` e `limite` válidos sobre um texto maior que o limite
- **THEN** o resultado DEVE conter o trecho correspondente e sinalizar o total e a existência de continuação

#### Scenario: Texto menor que a página
- **WHEN** o texto cabe dentro do `limite`
- **THEN** o resultado DEVE conter o texto inteiro e sinalizar que não há continuação

#### Scenario: Offset além do fim
- **WHEN** o `offset` é maior ou igual ao total do texto
- **THEN** o resultado DEVE ser vazio e sinalizar que não há continuação, sem erro

#### Scenario: Campo inválido
- **WHEN** `offset`/`limite` têm tipo ou valor inválidos (ex.: negativo, zero no limite)
- **THEN** o sistema DEVE devolver erro estruturado `tipo_invalido` com dica do tipo esperado

#### Scenario: Manifesto orienta a paginação
- **WHEN** o manifesto é montado
- **THEN** ele DEVE orientar a ler textos longos em páginas sucessivas via `obter` com `offset`/`limite`

### Requirement: Manifesto anuncia os caminhos de direitos e obrigações

Quando o ramo `/direitos-obrigacoes` existir na árvore corrente, o manifesto e o playbook DEVEM anunciar os caminhos canônicos aninhados aplicáveis:

- `/direitos-obrigacoes/data-referencia`;
- `/direitos-obrigacoes/<obrigacoes|direitos>/titulos/<tipo>/<id>/geral`;
- `/direitos-obrigacoes/<obrigacoes|direitos>/titulos/<tipo>/<id>/adicionais`;
- `/direitos-obrigacoes/<obrigacoes|direitos>/titulos/<tipo>/<id>/ltv`;
- `/direitos-obrigacoes/<obrigacoes|direitos>/titulos/<tipo>/<id>/documentos`;
- `/direitos-obrigacoes/<obrigacoes|direitos>/titulos/<tipo>/agregado/resumo`;
- `/direitos-obrigacoes/<obrigacoes|direitos>/titulos/<tipo>/sem-fonte`.

O manifesto DEVE anunciar apenas os tipos e caminhos efetivamente presentes na árvore corrente, omitindo caminhos de tipos ausentes. O playbook DEVE orientar a LLM a navegar por esses caminhos para responder sobre títulos emitidos, títulos mantidos, LTV, garantias, situação e documentos relacionados.

A árvore DEVE ser montada exclusivamente a partir do cache normalizado por ticker, sem baixar, extrair, resumir ou consultar a CVM/B3 durante a conversa. Um nó `sem-fonte` DEVE ser uma folha com conteúdo explicativo, não um nó interno vazio.

#### Scenario: Caminhos de obrigações no manifesto
- **WHEN** o ticker possui obrigações de renda fixa em cache
- **THEN** o manifesto DEVE anunciar os caminhos de `/direitos-obrigacoes/obrigacoes/titulos/<tipo>/<id>/...` presentes

#### Scenario: Caminhos de direitos no manifesto
- **WHEN** o ticker possui direitos de renda fixa em cache
- **THEN** o manifesto DEVE anunciar os caminhos de `/direitos-obrigacoes/direitos/titulos/<tipo>/<id>/...` presentes

#### Scenario: Agregado e ausência de fonte anunciados
- **WHEN** o tipo possui apenas agregado ou ausência de fonte
- **THEN** o manifesto DEVE anunciar `agregado/resumo` ou `sem-fonte`, sem inventar o caminho de um título individual

#### Scenario: Tipo ausente não é anunciado
- **WHEN** o ticker não possui um tipo de título
- **THEN** o manifesto NÃO DEVE anunciar os caminhos desse tipo

#### Scenario: Cache frio
- **WHEN** o ticker não possui cache de direitos e obrigações
- **THEN** a árvore DEVE manter o ramo navegável com a indicação de ausência de dados, sem erro e sem download

#### Scenario: Sem efeitos colaterais no chat
- **WHEN** a LLM navega os caminhos de direitos e obrigações
- **THEN** nenhum download, extração, resumo ou chamada à CVM/B3 DEVE ocorrer

### Requirement: Ramo `/performance` da árvore de conhecimento

O sistema DEVE expor o ramo `/performance` na árvore de conhecimento quando houver snapshot local válido, com `configuracao`, `benchmarks/<benchmark>/resumo` e `benchmarks/<benchmark>/tickers/<ticker>`. O ramo DEVE ser montado somente do snapshot, sem recalcular, baixar ou consultar B3/CVM. Snapshot ausente ou inválido DEVE omitir o ramo; snapshot sem resultados DEVE expor a configuração e uma orientação de estado vazio.

#### Scenario: Navegação do ramo

- **WHEN** a LLM lista `/performance` e existe snapshot
- **THEN** a árvore DEVE devolver a configuração e os benchmarks disponíveis como nós navegáveis

#### Scenario: Leitura de um ticker

- **WHEN** a LLM obtém `/performance/benchmarks/IFIX/tickers/<ticker>`
- **THEN** o conteúdo DEVE trazer retorno do ticker, retorno do índice, excesso em pontos percentuais, número de observações e aviso de evento suspeito quando aplicável

#### Scenario: Resumo do benchmark

- **WHEN** a LLM obtém `/performance/benchmarks/<benchmark>/resumo`
- **THEN** o conteúdo DEVE informar a disponibilidade do índice, a base de retorno e os tickers elegíveis

#### Scenario: Snapshot ausente

- **WHEN** não existe snapshot local de Performance
- **THEN** o ramo `/performance` NÃO DEVE existir e os demais ramos DEVEM permanecer navegáveis

#### Scenario: Snapshot inválido

- **WHEN** o snapshot está corrompido ou tem schema divergente
- **THEN** o ramo `/performance` NÃO DEVE existir, o problema DEVE ser registrado e a árvore NÃO DEVE falhar

#### Scenario: Snapshot sem resultados

- **WHEN** o snapshot existe, mas não há benchmark ou ticker elegível
- **THEN** o ramo DEVE expor `/performance/configuracao` e uma folha de orientação com o motivo, sem barras ou resultados inventados

#### Scenario: Sem efeitos colaterais

- **WHEN** o chat navega o ramo `/performance`
- **THEN** nenhum cálculo, download, extração ou consulta externa DEVE ocorrer

### Requirement: Manifesto anuncia os caminhos de Performance

O manifesto DEVE anunciar `/performance` e seus caminhos canônicos apenas quando o ramo existir, incluindo uma linha no playbook para perguntas de desempenho relativo ao índice. O conteúdo pesado e os resultados por ticker NÃO DEVEM integrar o manifesto; configuração e resumo DEVEM ser obtidos por navegação, respeitando o teto de tokens.

#### Scenario: Ramo presente é anunciado

- **WHEN** o snapshot existe e o ramo `/performance` está na árvore
- **THEN** o mapa e a descrição DEVEM anunciar `/performance/configuracao` e `/performance/benchmarks/<benchmark>/{resumo,tickers/<ticker>}`

#### Scenario: Ramo ausente não é anunciado

- **WHEN** não há snapshot ou o ramo foi omitido
- **THEN** o manifesto NÃO DEVE citar caminhos de `/performance`

#### Scenario: Playbook de desempenho

- **WHEN** o ramo `/performance` existe
- **THEN** o playbook DEVE orientar a navegar `/performance/benchmarks/<benchmark>/resumo` e as folhas de ticker para responder sobre desempenho relativo ao índice

#### Scenario: Metadados não pré-injetam resultados

- **WHEN** o manifesto é montado com o ramo `/performance`
- **THEN** os resultados por ticker NÃO DEVEM integrar a seção de metadados e o teto de tokens DEVE ser respeitado

#### Scenario: Contexto do cálculo anunciado

- **WHEN** a LLM navega o ramo
- **THEN** o período, a amostragem e a data de referência DEVEM estar disponíveis em `/performance/configuracao` e no resumo do benchmark

### Requirement: Campo `fontes` no JSON de resposta

O protocolo DEVE aceitar um campo opcional `fontes` no objeto JSON de resposta, relevante apenas no turno final (quando `solicitacoes` está vazio). Cada entrada DEVE aceitar `{"caminho": ..., "rotulo": ...}`, com `rotulo` opcional, e, por tolerância, uma string contendo apenas o caminho. Entradas sem `caminho` textual válido DEVEM ser ignoradas. Respostas sem `fontes`, em texto puro, ou o resumo forçado por limite de iterações DEVEM ser aceitos sem erro, com conjunto declarado vazio.

#### Scenario: Fontes declaradas no turno final
- **WHEN** a resposta final da LLM contém `"fontes": [{"caminho": "/documentos/PETR4/<chave>/texto", "rotulo": "Fato Relevante 15/07"}]`
- **THEN** o caminho e o rótulo DEVEM ser registrados como fontes declaradas da resposta

#### Scenario: Caminho declarado como string
- **WHEN** a resposta final contém `"fontes": ["/noticias/<grupo>/<chave>"]`
- **THEN** o caminho DEVE ser aceito como fonte declarada, sem rótulo

#### Scenario: Fontes em turno intermediário são ignoradas
- **WHEN** a resposta contém `solicitacoes` não vazias e também um campo `fontes`
- **THEN** o campo `fontes` NÃO DEVE ser usado para a resposta final do turno

#### Scenario: Entrada inválida é ignorada
- **WHEN** `fontes` contém um item sem `caminho` textual válido
- **THEN** o item DEVE ser descartado sem encerrar o loop, preservando as demais entradas

#### Scenario: Resposta sem fontes declaradas
- **WHEN** a resposta final não traz `fontes` ou o texto não é JSON reconhecido
- **THEN** o conjunto de fontes declaradas DEVE ser vazio, sem erro

### Requirement: Derivação determinística das fontes consultadas

O sistema DEVE derivar as fontes consultadas dos resultados de navegação bem-sucedidos de cada ciclo: os itens de `listar`, o caminho obtido por `obter` e os itens de `buscar`/`buscar_semantico`/`buscar_textual`. Os caminhos DEVEM ser deduplicados preservando a primeira ocorrência e mantidos em ordem determinística. Resultados com erro NÃO DEVEM gerar fonte.

#### Scenario: `obter` gera fonte
- **WHEN** a LLM obtém com sucesso `/documentos/PETR4/<chave>/texto`
- **THEN** esse caminho DEVE integrar as fontes consultadas

#### Scenario: `listar` gera fonte dos filhos
- **WHEN** a LLM lista um nó interno com filhos
- **THEN** o caminho de cada filho retornado DEVE integrar as fontes consultadas

#### Scenario: Busca gera fonte dos resultados
- **WHEN** `buscar`, `buscar_semantico` ou `buscar_textual` retorna itens
- **THEN** o caminho de cada item retornado DEVE integrar as fontes consultadas

#### Scenario: Duplicatas são deduplicadas
- **WHEN** o mesmo caminho é consultado em mais de um ciclo
- **THEN** ele DEVE aparecer uma única vez nas fontes consultadas

#### Scenario: Operação com erro não gera fonte
- **WHEN** uma operação de navegação responde com erro estruturado
- **THEN** nenhum caminho daquela operação DEVE integrar as fontes consultadas

### Requirement: Merge de rótulos declarados com caminhos da árvore

Cada caminho declarado pela LLM DEVE ser normalizado e validado contra a árvore de conhecimento. Caminho existente DEVE receber o rótulo declarado e ser incluído na lista final caso ainda não tenha sido derivado; caminho inexistente DEVE ser descartado e registrado em log. A lista final DEVE ter como base as fontes derivadas, com os rótulos declarados associados quando houver; sem declaradas, a lista final DEVE conter apenas as derivadas, sem rótulos.

#### Scenario: Caminho declarado existente recebe rótulo
- **WHEN** a LLM declara um caminho que integra as fontes derivadas
- **THEN** a fonte correspondente DEVE exibir o rótulo declarado

#### Scenario: Caminho declarado inexistente é descartado
- **WHEN** a LLM declara um caminho que não existe na árvore
- **THEN** ele NÃO DEVE integrar a lista final e o descarte DEVE ser registrado em log

#### Scenario: Caminho existente não derivado é incluído
- **WHEN** a LLM declara um caminho válido que a extração não capturou
- **THEN** ele DEVE integrar a lista final, com o rótulo declarado quando houver

#### Scenario: Sem fontes declaradas
- **WHEN** a LLM não declara `fontes`
- **THEN** a lista final DEVE conter as fontes derivadas, sem rótulos

#### Scenario: Declaração repetida não duplica
- **WHEN** a LLM declara o mesmo caminho mais de uma vez
- **THEN** a lista final DEVE conter o caminho uma única vez

### Requirement: Fontes fora do corpo da resposta

As instruções enviadas à LLM DEVEM proibir a citação da lista de fontes no corpo de `resposta` e exigir que as fontes consultadas sejam declaradas no campo estruturado `fontes` do JSON de resposta.

#### Scenario: Instrução proíbe citação no corpo
- **WHEN** o prompt de sistema e o formato de resposta são montados
- **THEN** eles DEVEM orientar a LLM a não listar nem citar as fontes dentro do texto de `resposta`

#### Scenario: Instrução exige o campo estruturado
- **WHEN** a resposta final é conclusiva
- **THEN** as instruções DEVEM orientar a LLM a declarar as fontes consultadas em `fontes`

### Requirement: Ramo `/mapa-mental` na árvore de conhecimento

O sistema DEVE expor um ramo `/mapa-mental` somente-leitura na árvore de conhecimento, montado exclusivamente a partir dos mapas mentais da fonte ativa (cache JSON legado antes do cutover; repositório SQLite depois). O ramo DEVE conter um nó por ticker com mapa válido, com `meta`, `indice`, agrupamentos, elementos, relações e evidências navegáveis por caminho canônico.

#### Scenario: Ticker com mapa em cache
- **WHEN** a árvore é montada com a fonte ativa `legacy` e existe mapa mental em cache para PETR4
- **THEN** `/mapa-mental/PETR4` DEVE existir com `meta`, `indice` e os agrupamentos do mapa

#### Scenario: Ticker com mapa após o cutover
- **WHEN** a árvore é montada com a fonte ativa `sqlite` e existe mapa mental persistido para PETR4
- **THEN** `/mapa-mental/PETR4` DEVE existir com `meta`, `indice` e os agrupamentos do mapa

#### Scenario: Ticker sem mapa em cache
- **WHEN** não existe mapa mental persistido para um ticker na fonte ativa
- **THEN** esse ticker NÃO DEVE ser exposto no ramo `/mapa-mental`

#### Scenario: Cache corrompido omitido
- **WHEN** o registro de mapa de um ticker está corrompido na fonte ativa
- **THEN** o ramo desse ticker DEVE ser omitido sem interromper a montagem dos demais ramos da árvore

#### Scenario: Navegação sem efeitos colaterais
- **WHEN** o chat navega em `/mapa-mental`
- **THEN** nenhum mapa DEVE ser gerado, atualizado ou consultado fora da fonte local persistida

### Requirement: Conteúdo epistemológico preservado no ramo do mapa

Os nós do ramo `/mapa-mental` DEVEM preservar classificação epistemológica, grau de confiança, materialidade, dimensão temporal, evidências, premissas e relações do mapa. O conteúdo DEVE ser pesquisável pelos campos estruturados nas operações de busca da árvore.

#### Scenario: Elemento classificado e rastreável
- **WHEN** o chat obtém um elemento de `/mapa-mental/<ticker>/...`
- **THEN** o conteúdo DEVE informar classificação, confiança e evidências associadas

#### Scenario: Busca por classificação
- **WHEN** a LLM executa busca determinística em `/mapa-mental`
- **THEN** os campos de título, texto, classificação, categoria e evidências DEVEM ser pesquisáveis

#### Scenario: Orientação contra inferência como fato
- **WHEN** o manifesto ou playbook descreve o ramo `/mapa-mental`
- **THEN** ele DEVE orientar a LLM a distinguir fatos, interpretações, inferências e hipóteses ao responder

### Requirement: Manifesto e descrição anunciam o mapa mental

O manifesto e a descrição da árvore DEVEM anunciar `/mapa-mental` e seus formatos de caminho apenas quando o ramo existir, incluindo o playbook de intenção correspondente. A seção de metadados do manifesto NÃO DEVE pré-injetar metadados de todos os nós do mapa.

#### Scenario: Ramo presente no manifesto
- **WHEN** existe ao menos um mapa em cache
- **THEN** o manifesto DEVE descrever os caminhos canônicos de `/mapa-mental` e o playbook de consulta ao mapa

#### Scenario: Ramo ausente não anunciado
- **WHEN** não existe mapa mental em cache
- **THEN** o manifesto NÃO DEVE citar `/mapa-mental`

#### Scenario: Teto de manifesto preservado
- **WHEN** existe um mapa mental extenso em cache
- **THEN** o manifesto DEVE permanecer dentro do teto de tokens, sem listar todos os nós do mapa na seção de metadados

### Requirement: Assinatura de estado considera o cache do mapa mental

A assinatura de estado usada pelo Chat AI DEVE incluir tokens determinísticos de estado dos mapas mentais da fonte ativa (caminho e mtime no legado; ticker e hash de conteúdo no SQLite), para que a criação ou atualização de um mapa invalide a navegação acumulada e recompute o manifesto.

#### Scenario: Mapa atualizado invalida navegação
- **WHEN** o arquivo de mapa mental de um ticker é criado ou atualizado entre dois turnos com a fonte ativa `legacy`
- **THEN** a assinatura de estado DEVE mudar e a navegação acumulada DEVE ser descartada

#### Scenario: Mapa atualizado invalida navegação no SQLite
- **WHEN** o mapa mental de um ticker é criado ou atualizado no repositório entre dois turnos com a fonte ativa `sqlite`
- **THEN** a assinatura de estado DEVE mudar e a navegação acumulada DEVE ser descartada

#### Scenario: Manifesto estável sem mudança
- **WHEN** duas perguntas consecutivas são feitas sem alteração nos mapas da fonte ativa
- **THEN** o manifesto DEVE permanecer byte-a-byte idêntico
