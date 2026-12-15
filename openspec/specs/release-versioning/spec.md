## Purpose

Expõe a data de lançamento da versão corrente do FlowScope e garante que o fluxo de release a mantenha atualizada junto da versão.

## Requirements

### Requirement: Constante de data de lançamento

O pacote `flowscope` DEVE expor `__release_date__` em `src/flowscope/__init__.py`, no formato ISO `YYYY-MM-DD`, correspondente à data do lançamento da `__version__` corrente.

#### Scenario: Constante disponível

- **WHEN** o módulo `flowscope` é importado
- **THEN** `__release_date__` DEVE estar disponível no formato ISO `YYYY-MM-DD`

#### Scenario: Data da versão corrente

- **WHEN** `__version__` é "1.1.0"
- **THEN** `__release_date__` DEVE ser "2026-09-18"

### Requirement: Atualização coordenada da data de lançamento

O fluxo de release DEVE atualizar `__release_date__` junto de `__version__` de modo que a data corresponda ao lançamento corrente e permaneça consistente com o cabeçalho de release do `CHANGELOG.md`. A atualização DEVE ser feita pelo release-please no release PR, usando a data em que o release PR é gerado ou atualizado, e a versão DEVE ser refletida também em `flowscope.spec`.

#### Scenario: Nova versão atualiza a data

- **WHEN** o fluxo de release define uma nova versão
- **THEN** `__release_date__` DEVE ser atualizada para a data do lançamento
- **AND** a versão DEVE ser atualizada em `pyproject.toml`, `src/flowscope/__init__.py` e `flowscope.spec`

#### Scenario: Consistência com o changelog

- **WHEN** a versão e a data são verificadas
- **THEN** elas DEVEM ser consistentes com o cabeçalho de release correspondente no `CHANGELOG.md`

#### Scenario: Data do release PR

- **WHEN** o release PR é gerado ou atualizado pelo release-please
- **THEN** `__release_date__` DEVE receber a data desse processamento
- **AND** essa data DEVE ser consistente com a data usada pelo changelog gerado no mesmo processamento

### Requirement: Anotações de atualização automática de versão e data

Os arquivos atualizados pelo release-please além do strategy Python DEVEM conter anotações reconhecidas pelo updater generic: `flowscope.spec` DEVE anotar as duas chaves de versão do bundle macOS com `x-release-please-version` e `src/flowscope/__init__.py` DEVE anotar `__release_date__` com `x-release-please-date`. NÃO DEVE existir updater custom para `__release_date__`.

#### Scenario: Versão do bundle macOS atualizada
- **WHEN** o release-please atualiza a versão do projeto
- **THEN** `CFBundleShortVersionString` e `CFBundleVersion` em `flowscope.spec` DEVEM receber a nova versão

#### Scenario: Data de lançamento atualizada por anotação
- **WHEN** o release-please gera o release PR
- **THEN** a linha de `__release_date__` em `src/flowscope/__init__.py` DEVE ser atualizada pelo updater generic

#### Scenario: Sem updater custom
- **WHEN** a configuração do release-please é inspecionada
- **THEN** ela NÃO DEVE depender de código ou plugin customizado para atualizar `__release_date__`

### Requirement: Versão base do release-please alinhada ao projeto

O manifest do release-please DEVE refletir a versão corrente do projeto e a configuração DEVE identificar o pacote como `flowscope`, permitindo que o release-please calcule a próxima versão SemVer a partir da base correta.

#### Scenario: Versão base correta
- **WHEN** o release-please calcula a próxima versão
- **THEN** ele DEVE partir da versão registrada em `.release-please-manifest.json`
- **AND** essa versão DEVE corresponder à versão corrente de `pyproject.toml` e `src/flowscope/__init__.py`

#### Scenario: Pacote identificado como flowscope
- **WHEN** o release-please cria o release PR e a tag
- **THEN** o componente e o nome do pacote DEVEM ser `flowscope`
- **AND** a tag DEVE ser `vX.Y.Z`, sem componente no nome
