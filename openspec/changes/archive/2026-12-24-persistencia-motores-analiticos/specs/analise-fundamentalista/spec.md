# Spec Delta

## MODIFIED Requirements

### Requirement: Histórico append-only e causa das mudanças
O sistema DEVE preservar o histórico das avaliações sem sobrescrever silenciosamente uma execução anterior e DEVE classificar a causa da mudança de recomendação como alteração de preço, dados financeiros, evidências qualitativas, critérios, classificação do ativo ou outra causa registrada. As avaliações DEVEM ser persistidas no repositório de motores analíticos, identificadas por instrumento, tipo de análise, perfil, versões, data de referência e fingerprint quando disponível, selecionando legado ou SQLite pela fonte ativa do domínio.

#### Scenario: Nova execução preserva anterior
- **WHEN** uma nova avaliação é gravada para o mesmo ticker
- **THEN** a execução anterior DEVE permanecer recuperável com suas entradas, versões e recomendações

#### Scenario: Mudança apenas de preço
- **WHEN** a recomendação muda entre duas execuções porque apenas a cotação de referência mudou
- **THEN** a evolução DEVE registrar alteração de preço como causa

#### Scenario: Mudança de critérios
- **WHEN** a recomendação muda após atualização da versão dos critérios com os mesmos dados
- **THEN** a evolução DEVE registrar alteração de critérios como causa e preservar as duas versões

#### Scenario: Persistência pela fonte ativa
- **WHEN** a avaliação completa é registrada antes ou depois do cutover de `motores_analiticos`
- **THEN** ela DEVE usar o store legado ou o repositório SQLite conforme a fonte ativa, sem dual-write, mantendo o mesmo resultado e histórico recuperáveis
