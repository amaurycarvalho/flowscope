# Tasks

## 1. Baseline Python 3.12, ADR e documentação inicial

- [x] 1.1 Atualizar `pyproject.toml` para `requires-python = ">=3.12"` e `CONTRIBUTING.md` para exigir Python 3.12+; verificar que CI (3.12/3.13) e build de release (3.12) permanecem coerentes e que a mudança está registrada como breaking change para instalações via fonte
- [x] 1.2 Criar `docs/adrs/ADR-005.md` registrando as decisões da persistência (Python 3.12, diretório de dados, camadas, decimais por campo, segurança/limites, arquivos legados mantidos no lugar, exclusão de proteção de permissões e de smoke PyInstaller); verificar que o ADR cobre as decisões do `design.md` e não contradiz os ADRs vigentes
- [x] 1.3 Criar `docs/misc/persistence.md` documentando a base de dados (arquitetura, localização, estrutura dos módulos, convenções de repositórios, versionamento, migrações, backup/retenção/recuperação, diagnóstico, inventário legado, matriz decimal, segurança/limites e desenvolvimento/testes) e adicionar referência a esse arquivo em `CONTRIBUTING.md` e `docs/misc/datasources.md`; verificar que os três arquivos existem, contêm a referência e descrevem a fronteira entre fontes/cache e dados persistidos

## 2. Estrutura, caminhos e fronteiras

- [x] 2.1 Criar o pacote `infrastructure/persistence/` com `DataPaths` resolvendo data dir persistente, cache atual, config, logs, backups e raiz lógica do legado, com defaults por plataforma e injeção em testes; verificar resolução padrão com `HOME`/ambiente isolado e que nenhum teste toca o banco real
- [x] 2.2 Definir as portas base na `application` (unidade de trabalho, backup, integridade e diagnóstico), sem repositório CRUD genérico, e as convenções de repositório orientado ao domínio; verificar com testes de contrato/fake que `domain` e `application` não importam SQLite e que a transação é controlada pela aplicação
- [x] 2.3 Adicionar testes arquiteturais que falhem se `sqlite3` for importado ou uma conexão for aberta fora de `infrastructure/persistence/`, ou se `enable_load_extension(True)` aparecer no código; verificar o guardrail com um caso positivo e um negativo isolado (sem alterar código de produção)

## 3. Conexão, transações e concorrência

- [x] 3.1 Implementar o gerenciador/fábrica central de conexões com conexão por unidade de trabalho, `isolation_level=None`, `journal_mode=WAL`, `foreign_keys=ON`, `busy_timeout` interno, `synchronous=NORMAL` e aplicação de PRAGMAs a cada abertura; verificar com testes os valores efetivos em cada conexão e o fechamento ao final da unidade de trabalho
- [x] 3.2 Implementar o controle transacional explícito com `BEGIN IMMEDIATE` para escrita, commit/rollback e tradução de erros para a camada de persistência; verificar rollback em falha, commit de operação composta e ausência de escrita parcial
- [x] 3.3 Cobrir concorrência e bloqueios com testes em threads e processos usando banco temporário (leitores simultâneos, escritor único, `SQLITE_BUSY`/timeout e retry limitado); verificar que não há compartilhamento de conexão entre threads e que o comportamento está documentado em `docs/misc/persistence.md`
- [x] 3.4 Implementar/registrar a convivência com `ActionLock`: banco usa locks do SQLite, `ActionLock` permanece para `config.json`/arquivos, leitores não tomam `ActionLock`, escritas combinadas seguem ordem documentada e não mantêm transação durante rede/espera; verificar com teste de bloqueio de arquivo e documentação na seção de concorrência de `docs/misc/persistence.md`

## 4. Segurança, limites e prevenção de SQL injection

- [x] 4.1 Implementar a configuração central de segurança em `security.py`: `enable_load_extension(False)`, `ENABLE_LOAD_EXTENSION=False`, `DEFENSIVE=True`, `TRUSTED_SCHEMA=False`, `PRAGMA trusted_schema=OFF`, `PRAGMA foreign_keys=ON`, tokenizer FTS3 desligado e DQS desligado, com detecção de suporte e registro de indisponibilidade; verificar valores efetivos, rejeição de `load_extension`, funcionamento de FK e diagnóstico sem bloqueio por versão
- [x] 4.2 Definir e aplicar os limites de execução por conexão (`SQL_LENGTH`, `LENGTH`, `COLUMN`, `EXPR_DEPTH`, `COMPOUND_SELECT`, `ATTACHED`, `TRIGGER_DEPTH`, além de avaliar `VARIABLE_NUMBER`/`WORKER_THREADS`), compatíveis com as operações reais e com o maior texto legado conhecido; verificar valores efetivos, rejeição de operação acima do limite, bloqueio de `ATTACH`, preservação de migrações/transações/backup e documentação dos limites em `docs/misc/persistence.md`
- [x] 4.3 Criar utilitários de SQL parametrizado e allowlist explícita para identificadores dinâmicos (quando necessários), sem expor execução de SQL livre em GUI/CLI/MCP/configuração; verificar com testes que texto malicioso permanece dado comum e identificador fora da allowlist é rejeitado
- [x] 4.4 Criar validadores reutilizáveis para entradas externas (estrutura, tipos, obrigatórios, datas, decimais e tamanhos máximos) e o fluxo de validação isolada para arquivo SQLite de terceiro/backup; verificar com fixtures malformadas, campo obrigatório ausente, tipo inválido, valor excessivo e rejeição de arquivo SQLite externo na conexão principal
- [x] 4.5 Atualizar `docs/misc/persistence.md` com a configuração de segurança, capacidades compiladas observadas (FTS3/FTS4/FTS5/R-Tree etc.), limitações sem recompilação, limites adotados e política de SQL parametrizado/FTS5 futura; verificar que o documento corresponde às configurações testadas

## 5. Backup, restauração e integridade

- [x] 5.1 Implementar backup com `Connection.backup()` para arquivo temporário em `<data_dir>/backups/`, verificação de integridade e versão de schema, promoção atômica e retenção por quantidade/idade; verificar backup com aplicação em uso e transação confirmada, rejeição de backup inválido, aplicação da retenção e ausência de bloqueio com transação implícita aberta
- [x] 5.2 Implementar restauração com lock exclusivo, validação em conexão isolada, tratamento de `-wal`/`-shm` e substituição atômica do banco; verificar restauração real, rejeição de backup corrompido/incompatível sem danificar o banco atual e bloqueio diante de escrita concorrente
- [x] 5.3 Implementar verificação de integridade do banco e das restrições relacionais, com resultado compreensível e logging seguro; verificar banco íntegro e detecção de corrupção, e documentar backup/restauração/integridade em `docs/misc/persistence.md`

## 6. Migrações de schema

- [x] 6.1 Implementar o runner de migrações ordenadas e determinísticas com tabela `schema_migrations` (`id`, `version`, `checksum`, `applied_at`, `app_version`), transação por migração, detecção de checksum divergente e falha segura; verificar banco vazio, reexecução idempotente, atualização a partir de versão anterior, migração inválida com rollback e parada da inicialização
- [x] 6.2 Integrar backup automático antes de migrações pendentes e garantir independência entre schema, parser, algoritmo e perfil; verificar que migração só de schema não altera regras de negócio e que migração aplicada não é reexecutada nem modificada silenciosamente
- [x] 6.3 Documentar processo de migração, tabela de controle e relação com importação de dados em `docs/misc/persistence.md`; verificar os cenários de sucesso, falha, reexecução e versão anterior descritos no documento

## 7. Representação decimal

- [x] 7.1 Implementar o módulo central `decimals.py` com conversão `Decimal` ↔ INTEGER escalado, TEXT canônico, representação literal original e híbrido, validação de escala, overflow de 64 bits, rejeição de `NaN`/infinitos e proibição de arredondamento silencioso; verificar ida e volta exata, negativos, zero, notação científica, escala excedida, overflow e ausência de `float`
- [x] 7.2 Implementar o registro/verificação de estratégia decimal por campo e o modelo de inventário/matriz, sem escolher escalas de domínio nesta etapa; verificar que campo declarado sem unidade/escala/estratégia reprova e que o conversor é usado pelos repositórios/importadores
- [x] 7.3 Documentar em `docs/misc/persistence.md` a política decimal, regras de arredondamento explícito, relação com SQL inteiro e o formato do inventário/matriz que as etapas 2–7 preencherão; verificar que o documento cobre todos os critérios de aceitação decimais

## 8. Framework de importação legada e inventário

- [x] 8.1 Criar a migração/tabela de controle `import_runs` e o framework de importação com lotes transacionais, chaves naturais/hashes, checkpoint de retomada e relatório de lidos/inseridos/atualizados/ignorados/inconsistentes/status; verificar com um importador fake: reexecução idempotente, retomada após falha, registro de inconsistências e fidelidade da fonte
- [x] 8.2 Implementar o contrato de validação de equivalência e de cutover por domínio (validação bloqueia cutover, backup obrigatório, troca explícita de fonte e rollback), sem importar dados reais de domínio; verificar com fixtures temporárias que o arquivo legado permanece inalterado e que referências relativas à raiz lógica são preservadas
- [x] 8.3 Produzir o inventário legado classificado por etapa em `docs/misc/persistence.md` (stores JSON/JSONL, caches, arquivos originais, configuração e transitórios), mapeando cada um para as etapas 2–7 ou exclusão justificada; verificar que nenhum store conhecido em `~/.cache/flowscope`/configuração fica sem classificação
- [x] 8.4 Documentar em `docs/misc/persistence.md` o fluxo de importação, controle de execução, validação de equivalência, cutover sem duas fontes de verdade e a regra de não mover arquivos; verificar que a documentação cobre os cenários da capability `migracao-persistencia-legada`

## 9. Diagnóstico, inicialização e verificação final

- [x] 9.1 Implementar o serviço de diagnóstico de persistência com versão efetiva do SQLite/Python, disponibilidade e valores de DBCONFIG, limites aplicados, estado de extensões e capacidades compiladas relevantes, com logging no arranque e sem bloquear por versão; verificar snapshot completo em Python e cenário de opção indisponível
- [x] 9.2 Integrar a inicialização automática do banco e das migrações nos pontos de composição da GUI, CLI e MCP usando `DataPaths` e o gerenciador central, sem iniciar persistência de domínio; verificar banco vazio inicializado, schema reconhecido, migração inválida interrompendo com diagnóstico e isolamento por diretório temporário em testes
- [x] 9.3 Revisar `docs/misc/persistence.md`, `docs/adrs/ADR-005.md`, `CONTRIBUTING.md` e `docs/misc/datasources.md` ao final da implementação; verificar que todas as seções obrigatórias existem, as referências estão corretas e não há contradição com as decisões de escopo (sem permissões de arquivos, sem smoke PyInstaller)
- [x] 9.4 Executar os testes relacionados/impactados pela mudança, `make lint` e `make complexity`, corrigindo falhas sem ampliar o escopo; verificar saída limpa antes de encerrar a implementação
- [x] 9.5 (Manual, usuário) Executar a suíte completa (`make test`) ou o quality gate completo (`make quality-gate`) somente se desejar ou considerar a mudança ampla o suficiente; registrar o resultado sem torná-lo pré-requisito automático

## Workflow follow-up

- A implementação das etapas 2–8 ocorre nas changes futuras já propostas (`persistencia-mercado-ativos` e seguintes), detalhadas conforme as predecessoras avançarem.
- Reavaliar e adaptar `analise-tecnica-ativos` e `avaliacao-fundamentalista-relativa` antes de implementá-las; `llm-chat-rag` permanece fora desta iniciativa.
- Arquivar esta change somente após a implementação aprovada e as verificações exigidas serem concluídas.
