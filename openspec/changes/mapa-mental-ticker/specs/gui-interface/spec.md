# Spec Delta

## ADDED Requirements

### Requirement: Sub-aba Mapa Mental registrada após Documentos

O sistema DEVE registrar a sub-aba "Mapa Mental" na aba "Análise do Ticker" imediatamente após "Documentos", habilitada por padrão, com conteúdo explicativo próprio no OrientationPanel e suporte à restauração de sub-aba persistida.

#### Scenario: Ordem das sub-abas
- **WHEN** a aba "Análise do Ticker" é construída
- **THEN** "Mapa Mental" DEVE ser a sub-aba imediatamente seguinte a "Documentos"

#### Scenario: Sub-aba habilitada e restaurável
- **WHEN** o usuário fecha a aplicação na sub-aba "Mapa Mental" e a reabre
- **THEN** a sub-aba "Mapa Mental" DEVE ser restaurada como sub-aba ativa

#### Scenario: Orientação da sub-aba
- **WHEN** o usuário seleciona a sub-aba "Mapa Mental"
- **THEN** o OrientationPanel DEVE exibir título e orientação sobre objetivo, geração, atualização manual e interpretação do mapa

### Requirement: Troca de ticker na sub-aba Mapa Mental

A sub-aba "Mapa Mental" DEVE acompanhar o ticker selecionado na aplicação, atualizando a treeview com o mapa em cache do ticker corrente e sem misturar dados de tickers distintos.

#### Scenario: Novos dados de ticker
- **WHEN** o usuário seleciona outro ticker
- **THEN** a sub-aba "Mapa Mental" DEVE carregar o mapa em cache correspondente ao novo ticker

#### Scenario: Atualização independente de dados B3
- **WHEN** não há dados de mercado carregados, mas existe mapa em cache para o ticker
- **THEN** a sub-aba "Mapa Mental" DEVE ser atualizada a partir do cache local

### Requirement: Tratamento do botão global de cópia na sub-aba Mapa Mental

Na sub-aba "Mapa Mental", o sistema NÃO DEVE usar o botão global de cópia para dados CSV ou pré-visualização de documentos, preservando a cópia específica pelo botão `Copiar mapa`.

#### Scenario: Cópia na sub-aba Mapa Mental
- **WHEN** o usuário aciona a cópia global estando na sub-aba "Mapa Mental"
- **THEN** o sistema NÃO DEVE copiar CSV nem texto de pré-visualização; a cópia do mapa DEVE ocorrer pelo botão `Copiar mapa`
