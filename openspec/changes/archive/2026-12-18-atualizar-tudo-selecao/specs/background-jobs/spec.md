# Spec Delta

## ADDED Requirements

### Requirement: Limite de inatividade específico por job

O gerenciador de jobs DEVE aceitar um limite de inatividade opcional por job. Quando informado, o watchdog DEVE usar esse limite para aquele job; quando omitido, DEVE usar o limite global vigente, preservando o comportamento atual dos demais jobs.

#### Scenario: Job com limite próprio

- **WHEN** um job é submetido com limite de inatividade de 600 segundos
- **THEN** o watchdog DEVE considerar 600 segundos sem progresso como inatividade apenas para esse job

#### Scenario: Job sem limite próprio usa o global

- **WHEN** um job é submetido sem limite de inatividade específico
- **THEN** o watchdog DEVE aplicar o limite global vigente

#### Scenario: Limite por job não altera os demais

- **WHEN** um job com limite próprio de 600 segundos está ativo enquanto outro job sem limite próprio também está ativo
- **THEN** o segundo job DEVE continuar sujeito ao limite global de 120 segundos

#### Scenario: Progresso renova a atividade do job com limite próprio

- **WHEN** o job com limite próprio publica progresso
- **THEN** o marcador de atividade desse job DEVE ser renovado como nos demais jobs
