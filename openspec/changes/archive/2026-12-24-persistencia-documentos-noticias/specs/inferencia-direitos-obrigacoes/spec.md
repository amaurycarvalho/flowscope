# Spec Delta

## MODIFIED Requirements

### Requirement: Cache e proveniência das inferências

O sistema DEVE persistir as inferências separadas do cache oficial, com `parser_version`/versão do prompt, `fonte=LLM`, `adquirido_em` e, por item, documento, trecho, confiança e data de referência. Enquanto a fonte ativa do domínio `documentos_noticias` for o legado, as inferências DEVEM permanecer em `<cache>/direitos-obrigacoes/inferencias/<TICKER>.json`; após o cutover, DEVEM residir no repositório persistente central associadas ao documento de origem pela identidade canônica, deixando o arquivo legado de ser fonte de verdade. A inferência DEVE ser reutilizada quando o hash do documento e a versão do prompt não mudarem, e substituída atomicamente/transacionalmente quando houver mudança.

#### Scenario: Primeira inferência grava o cache
- **WHEN** não existe cache de inferências e a extração produz itens válidos
- **THEN** o registro do ticker DEVE ser gravado atomicamente com a proveniência de cada item

#### Scenario: Repetição sem mudança reutiliza
- **WHEN** o documento e a versão do prompt não mudaram desde a última inferência
- **THEN** a LLM NÃO DEVE ser chamada novamente para aquele documento

#### Scenario: Documento alterado invalida
- **WHEN** o hash do resumo do documento muda
- **THEN** a inferência daquele documento DEVE ser refeita e o cache substituído

#### Scenario: Persistência segue a fonte ativa
- **WHEN** o domínio está com fonte ativa `sqlite`
- **THEN** as inferências DEVEM ser lidas e gravadas no repositório persistido pelo documento canônico, sem usar o arquivo legado como fonte de verdade
