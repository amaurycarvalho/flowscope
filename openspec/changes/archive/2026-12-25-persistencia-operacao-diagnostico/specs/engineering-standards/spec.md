# Spec Delta

## ADDED Requirements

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
