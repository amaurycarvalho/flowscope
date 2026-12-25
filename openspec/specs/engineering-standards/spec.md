## Purpose

Define engineering standards and quality gates that apply to all code changes in FlowScope, ensuring consistency, reliability, and maintainability across the project.

## Requirements

### Requirement: Verificação mínima automática por alteração

Toda alteração de código DEVE ser finalizada com a execução automática de, no mínimo: (1) o lint limpo sem erros nem warnings (`make lint`), (2) a verificação de complexidade dentro dos thresholds (`make complexity`, CC <= 10 e MI >= 30) e (3) os testes relacionados ou impactados pela mudança. A suíte de testes completa e o quality gate completo NÃO DEVEM ser executados automaticamente em toda alteração.

#### Scenario: Lint automático em toda alteração
- **GIVEN** uma alteração de código
- **WHEN** a implementação é concluída
- **THEN** `make lint` DEVE ser executado automaticamente
- **AND** erros de lint DEVEM ser corrigidos antes de finalizar

#### Scenario: Complexidade automática em toda alteração
- **GIVEN** uma alteração de código
- **WHEN** a implementação é concluída
- **THEN** `make complexity` DEVE ser executado automaticamente (CC <= 10, MI >= 30)

#### Scenario: Testes relacionados ou impactados são automáticos
- **GIVEN** uma alteração de código
- **WHEN** a implementação é concluída
- **THEN** os testes relacionados ou impactados pela mudança DEVEM ser executados automaticamente
- **AND** falhas nesses testes DEVEM ser corrigidas antes de finalizar

#### Scenario: Suíte completa não é executada por padrão
- **GIVEN** uma alteração localizada
- **WHEN** a implementação é concluída
- **THEN** a suíte de testes completa NÃO DEVE ser executada automaticamente
- **AND** o quality gate completo NÃO DEVE ser executado automaticamente

### Requirement: Quality gate completo apenas quando estritamente necessário

A suíte de testes completa e o quality gate completo (`make test`, `make quality-gate`) DEVEM ser executados apenas quando estritamente necessário — tipicamente mudanças amplas: refatorações transversais, alterações de contrato compartilhado, mudanças de dependências/empacotamento, de infraestrutura de CI ou de cobertura. Incluir essa execução como task de uma change DEVE requerer autorização explícita do usuário. Quando a motivação for apenas precaução ("nice to have"), a execução DEVE figurar como task manual do usuário, e NÃO como task executada pelo agente.

#### Scenario: Mudança ampla exige autorização para entrar nas tasks
- **GIVEN** uma change que altera contratos compartilhados ou infraestrutura
- **WHEN** o agente propõe incluir a execução do quality gate completo como task
- **THEN** a inclusão DEVE depender de autorização explícita do usuário
- **AND** sem autorização a task NÃO DEVE ser incluída nem executada automaticamente

#### Scenario: Execução por precaução é task manual do usuário
- **GIVEN** uma mudança localizada em que rodar o gate completo seria apenas precaução ("nice to have")
- **WHEN** as tasks da change são montadas
- **THEN** a execução DEVE figurar como task manual do usuário, marcada para execução humana
- **AND** o agente NÃO DEVE executá-la automaticamente

#### Scenario: Quality gate completo executado sob demanda
- **GIVEN** autorização explícita (ou CI) para a mudança ampla
- **WHEN** `make quality-gate` é executado no diretório raiz
- **THEN** lint, complexidade, duplicação, testes com cobertura >= 85%, mutação >= 80% e segurança sem findings ERROR DEVEM ser verificados
- **AND** os thresholds de bloqueio DEVEM ser respeitados

### Requirement: Validação OpenSpec em português (não-strict)

Por decisão de documentação em língua nativa, as specs do projeto DEVEM ser escritas em português, usando "DEVE" como termo normativo em vez de SHALL/MUST. O warning de RFC 2119 do OpenSpec ("should contain SHALL or MUST") DEVE ser ignorado nesse projeto, e a validação de changes DEVE ser considerada satisfatória quando executada sem `--strict`.

#### Scenario: Specs em português com "DEVE"
- **GIVEN** uma spec do projeto redigida em português e usando "DEVE" como termo normativo
- **WHEN** a spec é validada com OpenSpec
- **THEN** o warning "should contain SHALL or MUST" NÃO DEVE ser tratado como falha
- **AND** a validação sem `--strict` DEVE ser considerada suficiente

#### Scenario: Validação com --strict reporta apenas o warning RFC 2119
- **GIVEN** uma change cujo único apontamento é o warning RFC 2119 por usar "DEVE"
- **WHEN** a change é validada com `openspec validate --strict`
- **THEN** o resultado DEVE ser aceito como equivalente à validação não-strict
- **AND** nenhuma reescrita para SHALL/MUST DEVE ser exigida

### Requirement: Referências de caminho portáveis

O código, os testes, os scripts e a documentação DEVEM referenciar arquivos do projeto por caminhos relativos à raiz do repositório, ou resolvidos a partir de `__file__`/configuração em tempo de execução. Caminhos absolutos específicos da máquina NÃO DEVEM ser embutidos em referências a arquivos do projeto. Ferramentas de desenvolvimento e agentes que acessam os arquivos do projeto DEVEM usar caminhos relativos à raiz do repositório.

#### Scenario: Código referencia arquivo do projeto por caminho relativo
- **WHEN** um módulo, teste ou script referencia um arquivo do projeto
- **THEN** a referência DEVE ser relativa à raiz do repositório ou derivada de `__file__`/configuração, sem embutir caminho absoluto da máquina

#### Scenario: Caminho absoluto específico da máquina é rejeitado
- **WHEN** uma referência a arquivo do projeto contém um caminho absoluto específico da máquina
- **THEN** isso DEVE ser considerado uma violação do engineering standard
- **AND** a referência DEVE ser convertida para caminho relativo à raiz

#### Scenario: Ferramenta ou agente acessa arquivos do projeto
- **WHEN** uma ferramenta de desenvolvimento ou um agente acessa arquivos do projeto
- **THEN** ela DEVE usar caminhos relativos à raiz do repositório

### Requirement: Critérios TRIMS para testes

Os testes DEVEM atender a TRIMS: Direcionado (comportamento ou regressão específica e rastreável), Confiável (determinístico e isolado, sem rede, relógio real ou banco do usuário), Informativo (nome, estrutura e assertivas que identifiquem a falha), Manutenível (baixo acoplamento à implementação, fakes mínimos, sem duplicação) e Rápido (unitário/headless por padrão, dentro do teto de testes de UI). Teste fora do critério DEVE ser ajustado, condensado ou removido.

#### Scenario: Teste direcionado e rastreável

- **WHEN** um teste novo ou revisado é proposto
- **THEN** ele DEVE verificar comportamento, requisito ou regressão específica e rastreável

#### Scenario: Teste confiável e isolado

- **WHEN** um teste depende de rede, relógio real, ambiente ou banco do usuário
- **THEN** ele DEVE ser isolado ou ajustado para não depender desses fatores

#### Scenario: Falha informativa

- **WHEN** um teste falha
- **THEN** nome, estrutura e assertivas DEVEM identificar o comportamento esperado e o obtido sem depuração extensa

#### Scenario: Teste sustentável e sem duplicação

- **WHEN** um teste acopla detalhes internos da implementação ou duplica cobertura sem valor adicional
- **THEN** ele DEVE ser refatorado, condensado ou removido

#### Scenario: Teste rápido e respeitando o teto de UI

- **WHEN** um teste exige interface gráfica ou depende de I/O pesado sem justificativa
- **THEN** ele DEVE ser limitado pelo teto de testes de UI ou convertido para teste headless/unitário

### Requirement: Housekeeping de testes obsoletos após consolidação SQLite

Após a consolidação SQLite, testes que só exercitam persistência JSON legada como fonte de verdade de fluxo de runtime ou que duplicam cobertura sem valor DEVEM ser removidos, condensados ou reapontados para repositório/gate SQLite. Testes de importadores, equivalência, gates pré-cutover, rollback, backup/restauração e de stores legados ainda alcançáveis DEVEM ser preservados. A remoção DEVE ser precedida de avaliação TRIMS e não pode reduzir cobertura de comportamento alcançável.

#### Scenario: Teste de runtime apoiado em JSON legado

- **WHEN** um teste valida arquivo JSON legado como fonte de verdade de fluxo de runtime já servido pelo repositório SQLite ou gate
- **THEN** esse teste DEVE ser reapontado para o repositório/gate ou removido

#### Scenario: Cobertura de migração e rollback preservada

- **WHEN** um teste cobre importador, equivalência, gate pré-cutover, rollback ou backup/restauração usando store legado
- **THEN** esse teste DEVE ser preservado

#### Scenario: Store legado ainda alcançável não é obsoleto por si

- **WHEN** um teste cobre store legado ainda instanciável por gate ou importador
- **THEN** ele NÃO DEVE ser removido apenas por usar JSON

#### Scenario: Duplicação sem valor condensada

- **WHEN** um teste duplica a mesma invariante já coberta em outra camada sem valor adicional
- **THEN** ele PODE ser condensado após avaliação TRIMS

#### Scenario: Housekeeping sem perda de cobertura

- **WHEN** o housekeeping remove ou condensa testes
- **THEN** a cobertura de comportamento alcançável DEVE ser mantida e verificada com lint, complexidade e testes impactados, respeitando o orçamento de UI
