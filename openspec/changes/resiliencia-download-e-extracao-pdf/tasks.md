# Tasks

## 1. Prazo rígido e timeouts de download

- [ ] 1.1 Adicionar `CONNECT_TIMEOUT_S` e ajustar `DOWNLOAD_TIMEOUT_S` para 60s, fazendo `_Prazo` expor `restante()` e cada requisição usar `timeout=(connect, read)` limitado ao prazo restante; verificar com teste de prazo rígido que uma requisição não prolonga o item além do restante (incluindo caso de restante pequeno) em `tests/test_infrastructure/test_download_resiliente.py`
- [ ] 1.2 Ajustar `_get`, `post_renovando_sessao` e o GET/POST do visualizador para abortar como `OrcamentoEsgotado` antes de iniciar uma fase sem tempo suficiente; verificar com teste que host sem conexão falha pelo timeout curto de conexão e não pelo timeout de leitura em `tests/test_infrastructure/test_download_resiliente.py`
- [ ] 1.3 Garantir que o timeout total observado no download permaneça abaixo do watchdog de inatividade; verificar com teste/constante comparando `DOWNLOAD_TIMEOUT_S` com `LIMITE_INATIVIDADE_S` em `tests/test_infrastructure/test_download_resiliente.py`

## 2. Circuito temporário por host

- [ ] 2.1 Implementar estado de saúde por host com relógio injetável, abertura após falhas consecutivas de conexão, cooldown e fechamento por sondagem; verificar com testes unitários de abertura, expiração, sondagem com sucesso e sondagem com falha em `tests/test_infrastructure/test_download_resiliente.py`
- [ ] 2.2 Integrar o circuito aos pontos de resolução de documentos externos sem abrir por HTTP permanente ou conteúdo inválido e sem afetar outro host; verificar com testes que um segundo documento do mesmo host falha rápido, que outro host continua e que 4xx/conteúdo inválido não abrem o circuito em `tests/test_infrastructure/test_download_resiliente.py` e `tests/test_infrastructure/test_cvm_pdf.py`
- [ ] 2.3 Propagar a sondagem do circuito para a rodada final de retentativa; verificar com teste que a primeira tentativa final de um host aberto sonda a conexão e que, se falhar, as seguintes falham rápido, em `tests/test_infrastructure/test_documentos_aquisicao.py`

## 3. Cancelamento e diagnóstico de causa no download

- [ ] 3.1 Expor `cancelar` em `baixar_pdf_cvm` e no caminho de download vinculado, propagando `OperacaoCancelada` sem convertê-la em `None`/falha; verificar com teste que o cancelamento durante GET/POST ou espera entre tentativas interrompe o download e propaga `OperacaoCancelada` em `tests/test_infrastructure/test_cvm_pdf.py` e `tests/test_infrastructure/test_download_resiliente.py`
- [ ] 3.2 Fazer `AquisicaoDocumentos` entregar o token de cancelamento ao download de material facts e documentos/informe de FII, relançando o cancelamento em vez de contá-lo como falha; verificar com teste de cancelamento durante o download de um documento em `tests/test_infrastructure/test_documentos_aquisicao.py`
- [ ] 3.3 Distinguir no log falha de conexão, orçamento esgotado (preservando a última causa) e cancelamento do usuário, sem aviso de falha/orçamento em cancelamento; verificar com teste de captura de log em `tests/test_infrastructure/test_download_resiliente.py`

## 4. Nova passada final dos documentos que falharam

- [ ] 4.1 Em `_adquirir_acao`, continuar após falha de cada material fact, acumular os falhos e executar uma única passada final na ordem original, contando somente o desfecho final por documento; verificar com testes de falha no meio, sucesso na retentativa, falha nas duas passadas (uma única falha) e ausência de terceira tentativa em `tests/test_infrastructure/test_documentos_aquisicao.py`
- [ ] 4.2 Aplicar a mesma isolamento + passada final única aos documentos relevantes e informe mensal de FIIs, preservando cache/deduplicação e contagem final; verificar com testes equivalentes para FII em `tests/test_infrastructure/test_documentos_aquisicao.py`
- [ ] 4.3 Interromper a passada final em cancelamento, preservando os documentos já adquiridos e as falhas da primeira passada sem novo aviso de falha; verificar com teste de cancelamento antes e durante a retentativa em `tests/test_infrastructure/test_documentos_aquisicao.py`

## 5. Extração de PDF em arquivo com menor pico de memória

- [ ] 5.1 Abrir o PDF por file handle no processo filho de extração de arquivo, mantendo-o aberto durante a extração e fechando-o em `finally`, sem `read_bytes()` + `BytesIO` no caminho de arquivo; verificar com teste que a extração de arquivo não chama `read_bytes`/não duplica integralmente os bytes e com o teste de extração existente em `tests/test_application/test_extracao_orcada.py`
- [ ] 5.2 Iterar páginas por índice em `iterar_paginas` sem copiar a lista de páginas e sem mutar `flattened_pages`; verificar que a extração de PDF completo permanece idêntica em `tests/test_application/test_document_preview.py`
- [ ] 5.3 Manter o caminho a partir de bytes funcionando (senha vazia/senha informada, estados e orçamento) após a refatoração do leitor; verificar com testes de extração em memória em `tests/test_application/test_extracao_orcada.py` e `tests/test_application/test_document_preview.py`

## 6. Adiamento e retentativa de páginas lentas

- [ ] 6.1 Estender o protocolo filho/pai com índice de página, total de páginas e marcador de início de página, aceitando lista/intervalo de índices a extrair; verificar com teste do auxiliar de consumo/fonte roteirizada para essas mensagens em `tests/test_application/test_extracao_orcada.py`
- [ ] 6.2 Implementar no pai o watchdog por página com limite suave configurável (5s), encerramento do filho ao estourar, registro do índice adiado e reinício para as páginas restantes; verificar com teste de página lenta no meio que as páginas leves seguintes são extraídas antes da tentativa final em `tests/test_application/test_extracao_orcada.py`
- [ ] 6.3 Implementar a passada final única das páginas adiadas usando o orçamento restante de forma justa entre elas, sem segundo adiamento; verificar com testes de sucesso no retry, falha no retry, orçamento esgotado antes do retry e ausência de nova rodada em `tests/test_application/test_extracao_orcada.py`
- [ ] 6.4 Montar o resultado pela ordem original dos índices de página, contabilizando falhas rápidas (`LimitReachedError` inclusive) e falhas/timeout de retry sem nunca classificar como `SEM_TEXTO`; verificar com testes de ordem 1,2,3,4 com página 2 adiada, PDF sem texto, parcial e falha em `tests/test_application/test_extracao_orcada.py` e `tests/test_application/test_document_preview.py`

## 7. Verificação de integração da change

- [ ] 7.1 Executar os testes relacionados afetados (`pytest tests/test_infrastructure/test_download_resiliente.py tests/test_infrastructure/test_cvm_pdf.py tests/test_infrastructure/test_documentos_aquisicao.py tests/test_infrastructure/test_regulacao/test_noticias_vinculo.py tests/test_application/test_extracao_orcada.py tests/test_application/test_document_preview.py -q`) e verificar que passam
- [ ] 7.2 Executar `make lint` e `make complexity` e verificar que passam sem erros
- [ ] 7.3 Verificar que não houve aumento de dependência nem alteração de contrato de cache/resumo além do previsto nas specs e revisar os arquivos alterados com `git diff --stat`

## Workflow follow-up

- Arquivar a change após os requisitos de revisão do projeto serem atendidos.
- Verificar o resultado arquivado.
