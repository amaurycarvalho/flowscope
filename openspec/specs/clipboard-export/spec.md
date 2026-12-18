## Purpose

Exportar dados e gráficos do FlowScope para a área de transferência do sistema operacional, em formato CSV e imagem PNG, com fallback entre mecanismos nativos por plataforma.

## Requirements

### Requirement: Cópia de dados CSV para clipboard
O sistema DEVE copiar os dados brutos do CSV original (SgmtNm=CASH) formatados como CSV para o clipboard do sistema operacional. Os campos copiados DEVERÃO ser: `RptDt;TckrSymb;MinPric;MaxPric;TradAvrgPric;LastPric;TradQty;FinInstrmQty;NtlFinVol`.

Na aba "Análise Geral", a cópia DEVE considerar os tickers ativos definidos pelo filtro global da watchlist (todos os tickers quando não houver filtro). A cópia DEVE usar `pyxclip` como mecanismo primário, com fallback para o clipboard nativo do Tkinter.

O formato DEVE usar separador de campo `;` (ponto-e-vírgula) e separador decimal `,` (vírgula) — padrão brasileiro.

#### Scenario: Copiar CSV bruto de todos os tickers selecionados na Análise Geral
- **WHEN** o usuário está na aba "Análise Geral" com tickers ativos (todos os tickers quando não há filtro global) e clica no botão "Copiar Dados" (ou `Ctrl+Shift+C`)
- **THEN** o sistema DEVE copiar linhas CSV com os campos `RptDt;TckrSymb;MinPric;MaxPric;TradAvrgPric;LastPric;TradQty;FinInstrmQty;NtlFinVol` para cada ticker ativo, com cabeçalho na primeira linha

#### Scenario: Filtro global restringe o CSV bruto
- **WHEN** o filtro global deixa apenas 2 de 20 tickers ativos e o usuário aciona "Copiar Dados" em uma sub-aba da Análise Geral diferente de Fundamentos
- **THEN** o CSV copiado DEVE conter apenas os tickers ativos, não a watchlist completa

#### Scenario: Copiar CSV bruto de um ticker na Análise do Ticker
- **WHEN** o usuário está na aba "Análise do Ticker" e clica no botão "Copiar Dados" (ou `Ctrl+Shift+C`)
- **THEN** o sistema DEVE copiar linhas CSV apenas do ticker selecionado para visualização no painel

#### Scenario: Fallback Tkinter quando pyxclip não está disponível
- **WHEN** `pyxclip` não está instalado e o usuário solicita cópia
- **THEN** o sistema DEVE usar `self.clipboard_clear()` + `self.clipboard_append()` e exibir mensagem na barra de status indicando fallback

#### Scenario: Botão desabilitado durante carregamento
- **WHEN** o sistema está baixando/processando dados
- **THEN** o botão "Copiar Dados" DEVE estar desabilitado, junto com os demais controles da interface

#### Scenario: Botão habilitado após dados carregados
- **WHEN** o carregamento de dados é concluído com sucesso
- **THEN** o botão "Copiar Dados" DEVE ser habilitado

#### Scenario: Cópia bem-sucedida com feedback na statusbar
- **WHEN** os dados CSV são copiados para o clipboard com sucesso
- **THEN** a barra de status DEVE exibir "Dados copiados!"

#### Scenario: Nenhum ticker selecionado na Análise Geral
- **WHEN** o usuário está na aba "Análise Geral" sem nenhum ticker ativo (watchlist vazia ou filtro global sem resultados) e aciona "Copiar Dados"
- **THEN** o sistema NÃO DEVE copiar conteúdo e DEVE exibir "Nenhum ticker disponível para cópia." na barra de status

#### Scenario: Formato decimal brasileiro no CSV
- **WHEN** o sistema gera o CSV
- **THEN** valores decimais DEVEM usar `,` como separador decimal (ex: `37,50` em vez de `37.50`)

### Requirement: Cópia de gráfico como imagem PNG para clipboard

O sistema DEVE copiar o gráfico matplotlib atual como imagem PNG para o clipboard. O botão "Copiar Gráfico" está localizado no toolbar nativo do chart (`ToolbarBR`), disponível para qualquer chart que utilize o toolbar.

O rendering da figura em PNG DEVE permanecer serializado com a thread da interface, mas a transferência da imagem ao clipboard do sistema DEVE ocorrer fora da thread da interface, mantendo-a responsiva. O feedback de sucesso ou erro DEVE ser exibido na barra de status na thread do Tk, e o estado ocupado dos controles DEVE ser governado pela autoridade única de estado enquanto a cópia estiver em andamento.

#### Scenario: Copiar gráfico para clipboard no Linux
- **WHEN** o usuário solicita cópia do gráfico no Linux
- **THEN** o sistema DEVE salvar a figura como PNG temporário e usar `xclip -selection clipboard -t image/png -i` para transferir ao clipboard

#### Scenario: Copiar gráfico para clipboard no Windows
- **WHEN** o usuário solicita cópia do gráfico no Windows
- **THEN** o sistema DEVE usar ctypes com `win32clipboard` (via `PIL.ImageGrab` ou API direta) para transferir a imagem PNG ao clipboard

#### Scenario: Copiar gráfico para clipboard no macOS
- **WHEN** o usuário solicita cópia do gráfico no macOS
- **THEN** o sistema DEVE usar `osascript` ou `pbcopy` com dados PNG codificados para transferir ao clipboard

#### Scenario: Falha na cópia de imagem
- **WHEN** o comando nativo de clipboard falha (ex: `xclip` não instalado no Linux)
- **THEN** o sistema DEVE exibir mensagem de erro descritiva na barra de status da GUI informando o comando faltante

#### Scenario: Cópia de gráfico bem-sucedida com feedback na statusbar
- **WHEN** o gráfico é copiado com sucesso
- **THEN** a barra de status DEVE exibir "Gráfico copiado para a área de transferência."

#### Scenario: Interface responsiva durante a cópia
- **WHEN** a transferência ao clipboard demora (ex: `xclip` lento ou figura grande)
- **THEN** a thread da interface NÃO DEVE aguardar a conclusão do comando de clipboard e DEVE permanecer responsiva

#### Scenario: Estado ocupado durante a transferência
- **WHEN** a transferência ao clipboard está em andamento
- **THEN** a autoridade única de estado DEVE entrar em ocupado ao iniciar e sair ao concluir, restaurando controles e cursor

### Requirement: Segmento e quantidade de trades propagados no daily_data
O sistema DEVE incluir os campos `segment` (SgmtNm) e `trades_qty` (TradQty) no dicionário `daily_data` retornado pelo `AnalyzeTickersUseCase.execute()`.

#### Scenario: daily_data contém segment e trades_qty
- **WHEN** o `AnalyzeTickersUseCase` constrói o dicionário resultado
- **THEN** cada registro em `daily_data` DEVE conter as chaves `"segment"` (str) e `"trades_qty"` (int)

### Requirement: CSV contém todas as datas de amostragem
O CSV DEVE incluir todas as datas de amostragem, independentemente de o ticker específico ter negociado ou não naquela data. Datas sem trades DEVEM aparecer como `RptDt;TckrSymb;;;;;;;` (valores vazios).

A lista completa de datas de amostragem DEVE ser propagada do use case até a GUI via chave `_sampling_dates` no dict resultado, extraída em `set_current_data()` e armazenada em `self._sampling_dates`.

#### Scenario: Data sem trade do ticker aparece vazia no CSV
- **WHEN** um ticker não negociou em uma data de amostragem
- **THEN** o CSV DEVE conter a linha `{data};{ticker};;;;;;;` com valores vazios

#### Scenario: Todas as datas de amostragem no CSV
- **WHEN** o CSV é gerado
- **THEN** o CSV DEVE conter exatamente N linhas por ticker, onde N é o número de datas de amostragem (incluindo datas sem trade)

### Requirement: Cópia dos dados da tabela de Fundamentos

O sistema DEVE, quando a aba principal "Análise Geral" e a sub-aba "Fundamentos" estiverem selecionadas, copiar o conteúdo da tabela de Fundamentos — uma linha de cabeçalho com os rótulos das colunas exibidas e uma linha por ticker exibido na tabela, respeitando o filtro global da watchlist, com os valores formatados como na tabela — em vez do CSV bruto de negociações.

A cópia DEVE usar separador de campo `;` (ponto-e-vírgula), preservar a ordem dos tickers exibida na tabela e reutilizar o mesmo mecanismo de clipboard do fluxo existente (`pyxclip` como primário e fallback para o clipboard do Tkinter).

#### Scenario: Fundamentos selecionada copia a tabela

- **WHEN** o usuário está na aba "Análise Geral" com a sub-aba "Fundamentos" selecionada e aciona "Copiar Dados" (botão ou `Ctrl+Shift+C`)
- **THEN** o sistema DEVE copiar o cabeçalho das colunas da tabela e uma linha por ticker exibido na tabela, com os valores formatados, em vez do CSV bruto de negociações

#### Scenario: Filtro global restringe as linhas copiadas de Fundamentos

- **WHEN** o filtro global deixa apenas 2 de 20 tickers ativos e a tabela de Fundamentos está sendo copiada
- **THEN** o CSV copiado DEVE conter apenas as linhas dos 2 tickers ativos, na ordem em que aparecem na tabela

#### Scenario: Cabeçalho e ordem dos tickers

- **WHEN** a tabela de Fundamentos é copiada
- **THEN** a primeira linha copiada DEVE conter os rótulos das colunas exibidas e as linhas seguintes DEVEM seguir a mesma ordem de tickers da tabela

#### Scenario: Outra sub-aba mantém o fluxo existente

- **WHEN** o usuário está na aba "Análise Geral" com uma sub-aba diferente de "Fundamentos" e aciona "Copiar Dados"
- **THEN** o sistema DEVE copiar o CSV bruto de negociações conforme o fluxo existente, restrito aos tickers ativos

#### Scenario: Análise do Ticker mantém o fluxo existente

- **WHEN** o usuário está na aba "Análise do Ticker" e aciona "Copiar Dados"
- **THEN** o sistema DEVE copiar o CSV bruto do ticker selecionado conforme o fluxo existente

#### Scenario: Tabela de Fundamentos vazia

- **WHEN** a sub-aba "Fundamentos" está selecionada e não há linhas para copiar (sem dados ou filtro global sem resultados)
- **THEN** o sistema NÃO DEVE copiar conteúdo e DEVE exibir a mensagem "Nenhum ticker disponível para cópia." na barra de status

#### Scenario: Fallback do clipboard

- **WHEN** `pyxclip` não está disponível e a tabela de Fundamentos é copiada
- **THEN** o sistema DEVE usar o clipboard do Tkinter e exibir o feedback de fallback do fluxo existente
