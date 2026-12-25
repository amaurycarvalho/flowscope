# Spec Delta

## MODIFIED Requirements

### Requirement: Cache por ticker idempotente e cache-aware

O sistema DEVE resolver o CNPJ do ticker — identidade do FII para fundos e FCA para companhias — e gravar os títulos normalizados na fonte ativa do domínio `direitos_obrigacoes`: em arquivo por ticker em `<cache>/direitos-obrigacoes/<TICKER>.json` antes do cutover e em snapshot corrente no SQLite depois do cutover, com escrita atômica.

O armazenamento ativo DEVE conter a assinatura do conteúdo normalizado, a fonte, a data de referência, a versão do parser e o instante de aquisição. Se a assinatura não mudou, o sistema DEVE reutilizar o armazenamento sem reescrever; se mudou, DEVE substituí-lo atomicamente. Uma falha de uma fonte NÃO DEVE apagar o último armazenamento válido das demais.

#### Scenario: Primeira aquisição
- **WHEN** não existe cache do ticker
- **THEN** o sistema DEVE gravar o conteúdo normalizado com as obrigações e os direitos

#### Scenario: Cache sem mudança
- **WHEN** a aquisição é repetida e a assinatura do conteúdo normalizado não mudou
- **THEN** o sistema DEVE reutilizar o armazenamento sem reescrevê-lo

#### Scenario: Cache com mudança
- **WHEN** a fonte remota ou a versão do parser muda o conteúdo normalizado
- **THEN** o sistema DEVE substituir o armazenamento atomicamente e atualizar a assinatura

#### Scenario: Falha parcial preserva o cache
- **WHEN** a fonte de direitos falha, mas a de obrigações responde
- **THEN** o sistema DEVE manter o último armazenamento válido de direitos e atualizar as obrigações

#### Scenario: Ticker sem CNPJ resolvido
- **WHEN** o CNPJ do ticker não pode ser resolvido
- **THEN** o sistema NÃO DEVE iniciar a aquisição nem criar cache, sem erro fatal

#### Scenario: Fonte ativa após cutover
- **WHEN** o domínio `direitos_obrigacoes` está com fonte ativa `sqlite`
- **THEN** a aquisição DEVE gravar e ler o snapshot corrente no SQLite, sem dual-write no arquivo legado
