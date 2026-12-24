# Tasks

## 1. Schema, medição e matriz decimal

- [x] 1.1 Medir o legado de `mind-maps/*.json` e `fundamental-qualitative/*.json` (quantidade de arquivos, maior payload, contagem de elementos/relações/evidências/avaliações e campos decimais) e registrar a matriz decimal da capability em `docs/misc/persistence.md` (`mapa_mental_elemento.confianca` como escore aproximado justificado; `avaliacao_qualitativa.confianca` e `valor_rubrica` como `text_canonical` exato); verificar que todo campo decimal proposto tem classificação/estratégia e que os limites comportam o maior payload medido sem truncamento.
- [x] 1.2 Criar a migração SQLite da Etapa 6 com `mapa_mental`, `mapa_mental_fonte`, `mapa_mental_elemento`, `mapa_mental_relacao`, `mapa_mental_evidencia`, `mapa_mental_questao`, `mapa_mental_evolucao`, `avaliacao_qualitativa` e `avaliacao_qualitativa_evidencia`, com FKs, índices e constraints; verificar com testes de banco vazio, upgrade idempotente, checksum divergente e rollback em falha.
- [x] 1.3 Implementar codecs e repositórios SQLite do mapa mental e das avaliações qualitativas: payload canônico versionado, projeções derivadas substituídas na mesma transação, reconstrução das projeções, resolução de `instrumento_id` e `documento_id` sem inventar vínculo, identidade I1 e decimais centrais; verificar round-trip fiel sem recálculo, rebuild de projeções, atomicidade em falha, tolerância a ausência/registro corrompido, rejeição de `float` financeiro, preservação de decimais qualitativos e evidência sem correspondência mantida bruta.

## 2. Portas, gate de fonte ativa e consumidores

- [x] 2.1 Definir/estender as portas orientadas ao domínio e o gate de fonte ativa dos domínios `mapa_mental` e `avaliacoes_qualitativas` em `cutover_state`, sem dual-write; verificar com testes arquiteturais de ausência de `sqlite3` em `domain`/`application` e de comportamento legado/SQLite antes e depois do cutover.
- [x] 2.2 Adaptar `JsonMindMapStore`, o repositório SQLite, `GatedMindMapStore`, `montar_adaptadores_mapa_mental`, o painel, a atualização incremental, o Chat/CLI/MCP e a composição ao gate, preservando geração, apresentação, cópia e atualização por ticker; verificar com testes de painel, ações de atualização, árvore `/mapa-mental`, CLI/MCP e ausência de leitura/escrita dos arquivos legados após o cutover.
- [x] 2.3 Adaptar `JsonQualitativeEvaluationStore`, o adaptador SQLite e `GatedQualitativeEvaluationStore` no `RatingService` e na composição; verificar que o motor fundamentalista recebe as mesmas avaliações antes e depois do cutover, tolera registro ausente/corrompido e que a escrita pós-cutover ocorre apenas no SQLite.
- [x] 2.4 Expor tokens determinísticos de estado na porta do mapa e generalizar a assinatura do Chat para incorporá-los (legado: arquivo/ticker+hash; SQLite: `ticker`+`hash_conteudo`), atualizando `FonteMapaMental`, `arvore_chat`, CLI e MCP; verificar que criar/atualizar um mapa invalida a navegação e recomputa o manifesto nas duas fontes, que estado sem mudança mantém o manifesto idêntico e que `buscar_textual` continua restrito a `/documentos` e `/notícias` sem novo índice FTS5.

## 3. Importação legada, equivalência, cutover e CLI

- [x] 3.1 Implementar os importadores legados `mapas_mentais` e `avaliacoes_qualitativas` pelo framework existente, em modo somente leitura, com chave natural/hash, checkpoint, retomada, idempotência, identidade I1 e proveniência sem recálculo; verificar reexecução idempotente, retomada após falha, arquivos legados intactos, dados preservados fielmente e registros corrompidos/inválidos contabilizados como inconsistentes.
- [x] 3.2 Implementar a validação de equivalência de `mapa_mental` (metadados, fontes, triagem, investigação, elementos, relações, evidências, questões, evolução e projeções) e de `avaliacoes_qualitativas` (tickers, critérios, campos, evidências, datas e decimais exatos), bloqueando divergência; verificar que divergência reprova o domínio e impede o cutover e que ausência versus vazio é distinguida.
- [x] 3.3 Implementar os serviços de migração dos dois domínios (importar → validar → backup obrigatório verificado → cutover → rollback) e os comandos `flowscope persistencia migrar-mapa-mental` e `flowscope persistencia migrar-avaliacoes-qualitativas` com relatório JSON estruturado; verificar sucesso, falha de importação/validação sem ativação, reexecução pós-cutover sem duplicar, rollback para `legacy`, independência entre domínios e ausência de migração no arranque.

## 4. Documentação, integração e verificação da alteração

- [x] 4.1 Atualizar `docs/misc/persistence.md` (schema, payload/projeções, gate, assinatura de estado, importação/equivalência/cutover, matriz decimal e inventário movendo os stores para a Etapa 6) e revisar referências em `docs/misc/datasources.md` e `CONTRIBUTING.md`; verificar consistência das referências e ausência de descrições desatualizadas.
- [x] 4.2 Executar `make lint`, `make complexity` e os testes relacionados/impactados (mapa mental, Chat/navegação, CLI/MCP, avaliação qualitativa/fundamentalista, persistência e arquitetura); verificar que todos passam sem regressão.
- [x] 4.3 Executar `make security` e eliminar os achados do código novo e os três achados médios pré-existentes (hash inseguro no catálogo e imports dinâmicos nos codecs), mantendo lint, complexidade e testes passando.

## Workflow follow-up

- Execução manual do usuário, se desejar, de `make test` e `make quality-gate` (suíte completa não é executada pelo agente sem autorização explícita).
- Arquivar a change após revisão e aprovação; a consolidação/remoção dos arquivos legados permanece nas etapas posteriores previstas.
