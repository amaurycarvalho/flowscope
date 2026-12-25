# Spec Delta

## MODIFIED Requirements

### Requirement: Cache por ano com TTL por recência

O sistema DEVE manter por ano os feriados, o TTL aplicado e os metadados de origem; antes do cutover do domínio `calendario` em arquivo JSON legado, e após o cutover somente no repositório SQLite, sem dual-write. Anos passados DEVEM ser imutáveis por expiração automática, mas podem ser revalidados por atualização forçada explícita; o ano corrente e anos futuros DEVEM usar TTL curto; ano futuro ainda não publicado DEVE usar cache negativo com TTL.

#### Scenario: Cache fresco evita nova carga
- **WHEN** o registro do ano existe na fonte ativa, é válido e está dentro do TTL
- **THEN** o sistema reutiliza o cache sem acessar a ANBIMA

#### Scenario: Cache do ano corrente expira
- **WHEN** o registro do ano corrente está além do TTL curto
- **THEN** a próxima carga de dados DEVE revalidar o ano na ANBIMA

#### Scenario: Ano futuro ainda não publicado
- **WHEN** a ANBIMA não publica o ano futuro solicitado, seja por ausência de página ou por página sem tabela de feriados
- **THEN** o sistema grava um marcador negativo com TTL na fonte ativa
- **THEN** o estado exposto é `calendario_indisponivel`
- **THEN** novas cargas NÃO DEVEM consultar o mesmo ano antes do TTL

#### Scenario: Leitura SQLite após o cutover
- **WHEN** a fonte ativa do domínio `calendario` é SQLite e o ano está persistido
- **THEN** os feriados e metadados DEVEM ser lidos do SQLite, sem consultar o arquivo JSON legado

### Requirement: Housekeeping de três anos

O sistema DEVE remover registros de anos fora do intervalo `[ano_corrente - 3, ano_corrente + 1]` após uma atualização bem-sucedida, usando o ano corrente no fuso local, na fonte ativa e nos arquivos legados elegíveis pelo housekeeping. O housekeeping NUNCA DEVE remover o ano usado pela operação corrente e DEVE ignorar registros corrompidos.

#### Scenario: Anos antigos são removidos
- **WHEN** o ano corrente é 2026 e existe registro do ano 2021 na fonte ativa
- **THEN** o housekeeping remove o registro de 2021
- **THEN** mantém 2023, 2024, 2025, 2026 e 2027

#### Scenario: Ano da operação é protegido
- **WHEN** a operação corrente usa um ano fora da janela de retenção
- **THEN** esse ano NÃO é removido durante a operação
- **THEN** os demais anos fora da janela são removidos normalmente

#### Scenario: Corrupção não interrompe a limpeza
- **WHEN** um registro de ano não pode ser lido
- **THEN** o housekeeping o ignora e continua os demais

### Requirement: Concorrência e escrita atômica

A gravação do calendário DEVE ser atômica na fonte ativa e protegida contra gravação concorrente, reutilizando o resultado fresco da primeira carga quando duas cargas disputarem o mesmo ano. Leituras somente de cache NÃO DEVEM gravar, renomear nem remover registros nem arquivos.

#### Scenario: Cargas concorrentes usam o mesmo cache
- **WHEN** duas cargas tentam atualizar o mesmo ano ao mesmo tempo
- **THEN** a exclusividade de escrita evita gravação concorrente
- **THEN** a segunda carga reutiliza o resultado da primeira

#### Scenario: Leitura não altera o cache
- **WHEN** a CLI, o MCP ou a GUI lê o calendário em modo somente cache
- **THEN** nenhum registro SQLite ou arquivo do calendário é criado, alterado ou removido

## ADDED Requirements

### Requirement: Persistência SQLite, equivalência e cutover do calendário

O domínio `calendario` DEVE persistir cada ano no SQLite com ano, origem, URL de origem, instante de extração, TTL, flag de publicação, versão de schema e feriados (data, dia da semana, nome e origem individual), preservando os mesmos valores do legado sem recálculo, com importação idempotente, equivalência, backup e cutover one-way próprios.

#### Scenario: Importação fiel dos anos legados
- **WHEN** os arquivos de calendário legados são importados
- **THEN** cada ano e seus feriados DEVEM ser preservados com proveniência, TTL e flag de publicação exatamente como no legado

#### Scenario: Marcador negativo preservado
- **WHEN** o legado contém ano não publicado com zero feriados
- **THEN** o SQLite DEVE registrar o marcador negativo (`published` falso) e o TTL, distintos de ausência de registro

#### Scenario: Validação reprovada bloqueia cutover
- **WHEN** a equivalência entre calendário legado e SQLite reprova
- **THEN** o cutover NÃO DEVE ser ativado e a fonte legada DEVE permanecer ativa

#### Scenario: Cutover automático após validação
- **WHEN** importação e equivalência do calendário passam e o backup é verificado
- **THEN** o domínio DEVE registrar `active_source='sqlite'` sem intervenção do usuário
