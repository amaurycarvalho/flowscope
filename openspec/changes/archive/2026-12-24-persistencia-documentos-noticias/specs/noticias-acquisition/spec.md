# Spec Delta

## MODIFIED Requirements

### Requirement: Índice de metadados para exibição sem rede

A aquisição DEVE gravar, em um índice local de metadados, os metadados de exibição de cada item com corpo em cache — seção, título, data de publicação, categoria e URL — indexados pelo caminho relativo do HTML. Enquanto a fonte ativa do domínio `documentos_noticias` for o legado, o índice DEVE ficar sob a raiz de cache; após o cutover, DEVE residir no repositório persistente central. O índice DEVE ser gravado de forma atômica/transacional e lido de forma tolerante a ausência e corrupção. Os metadados DEVEM ser registrados também quando o corpo já existe em cache, de modo que uma reexecução repare um índice ausente sem rebaixar o conteúdo.

#### Scenario: Índice gravado na aquisição
- **WHEN** um item é adquirido com sucesso
- **THEN** os seus metadados DEVEM constar do índice

#### Scenario: Reexecução repara o índice
- **WHEN** o índice é apagado e a aquisição é executada novamente
- **THEN** o corpo já em cache NÃO DEVE ser rebaixado e o índice DEVE ser reconstruído

#### Scenario: Cancelamento preserva o que foi processado
- **WHEN** a aquisição é cancelada após processar alguns itens
- **THEN** os metadados de cada item já processado DEVEM estar gravados no índice, permitindo exibir a carga parcial

#### Scenario: Gravação usa a fonte ativa
- **WHEN** a fonte ativa do domínio é `sqlite`
- **THEN** a aquisição DEVE gravar os metadados no repositório persistido, sem gravar o índice legado como fonte de verdade
