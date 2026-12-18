# Spec Delta

## ADDED Requirements

### Requirement: Ramo `/mapa-mental` acessível pelas tools `nav_*`

O servidor MCP DEVE montar a mesma árvore de conhecimento do Chat AI, incluindo o ramo `/mapa-mental` quando houver mapas mentais em cache. O ramo DEVE ser acessível pelas tools de navegação existentes (`nav_manifesto`, `nav_listar`, `nav_obter`, `nav_contar`, `nav_existe`, `nav_buscar` e `nav_buscar_semantico`), sem criar novas tools.

#### Scenario: Listagem de mapas em cache
- **WHEN** o cliente MCP chama `nav_listar` em `/mapa-mental`
- **THEN** o servidor DEVE retornar os tickers com mapa mental em cache

#### Scenario: Obtenção de conteúdo do mapa
- **WHEN** o cliente MCP chama `nav_obter` em um nó folha de `/mapa-mental/<ticker>/...`
- **THEN** o servidor DEVE retornar o conteúdo estruturado do elemento com classificação e evidências

#### Scenario: Manifesto anuncia o ramo
- **WHEN** há mapa mental em cache
- **THEN** `nav_manifesto` DEVE anunciar `/mapa-mental` e seus formatos de caminho

#### Scenario: Sem mapas em cache
- **WHEN** nenhum mapa mental está em cache
- **THEN** o ramo `/mapa-mental` NÃO DEVE existir na árvore e `nav_existe` DEVE retornar falso

#### Scenario: Somente leitura e sem geração
- **WHEN** o cliente MCP navega ou busca no ramo `/mapa-mental`
- **THEN** o servidor NÃO DEVE gerar, atualizar ou solicitar geração de mapa mental

### Requirement: Atualização do cache do mapa refletida na inicialização do MCP

O servidor MCP DEVE ler o cache de mapas mentais ao montar a árvore na inicialização. Mapas criados ou atualizados depois da inicialização serão visíveis em uma nova execução do servidor, preservando o comportamento cache-only das demais fontes.

#### Scenario: Mapa existente na inicialização
- **WHEN** o servidor MCP é iniciado com um mapa mental já gravado em cache
- **THEN** o ramo `/mapa-mental/<ticker>` DEVE estar disponível nas tools `nav_*`

#### Scenario: Mapa criado após iniciar o servidor
- **WHEN** um mapa mental é criado pela GUI após o servidor MCP já estar em execução
- **THEN** o servidor em execução NÃO DEVE gerar nem recarregar o mapa; uma nova instância DEVE enxergá-lo
