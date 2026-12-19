# Proposal

## Why

A atualização de documentos de um ticker pode levar minutos por documento quando o visualizador da CVM está inacessível, pois o orçamento de download não é um prazo rígido, o cancelamento não alcança a requisição em curso e falhas de conexão se repetem por item. Além disso, na extração de PDF uma única página patologicamente lenta consome todo o orçamento e impede a extração das páginas leves seguintes. Esta change torna o download resiliente e previsível, com uma última tentativa dos documentos que falharam, e garante que a extração parcial contenha ao menos as páginas leves.

## What Changes

- O download de cada item passa a ter prazo total rígido em tempo real, com timeout de conexão curto separado do timeout de leitura, mantendo o orçamento abaixo do limite de inatividade do job.
- Falhas de conexão repetidas com o mesmo host abrem um circuito temporário: os documentos seguintes daquele host falham rápido em vez de repetir minutos de tentativa; a rodada final de retentativa atua como probe para reabrir o host quando ele voltar.
- O token de cancelamento é propagado até a resolução do PDF em curso, interrompendo GET/POST e esperas entre tentativas sem registrar a interrupção como falha ou orçamento esgotado.
- A aquisição de documentos mantém o isolamento por documento e, ao final do ticker, faz uma única nova passada pelos documentos que falharam, contabilizando o desfecho final (uma falha por documento, não por tentativa).
- A extração de PDF adota watchdog por página no processo pai: página que exceder o limite suave é adiada, o processo filho é reiniciado para as páginas seguintes (preservando as páginas leves), e as páginas adiadas são tentadas uma única vez no final com o orçamento restante.
- O texto extraído é montado na ordem original das páginas, inclusive com páginas adiadas concluídas na rodada final; timeout/adiamento nunca resulta em `SEM_TEXTO`.
- A extração de PDF abre o arquivo por fluxo de arquivo no processo filho, reduzindo o pico de memória sem alterar a classificação de estados.

## Capabilities

### New Capabilities

(nenhuma)

### Modified Capabilities

- `download-conteudo-resiliente`: orçamento total vira prazo rígido com timeouts separados de conexão/leitura; falhas de conexão em série abrem circuito por host; cancelamento alcança a requisição em curso e não é registrado como falha.
- `documentos-aquisicao`: falha de um documento não interrompe os demais e há uma única nova tentativa ao final para os documentos que falharam, com contagem pelo desfecho final.
- `extracao-texto-pdf`: páginas lentas são adiadas e tentadas novamente no final, garantindo que as páginas leves sejam extraídas no resultado parcial; ordem original e classificação de estados preservadas na extração por arquivo e a partir de bytes.

## Impact

- Código afetado: `src/flowscope/infrastructure/download_resiliente.py`, `src/flowscope/infrastructure/cvm/pdf.py`, `src/flowscope/infrastructure/b3/documentos_aquisicao.py`, `src/flowscope/application/document_preview.py`, `src/flowscope/application/extracao_orcada.py` e testes correspondentes.
- Sem novas dependências; mantém o processo filho isolado para extração de PDF e o processo isolado por documento no download.
- A user-facing behavior: atualizações com o host da CVM indisponível terminam rápido com falhas explícitas em vez de travar por minutos; documentos que falharam são tentados uma última vez ao final; extrações parciais preservam ao menos as páginas leves.
