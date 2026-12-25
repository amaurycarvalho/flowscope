# persistencia-seguranca Specification

## Purpose

Define o endurecimento da superfície de ataque do SQLite: configuração central de segurança por conexão, bloqueio de extensões dinâmicas, opções defensivas, limites de execução, prevenção de SQL injection, validação de entradas externas e diagnóstico.

## Requirements

### Requirement: Configuração de segurança centralizada por conexão

Toda conexão SQLite DEVE ser criada pelo componente central de persistência e receber a mesma configuração de segurança antes do uso, incluindo conexões de migração, backup, restauração, verificação, diagnóstico e testes. Nenhum componente DEVE criar conexão contornando essa configuração.

#### Scenario: Conexão principal configurada
- **WHEN** uma conexão é solicitada ao componente central
- **THEN** ela DEVE receber todas as configurações de segurança e os limites aplicáveis antes de qualquer operação

#### Scenario: Conexões auxiliares configuradas
- **WHEN** migração, backup, verificação ou restauração abre uma conexão auxiliar
- **THEN** essa conexão DEVE usar o mesmo caminho de configuração central

#### Scenario: Criação direta rejeitada
- **WHEN** o código-fonte é analisado fora da camada de persistência
- **THEN** ele NÃO DEVE conter abertura direta de conexão SQLite

### Requirement: Carregamento dinâmico de extensões desabilitado

O carregamento dinâmico de extensões SQLite DEVE ser explicitamente desabilitado em toda conexão. A aplicação NÃO DEVE expor funcionalidade para carregar extensões ou bibliotecas arbitrárias e NÃO DEVE habilitar carregamento em nenhum fluxo.

#### Scenario: Tentativa de carregar extensão falha
- **WHEN** uma extensão tenta ser carregada em uma conexão da aplicação
- **THEN** a operação DEVE ser rejeitada pela configuração de segurança

#### Scenario: Nenhuma API de extensão exposta
- **WHEN** as interfaces de aplicação, CLI, MCP e repositórios são inspecionadas
- **THEN** NÃO DEVE existir operação que habilite carregamento de extensões

### Requirement: Opções defensivas e integridade relacional

As conexões DEVEM ativar o modo defensivo, desativar `TRUSTED_SCHEMA` e `trusted_schema`, ativar `foreign_keys`, desabilitar o tokenizer FTS3 e desabilitar a interpretação de aspas duplas como string. Quando uma opção não estiver disponível no SQLite efetivo, a condição DEVE ser registrada no diagnóstico sem bloquear a execução.

#### Scenario: Opções defensivas efetivas
- **WHEN** a configuração central termina de preparar uma conexão
- **THEN** o modo defensivo, `trusted_schema` desligado, chaves estrangeiras ligadas e tokenizer FTS3 desligado DEVEM estar ativos

#### Scenario: Violação de chave estrangeira
- **WHEN** uma escrita viola uma restrição de chave estrangeira
- **THEN** o banco DEVE rejeitar a operação pela integridade relacional

#### Scenario: Opção indisponível
- **WHEN** a biblioteca SQLite efetiva não suporta uma das opções defensivas
- **THEN** a ausência DEVE constar no diagnóstico e a aplicação DEVE continuar operando com as opções disponíveis

### Requirement: Limites de execução configurados e documentados

As conexões DEVEM aplicar limites de execução para comprimento de SQL, comprimento de valores, colunas, profundidade de expressão, consultas compostas, bancos anexados e profundidade de gatilhos, com valores compatíveis com as operações reais da aplicação. Os limites efetivos DEVEM ser documentados e expostos no diagnóstico; operações que os excedam DEVEM ser rejeitadas.

#### Scenario: Banco anexado bloqueado
- **WHEN** uma operação tenta anexar outro banco quando o limite de anexados é zero
- **THEN** a operação DEVE ser rejeitada

#### Scenario: Operação acima do limite
- **WHEN** uma instrução SQL ou valor de entrada excede um limite configurado
- **THEN** o SQLite DEVE rejeitar a operação e o erro DEVE ser tratado pela persistência

#### Scenario: Operações normais preservadas
- **WHEN** migrações, transações, leituras, escritas e backup executam dentro dos limites documentados
- **THEN** elas DEVEM funcionar normalmente

### Requirement: Prevenção de SQL Injection

Consultas DEVEM usar parâmetros para todos os valores externos ou variáveis. Entradas de usuário, arquivos ou fontes externas NÃO DEVEM ser concatenadas em comandos SQL; nomes dinâmicos de tabela, coluna ou ordenação DEVEM usar allowlist explícita; a aplicação NÃO DEVE oferecer execução de SQL arbitrário por GUI, CLI, MCP, configuração ou arquivo.

#### Scenario: Valor externo tratado como dado
- **WHEN** um texto contendo sintaxe SQL é persistido ou consultado como valor
- **THEN** ele DEVE permanecer dado comum, sem alterar a estrutura ou executar comandos adicionais

#### Scenario: Identificador dinâmico não permitido
- **WHEN** uma ordenação ou identificador fora da allowlist é solicitado
- **THEN** a operação DEVE ser rejeitada

#### Scenario: Execução de SQL arbitrário ausente
- **WHEN** as superfícies de GUI, CLI, MCP e configuração são inspecionadas
- **THEN** NÃO DEVE existir entrada para executar SQL livre

### Requirement: Validação de entradas externas antes da persistência

Dados obtidos de fontes externas DEVEM ser validados antes da persistência quanto a estrutura, tipos, campos obrigatórios, datas, valores decimais e tamanhos máximos. Estruturas malformadas ou incompatíveis DEVEM ser rejeitadas ou reportadas sem interpretação como SQL. Arquivos brutos permanecem fora do banco e arquivos SQLite de terceiros NÃO DEVEM ser abertos na conexão principal.

#### Scenario: Registro externo malformado
- **WHEN** um registro externo contém tipo inválido, campo obrigatório ausente ou data inválida
- **THEN** ele DEVE ser rejeitado ou reportado pela validação antes de atingir a persistência

#### Scenario: Conteúdo externo não vira comando
- **WHEN** um arquivo ou campo contém texto com aparência de SQL
- **THEN** esse conteúdo NÃO DEVE ser interpretado como comando pelo componente de persistência

#### Scenario: Arquivo SQLite externo
- **WHEN** um arquivo SQLite de terceiro ou backup é candidato a restauração
- **THEN** ele DEVE ser validado em conexão isolada antes de qualquer uso pela conexão principal

### Requirement: Diagnóstico de capacidades e configurações

O sistema DEVE expor diagnóstico com a versão efetiva do SQLite, versão do Python, disponibilidade e aplicação das opções defensivas, limites configurados, estado do carregamento de extensões e recursos opcionais relevantes compilados. O diagnóstico DEVE refletir os valores efetivos em runtime e NÃO DEVE bloquear a execução por versão ou opção ausente.

#### Scenario: Diagnóstico em runtime
- **WHEN** o diagnóstico de persistência é solicitado
- **THEN** ele DEVE informar versões, opções efetivamente aplicadas, limites e estado do carregamento de extensões

#### Scenario: Capacidades compiladas
- **WHEN** o SQLite efetivo possui módulos opcionais compilados, como FTS3, FTS4 ou R-Tree
- **THEN** o diagnóstico DEVE reportar sua presença e a aplicação NÃO DEVE habilitar seu uso sem necessidade funcional documentada

#### Scenario: Versão sem bloqueio
- **WHEN** a versão do SQLite não oferece alguma opção opcional de endurecimento
- **THEN** a ausência DEVE ser diagnosticada e a aplicação NÃO DEVE ser bloqueada apenas por isso
