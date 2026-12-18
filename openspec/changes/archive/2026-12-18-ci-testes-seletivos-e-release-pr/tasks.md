# Tasks

## 1. Seletor de testes por alteração

- [x] 1.1 Criar `scripts/select_changed_tests.py` com resolução do intervalo de diff, regras de arquivo global, mapeamento por imports estáticos diretos/transitivos em `src/` e `tests/`, seleção de testes alterados, no-op para mudanças apenas em docs/ícones/OpenSpec e fallback para suíte completa; verificar com os testes unitários da task 1.2
- [x] 1.2 Adicionar `tests/test_scripts/test_select_changed_tests.py` cobrindo código mapeado, testes alterados, arquivos globais, diff indeterminado, código sem testes mapeados, mudanças sem impacto e ausência de threshold de cobertura; verificar com pytest do arquivo
- [x] 1.3 Adicionar o target `test-ci` no `Makefile` usando o seletor e executando pytest sem `--cov-fail-under`; verificar que `make test-ci` funciona com intervalo informado e com fallback completo

## 2. Workflow de CI

- [x] 2.1 Atualizar o job `branch-tests` do `ci.yml` para checkout com `fetch-depth: 0`, passar as referências do evento de push e executar `make test-ci` em 3.12 e 3.13; verificar que `branch-quality` e o fluxo de PR permanecem inalterados e que o job usa o diff correto
- [x] 2.2 Atualizar o job `quality-gate` do `ci.yml` para dispensar as verificações apenas em release PR legítimo do release-please (mesmo repositório, branch `release-please--*`, autor do App de release e título `chore(main): release ...`), mantendo `commit-lint` e checks obrigatórios reportando sucesso; verificar a condição contra os metadados do PR #3 e um PR comum/fork
- [x] 2.3 Executar os testes de `tests/test_scripts/test_select_changed_tests.py` e os testes impactados pelo seletor; verificar que passam
- [x] 2.4 Executar `make lint` e `make complexity`; verificar que concluem sem erros

## Workflow follow-up

- Revisar a change antes de aplicar e após a implementação.
- Arquivar a change após a revisão e validação no CI.
- Execução manual do usuário: suíte completa (`make test`) e quality gate completo (`make quality-gate`) são executados pelo CI do PR de origem; rodar localmente apenas se desejar, por precaução.
