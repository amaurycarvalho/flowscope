# Spec Delta

## ADDED Requirements

### Requirement: Filtro de busca na árvore de documentos

A sub-aba "Documentos" DEVE filtrar sob demanda toda a árvore exibida — Documentos, Guidance, Direitos e obrigações e títulos — por rótulos, textos de agrupamentos e guidance, resumos curto/longo e texto extraído em cache. Folhas correspondentes DEVEM manter ancestrais como caminho; agrupamento correspondente DEVE manter a subárvore. A busca NÃO DEVE baixar nem extrair documentos; esvaziar o campo DEVE limpar o filtro.

#### Scenario: Correspondência no rótulo de arquivo ou agrupamento
- **WHEN** a consulta corresponde ao rótulo de um arquivo ou de um nó de agrupamento da árvore de documentos
- **THEN** o nó correspondente DEVE ser exibido com os ancestrais necessários, e os descendentes do agrupamento DEVEM permanecer visíveis quando o próprio agrupamento corresponder

#### Scenario: Correspondência no resumo curto ou longo
- **WHEN** a consulta corresponde apenas ao `short_summary` ou ao `long_summary` de um documento
- **THEN** o documento DEVE ser exibido com seus ancestrais

#### Scenario: Correspondência no texto extraído em cache
- **WHEN** a consulta corresponde apenas ao texto extraído persistido no cache de textos do documento
- **THEN** o documento DEVE ser exibido com seus ancestrais

#### Scenario: Documento sem texto em cache não é extraído pela busca
- **WHEN** um documento não possui texto extraído em cache e o rótulo e os resumos não correspondem à consulta
- **THEN** o sistema NÃO DEVE extrair nem baixar o documento durante a busca e ele NÃO DEVE ser exibido por esse critério

#### Scenario: Busca nos ramos extras
- **WHEN** a consulta corresponde ao conteúdo de uma folha de Guidance ou ao texto de um nó de Direitos e obrigações ou de título de renda fixa
- **THEN** o nó correspondente DEVE ser exibido com seus ancestrais, sem acionar extração nem chamadas externas

#### Scenario: Sem resultados
- **WHEN** a busca não encontra correspondência
- **THEN** o sistema DEVE informar ausência de resultados durante o filtro

#### Scenario: Esvaziar campo restaura a árvore
- **WHEN** o filtro está aplicado e o usuário apaga todo o conteúdo do campo de busca
- **THEN** a árvore completa DEVE ser restaurada, com a expansão anterior

#### Scenario: Seleção preservada ou limpa
- **WHEN** o filtro é aplicado e o arquivo selecionado continua visível
- **THEN** a seleção e a pré-visualização DEVEM ser preservadas; se ele ficar oculto, a seleção e a pré-visualização DEVEM ser limpas

#### Scenario: Busca em segundo plano e troca de ticker
- **WHEN** a busca percorre os textos em cache de muitos documentos ou o ticker apresentado muda durante a busca
- **THEN** a leitura e o casamento DEVEM ocorrer fora da thread do Tk, a interface DEVE permanecer responsiva e o resultado de uma busca de outro ticker ou obsoleto NÃO DEVE ser aplicado à árvore atual
