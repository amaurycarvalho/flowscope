# Spec Delta

## MODIFIED Requirements

### Requirement: Coleta de fontes do ticker

A geração DEVE considerar documentos em cache do ticker e notícias relacionadas ao ticker. Notícias candidatas DEVEM passar por pré-filtro determinístico pelo ticker — usando o índice lexical persistido quando a fonte persistida estiver ativa e a varredura legada como fallback — e por triagem de relevância com IA, cacheada por hash do item; apenas fontes relevantes DEVEM alimentar os analistas. O pré-filtro DEVE preservar a ordem determinística, os tetos atuais de candidatas e a validação exata da menção ao ticker, carregando texto apenas para os candidatos.

#### Scenario: Notícia sem relação com o ticker
- **WHEN** uma notícia em cache não menciona o ticker e a triagem a classifica como irrelevante
- **THEN** ela NÃO DEVE ser incluída no mapa mental do ticker

#### Scenario: Triagem de notícia reutilizada
- **WHEN** uma notícia candidata já foi triada e seu conteúdo não mudou
- **THEN** a triagem anterior DEVE ser reutilizada sem nova chamada de IA

#### Scenario: Sem fontes elegíveis
- **WHEN** o ticker não possui documentos nem notícias relevantes em cache
- **THEN** o sistema DEVE informar a ausência de fontes e não gerar mapa vazio

#### Scenario: Pré-filtro lexical preserva candidatos
- **WHEN** o mapa mental coleta notícias com a fonte persistida e o índice lexical ativos
- **THEN** os candidatos obtidos pelo índice DEVEM manter a ordem do catálogo, respeitar o teto atual e passar pela validação exata de menção ao ticker

#### Scenario: Fallback legado sem índice
- **WHEN** o índice lexical está indisponível ou a fonte ativa é o legado
- **THEN** a coleta DEVE usar a varredura legada pelo ticker sem interromper a geração do mapa mental
