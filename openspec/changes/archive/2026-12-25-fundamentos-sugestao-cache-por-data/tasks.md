# Tasks

## 1. Pré-requisito e política de cache

- [x] 1.1 Confirmar que `persistencia-consolidacao-legado` está implementada (fonte ativa SQLite, cutover automático e caches de exibição/metadados no banco) e registrar bloqueio caso a dependência ainda esteja pendente; verificar por inspeção dos domínios de cutover e pelos testes da dependência.
- [x] 1.2 Criar módulo puro de política de cache de fundamentos em `application` com a constante do TTL de segurança de 24h compartilhada com o provider do Fundamentus e a função de decisão (passado, hoje dentro/após o TTL, fallback stale, sugestão ou erro); verificar com testes unitários em `tests/test_application` cobrindo todos os ramos, a data local de "hoje" e a igualdade do TTL com o provider.
- [x] 1.3 Ajustar o provider do Fundamentus para consumir a constante de TTL compartilhada sem alterar o frescor de 1h nem a revalidação; verificar pelos testes existentes do provider e por teste que o TTL de segurança permanece 24h.

## 2. Porta de histórico e metadados

- [x] 2.1 Estender a porta `FundamentalHistoryStore` com a leitura da observação acompanhada de `fetched_at`/completude/versão e com `datas_com_cache_valido(tickers)`; verificar com testes de contrato que os métodos atuais permanecem compatíveis.
- [x] 2.2 Implementar a consulta de datas válidas para todos os tickers no repositório SQLite (filtro de completa/schema/janela e interseção por `COUNT(DISTINCT instrumento_id)`) e no store JSON enquanto o gate/legado existir; verificar com testes de interseção completa/parcial, ticker ausente, observação parcial, schema antigo, retenção, corrupção, `fetched_at` ausente/inválido e uso dos índices da tabela.
- [x] 2.3 Permitir que a recomputação de hoje disparada pelo TTL substitua a observação completa existente do mesmo dia, usando bypass explícito somente nesse caso; verificar com testes de substituição após o TTL e de imutabilidade nos demais casos.

## 3. Desfecho da aquisição e regras de read-through

- [x] 3.1 Introduzir o desfecho neutro de aquisição (fontes tentadas, falhas, categoria conexão/indisponibilidade, ticker inexistente, layout ou outra, e contribuição utilizável) e adaptar adaptadores/composto para reportá-lo sem mudar a prioridade de campos nem o fallback parcial; verificar com testes de contribuição total/parcial, fonte primária falha + fallback ok, todas falham por conexão, falhas não conexão, causas mistas e teste de fronteira sem import de infraestrutura na aplicação.
- [x] 3.2 Integrar a política ao caso de uso da análise fundamentalista (passado com/sem cache, hoje dentro/após o TTL, sucesso com substituição, cache stale com aviso, sugestão de data ou apenas erro) e garantir que a sugestão só ocorra em indisponibilidade total de conexão sem contribuição utilizável; verificar com testes em `tests/test_application` cobrindo todos os cenários das specs.
- [x] 3.3 Transportar o desfecho agregado (erro de conexão, aviso de cache existente e data sugerida) do job ao controller pelo evento de resultado; verificar com testes do job/controller confirmando o repasse e a ausência de sugestão em sucesso parcial.

## 4. Apresentação na barra de status

- [x] 4.1 Ajustar o presenter para priorizar a mensagem de erro de conexão com sugestão (formato `YYYY-MM-DD`) ou aviso de exibição do cache existente sobre o desfecho genérico de mitigação, sem alterar a data exibida; verificar com testes de apresentação dos cenários de sugestão, aviso de hoje, erro sem sugestão, precedência e ausência de sugestão em sucesso parcial.
- [x] 4.2 Verificar que a sugestão na barra de status não altera a data e que a seleção manual no `DateEntry` segue o fluxo existente de recarga, sem regressão; verificar por teste leve de controller/presenter sem exigir display real.

## 5. Documentação e verificação

- [x] 5.1 Atualizar a documentação afetada (ex.: `docs/misc/datasources.md` para a regra de TTL de segurança/fallback do histórico de fundamentos e consulta de datas válidas) e verificar por revisão que descreve o comportamento implementado.
- [x] 5.2 Executar `make lint`, `make complexity` e os testes impactados de aplicação, infraestrutura/persistência/cache e apresentação, corrigindo falhas; verificar que os cenários das specs estão cobertos.
- [x] 5.3 [MANUAL DO USUÁRIO] Caso deseje verificação ampla antes do release, executar `make test` e `make quality-gate` e registrar o resultado fora do agente.

## Workflow follow-up

- Arquivar a change após a revisão e aprovação do projeto.
- Implementar somente depois de concluir a dependência `persistencia-consolidacao-legado` nas partes de SQLite/cutover exibição.
