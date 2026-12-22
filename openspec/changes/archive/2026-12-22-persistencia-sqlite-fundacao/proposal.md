# Proposal

## Why

O FlowScope persiste dados estruturados em arquivos JSON/JSONL espalhados por `~/.cache/flowscope`, com `schema_version` próprio por store, escrita atômica por arquivo e locks majoritariamente em processo. O desgaste já aparece em shards de notícias (`noticias_shards.py`), reescrita integral de históricos JSONL e varredura de diretórios para montar catálogos. Antes de migrar domínios, é necessário criar uma fundação local de persistência estruturada, transacional, versionada, recuperável e diagnosticável, que também seja a base de segurança, decimais exatos e importação legada das etapas seguintes.

## What Changes

- **BREAKING**: elevar o baseline de Python para `requires-python = ">=3.12"` em `pyproject.toml` e documentação, viabilizando `Connection.setconfig`/`setlimit` sem camada de compatibilidade com versões anteriores.
- Criar a infraestrutura `infrastructure/persistence/` com resolvedor central de caminhos (`DataPaths`), fábrica única de conexões, gerenciamento de transações/`UnitOfWork`, convenções de repositório e portas na `application`.
- Definir o banco SQLite em diretório de dados persistente próprio, separado de cache, configuração, código e temporários. Os arquivos legados existentes permanecem onde estão e serão referenciados por caminho relativo; a configuração continua em `~/.flowscope/config.json`.
- Implementar migrações de schema versionadas, transacionais e com falha segura, além de `schema_migrations`; separar migração de schema da importação/cutover de dados legados.
- Implementar backup via `Connection.backup()`, verificação de integridade, restauração sob lock exclusivo e política de retenção; criar framework de importação legada com `import_runs`, idempotência, retomada, relatório e validação de equivalência, sem migrar dados de domínio nesta etapa.
- Centralizar o endurecimento do SQLite: desabilitar carregamento de extensões, aplicar opções defensivas (`DEFENSIVE`, `TRUSTED_SCHEMA`, `trusted_schema`, `foreign_keys`, tokenizer FTS3, DQS), limites de execução, consultas parametrizadas, allowlist de identificadores e validação de entradas externas. Expor diagnóstico de versões, opções disponíveis/aplicadas, limites e estado de extensões, sem bloquear execução por versão.
- Criar o módulo central de conversão decimal e o padrão de inventário/matriz por campo (INTEGER escalado para campos de origem conhecidos; TEXT canônico para derivados/precisão variável; híbrido só quando justificado; REAL apenas com justificativa; nunca `DECIMAL` esperando exatidão).
- Adicionar guardrails arquiteturais e testes de fundação (migrações, transações, concorrência, bloqueios, backup/restauração, integridade, decimais, segurança, framework de importação), usando bancos temporários isolados.
- Documentar a arquitetura e operação da base em `docs/misc/persistence.md`, com referência em `CONTRIBUTING.md` e `docs/misc/datasources.md`, e registrar as decisões arquiteturais em ADR.

Fora de escopo nesta change: tabelas e importação de domínios (etapas 2–7), FTS5 e busca textual (etapa 5), mapa mental/Chat AI (etapa 6), consolidação de stores restantes (etapa 7), superfícies de manutenção (etapa 8), qualquer item de `llm-chat-rag`, mudança de regras de negócio, relocalização de arquivos legados, endurecimento de permissões de arquivos/diretórios, smoke do binário PyInstaller, ORM ou dependências externas.

## Capabilities

### New Capabilities

- `persistencia-local`: contrato transversal da fundação SQLite local — caminhos, conexão/transação, repositórios, migrações de schema, backup/restauração e integridade.
- `persistencia-seguranca`: endurecimento da superfície SQLite — configuração central por conexão, bloqueio de extensões dinâmicas, opções defensivas, limites de execução, parametrização/allowlist, validação de entradas externas e diagnóstico.
- `persistencia-decimal`: inventário e representação exata de valores decimais por campo, com conversão centralizada e proibição de perda silenciosa de precisão.
- `migracao-persistencia-legada`: framework de inventário, importação idempotente/retomável e cutover de dados legados sem mover arquivos de lugar.

### Modified Capabilities

- Nenhuma. A fundação introduz capacidades novas e não altera o comportamento funcional dos domínios existentes nesta etapa.

## Impact

- Novo pacote de infraestrutura, portas de aplicação e ponto de composição; nenhuma rotina de domínio passa a usar SQLite ainda.
- `pyproject.toml` e `CONTRIBUTING.md` passam a exigir Python 3.12+; CI e build de release já usam 3.12/3.13.
- Novo diretório de dados persistente e banco SQLite; `config.json` e arquivos legados permanecem nos locais atuais.
- Documentação: novo `docs/misc/persistence.md`, referências em `CONTRIBUTING.md`, `docs/misc/datasources.md` e ADR em `docs/adrs/`.
- Testes e guardrails arquiteturais novos; sem dependências externas novas.
- Changes futuras (propostas iniciais nesta branch): `persistencia-mercado-ativos`, `persistencia-fundamentos`, `persistencia-motores-analiticos`, `persistencia-documentos-noticias`, `persistencia-mapa-mental-chat`, `persistencia-consolidacao-legado` e `persistencia-operacao-diagnostico`. As changes ativas `analise-tecnica-ativos` e `avaliacao-fundamentalista-relativa` já registram a necessidade de reavaliação antes de implementar; `llm-chat-rag` permanece fora desta iniciativa.
