# Spec Delta

## MODIFIED Requirements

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
