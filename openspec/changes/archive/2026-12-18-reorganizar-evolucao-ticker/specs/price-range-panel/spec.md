# Spec Delta

## MODIFIED Requirements

### Requirement: Integration with GUI (FS606)

The system SHALL integrate the Price Range Panel into the "Evolução" sub-tab under the "Amplitude de Preço" tab of the "Análise do Ticker" tab.

#### Scenario: Tab is enabled

- **WHEN** the application starts
- **THEN** the "Amplitude de Preço" tab SHALL be enabled and selectable inside "Evolução"

#### Scenario: Panel updates on ticker selection

- **WHEN** a ticker is selected AND data is available
- **THEN** the Price Range Panel SHALL update to display data for the selected ticker

#### Scenario: Panel updates on data load

- **WHEN** new data is loaded
- **THEN** the Price Range Panel SHALL refresh to display the updated data

### Requirement: Orientation Text (FS607)

The system SHALL display updated orientation text for the Amplitude de Preço panel.

#### Scenario: Orientation explains the question answered

- **WHEN** the "Amplitude de Preço" tab is selected inside "Evolução"
- **THEN** the orientation panel SHALL display text explaining that the panel answers "O preço apenas oscilou ou houve um movimento direcional convincente durante o pregão?"

#### Scenario: Orientation explains indicators

- **WHEN** the "Amplitude de Preço" tab is selected inside "Evolução"
- **THEN** the orientation panel SHALL explain Range, Range%, CLV, Daily Efficiency, Median Price, Typical Price, Weighted Close, and VWAP in the context of the visual panel
