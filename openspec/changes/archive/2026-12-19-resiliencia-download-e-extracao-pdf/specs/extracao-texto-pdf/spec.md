# Spec Delta

## ADDED Requirements

### Requirement: Adiamento e nova tentativa de páginas lentas

Na extração orçada de PDF, uma página que exceder um limite suave de tempo DEVE ser adiada sem interromper a extração das páginas seguintes: o sistema DEVE prosseguir para as demais páginas e tentar uma única vez as páginas adiadas ao final, com o orçamento restante do documento. O texto final DEVE preservar a ordem original das páginas e a classificação DEVE refletir as páginas efetivamente extraídas.

#### Scenario: Página lenta não bloqueia as páginas leves seguintes
- **WHEN** um PDF tem uma página lenta no meio e páginas leves depois dela
- **THEN** as páginas leves DEVEM ser extraídas antes da tentativa final e o texto parcial DEVE conter o texto delas

#### Scenario: Página adiada tem sucesso na tentativa final
- **WHEN** uma página adiada é tentada novamente ao final e produz texto dentro do orçamento restante
- **THEN** o texto dela DEVE ser incorporado na posição original da página e a classificação final DEVE refletir o resultado completo ou parcial das páginas

#### Scenario: Página adiada falha novamente
- **WHEN** uma página adiada também falha ou excede o tempo na tentativa final
- **THEN** ela DEVE ser contabilizada como página com falha, e o resultado DEVE ser `PARCIAL` quando houver texto de outras páginas ou `FALHA` quando nenhuma página produzir texto

#### Scenario: Orçamento termina antes da tentativa final
- **WHEN** o orçamento total do documento se esgota após extrair páginas leves e antes de concluir as páginas adiadas
- **THEN** o texto das páginas leves DEVEM ser preservado com estado `PARCIAL`, NUNCA `SEM_TEXTO`

#### Scenario: Ordem original preservada com páginas adiadas
- **WHEN** a página 2 é adiada e as páginas 3 e 4 são extraídas antes de a página 2 ser concluída na tentativa final
- **THEN** o texto final DEVE ser montado na ordem 1, 2, 3, 4 das páginas

#### Scenario: Regra vale para arquivo e bytes
- **WHEN** a extração orçada de PDF é chamada tanto para um arquivo quanto para conteúdo em memória
- **THEN** o adiamento e a tentativa final de páginas lentas DEVEM ser aplicados nos dois modos

#### Scenario: Falha rápida não é adiada
- **WHEN** uma página falha rapidamente por erro da biblioteca, inclusive `LimitReachedError`
- **THEN** ela DEVE ser contabilizada como falha na primeira passada e a extração DEVE seguir para as páginas seguintes sem tratá-la como página lenta

### Requirement: Uso de memória na extração de PDF em arquivo

Na extração orçada a partir de arquivo, o sistema DEVE limitar o pico de memória para não manter uma cópia integral adicional do conteúdo PDF além do necessário para o leitor, preservando o encerramento do processo isolado ao final ou no estouro do orçamento.

#### Scenario: Arquivo grande sem duplicação integral do conteúdo
- **WHEN** um PDF grande em arquivo é extraído pelo processo isolado
- **THEN** o processo NÃO DEVE manter uma segunda cópia integral dos bytes do PDF além da usada pelo leitor

#### Scenario: Processo filho é liberado ao final ou no estouro
- **WHEN** a extração termina por conclusão ou por estouro do orçamento
- **THEN** o processo filho DEVE ser encerrado, liberando a memória usada antes de prosseguir para o próximo documento
