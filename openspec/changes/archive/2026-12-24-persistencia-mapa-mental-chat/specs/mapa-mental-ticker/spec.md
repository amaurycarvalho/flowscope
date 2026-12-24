# Spec Delta

## MODIFIED Requirements

### Requirement: Cache JSON rastreável do mapa mental

O mapa DEVE ser persistido de forma rastreável com versão de schema, versão de prompt, modelo utilizado, datas de geração/atualização, hashes das fontes processadas, mapa consolidado, relações e evidências. Antes do cutover do domínio `mapa_mental`, a persistência DEVE ser o arquivo `~/.cache/flowscope/mind-maps/<TICKER>.json` gravado de forma atômica; após o cutover, somente o repositório SQLite. A leitura DEVE tolerar ausência ou registro corrompido sem derrubar a aplicação.

#### Scenario: Persistência por ticker
- **WHEN** o mapa é gerado para PETR4 com a fonte ativa `legacy`
- **THEN** o arquivo `~/.cache/flowscope/mind-maps/PETR4.json` DEVE ser gravado de forma atômica

#### Scenario: Persistência por ticker após o cutover
- **WHEN** o mapa é gerado para PETR4 com a fonte ativa `sqlite`
- **THEN** o mapa DEVE ser gravado apenas no repositório SQLite, sem escrever o arquivo JSON legado

#### Scenario: Cache corrompido
- **WHEN** o arquivo de mapa do ticker contém JSON inválido na fonte legada
- **THEN** o sistema DEVE tratar o ticker como sem mapa gerado, registrar aviso e exibir a orientação de geração

#### Scenario: Registro persistido corrompido
- **WHEN** o payload persistido do mapa de um ticker é inválido na fonte SQLite
- **THEN** o sistema DEVE tratar o ticker como sem mapa gerado, registrar aviso e exibir a orientação de geração

### Requirement: Seção determinística de avaliação fundamentalista no Mapa Mental

O Mapa Mental DEVE exibir a seção `## Análise fundamentalista` com dois núcleos independentes, um para Graham e outro para Buffett. A seção DEVE ser derivada do resultado versionado do perfil configurado internamente em `config.json` — com a modalidade simplificada como padrão —, sem participação de IA na pontuação ou na recomendação, e NÃO DEVE alterar o esquema ou o cache do mapa mental gerado por IA. A seção NÃO DEVE exibir identificador ou seletor de perfil ao usuário final e NÃO DEVE misturar resultados ou evolução histórica de perfis diferentes.

#### Scenario: Seção presente no mapa após Análise SWOT
- **WHEN** o ticker possui avaliação fundamentalista persistida e o usuário abre o Mapa Mental
- **THEN** a treeview DEVE conter o nó `Análise fundamentalista` com as folhas `Graham` e `Buffett` como ramos independentes, posicionado após o nó `Análise SWOT`

#### Scenario: Seção disponível na primeira carga do painel
- **WHEN** o painel do Mapa Mental é construído antes do controller e o ticker já possui avaliação fundamentalista persistida no perfil configurado
- **THEN** a seção DEVE aparecer já na primeira carga do ticker, sem depender de nova troca de ticker

#### Scenario: Atualização após novas avaliações
- **WHEN** novas avaliações fundamentalistas são persistidas para o ticker atualmente exibido no Mapa Mental
- **THEN** a seção DEVE ser recarregada/atualizada para o ticker atual sem exigir troca de ticker nem recriação da aba

#### Scenario: Perfil configurado interno sem exibição
- **WHEN** o ticker possui avaliações persistidas em mais de um perfil interno
- **THEN** a seção DEVE usar o perfil configurado internamente como padrão, sem exibir identificador/seletor de perfil e sem misturar históricos

#### Scenario: Seção não depende da IA
- **WHEN** o ticker possui avaliação fundamentalista e a IA não está configurada
- **THEN** a seção DEVE ser exibida e navegável normalmente

#### Scenario: Mapa de IA ausente
- **WHEN** o ticker possui avaliação fundamentalista e não possui mapa mental de IA persistido
- **THEN** a seção DEVE ser exibida sem criar elementos de IA nem alterar o registro persistido do mapa

#### Scenario: Cache do mapa de IA preservado
- **WHEN** a seção determinística é atualizada
- **THEN** o registro persistido do mapa mental de IA na fonte ativa DEVE permanecer inalterado
