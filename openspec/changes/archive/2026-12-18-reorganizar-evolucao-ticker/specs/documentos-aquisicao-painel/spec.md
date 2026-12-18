# Spec Delta

## MODIFIED Requirements

### Requirement: Exibição do catálogo de leitura ao abrir a sub-aba

Ao se tornar ativa, a sub-aba "Documentos" DEVE exibir apenas os documentos constantes no catálogo de leitura do cache do ticker apresentado (o mesmo da sub-aba "Evolução → Fundamentos"), sem acionar nenhuma aquisição ou download.

#### Scenario: Ativação exibe o cache
- **WHEN** a sub-aba "Documentos" se torna ativa para um ticker apresentado
- **THEN** o sistema DEVE montar a árvore somente com os documentos do catálogo de leitura do cache, sem realizar download

#### Scenario: Ticker sem documentos em cache
- **WHEN** o ticker apresentado não possui documentos no catálogo de leitura
- **THEN** a sub-aba DEVE exibir o estado vazio, sem acionar aquisição

#### Scenario: Ticker apresentado é usado
- **WHEN** há um ticker selecionado na tabela de Fundamentos
- **THEN** a exibição DEVE usar esse mesmo ticker, mantendo a sincronização entre as sub-abas
