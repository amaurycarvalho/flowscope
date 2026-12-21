# Spec Delta

## ADDED Requirements

### Requirement: Resultado textual da análise técnica abaixo da figura

A sub-aba `Fundamentos` dentro de `Evolução` DEVE exibir, abaixo da figura de small multiples, o resultado textual da análise técnica persistida do ticker, sem executar cálculo, sem consultar rede e sem introduzir novos gráficos de indicadores nesta entrega.

#### Scenario: Texto exibido abaixo da figura
- **WHEN** o ticker selecionado possui resultado técnico persistido para a data de referência
- **THEN** o painel DEVE exibir o texto da análise técnica abaixo da figura, mantendo os oito mini-gráficos existentes

#### Scenario: Conteúdo mínimo do texto
- **WHEN** o texto da análise técnica é exibido
- **THEN** ele DEVE apresentar classificação consolidada, nome do movimento predominante, descrição interpretativa, principais evidências, movimentos secundários relevantes, ressalvas e sinais de atenção e data de referência da análise

#### Scenario: Sem cálculo e sem rede
- **WHEN** a sub-aba é aberta ou atualizada
- **THEN** o painel DEVE apenas ler o resultado persistido, sem calcular indicadores nem consultar fonte remota

#### Scenario: Independência da amostragem
- **WHEN** o usuário altera período ou método de amostragem dos gráficos
- **THEN** o texto da análise técnica DEVE permanecer o resultado persistido do ticker e da data de referência, sem ser recalculado pela amostragem

#### Scenario: Resultado indisponível
- **WHEN** não existe resultado técnico persistido para o ticker ou o resultado está em `insufficient_data`
- **THEN** o painel DEVE informar a ausência ou indisponibilidade da análise, sem lançar erro e sem inventar classificação

#### Scenario: Análise desabilitada
- **WHEN** a análise técnica está desabilitada na configuração
- **THEN** o painel NÃO DEVE exibir classificação técnica nem executar cálculo

#### Scenario: Consistência com o grid e o mapa mental
- **WHEN** o mesmo ticker é exibido no grid de Fundamentos, nesta sub-aba e no Mapa Mental
- **THEN** a classificação e os movimentos apresentados DEVEM derivar do mesmo resultado persistido
