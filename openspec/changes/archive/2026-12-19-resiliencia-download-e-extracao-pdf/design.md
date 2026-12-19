# Design

## Context

Ver `proposal.md` para a motivação. O estado atual relevante:

- `download_resiliente.py` centraliza o orçamento em `_Prazo`, mas `efetivo(timeout)` só limita cada requisição isoladamente; no download da CVM os avisos chegaram a ~119s para um orçamento nominal de 90s, perto do watchdog de 120s.
- `post_renovando_sessao` e `baixar_conteudo` aceitam `cancelar`, porém `baixar_pdf_cvm` não expõe nem repassa esse gancho, e `AquisicaoDocumentos._persistir_material_fact` chama o download sem token.
- `AquisicaoDocumentos` já isola falhas por documento, mas não há nova passada final e o resultado conta tentativas falhas sem distinguir a causa.
- `extracao_orcada` executa o `pypdf` em processo filho com orçamento global de 90s. `_consumir` recebe mensagens de página e, ao estourar o prazo, mata o filho; uma página lenta no início bloqueia todas as seguintes.
- `document_preview.abrir_pdf` recebe `bytes`; no caminho de arquivo o filho faz `read_bytes()` e ainda cria `BytesIO`, mantendo duas cópias integrais do PDF (medido: ~87 MB vs ~46 MB de pico no PDF de 25 MB usando file handle).

## Goals / Non-Goals

**Goals:**

- Prazo total de download realista, com falha rápida em host sem conexão, circuito por host e tentativa final dos documentos que falharam.
- Cancelamento cooperativo efetivo inclusive durante a requisição de download em curso.
- Extração de PDF em que páginas lentas não impeçam a extração das leves, com tentativa final limitada e ordem original preservada.
- Redução segura do pico de memória na extração de arquivo, mantendo um único processo filho por vez.

**Non-Goals:**

- Trocar `pypdf` por outro motor (ex.: `pypdfium2`) ou paralelizar páginas/documentos.
- Aumentar o orçamento global de extração de 90s ou alterar o watchdog de 120s.
- Persistir extração parcial ou mudar as regras do cache de texto/resumos.
- Garantir download quando o host remoto está inacessível; nesse caso o comportamento é falhar rápido e deixar os documentos pendentes.

## Decisions

### 1. Prazo rígido com timeouts separados de conexão e leitura

- `CONNECT_TIMEOUT_S = 5.0` (novo) e timeout de leitura mantido em `TIMEOUT = 30.0`.
- `DOWNLOAD_TIMEOUT_S` passa a `60.0` para manter margem confortável em relação ao watchdog de 120s e porque o download não publica progresso enquanto está bloqueado.
- `_Prazo` ganha `restante()`; cada requisição recebe `timeout=(connect, read)` calculado a partir do restante, de modo que a soma das fases caiba no prazo do item. Antes de cada fase, se o restante for insuficiente, o download aborta como `OrcamentoEsgotado`.
- Motivo: eliminar o caso em que 30s de connect + 30s de read por tentativa estouram o orçamento nominal e chegam perto do limite de inatividade. Alternativa descartada: apenas reduzir o `timeout` único para todos os casos, o que penalizaria respostas legítimas grandes da CVM (base64).

### 2. Circuito temporário por host, com estado injetável

- Um objeto pequeno de saúde de hosts (por exemplo, `CircuitoHosts`) guarda, por host, contagem de falhas consecutivas de conexão, estado aberto e instante de expiração do cooldown; recebe relógio injetável para testes.
- Abre após 2 falhas consecutivas de conexão (não após HTTP 4xx/5xx nem conteúdo inválido). Enquanto aberto, os documentos seguintes do mesmo host falham imediatamente com `falha de host`, sem rede.
- A rodada final de retentativa autoriza uma sondagem por host com circuito aberto: uma tentativa limitada; se falhar, reabre o circuito e os demais documentos daquele host falham rápido; se tiver sucesso, fecha o circuito.
- Estado compartilhado por aquisição/lote quando disponível; por padrão, criado no escopo da chamada de `AquisicaoDocumentos.adquirir`, para não acoplar jobs e não vazar estado entre testes/execuções.
- Motivo: com o host da CVM fora, cada atualização de ticker não deve gastar minutos por documento. Alternativa descartada: estado global de módulo, que afetaria jobs concorrentes e dificultaria testes.

### 3. Nova passada final nos documentos que falharam

- Em cada aquisição de ticker (material facts de ações/BDRs; documentos relevantes e informe mensal de FIIs), a primeira passada percorre todos os documentos e separa os que falharam, sem interromper os demais.
- Apenas os desfechos de sucesso da primeira passada entram no acumulador. Ao final, se não houver cancelamento, uma única passada tenta os itens que falharam, na ordem original, reutilizando as travas de cache/URL já existentes.
- O desfecho final soma cada documento uma vez: sucesso na retentativa vira `novos`/`reutilizados`; falha nas duas passadas soma um único `falhas`.
- Cancelamento antes/durante a passada final encerra a retentativa preservando adquiridos; as falhas da primeira passada permanecem contadas e não há registro de falha pelo cancelamento.
- A passada final pode ser reportada como fase de progresso própria, mantendo a contagem total coerente.
- Motivo: isola falhas transitórias/por host que se recupera durante o processamento, sem transformar a passada final em loop infinito. Alternativa descartada: retry imediato por documento, que atrasaria os seguintes e não aproveitaria uma possível recuperação do host.

### 4. Propagação de cancelamento e diagnóstico de causa

- `baixar_pdf_cvm` aceita `cancelar: Callable[[], None] | None` e o repassa a `post_renovando_sessao`; `AquisicaoDocumentos` passa um callback baseado no `CancellationToken`.
- `OperacaoCancelada` é relançada explicitamente (não é capturada como `None`/falha) em `baixar_pdf_cvm`, `post_renovando_sessao`, `baixar_conteudo` e nos pontos de chamada de aquisição; `_checador` verifica o cancelamento antes de cada requisição/tentativa e antes de registrar aviso.
- O motor de retry mantém a última exceção de conexão/conteúdo observada; quando o orçamento se esgota, o log inclui a última causa, em vez de mostrar apenas “orçamento esgotado”. Cancelamento não gera aviso de falha/orçamento.
- Motivo: o log atual escondia `ConnectTimeout`; e o cancelamento do usuário continuava gastando rede e registrando falha.

### 5. Watchdog por página controlado pelo processo pai

- O processo filho da extração passa a receber o conjunto/intervalo de índices de páginas a extrair e envia marcadores de protocolo: abertura concluída/total de páginas, início de cada página (`INICIANDO_PAGINA(i)`) e resultado da página (`PAGINA(i, texto, falhou)`). Sem o marcador de início, o pai não distingue abertura lenta do PDF de página lenta.
- O cronômetro suave de página (`EXTRACAO_PAGINA_TIMEOUT_S = 5.0`, configurável) só começa após `INICIANDO_PAGINA(i)` e é sempre limitado ao restante do orçamento global de 90s.
- Ao estourar o limite suave, o pai encerra o filho (respeitando o encerramento/`join` já existente), registra o índice como adiado e inicia outro filho para as páginas restantes. Assim as páginas leves seguintes são extraídas antes de qualquer nova tentativa.
- Depois da primeira passada, as páginas adiadas são tentadas uma única vez, na ordem original. O tempo de retry usa o orçamento restante dividido de forma justa entre as adiadas que faltam (sem nova rodada de adiamento); página que falhar ou estourar de novo conta como falha.
- O texto final é montado por índice de página (ordenado), preservando a saída de PDF completo idêntica à atual. Falhas rápidas, inclusive `LimitReachedError`, continuam contabilizadas na hora e não são adiadas. Timeout/adiamento nunca produz `SEM_TEXTO`; com algum texto o estado é `PARCIAL`, sem texto é `FALHA` (ou `OK` se todas as páginas adiadas concluírem com sucesso).
- Motivo: o `pypdf` é Python puro e uma chamada travada não pode ser interrompida na mesma thread/processo; `signal.alarm` não existe no Windows. Alternativas descartadas: threads (GIL), subprocesso por página (import/reabertura em todas as páginas), paralelismo de páginas (multiplica memória) e outro motor de PDF (fora de escopo). O custo de reiniciar o filho só ocorre em páginas lentas e mantém um único filho vivo por vez.

### 6. Extração de arquivo via file handle

- No filho de extração de arquivo, abrir o PDF com `with open(caminho, "rb") as fh: PdfReader(fh)` (em vez de `read_bytes()` + `BytesIO`), mantendo o arquivo aberto durante toda a extração e fechando-o no `finally`. O caminho a partir de bytes permanece em memória, eliminando ao menos a referência integral desnecessária quando possível.
- Manter `iterar_paginas` sem `list(leitor.pages)` (usar índice/iteração) para não copiar a lista de páginas, sem depender de mutações em estruturas internas do `pypdf`.
- Não adotar `orientations=(0,)`, `disable_legacy_handling` nem patch/vendor do parser: medições não mostraram ganho consistente e o patch perderia as proteções/limites do `pypdf` 6.21.2.
- Motivo: reduz o pico de memória (medido ~46 MB vs ~87 MB no PDF de 25 MB) sem piorar o tempo e sem nova dependência.

## Risks / Trade-offs

- [Reinício do filho em página lenta adiciona custo de importar `pypdf`/reabrir o PDF] → Só ocorre quando a página excede 5s; o custo é pequeno frente ao tempo perdido e preserva as páginas leves. O orçamento global continua limitando o total.
- [Limite suave fixo pode adiar uma página que concluiria em pouco mais de 5s] → A retentativa final tem orçamento maior/fair-share e normalmente conclui; o valor fica configurável e pode ser calibrado com dados reais.
- [Muitas páginas lentas antes de qualquer página leve ainda podem consumir o orçamento global] → Limite suave curto (5s) e encerramento global de 90s evitam travar; o resultado é `PARCIAL`/`FALHA`, nunca `SEM_TEXTO`.
- [Orçamento de 60s no download pode ser insuficiente para respostas legítimas muito grandes em conexão lenta] → Read timeout é por inatividade entre bytes; respostas que fluem dentro de 30s por etapa continuam cabendo, e o valor é configurável. Se aparecerem downloads legítimos próximos do limite, ajustar o orçamento mantendo margem do watchdog.
- [Circuito aberto pode mascarar uma recuperação do host no meio da primeira passada] → A passada final faz uma sondagem limitada por host; se o host voltou, os documentos falhados são retentados e recuperados.
- [Contagem de falhas em duas passadas pode duplicar] → Acumular somente o desfecho final por item (ou manter os falhos em lista e escolher sucesso/falha uma vez no fechamento).
- [Reinício do filho e recebimento de páginas fora de ordem podem alterar a concatenação] → Acumular por índice e ordenar antes de montar o resultado; testar PDF com página adiada no meio e ordem final.

## Migration Plan

Sem migração de dados ou cache; a mudança é de comportamento em memória e nos arquivos já existentes. Implantação direta com reversão pelos arquivos alterados. Os testes existentes de `extracao_orcada` e `download_resiliente` devem ser adaptados para os novos protocolos/assinaturas mantendo os cenários já garantidos.

## Open Questions

Nenhuma pendente que altere as specs ou a abordagem; os valores de limite suave/retry de página e cooldown do circuito podem ser calibrados depois sem mudar o contrato.
