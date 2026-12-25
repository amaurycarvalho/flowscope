# Tasks

## 1. Schema, matriz decimal e codecs

- [x] 1.1 Inventariar os campos decimais dos resultados legados e das propostas técnica/relativa, classificando cada um por uso a jusante (cálculo/comparação/ordenação/agregação, apresentação/metadado ou exceção TEXT) e registrar inventário/escala/unidade/limites em `docs/misc/persistence.md`; verificar que todo campo decimal analítico proposto tem classificação e estratégia registradas.
- [x] 1.2 Criar as migrações SQLite de `snapshot_analitico` e `analise_resultado` (colunas de identidade, status, origem, payload, versão e índices de consulta) com constraints de imutabilidade; verificar com testes de migração (banco vazio, upgrade idempotente, checksum divergente e rollback em falha).
- [x] 1.3 Implementar os adaptadores/codecs de `analise_resultado` e `snapshot_analitico` usando o componente central de decimais e os codecs existentes dos motores; verificar round-trip fiel de `ResultadoAvaliacao` e `AvaliacaoSimplificada`, ida/volta escalada exata, rejeição de `float` e preservação de versão antiga de payload.

## 2. Portas, repositório e read-through

- [x] 2.1 Definir portas orientadas ao domínio em `application` para gravar/anexar resultados, consultar corrente/histórico, persistir snapshot e validar leitura por fingerprint; verificar teste arquitetural de que `domain`/`application` não importam SQLite.
- [x] 2.2 Implementar o repositório SQLite de resultados e snapshots com escrita transacional, leitura corrente compatível por tipo/perfil/versão/data, histórico completo, snapshot idempotente por hash e tolerância a payload inválido como ausência; verificar com testes de repositório (append-only, isolamento de perfis/versões, snapshot repetido, conteúdo diferente gera novo hash e registro inválido).
- [x] 2.3 Implementar o serviço de read-through/invalidação por fingerprint em background, distinguindo cache hit, divergência de dados/algoritmo/perfil e resultado importado sem fingerprint (último conhecido para exibição, nunca cache hit); verificar com testes de cache hit, mudança de dado/versão/perfil sem apagar histórico e ausência de cálculo na renderização.

## 3. Importação legada, equivalência e cutover

- [x] 3.1 Implementar os importadores de `fundamental-ratings/*.jsonl` e `fundamental-ratings-simple/*.jsonl` pelo framework de importação, com resolução I1 de ticker, lotes/checkpoint/retomada, preservação de versões/perfis/fingerprints/execuções, sem recálculo e com fonte intacta; verificar com testes de equivalência de payload, reexecução idempotente, falha/retomada, ticker desconhecido e contagem de linhas sem fingerprint.
- [x] 3.2 Implementar as verificações de equivalência do domínio `motores_analiticos` (contagens, instrumentos/tickers, históricos, perfis/versões, fingerprints existentes, payload decodificado e ausência vs zero); verificar que divergência reprova e bloqueia o cutover.
- [x] 3.3 Implementar o gateway do domínio `motores_analiticos` em `cutover_state`, o gate de seleção legado/SQLite e o rollback com backup verificado, proibindo dual-write e migração no arranque; verificar com testes de cutover, rollback, gate antes/depois e inicialização sem migração.
- [x] 3.4 Expor `flowscope persistencia migrar-motores-analiticos` (importar, validar, backup, cutover e relatório JSON estruturado), impedindo ativação em falha e sem duplicar na reexecução; verificar com testes de CLI para sucesso, falha, reexecução pós-cutover e relatório.

## 4. Consumidores e integração

- [x] 4.1 Adaptar `presentation/composicao.py`, serviços de rating/perfis, painel de evolução, mapa mental e leitores para selecionar legado ou SQLite pelo gate, preservando contratos e saídas; verificar com testes de equivalência antes/depois do cutover e de ausência de leitura do JSONL após cutover.
- [x] 4.2 Garantir que o read-model de grade, evolução e mapa mental apenas leia resultados persistidos (sem validação de fingerprint nem cálculo na renderização); verificar com testes de integração dos consumidores e da apresentação.
- [x] 4.3 Atualizar os designs/specs/tasks de `analise-tecnica-ativos` e `avaliacao-fundamentalista-relativa` para substituir JSON/JSONL próprios pelo repositório de motores analíticos e pelo snapshot analítico, sem alterar critérios/fórmulas; verificar revisão dos artefatos das duas changes e ausência de referências a stores JSON/JSONL de resultados.
- [x] 4.4 Atualizar `docs/misc/persistence.md` com arquitetura/módulos, modelo, leitura/invalidação, matriz decimal por uso, importação/equivalência/cutover e inventário movendo `guidance` e inferências de direitos/obrigações para a Etapa 5; verificar consistência das referências em `CONTRIBUTING.md` e `docs/misc/datasources.md` quando citarem a persistência desses stores.

## 5. Verificação final da alteração

- [x] 5.1 Executar `make lint`, `make complexity` e os testes relacionados/impactados (fundamentos, fundamentos simplificado, persistência, arquitetura e apresentação afetada); verificar que todos passam sem regressão.

## Workflow follow-up

- Execução manual do usuário, se desejar, de `make test` e `make quality-gate` (suíte completa não é executada pelo agente sem autorização explícita).
- Arquivar a change após revisão e aprovação; a implementação das changes `analise-tecnica-ativos` e `avaliacao-fundamentalista-relativa` deve ocorrer somente após a reconciliação prevista na task 4.3.
