# relatorio-gerencial-guidance Specification

## Purpose

Manter, por FII, o guidance de distribuição de rendimentos — valor (ou faixa) por cota, período de validade e data do Relatório Gerencial que o apontou — em cache; avaliá-lo ao ler um Relatório Gerencial mais recente que o cache, preferindo a LLM e usando extração determinística quando ela não estiver disponível ou funcional; e alimentar a coluna `Informações adicionais` da análise fundamentalista a partir do cache, sem calcular guidance na carga de dados nem na exibição.

## Requirements

### Requirement: Ledger de avaliação de guidance por RG

O sistema DEVE persistir, por FII, um ledger de avaliações de Relatório Gerencial. Enquanto a fonte ativa do domínio `documentos_noticias` for o legado, o ledger DEVE permanecer em `~/.cache/flowscope/guidance/<TICKER>.json`; após o cutover, DEVE residir no repositório persistente central, deixando o arquivo legado de ser fonte de verdade. Cada entrada DEVE ser identificada pela chave de conteúdo do RG (hash SHA-256, ou caminho relativo como identidade substituta) reconciliada com a identidade canônica do documento quando persistida, e registrar o método (`ia` ou `deterministico`), a data do relatório, o caminho do PDF, o resultado (guidance com valor mínimo, valor máximo e período, ou ausência) e a proveniência (`avaliado_em`, versão do prompt e, quando disponível, modelo). A escrita DEVE ser atômica/transacional e a leitura tolerar ausência, corrupção, ausência de campos de proveniência ou formato v1 (guidance único, sem hash nem origem), tratando o v1 como entrada `deterministico`. Entrada sem `prompt_version` DEVE ser considerada desatualizada para reavaliação. Documento sem hash disponível DEVE usar o caminho relativo como identidade substituta.

#### Scenario: FII sem guidance conhecido
- **WHEN** um FII nunca teve nenhuma entrada de guidance avaliada
- **THEN** a leitura DEVE resultar em ledger vazio, sem erro

#### Scenario: Guidance recuperado entre execuções
- **WHEN** uma avaliação é gravada no ledger e lida novamente
- **THEN** o método, a data do relatório, o caminho do PDF e o resultado DEVEM ser recuperados da entrada do RG

#### Scenario: Proveniência da avaliação recuperada
- **WHEN** uma avaliação por IA é gravada e lida novamente
- **THEN** o momento da avaliação, a versão do prompt e o modelo utilizado DEVEM ser recuperados da entrada

#### Scenario: Cache corrompido
- **WHEN** o armazenamento do ledger do ticker contém dado inválido
- **THEN** a leitura DEVE ser tolerada como ledger vazio, sem erro

#### Scenario: Migração do formato v1
- **WHEN** o arquivo do ticker está no formato v1, com um guidance único sem hash nem origem
- **THEN** o sistema DEVE lê-lo como uma entrada `deterministico`, preservando o guidance exposto até a próxima avaliação

#### Scenario: Entrada antiga sem proveniência
- **WHEN** uma entrada do ledger não possui versão de prompt ou momento de avaliação
- **THEN** a leitura DEVE preservar o resultado existente e tratá-la como desatualizada para reavaliação

#### Scenario: Documento sem hash
- **WHEN** o documento avaliado ainda não possui hash de conteúdo registrado
- **THEN** o sistema DEVE usar o caminho relativo do arquivo como identidade da entrada

#### Scenario: Persistência segue a fonte ativa
- **WHEN** o domínio está com fonte ativa `sqlite`
- **THEN** o ledger DEVE ser lido e gravado no repositório persistido, associado à identidade canônica do documento, sem usar o arquivo legado como fonte de verdade

### Requirement: Leitura do guidance pela análise fundamentalista sem cálculo

A análise fundamentalista DEVE ler o guidance corrente derivado do ledger e expô-lo em `AnaliseFundamental` apenas para tickers do tipo `FII`. A leitura NÃO DEVE calcular nem disparar extração de guidance: a carga de dados e a exibição da tabela apenas consultam o ledger. A ausência de guidance NÃO DEVE impedir o preenchimento das demais métricas nem a exibição da linha do ticker.

#### Scenario: FII com guidance em cache
- **WHEN** o ledger do FII contém alguma entrada com guidance e a análise é carregada
- **THEN** a análise DEVE expor o guidance corrente derivado, sem reprocessar PDFs

#### Scenario: Cache vazio não dispara cálculo
- **WHEN** o ledger do FII não contém nenhuma entrada com guidance e a análise é carregada
- **THEN** a análise NÃO DEVE expor guidance e NÃO DEVE iniciar extração

#### Scenario: Papel não consulta guidance
- **WHEN** o ticker é do tipo `Papel`
- **THEN** a análise NÃO DEVE expor guidance

#### Scenario: Ausência não impede as demais métricas
- **WHEN** o FII não possui guidance no ledger
- **THEN** as demais colunas da análise DEVEM permanecer preenchidas normalmente

### Requirement: Avaliação de guidance no processamento em lote dos pendentes

Ao processar documentos pelo botão "Resumir pendentes" da sub-aba "Documentos", o sistema DEVE avaliar o guidance dos documentos da categoria `Relatorio`, aplicando o controle de avaliação uma vez por método e a cascata de fontes, reaproveitando os resumos e o texto já preparado, sem reextrair o arquivo. Para os Relatórios Gerenciais pendentes de resumo, a avaliação DEVE ocorrer após a geração do resumo de cada item. Com a IA ativa, o lote DEVE também mirar os Relatórios Gerenciais (documentos da categoria `Relatorio`, própria de FII) já resumidos cuja avaliação de guidance seja acionável: entrada ausente no ledger, ou marcada como `deterministico` com a IA funcional e sem falha de interação registrada; para esses, a geração de resumo DEVE ser pulada e somente a avaliação de guidance DEVE executar. A avaliação NÃO DEVE interromper o processamento em lote nem marcar a entrada como `ia` quando a interação com a IA falhar, mas a falha DEVE ser registrada de modo que a decisão de pendência seguinte distinga "IA tentou e falhou" de "IA nunca tentou", e DEVE ser reportada no desfecho do lote. O lote NÃO DEVE avaliar guidance de documentos de outra categoria.

#### Scenario: Relatório pendente de resumo dispara avaliação
- **WHEN** o usuário aciona "Resumir pendentes" e um Relatório Gerencial pendente de resumo ainda não foi avaliado
- **THEN** o sistema DEVE avaliá-lo pela cascata após gerar o resumo, reaproveitando os resumos e o texto preparado

#### Scenario: Relatório já resumido pendente de guidance dispara avaliação
- **WHEN** o usuário aciona "Resumir pendentes", a IA está ativa, e um Relatório Gerencial já resumido tem avaliação de guidance acionável
- **THEN** o sistema DEVE avaliá-lo pela IA sem regerar o resumo, reaproveitando os resumos e o texto em cache

#### Scenario: Documento não pendente é ignorado
- **WHEN** um Relatório Gerencial já possui resumo e entrada de guidance marcada como `ia`
- **THEN** o lote NÃO DEVE avaliar seu guidance

#### Scenario: RG com falha de IA registrada não é alvo enquanto não reabilitado
- **WHEN** um Relatório Gerencial já resumido tem entrada `deterministico` com falha de interação de IA registrada
- **THEN** o lote NÃO DEVE mirá-lo por guidance até que a avaliação seja reabilitada

#### Scenario: Sem IA, RG já resumido não é alvo por guidance
- **WHEN** um Relatório Gerencial já resumido não possui entrada de guidance e a IA não está disponível
- **THEN** o lote NÃO DEVE mirá-lo por guidance

#### Scenario: Documento de outra categoria é ignorado
- **WHEN** um documento pendente de resumo não é da categoria `Relatorio`
- **THEN** o lote NÃO DEVE avaliar guidance

#### Scenario: Documento sem texto extraível é ignorado
- **WHEN** um Relatório pendente de resumo não possui resumos nem texto extraível
- **THEN** o lote NÃO DEVE avaliar guidance nem alterar o ledger

#### Scenario: Falha na avaliação não interrompe o lote
- **WHEN** a avaliação de guidance de um Relatório falha
- **THEN** o processamento em lote DEVE continuar, sem propagar a exceção

#### Scenario: Falha de avaliação é reportada no desfecho
- **WHEN** a avaliação de guidance de um Relatório falha durante o lote
- **THEN** a falha DEVE ser registrada e reportada no desfecho do lote

### Requirement: Filtragem de menções não relacionadas ao guidance de distribuição

O sistema DEVE descartar menções que não representem guidance de distribuição, incluindo definições de glossário (`Guidance: Projeção ...`) e referências macroeconômicas (`forward guidance`).

#### Scenario: Definição de glossário
- **WHEN** o relatório define `Guidance: Projeção em relação ao desempenho financeiro futuro`
- **THEN** essa menção NÃO DEVE ser tratada como guidance de distribuição

#### Scenario: Guidance macroeconômico
- **WHEN** o relatório menciona `sem forward guidance` em comentário sobre política monetária
- **THEN** essa menção NÃO DEVE ser tratada como guidance de distribuição

### Requirement: Resultado da avaliação com proveniência

O resultado da avaliação DEVE conter valor mínimo, valor máximo, período de validade, data do relatório, caminho do PDF e o método (`ia` ou `deterministico`). A ausência de guidance DEVE ser registrada como resultado vazio daquele RG, distinguindo-se de falha de leitura, que não registra entrada.

#### Scenario: Resultado com proveniência
- **WHEN** o guidance é extraído do relatório de `2026/08`
- **THEN** a entrada do ledger DEVE conter os valores, o período, a data `2026-08`, o caminho do PDF e o método usado

#### Scenario: Ausência distinta de falha
- **WHEN** o FII não publica guidance e a avaliação conclui sem encontrar
- **THEN** a entrada do RG DEVE registrar a ausência, sem erro

### Requirement: Resiliência a falha de leitura do PDF

Uma falha de leitura ou de extração de texto de um PDF DEVE ser tolerada, resultando em não alteração do ledger e não interrompendo a leitura do documento nem a análise dos demais tickers.

#### Scenario: PDF corrompido
- **WHEN** um PDF do relatório não pode ser lido
- **THEN** o sistema DEVE manter o ledger intacto, sem propagar a exceção

### Requirement: Avaliação uma vez por método

Para cada Relatório Gerencial, o sistema DEVE avaliar no máximo uma vez por método e por versão de avaliação. Quando a entrada do RG no ledger estiver marcada como `ia` com a versão de prompt e o modelo atuais, nenhuma nova avaliação DEVE ocorrer. Quando estiver marcada como `ia` com versão de prompt ou modelo anterior, ou sem esses dados, o sistema DEVE reavaliá-la pela IA e substituir a entrada quando a IA estiver disponível. Quando estiver marcada como `deterministico` e a IA estiver disponível, o sistema DEVE avaliar pela IA e substituir a entrada (a IA prevalece sobre o determinístico). Quando estiver marcada como `deterministico` e a IA não estiver disponível, nenhuma nova avaliação DEVE ocorrer. Uma falha na interação com a IA NÃO DEVE marcar a entrada como `ia`, DEVE preservar o resultado anterior e DEVE ser registrada de modo que a decisão de pendência seguinte distinga "IA tentou e falhou" de "IA nunca tentou". Uma entrada determinística com falha de interação registrada NÃO DEVE manter o botão "Resumir pendentes" habilitado indefinidamente; o RG volta a ser acionável quando a avaliação for autorizada novamente (por reconfiguração da IA, por uma nova sessão de uso, ou quando uma nova avaliação por IA concluir com sucesso).

#### Scenario: RG já avaliado por IA não é reavaliado
- **WHEN** a entrada do RG está marcada como `ia` com a versão de prompt e o modelo atuais e o documento é processado novamente
- **THEN** o sistema NÃO DEVE avaliar nem alterar o ledger do RG

#### Scenario: RG com IA de versão anterior é reavaliado
- **WHEN** a entrada do RG está marcada como `ia` com versão de prompt ou modelo diferente da atual
- **THEN** o sistema DEVE avaliar novamente pela IA e substituir a entrada com a proveniência atual

#### Scenario: Entrada sem versão é reavaliada
- **WHEN** a entrada do RG está marcada como `ia` sem `prompt_version` ou momento de avaliação e a IA está disponível
- **THEN** o sistema DEVE reavaliá-la pela IA e gravar a proveniência atual

#### Scenario: Falha na reavaliação preserva a entrada anterior
- **WHEN** a reavaliação por IA de uma entrada antiga falha
- **THEN** o sistema DEVE manter o resultado anterior e registrar a falha, sem marcar a entrada como atual

#### Scenario: RG determinístico é reavaliado pela IA quando disponível
- **WHEN** a entrada do RG está marcada como `deterministico`, a IA está funcional e não há falha de interação registrada
- **THEN** o sistema DEVE avaliar pela IA e substituir a entrada do RG, prevalecendo a IA

#### Scenario: RG determinístico não é reavaliado sem IA
- **WHEN** a entrada do RG está marcada como `deterministico` e a IA não está disponível
- **THEN** o sistema NÃO DEVE avaliar nem alterar o ledger do RG

#### Scenario: Falha da IA preserva a entrada e permite nova tentativa
- **WHEN** a interação com a IA falha ao avaliar um RG
- **THEN** a entrada NÃO DEVE ser marcada como `ia`, DEVE manter o resultado determinístico e DEVE registrar a falha da interação, distinguindo-a de "IA nunca tentou"

#### Scenario: Falha repetida não mantém a pendência acionável
- **WHEN** a avalição por IA de um RG determinístico falhou e o usuário reexecuta "Resumir pendentes" sem que a IA tenha se recuperado
- **THEN** o RG NÃO DEVE contar como pendência acionável que mantenha o botão habilitado

#### Scenario: RG volta a ser acionável quando a IA se recupera
- **WHEN** a IA volta a responder com sucesso para um RG cuja entrada estava determinística com falha registrada
- **THEN** o sistema DEVE substituir a entrada pela avaliação por IA

#### Scenario: Reconfiguração da IA reabilita a avaliação
- **WHEN** o usuário reconfigura o provedor de IA e há RG determinístico com falha registrada
- **THEN** o RG DEVE voltar a ser acionável para nova avaliação por IA

### Requirement: Cascata de fontes de avaliação

A avaliação de um RG DEVE consultar as fontes na ordem: resumo curto, resumo longo e texto extraído, interrompendo na primeira que contiver guidance. Fontes ausentes DEVEM ser puladas. Quando nenhuma fonte contiver guidance, o sistema DEVE registrar a ausência de guidance para aquele RG.

#### Scenario: Guidance no resumo curto interrompe a cascata
- **WHEN** o resumo curto do RG contém guidance
- **THEN** o sistema DEVE registrar esse resultado sem consultar o resumo longo nem o texto

#### Scenario: Guidance apenas no resumo longo
- **WHEN** o resumo curto não contém guidance e o resumo longo contém
- **THEN** o sistema DEVE registrar o resultado do resumo longo sem consultar o texto

#### Scenario: Guidance apenas no texto extraído
- **WHEN** nem o resumo curto nem o resumo longo contêm guidance e o texto extraído contém
- **THEN** o sistema DEVE registrar o guidance extraído do texto

#### Scenario: Nenhuma fonte contém guidance
- **WHEN** o resumo curto, o resumo longo e o texto extraído não contêm guidance
- **THEN** o sistema DEVE registrar a ausência de guidance para o RG

#### Scenario: Resumos ausentes usam o texto
- **WHEN** o RG não possui resumo curto nem longo e possui texto extraído
- **THEN** o sistema DEVE avaliar apenas o texto extraído

### Requirement: Derivação do guidance corrente

O guidance exposto à análise fundamentalista DEVE ser derivado do ledger, selecionando a entrada com resultado de guidance e maior `data_relatorio`. Quando houver mais de uma entrada com a mesma `data_relatorio`, o desempate DEVE preferir o método `ia` sobre `deterministico` e, dentro do mesmo método, a avaliação mais recente por `avaliado_em`. Entradas cujo resultado seja ausência de guidance NÃO DEVEM remover o guidance corrente apontado por outro RG. Sem nenhuma entrada com resultado de guidance, o FII DEVE ser tratado como sem guidance.

#### Scenario: Entrada mais recente vence
- **WHEN** o ledger possui guidance em `2026/07` e em `2026/08`
- **THEN** o guidance derivado DEVE ser o de `2026/08`

#### Scenario: Mesma data, IA prevalece sobre determinístico
- **WHEN** o ledger possui, para a mesma data, uma entrada `deterministico` e uma entrada `ia` com guidance
- **THEN** o guidance derivado DEVE ser o da entrada `ia`

#### Scenario: Mesma data e mesmo método, avaliação mais recente prevalece
- **WHEN** o ledger possui duas entradas `ia` com a mesma data de relatório e momentos de avaliação diferentes
- **THEN** o guidance derivado DEVE ser o da avaliação mais recente

#### Scenario: Ausência recente não apaga guidance anterior
- **WHEN** a entrada mais recente do ledger registra ausência de guidance e uma entrada anterior registra guidance
- **THEN** o guidance derivado DEVE ser o da entrada anterior

#### Scenario: Ledger sem guidance
- **WHEN** nenhuma entrada do ledger registra guidance
- **THEN** o FII DEVE ser tratado como sem guidance

### Requirement: Avaliação de guidance ao ler um Relatório Gerencial

Ao ler um documento da categoria `Relatorio` na sub-aba "Documentos", o sistema DEVE aplicar o controle de avaliação uma vez por método e a cascata de fontes, reaproveitando os resumos curto e longo do documento e o texto extraído obtido do cache de texto, sem reextrair o arquivo. A avaliação DEVE ocorrer fora da thread da interface e após a geração do resumo. Documento cujas fontes (resumos e texto) estejam todas ausentes NÃO DEVE disparar avaliação. NÃO há portão de data: um RG ainda não avaliado DEVE ser avaliado mesmo que seja anterior ao guidance corrente, e um RG já avaliado pelo mesmo método NÃO DEVE ser reavaliado.

#### Scenario: RG ainda não avaliado dispara avaliação
- **WHEN** o usuário lê um Relatório Gerencial cuja entrada ainda não existe no ledger
- **THEN** o sistema DEVE avaliá-lo pela cascata e registrar o resultado

#### Scenario: RG já avaliado por IA é ignorado
- **WHEN** o usuário lê um Relatório Gerencial cuja entrada está marcada como `ia`
- **THEN** o sistema NÃO DEVE avaliar nem alterar o ledger

#### Scenario: RG anterior ainda não avaliado é avaliado
- **WHEN** o ledger contém guidance de `2026/08` e o usuário lê um Relatório Gerencial de `2026/07` ainda não avaliado
- **THEN** o sistema DEVE avaliar o relatório de `2026/07`

#### Scenario: Documento de outra categoria
- **WHEN** o usuário lê um documento que não é da categoria `Relatorio`
- **THEN** o sistema NÃO DEVE avaliar guidance nem alterar o ledger

#### Scenario: Documento sem fontes
- **WHEN** o usuário lê um Relatório Gerencial sem resumos e sem texto extraível
- **THEN** o sistema NÃO DEVE avaliar guidance nem alterar o ledger, sem interromper a leitura nem a abertura do documento

### Requirement: Exposure do guidance do RG para exibição na leitura

Ao ler um Relatório Gerencial na sub-aba "Documentos", o resultado da avaliação daquele RG — o guidance ou a ausência — DEVE ser disponibilizado ao fluxo de leitura para exibição, sem nova consulta ao ledger na thread da interface e sem reavaliar o RG. O guidance disponibilizado DEVE corresponder à entrada do ledger identificada pela chave de conteúdo do documento selecionado, e não ao guidance corrente derivado do FII. Quando o RG já possui entrada no ledger por um método que dispensa reavaliação, a entrada existente DEVE ser a fonte do guidance disponibilizado. O lote de resumos DEVE propagar o resultado da avaliação de cada RG junto do resumo, para a recomposição da pré-visualização.

#### Scenario: RG com guidance é disponibilizado na leitura
- **WHEN** o usuário lê um Relatório Gerencial cuja entrada no ledger registra guidance
- **THEN** o sistema DEVE disponibilizar esse guidance ao fluxo de leitura para exibição

#### Scenario: RG com ausência registrada não expõe guidance
- **WHEN** o usuário lê um Relatório Gerencial cuja entrada no ledger registra ausência de guidance
- **THEN** o sistema NÃO DEVE disponibilizar item de guidance para exibição

#### Scenario: Guidance exposto é o do RG lido, não o corrente
- **WHEN** o ledger tem guidance de um RG mais recente e o usuário lê um RG anterior com guidance registrado
- **THEN** o guidance disponibilizado DEVE ser o do RG lido

#### Scenario: RG avaliado não é reavaliado para exibição
- **WHEN** o usuário lê um Relatório Gerencial já avaliado pelo mesmo método
- **THEN** o sistema NÃO DEVE reavaliar nem alterar o ledger, reutilizando a entrada existente para exibição

#### Scenario: Lote propaga a avaliação para a recomposição
- **WHEN** o lote de resumos avalia o guidance de um Relatório Gerencial pendente
- **THEN** o resultado daquela avaliação DEVE ser propagado junto do resumo para a recomposição da pré-visualização

### Requirement: Avaliação preferencial pela IA

Quando o provedor de chat estiver configurado, o sistema DEVE submeter cada fonte da cascata à avaliação pela IA via porta `LLMPort`, para determinar se ela contém guidance de distribuição. Havendo guidance, o resultado DEVE ser registrado com método `ia`, substituindo a entrada anterior do mesmo RG. Não havendo guidance em nenhuma fonte, o sistema DEVE registrar a ausência com método `ia`. O flag `llm.guidance.enabled` NÃO DEVE mais existir; a disponibilidade da IA corresponde a haver provedor de chat configurado. Uma falha na interação com a IA DEVE recorrer à extração determinística.

#### Scenario: IA disponível encontra guidance
- **WHEN** o provedor de chat está configurado e alguma fonte da cascata contém guidance
- **THEN** o guidance extraído pela IA DEVE ser registrado com método `ia`, substituindo a entrada anterior do RG

#### Scenario: IA disponível não encontra guidance
- **WHEN** o provedor de chat está configurado e nenhuma fonte da cascata contém guidance
- **THEN** o sistema DEVE registrar a ausência de guidance com método `ia` para o RG

#### Scenario: IA indisponível usa extração determinística
- **WHEN** nenhum provedor de chat está configurado
- **THEN** o sistema NÃO DEVE chamar a IA e DEVE avaliar pela extração determinística

#### Scenario: Flag de guidance removido
- **WHEN** a configuração da aplicação é lida
- **THEN** o sistema NÃO DEVE consultar nem exigir o flag `llm.guidance.enabled`

### Requirement: Extração determinística como reserva

Quando a IA não estiver disponível ou a interação com ela falhar, o sistema DEVE extrair o guidance por correspondência de padrões textuais (expressões regulares), percorrendo a cascata. Extraindo guidance, o resultado DEVE ser registrado com método `deterministico`, substituindo a entrada determinística anterior do mesmo RG; não extraindo, DEVE registrar a ausência com método `deterministico`. O valor DEVE ser normalizado para um mínimo e um máximo por cota, iguais quando o guidance for um valor único, e o período de validade DEVE ser preservado na forma reconhecida no relatório.

#### Scenario: Guidance determinístico gravado
- **WHEN** a IA está indisponível e o texto do relatório contém `Guidance 2S26: R$ 0,85/cota`
- **THEN** o sistema DEVE extrair valor mínimo e máximo `0,85`, período `2S26` e registrar a entrada com método `deterministico`

#### Scenario: Faixa determinística em tabela de bandas
- **WHEN** o relatório apresenta `Banda Superior R$ 0,10` e `Banda Inferior R$ 0,08` sob o título de guidance e a IA está indisponível
- **THEN** o sistema DEVE extrair valor mínimo `0,08` e máximo `0,10`

#### Scenario: Guidance em inglês
- **WHEN** o relatório contém `Guidance for the next 3 months: R$ 0.10 to R$ 0.11/unit` e a IA está indisponível
- **THEN** o sistema DEVE extrair a faixa `0.10` a `0.11` e o período `next 3 months`

#### Scenario: Nada extraído registra ausência
- **WHEN** o relatório menciona guidance mas o valor está apenas em gráfico sem texto adjacente
- **THEN** o sistema DEVE registrar a ausência de guidance para o RG, sem interromper a análise

### Requirement: Exposição somente-leitura das avaliações de guidance para a árvore e o chat

O sistema DEVE expor, em modo somente-leitura, as entradas do ledger de guidance de um ticker que possuam resultado de guidance (valor), com a data do relatório e a identidade do Relatório Gerencial associado, para montar o ramo Guidance da sub-aba "Documentos" e o ramo de guidance da árvore de conhecimento do chat. A exposição NÃO DEVE avaliar, alterar o ledger, reextrair arquivos nem consultar a B3/CVM. Entradas cujo resultado seja ausência de guidance NÃO DEVEM integrar a exposição.

#### Scenario: Entradas com guidance são disponibilizadas
- **WHEN** o ledger do FII contém uma avaliação com valor de guidance
- **THEN** o sistema DEVE disponibilizar essa entrada com a data do relatório e a identidade do Relatório Gerencial associado

#### Scenario: Ausências não integram a exposição
- **WHEN** o ledger do FII contém apenas entradas cujo resultado é ausência de guidance
- **THEN** o sistema NÃO DEVE disponibilizar nenhuma entrada

#### Scenario: Leitura sem efeitos colaterais
- **WHEN** a exposição é consultada
- **THEN** o ledger DEVE permanecer inalterado e nenhum PDF DEVE ser relido ou reextraído

### Requirement: Prefixo de sistema estável na avaliação de guidance

Ao avaliar uma fonte pela IA, o sistema DEVE enviar as instruções de avaliação como um prefixo de sistema (`system_prompt`) constante e a mensagem de usuário DEVE conter apenas o trecho avaliado. O prefixo DEVE ser idêntico entre fontes e entre Relatórios Gerenciais, de modo que o provedor possa reaproveitar o cache de prompt.

#### Scenario: Instruções no prefixo de sistema
- **WHEN** uma fonte é avaliada pela IA
- **THEN** as instruções DEVEM ser enviadas em `system_prompt` e a mensagem `user` DEVE conter apenas o trecho

#### Scenario: Prefixo idêntico entre fontes
- **WHEN** duas fontes distintas são avaliadas pela IA
- **THEN** o `system_prompt` enviado DEVE ser idêntico nos dois casos

### Requirement: Formato e regras da resposta da avaliação pela IA

O prefixo de sistema DEVE exigir a resposta em quatro linhas, nesta ordem: `GUIDANCE: SIM ou NAO`, `VALOR_MIN: <valor por cota ou vazio>`, `VALOR_MAX: <valor por cota ou vazio>` e `PERIODO: <período ou vazio>`. O prompt DEVE ainda definir que, com `GUIDANCE: NAO`, os campos de valor e período ficam vazios; que um valor único preenche mínimo e máximo com o mesmo número; que o separador decimal é o ponto, sem símbolo de moeda; e que, na dúvida, deve-se responder `NAO`. A interpretação da resposta DEVE tolerar símbolo de moeda, separador de milhar, faixa na mesma linha e sufixo por cota; uma resposta `GUIDANCE: SIM` sem nenhum valor interpretável DEVE ser tratada como falha da IA, acionando a extração determinística. O período DEVE ser normalizado, convertendo valores vagos em ausência de período.

#### Scenario: Saída vazia quando não há guidance
- **WHEN** o trecho não contém guidance de distribuição
- **THEN** o prefixo DEVE exigir `GUIDANCE: NAO` com `VALOR_MIN`, `VALOR_MAX` e `PERIODO` vazios

#### Scenario: Valor único replica em mínimo e máximo
- **WHEN** o trecho projeta um único valor por cota
- **THEN** o prefixo DEVE exigir que `VALOR_MIN` e `VALOR_MAX` recebam o mesmo número

#### Scenario: Separador decimal sem símbolo
- **WHEN** o trecho projeta um valor por cota
- **THEN** o prefixo DEVE exigir ponto como separador decimal e vedar símbolos de moeda

#### Scenario: Símbolo de moeda é tolerado na resposta
- **WHEN** a IA responde `GUIDANCE: SIM` com `VALOR_MIN: R$ 0,85` e `VALOR_MAX: R$ 0,90`
- **THEN** o sistema DEVE interpretar os valores `0,85` e `0,90`, sem descartar a resposta

#### Scenario: Faixa na mesma linha é tolerada
- **WHEN** a IA responde `VALOR_MIN: 0,85 a 0,90` e deixa `VALOR_MAX` vazio
- **THEN** o sistema DEVE interpretar mínimo `0,85` e máximo `0,90`

#### Scenario: SIM sem valores aciona o determinístico
- **WHEN** a IA responde `GUIDANCE: SIM` sem nenhum valor interpretável
- **THEN** o sistema DEVE tratar a resposta como falha da IA e recorrer à extração determinística, sem registrar ausência por IA

#### Scenario: Período vago é normalizado
- **WHEN** a IA responde com período `não especificado`, `sem período` ou `N/A`
- **THEN** o sistema DEVE registrar o guidance sem período, em vez de manter o texto vago

### Requirement: Registro de conflito entre IA e extração determinística

Quando a IA concluir ausência de guidance em todas as fontes, o sistema DEVE executar a extração determinística apenas para diagnóstico e, se ela encontrar guidance, DEVE registrar um aviso de conflito com ticker, data do relatório, valores e período, sem alterar automaticamente o resultado da IA nem o ledger.

#### Scenario: Conflito registrado sem sobrescrever a IA
- **WHEN** a IA conclui ausência em todas as fontes e o extrator determinístico encontra guidance
- **THEN** o sistema DEVE registrar o conflito em log e manter a ausência avaliada pela IA

#### Scenario: Sem conflito nada é registrado
- **WHEN** a IA e o extrator determinístico concordam com a ausência
- **THEN** o sistema NÃO DEVE registrar aviso de conflito
