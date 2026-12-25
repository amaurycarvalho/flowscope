# Spec Delta

## MODIFIED Requirements

### Requirement: Perfil independente e versionado

O sistema DEVE implementar o perfil `GB_SIMPLE_V1` como modalidade independente do motor fundamentalista completo, com configuração, critérios, pesos, limiares, regras de decisão, adaptador de entrada, resultado, codec e histórico próprios. O perfil simplificado NÃO DEVE alterar critérios, pesos, limiares, resultados ou histórico do motor completo. O histórico do perfil DEVE ser separado por tipo de análise e perfil no repositório de motores analíticos, selecionando legado ou SQLite pela fonte ativa do domínio.

#### Scenario: Motor completo preservado
- **WHEN** o perfil simplificado é executado para um ticker que já possui avaliação completa
- **THEN** o resultado e o histórico do motor completo DEVEM permanecer idênticos e recuperáveis

#### Scenario: Adaptador não muta o pacote do motor completo
- **WHEN** o perfil simplificado usa dados de FFO ou margens de FII que não estão no pacote do motor completo
- **THEN** esses dados DEVEM entrar por adaptador próprio, sem alterar `DadosAvaliacao` nem o resultado do bloqueio de distribuição do motor principal

#### Scenario: Mudança de regra exige nova versão
- **WHEN** qualquer peso, limiar, curva, fórmula, taxa exigida, janela de validade ou regra de risco do perfil simplificado é alterada
- **THEN** uma nova versão interna do perfil DEVE ser registrada, sem sobrescrever avaliações anteriores

#### Scenario: Históricos separados por perfil
- **WHEN** o resultado simplificado é persistido
- **THEN** ele DEVE ser armazenado no histórico do perfil configurado dentro do repositório de motores analíticos, sem misturar linhas de evolução com o histórico de outro perfil

#### Scenario: Persistência pela fonte ativa
- **WHEN** o resultado simplificado é registrado antes ou depois do cutover de `motores_analiticos`
- **THEN** ele DEVE usar o store legado ou o repositório SQLite conforme a fonte ativa, sem dual-write
