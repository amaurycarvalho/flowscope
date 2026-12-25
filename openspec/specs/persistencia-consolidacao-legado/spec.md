# persistencia-consolidacao-legado Specification

## Purpose

Consolidar os mecanismos de persistência restantes ao final do programa de migração, com classificação definitiva do inventário, housekeeping automático com TTL para brutos já migrados, backfill controlado pelo framework de importação e revisão fundamentada de índices SQLite.

## Requirements

### Requirement: Inventário consolidado e classificação final

O sistema DEVE manter o inventário dos stores legados classificado como DSP, CFG, ORIG, REV ou TRANS, indicando para cada um a etapa responsável, o domínio de cutover e a política de housekeeping aplicável; store sem classificação DEVE bloquear o cutover e a remoção do domínio correspondente.

#### Scenario: Cobertura final do inventário
- **WHEN** o inventário consolidado é revisado após as etapas 1–6
- **THEN** cada store conhecido em cache, configuração ou diretório de dados DEVE possuir classificação e destino documentados

#### Scenario: Store novo sem classificação
- **WHEN** um mecanismo de persistência é encontrado sem classificação no inventário
- **THEN** o cutover e o housekeeping do domínio correspondente NÃO DEVEM ser concluídos até a classificação

#### Scenario: Inventário publicado na documentação
- **WHEN** a consolidação da etapa é concluída
- **THEN** o inventário atualizado DEVE estar publicado em `docs/misc/persistence.md`

### Requirement: Housekeeping automático com TTL

O sistema DEVE executar housekeeping automático dos stores classificados como removíveis após o cutover, mantendo cada arquivo removível disponível por um TTL configurável contado a partir do cutover com backup verificado, e removendo-o somente após o vencimento desse prazo.

#### Scenario: Arquivo removível dentro do TTL
- **WHEN** um store migrado ainda está dentro do TTL após o cutover
- **THEN** o housekeeping DEVE preservar o arquivo e reportar sua elegibilidade futura

#### Scenario: Arquivo removível após o TTL
- **WHEN** um store migrado atende à elegibilidade e o TTL venceu
- **THEN** o housekeeping DEVE remover o arquivo e registrar a remoção no journal

#### Scenario: TTL configurável
- **WHEN** o usuário configura outro valor de TTL
- **THEN** o housekeeping DEVE usar o valor configurado, respeitando um mínimo seguro validado

### Requirement: Elegibilidade segura para remoção

O housekeeping NÃO DEVE remover um arquivo quando o domínio não estiver com `active_source='sqlite'`, quando a importação/equivalência não estiverem aprovadas, quando não houver backup verificado, quando o hash atual divergir do hash importado ou quando o arquivo estiver referenciado no banco por caminho relativo.

#### Scenario: Domínio ainda em legado
- **WHEN** o domínio do arquivo ainda está com `active_source='legacy'`
- **THEN** o arquivo NÃO DEVE ser removido

#### Scenario: Hash divergente após o cutover
- **WHEN** o hash do arquivo mudou depois da importação
- **THEN** o arquivo NÃO DEVE ser removido e a divergência DEVE ser reportada

#### Scenario: Arquivo referenciado
- **WHEN** o arquivo é referenciado por documento, evidência, proveniência ou outro vínculo persistido
- **THEN** o arquivo NÃO DEVE ser removido

#### Scenario: Sem backup verificado
- **WHEN** o cutover do domínio não possui backup verificado registrado
- **THEN** o arquivo NÃO DEVE ser removido

### Requirement: Preservação de originais e caches externos

O housekeeping automático NÃO DEVE remover configuração, logs, banco, backups, locks, arquivos originais (PDF, HTML, ZIP, CSV de proveniência), bases CVM brutas nem caches REV de providers; esses stores permanecem no filesystem até decisão específica.

#### Scenario: Original documental
- **WHEN** o housekeeping percorre PDFs, HTMLs ou ZIPs originais
- **THEN** eles NÃO DEVEM ser removidos pelo housekeeping desta etapa

#### Scenario: Cache revalidável de provider
- **WHEN** o housekeeping encontra cache de revalidação de fonte externa fora da allowlist de migrados
- **THEN** ele NÃO DEVE ser removido e DEVE constar como preservado no relatório

#### Scenario: Configuração e backup
- **WHEN** o housekeeping percorre `config.json`, logs, backups ou locks
- **THEN** eles NÃO DEVEM ser candidatos à remoção

### Requirement: Backfill de histórico pelo framework de importação

Quando houver arquivo legado ainda não importado ou com pendência de backfill, o housekeeping DEVE acionar o importador de domínio existente pelo framework (lotes, checkpoint, ledger e idempotência) antes de considerar o arquivo elegível, sem usar ETL genérico.

#### Scenario: Histórico pendente antes da limpeza
- **WHEN** o housekeeping encontra arquivo de domínio suportado ainda não importado
- **THEN** ele DEVE executar a importação pelo framework e só prosseguir após sucesso e equivalência aprovada

#### Scenario: Falha de backfill
- **WHEN** a importação ou a validação de equivalência do arquivo pendente falha
- **THEN** o arquivo NÃO DEVE ser removido e a falha DEVE ser reportada no relatório

#### Scenario: Fonte fora de domínio suportado
- **WHEN** o arquivo não pertence a um domínio com importador e schema definidos
- **THEN** o housekeeping NÃO DEVE tentar carregá-lo em tabela genérica

### Requirement: Journal, idempotência e dry-run do housekeeping

O housekeeping DEVE ser idempotente, registrar execuções e itens removidos ou ignorados com motivo, oferecer modo dry-run sem alterar arquivos e tolerar falha parcial por item sem remover arquivos em dúvida.

#### Scenario: Execução dry-run
- **WHEN** o housekeeping é executado em dry-run
- **THEN** nenhum arquivo DEVE ser removido e o relatório DEVE listar elegíveis, preservados e motivos

#### Scenario: Reexecução idempotente
- **WHEN** o housekeeping é reexecutado após uma limpeza concluída
- **THEN** ele NÃO DEVE falhar nem registrar remoções duplicadas

#### Scenario: Falha em um item
- **WHEN** a remoção de um item falha por permissão ou uso concorrente
- **THEN** os demais itens DEVEM ser processados, a falha DEVE ser registrada e o item DEVE permanecer para retry

### Requirement: Consolidação de consumidores sem fontes duplicadas

Após o cutover, leituras e escritas dos domínios consolidados DEVEM usar somente a fonte SQLite, sem instâncias diretas de stores legados em GUI, CLI, MCP ou exportações, e sem dual-write. O cutover é one-way: não existe retorno ao tratamento legado.

#### Scenario: Consumidor de exportação e navegação
- **WHEN** CLI, MCP ou GUI lê ou exporta dados de domínio consolidado com a fonte ativa SQLite
- **THEN** ele DEVE usar o repositório gateado e NÃO DEVEM consultar o arquivo legado

#### Scenario: Remoção após o TTL
- **WHEN** um arquivo legado é removido após o TTL com os consumidores já gateados
- **THEN** as leituras e exportações DEVEM continuar funcionando somente com o SQLite

#### Scenario: Tentativa de retorno ao legado
- **WHEN** qualquer operação solicita rollback de um domínio já migrado para leitura/gravação legada
- **THEN** a operação NÃO DEVE ser permitida e a fonte ativa DEVE permanecer SQLite

#### Scenario: Restauração de backup sem retorno ao legado
- **WHEN** um backup do SQLite é restaurado após o cutover
- **THEN** a recuperação DEVE ocorrer no SQLite, sem reativar o tratamento legado de leitura/gravação

### Requirement: Retirada final das rotinas legadas de runtime

Após cutover, TTL e regressão aprovados, as rotinas legadas de runtime dos domínios migrados DEVEM ser retiradas (gates de seleção, stores JSON/JSONL, fallbacks de leitura/escrita, metadados JSON de cache e stores/locks/housekeeping de arquivo de Performance e calendário), mantendo importadores/parsers/validadores isolados como única camada de bootstrap.

#### Scenario: Retirada das rotinas de runtime
- **WHEN** o decommission de um domínio migrado é executado após validação e regressão
- **THEN** o runtime DEVE operar apenas com SQLite e NÃO DEVE conter stores/gates/fallbacks legados ativos

#### Scenario: Importadores preservados para bootstrap
- **WHEN** uma instalação antiga ainda possui apenas arquivos legados
- **THEN** os importadores/validadores DEVEM permanecer capazes de migrar os dados para SQLite, sem servir como fonte de verdade de runtime

#### Scenario: Runtime não recria arquivos legados
- **WHEN** o domínio consolidado executa leituras e gravações após a retirada das rotinas legadas
- **THEN** nenhum arquivo legado DEVE ser criado ou reescrito pelo runtime

#### Scenario: Falha de migração em instalação antiga
- **WHEN** a importação/validação falha em uma máquina ainda em `legacy`
- **THEN** o domínio DEVE ficar em estado pendente recuperável com retry, sem servir SQLite vazio nem apagar os arquivos legados

### Requirement: Revisão de índices fundamentada em consultas

O sistema DEVE registrar e criar apenas índices SQLite justificados pelos padrões de consulta reais dos domínios consolidados e de housekeeping, documentando a consulta que cada índice atende.

#### Scenario: Índice para consulta de exibição
- **WHEN** uma consulta de exibição de Performance, calendário ou metadados de cache é executada com filtro e ordenação recorrentes
- **THEN** o índice correspondente DEVE existir e ser verificado pelo plano de consulta

#### Scenario: Índice sem justificativa
- **WHEN** um índice é proposto sem consulta de origem documentada
- **THEN** ele NÃO DEVE ser adicionado ao schema
