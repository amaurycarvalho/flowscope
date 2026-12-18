## Purpose

Define UI polish improvements for FlowScope's main window, covering loading state guards, statusbar icons, auto-clearing messages, ticker counter, keyboard shortcuts, tooltips, cursor styles, visual grouping, consistent padding, empty-state messaging, friendly error messages, dynamic window title, animated processing indicator, context menu, persistent preferences, application icon, initial focus, copy confirmation, double-click filtering, and button separation.

## Requirements

### Requirement: Loading guard
O sistema DEVE desabilitar os botões "Carregar" e "Hoje" e o campo DateEntry durante a execução de `_on_load_data()`, e alterar o cursor para "watch". Ao final (inclusive em caso de erro), DEVE restaurar todos os controles.

#### Scenario: Botões desabilitados durante carregamento
- **WHEN** o usuário clica em "Carregar" ou "Hoje"
- **THEN** ambos os botões DEVEM ser desabilitados e o cursor DEVE mudar para "watch" imediatamente

#### Scenario: Controles restaurados após carregamento
- **WHEN** o carregamento termina (com ou sem erro)
- **THEN** os botões DEVEM ser reabilitados e o cursor DEVE voltar ao normal

### Requirement: Statusbar com ícones de estado
A barra de status DEVE exibir um ícone Unicode antes da mensagem, variando conforme o contexto: ✓ (sucesso), ⏳ (carregando), ⚠ (erro/aviso), ℹ (informativo).

#### Scenario: Ícone de sucesso
- **WHEN** uma operação é concluída com sucesso
- **THEN** a barra DEVE mostrar "✓ <mensagem>"

#### Scenario: Ícone de carregamento
- **WHEN** uma operação demorada está em andamento
- **THEN** a barra DEVE mostrar "⏳ <mensagem>"

### Requirement: Mensagens temporárias na statusbar
O sistema DEVE limpar a mensagem da barra de status automaticamente após 2.5 segundos para mensagens de sucesso.

#### Scenario: Auto-limpeza após cópia
- **WHEN** o usuário copia dados com sucesso
- **THEN** a mensagem "✓ Dados copiados" DEVE ser exibida por 2.5 segundos e depois reverter para "Pronto."

### Requirement: Contador de tickers
O sistema DEVE exibir um contador de tickers ao lado da lista, atualizado automaticamente após carregar dados e após aplicar ou limpar o filtro global da watchlist.

#### Scenario: Contador após carregamento
- **WHEN** 37 tickers são carregados
- **THEN** o sistema DEVE exibir "Tickers (37)" no título da lista

#### Scenario: Contador após filtro
- **WHEN** o filtro global de Fundamentos deixa 15 tickers ativos de 37 totais
- **THEN** o sistema DEVE exibir "Exibindo 15 de 37 ativos"

#### Scenario: Contador após limpar o filtro global
- **WHEN** o filtro global é removido com 37 tickers na watchlist
- **THEN** o sistema DEVE voltar a exibir "Tickers (37)"

### Requirement: Data carregada visível
O sistema DEVE exibir a data de referência atualmente carregada em algum lugar da interface após o carregamento.

#### Scenario: Data exibida após carregamento
- **WHEN** dados são carregados para a data 2026-06-25
- **THEN** a interface DEVE mostrar "Dados: 2026-06-25"

### Requirement: Atalhos de teclado
O sistema DEVE fornecer atalhos de teclado: Enter para Carregar, Ctrl+Shift+C para Copiar Dados, F5 para Recarregar. Os atalhos NÃO DEVEM conflitar com atalhos padrão do sistema operacional.

#### Scenario: Enter aciona Carregar
- **WHEN** o usuário pressiona Enter com o DateEntry focado
- **THEN** o sistema DEVE executar a mesma ação do botão "Carregar"

#### Scenario: F5 recarrega
- **WHEN** o usuário pressiona F5
- **THEN** o sistema DEVE recarregar os dados da data atualmente selecionada

#### Scenario: Ctrl+C copia dados
- **WHEN** o usuário pressiona Ctrl+Shift+C
- **THEN** o sistema DEVE copiar os dados CSV para o clipboard

### Requirement: Tooltips nos controles
O sistema DEVE exibir tooltips ao passar o mouse sobre controles: indicadores (VWAP, CVD, Dispersão), botões de ação e campos de entrada.

#### Scenario: Tooltip no VWAP
- **WHEN** o mouse passa sobre o radio button "VWAP"
- **THEN** DEVE exibir "Preço médio ponderado por volume"

#### Scenario: Tooltip no CVD
- **WHEN** o mouse passa sobre o radio button "CVD"
- **THEN** DEVE exibir "Cumulative Volume Delta"

### Requirement: Cursor de mão em botões
Botões e controles interativos DEVEM usar o cursor "hand2".

#### Scenario: Cursor de mão no botão Carregar
- **WHEN** o mouse passa sobre o botão "Carregar"
- **THEN** o cursor DEVE mudar para uma mão

### Requirement: LabelFrame para agrupamento visual
O seletor de gráfico DEVE ser agrupado em um `LabelFrame` com título "Visualização". Os botões de ação agora estão em locais separados: "Copiar Gráfico" no toolbar do chart, "Copiar Dados" na barra superior ao lado de "Carregar".

#### Scenario: Seletor agrupado
- **WHEN** a interface é renderizada
- **THEN** os radio buttons DEVEM estar dentro de um LabelFrame "Visualização"

#### Scenario: Botão Copiar Dados na barra superior
- **WHEN** a interface é renderizada sem dados carregados
- **THEN** o botão "Copiar Dados" DEVE estar na barra superior, ao lado de "Carregar", no estado desabilitado

#### Scenario: Botão Copiar Gráfico no toolbar
- **WHEN** um chart é renderizado
- **THEN** o toolbar DEVE conter um botão "Copiar Gráfico" para copiar a imagem do chart

### Requirement: Padding consistente
O sistema DEVE usar constantes de padding centralizadas (PAD_SMALL=4, PAD=8, PAD_LARGE=12) em vez de valores numéricos isolados.

#### Scenario: Padding substituído
- **WHEN** a interface é construída
- **THEN** todos os valores de padx/pady DEVEM usar as constantes definidas

### Requirement: Mensagem de ausência de dados
Quando o filtro global eliminar todos os tickers ativos, as sub-abas com recorte por ticker DEVEM exibir uma mensagem textual de estado vazio em vez de gráfico ou tabela vazios, usando a mensagem específica de cada painel; a tabela de Fundamentos DEVE exibir `Nenhum ticker corresponde ao filtro.`.

#### Scenario: Filtro sem resultados
- **WHEN** o filtro global remove todos os tickers ativos e a sub-aba Fundamentos é exibida
- **THEN** a tabela DEVE exibir a mensagem "Nenhum ticker corresponde ao filtro."

#### Scenario: Filtro global sem resultados em gráfico
- **WHEN** o filtro global remove todos os tickers ativos e o usuário abre uma sub-aba com gráfico
- **THEN** o gráfico DEVE exibir uma mensagem textual de estado vazio em vez de ficar em branco

### Requirement: Mensagens de erro amigáveis
Erros durante carregamento DEVEM ser exibidos na barra de status com o ícone ⚠ e uma mensagem curta e legível, não o stack trace completo.

#### Scenario: Erro de carregamento
- **WHEN** ocorre um erro ao carregar dados
- **THEN** a barra de status DEVE mostrar "⚠ Não foi possível carregar os dados." + breve descrição

### Requirement: Título dinâmico da janela

A janela DEVE exibir no título o nome do arquivo de watchlist atualmente aberto, no formato `FlowScopeBR v{versão} — <arquivo>[*]`, onde `<arquivo>` é o nome-base (sem path) do arquivo carregado ou salvo e `[*]` é um asterisco exibido quando o conteúdo do watchlist foi editado e ainda não foi salvo. Quando não houver arquivo associado, o sistema DEVE exibir `Nova lista.txt` no lugar de `<arquivo>`. Ao carregar ou salvar um arquivo, o título DEVE refletir o nome-base sem asterisco. Ao editar o conteúdo do watchlist (adicionar ou remover tickers), o asterisco DEVE ser exibido; mudanças de seleção ou de filtro NÃO DEVEM exibir o asterisco. Ao preencher a lista por um botão de índice (IBOV/IDIV/IFIX), o sistema DEVE exibir `<ÍNDICE>.txt` sem asterisco. Ao iniciar com um arquivo de watchlist guardado, o título DEVE exibir o nome-base correspondente. Ao acionar o botão "Novo", o título DEVE passar a exibir `Nova lista.txt` sem asterisco.

#### Scenario: Título após carregamento

- **WHEN** o usuário carrega a watchlist do arquivo `/home/user/dados/petr4.txt`
- **THEN** o título DEVE ser `FlowScopeBR v{versão} — petr4.txt`, sem asterisco

#### Scenario: Título após salvar arquivo

- **WHEN** o usuário salva a watchlist no arquivo `carteira.txt`
- **THEN** o título DEVE passar a `FlowScopeBR v{versão} — carteira.txt`, sem asterisco

#### Scenario: Asterisco após editar o conteúdo

- **WHEN** o usuário adiciona ou remove tickers do conteúdo da watchlist
- **THEN** o título DEVE exibir o asterisco ao lado do nome do arquivo

#### Scenario: Seleção não marca alteração

- **WHEN** o usuário apenas marca ou desmarca tickers na listbox (filtro)
- **THEN** o título NÃO DEVE exibir o asterisco

#### Scenario: Título após botão de índice

- **WHEN** o usuário clica no botão "IBOV"
- **THEN** o título DEVE ser `FlowScopeBR v{versão} — IBOV.txt`, sem asterisco

#### Scenario: Título sem arquivo

- **WHEN** a aplicação inicia e não há arquivo de watchlist guardado
- **THEN** o título DEVE exibir `Nova lista.txt` no lugar do nome do arquivo

#### Scenario: Título restaurado ao iniciar

- **WHEN** a aplicação inicia e há o arquivo `/home/user/dados/petr4.txt` guardado
- **THEN** o título DEVE exibir `FlowScopeBR v{versão} — petr4.txt`

#### Scenario: Título após criar nova lista

- **WHEN** o usuário clica no botão "Novo" e cria uma nova lista
- **THEN** o título DEVE ser `FlowScopeBR v{versão} — Nova lista.txt`, sem asterisco

### Requirement: Indicador de processamento animado
Durante o carregamento, a barra de status DEVE mostrar uma animação de pontos usando `after()`.

#### Scenario: Animação durante carregamento
- **WHEN** dados estão sendo carregados
- **THEN** a barra DEVE mostrar "Carregando." → "Carregando.." → "Carregando..." ciclicamente

### Requirement: Menu de contexto na lista de tickers
O campo de tickers DEVE ter um menu de contexto (botão direito) com opções: Copiar ticker, Remover do filtro, Selecionar todos, Limpar seleção.

#### Scenario: Menu de contexto
- **WHEN** o usuário clica com o botão direito no campo de tickers
- **THEN** um menu DEVE aparecer com as opções disponíveis

### Requirement: Preferências persistentes
O sistema DEVE salvar e restaurar a última data selecionada, último gráfico, geometria da janela, a **largura do painel direito do divisor principal** (abas à esquerda / watch list e orientação à direita) e o último diretório dos diálogos de ticker em `~/.flowscope/config.json`. A largura do painel direito DEVE ser persistida como uma largura (não como a coordenada absoluta do divisor) e restaurada após a janela estar mapeada e no tamanho final, de modo que o painel direito mantenha a mesma largura mesmo quando a aplicação for reaberta em uma resolução diferente. O formato de posição absoluta do divisor DEVE ser descartado como base de restauração quando incompatível, e o divisor vertical sem sash (a estrutura de painel único) NÃO DEVE ser usado para salvar nem restaurar posição.

#### Scenario: Restauração de preferências
- **WHEN** o aplicativo inicia
- **THEN** a janela DEVE restaurar sua geometria, data, e `last_ticker_dir` da última sessão

#### Scenario: Último diretório salvo após salvar tickers
- **WHEN** o usuário clica em "Salvar Tickers" e seleciona um arquivo em `/home/user/dados/tickers.txt`
- **THEN** o diretório `/home/user/dados/` DEVE ser salvo como `last_ticker_dir` em `~/.flowscope/config.json`

#### Scenario: Último diretório salvo após carregar tickers
- **WHEN** o usuário clica em "Carregar Tickers" e seleciona um arquivo em `/home/user/dados/tickers.txt`
- **THEN** o diretório `/home/user/dados/` DEVE ser salvo como `last_ticker_dir` em `~/.flowscope/config.json`

#### Scenario: Diálogo abre no último diretório
- **WHEN** o usuário clica em "Salvar Tickers" ou "Carregar Tickers" e existe `last_ticker_dir` nas preferências
- **THEN** o diálogo DEVE abrir com `initialdir` apontando para `last_ticker_dir`

#### Scenario: Largura do painel direito salva no fechamento
- **WHEN** o usuário ajusta o divisor principal e fecha a aplicação
- **THEN** a largura do painel direito DEVE ser salva em `~/.flowscope/config.json`

#### Scenario: Largura do painel direito restaurada
- **WHEN** a aplicação inicia e há uma largura de painel direito salva
- **THEN** o divisor principal DEVE ser posicionado de modo que o painel direito fique com aquela largura

#### Scenario: Largura preservada em resolução maior
- **WHEN** a aplicação é fechada em uma resolução e reaberta em uma resolução maior
- **THEN** o painel direito DEVE manter a largura salva e o espaço adicional DEVE ser absorvido pelo painel esquerdo

#### Scenario: Largura preservada em resolução menor
- **WHEN** a aplicação é reaberta em uma resolução menor que a da sessão anterior
- **THEN** o painel direito DEVE manter a largura salva, limitada de modo que o painel esquerdo não colapse

#### Scenario: Posição absoluta legada descartada
- **WHEN** o arquivo de configuração contém uma posição absoluta de divisor no formato antigo
- **THEN** o sistema NÃO DEVE usá-la para restaurar o divisor e DEVE aplicar o posicionamento padrão

### Requirement: Ícone da aplicação
O sistema DEVE definir o ícone da janela para aparecer na barra de tarefas, buscando o arquivo apropriado em `src/flowscope/icons/`.

#### Scenario: Ícone definido no Windows
- **WHEN** o aplicativo inicia no Windows e `flowscope.ico` existe
- **THEN** a janela DEVE usar esse ícone via `iconbitmap()`

#### Scenario: Ícone definido no Linux
- **WHEN** o aplicativo inicia no Linux e `flowscope.png` existe
- **THEN** a janela DEVE usar esse ícone via `wm_iconphoto()`

### Requirement: Foco inicial no DateEntry
Ao abrir, o campo DateEntry DEVE receber o foco do teclado.

#### Scenario: Foco no DateEntry
- **WHEN** a interface é carregada
- **THEN** o DateEntry DEVE estar com o foco para digitação

### Requirement: Confirmação visual de cópia
Após copiar dados ou gráfico, o sistema DEVE mostrar "✓ Dados copiados" ou "✓ Gráfico copiado" na barra de status e reverter para "Pronto." após 2.5 segundos.

#### Scenario: Cópia confirmada
- **WHEN** o usuário copia dados com sucesso
- **THEN** a mensagem "✓ Dados copiados" DEVE aparecer por 2.5s

### Requirement: Ciclo de vida dos tooltips
Um tooltip DEVE manter no máximo uma janela viva por instância. Ao exibir uma dica, qualquer janela anterior da mesma instância DEVE ser destruída antes de a nova ser criada; ao agendar a exibição, um agendamento pendente anterior DEVE ser cancelado, de modo que exista no máximo um agendamento pendente. Nenhuma janela de tooltip DEVE permanecer visível após o ponteiro sair do widget associado nem após um clique no widget, mesmo que eventos de entrada se repitam sem uma saída intermediária.

#### Scenario: Entradas repetidas sem saída não deixam janela órfã
- **WHEN** o widget associado recebe duas entradas do ponteiro sem uma saída entre elas
- **THEN** o sistema DEVE exibir apenas uma janela de tooltip e não DEVE deixar nenhuma janela órfã

#### Scenario: Sair do widget oculta a janela
- **WHEN** o ponteiro sai do widget associado após a dica estar visível
- **THEN** a janela de tooltip DEVE ser destruída

#### Scenario: Clique oculta a janela
- **WHEN** o usuário clica no widget associado após a dica estar visível
- **THEN** a janela de tooltip DEVE ser destruída

#### Scenario: Saída durante o atraso não exibe a dica
- **WHEN** o ponteiro sai do widget antes de decorrido o atraso de exibição
- **THEN** o agendamento DEVE ser cancelado e a dica NÃO DEVE ser exibida

### Requirement: Cobertura de tooltips nos botões
Todo botão visível da aplicação DEVE expor uma dica de ferramenta (tooltip) com uma descrição da ação, exceto quando a própria barra já fornece descrição equivalente por outro mecanismo (itens de toolbar do matplotlib). Dicas já existentes NÃO DEVEM ter seu texto alterado.

#### Scenario: Botão de ícone sem texto expõe dica
- **WHEN** um botão é composto apenas por ícone e não possui rótulo textual visível
- **THEN** o botão DEVE ter um tooltip descrevendo sua ação

#### Scenario: Botões de ação textual expõem dica
- **WHEN** um botão como "Atualizar", "Abrir", "Salvar" ou "Enviar" é criado
- **THEN** o botão DEVE ter um tooltip descrevendo sua ação

#### Scenario: Dicas existentes permanecem inalteradas
- **WHEN** um botão já possuía tooltip antes da mudança
- **THEN** o texto da dica DEVE permanecer o mesmo
