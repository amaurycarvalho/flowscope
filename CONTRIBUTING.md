# Contribuindo com o FlowScopeBR

Obrigado pelo interesse em contribuir. Este guia reúne como abrir issues, preparar o ambiente, executar testes e qualidade, integrar mudanças e acompanhar o processo de release.

Ao participar, siga o [Código de Conduta](CODE_OF_CONDUCT.md).

---

## 🧑‍💻 Para usuários: abrindo issues

Antes de abrir uma issue, procure uma existente na
[lista de issues](https://github.com/amaurycarvalho/flowscope/issues).

Ao abrir uma issue, inclua:

- a versão exibida por `flowscope --version` (ou pelo binário baixado, como `./flowscope-linux --version`) e a plataforma usada (Linux, Windows ou macOS);
- o comando da CLI ou o caminho seguido na interface gráfica;
- os passos para reproduzir o problema;
- o comportamento esperado e o comportamento observado;
- mensagens de erro ou trechos de log relevantes, sem dados sensíveis.

Use as issues para relatar bugs, sugerir melhorias e tirar dúvidas sobre o uso.

---

## 👨‍🔧 Para desenvolvedores: preparando o ambiente

### Baixando o código-fonte

```bash
git clone https://github.com/amaurycarvalho/flowscope.git
cd flowscope
```

Requisitos:

- Python 3.12+ (versão declarada em `pyproject.toml`; o CI testa Python 3.12 e 3.13 e o build de release usa Python 3.12). A elevação do baseline de Python 3.10 para 3.12 é uma mudança incompatível para instalações via código-fonte que ainda usavam versões anteriores;
- `make` e `git`;
- no Linux, `python3-tk` para a interface gráfica;
- Node.js/npm para o alvo `make duplication` e para `make install-quality-tools` (instala `jscpd@4.0.1` globalmente);
- as dependências Python são instaladas no `.venv/` pelo Makefile.

### Instalando e compilando

```bash
make install   # cria .venv/ e instala [dev,llm]
make build     # instala PyInstaller e gera o executável em dist/
```

O executável é gerado em `dist/flowscope` (Linux/macOS) ou `dist/flowscope.exe` (Windows). Os binários publicados nas releases são renomeados para `flowscope-linux`, `flowscope-windows.exe` e `flowscope-macos`.

### Qualidade e testes

Verificação mínima recomendada para toda alteração:

```bash
make lint
make complexity
.venv/bin/pytest <testes relacionados>
```

A suíte completa (com cobertura mínima de 85%) pode ser executada com:

```bash
make test
```

Novos testes e testes revisados devem atender aos critérios **TRIMS**:

- **Direcionado (Targeted):** cobre comportamento, requisito ou regressão
  específica e rastreável;
- **Confiável (Reliable):** determinístico e isolado, sem rede, relógio real ou
  banco do usuário;
- **Informativo (Informative):** nome, estrutura e assertivas identificam
  claramente o esperado e o obtido;
- **Manutenível (Maintainable):** baixo acoplamento à implementação, fakes
  mínimos e sem duplicação de invariantes;
- **Rápido (Speedy):** unitário/headless por padrão, dentro do teto de testes
  de UI (`tests/architecture/test_ui_test_budget.txt`, que só encolhe).

O housekeeping de testes após a consolidação SQLite remove, condensa ou
reaponta apenas testes de persistência legada que servem como dublê de runtime
ou duplicam cobertura sem valor. Testes de importadores, equivalência, gates
pré-cutover, rollback, backup/restauração, guardrails de decommission e stores
legados ainda alcançáveis são preservados; nenhuma remoção pode reduzir a
cobertura de comportamento alcançável. O inventário e a política completa estão
em [`docs/misc/persistence.md`](docs/misc/persistence.md).

Cenários lentos, desmarcados por padrão:

```bash
make test-slow
```

O _quality gate_ segue a RFC-005 e o [ADR-003](docs/adrs/ADR-003.md):

```bash
make quality-gate
```

No Makefile atual, `make quality-gate` executa, em sequência, `lint`, `complexity`, `duplication`, `test` e `security`. Verificações individuais: `make complexity`, `make duplication`, `make mutation-check` e `make security`. A instalação das ferramentas pesadas e do `jscpd` é feita por `make install-quality-tools` (grupos `[dev,quality,llm]`).

### Mutation testing

Instale as ferramentas de qualidade (inclui `mutmut` e `jscpd`):

```bash
make install-quality-tools
```

Execute os testes de mutação (pode levar muito tempo e exigir processamento significativo):

```bash
make mutation-run
```

Gere o relatório de resultados para apoiar a correção dos testes unitários:

```bash
make mutation-results
```

O relatório fica em `mutants/mutmut-cicd-results.log` e os dados em `mutants/mutmut-cicd-stats.json`. A verificação do threshold de mutação (>= 80%) é feita com:

```bash
make mutation-check
```

A verificação de mutação não é chamada pelo alvo `make quality-gate` atual; ela é executada separadamente pelos alvos acima.

### Como usar a partir do código-fonte

Via comando instalado no ambiente virtual ou via módulo:

```bash
.venv/bin/flowscope                         # interface gráfica
.venv/bin/flowscope --gui                   # interface gráfica
.venv/bin/flowscope --create-shortcut       # criar atalho no desktop (Linux)
.venv/bin/flowscope mcp                     # servidor MCP (stdio)
.venv/bin/flowscope nav listar /noticias/grupos   # navegar a árvore de conhecimento
.venv/bin/flowscope persistencia migrar-mercado   # importar/validar/cutover do mercado
.venv/bin/flowscope persistencia migrar-fundamentos  # importar/validar/cutover de fundamentos
.venv/bin/flowscope persistencia migrar-direitos-obrigacoes  # importar/validar/cutover de direitos
.venv/bin/flowscope persistencia migrar-motores-analiticos  # importar/validar/cutover dos motores analíticos
.venv/bin/flowscope persistencia migrar-documentos-noticias  # importar/validar/cutover de documentos/notícias
.venv/bin/flowscope persistencia migrar-mapa-mental  # importar/validar/cutover do mapa mental
.venv/bin/flowscope persistencia migrar-avaliacoes-qualitativas  # importar/validar/cutover das avaliações qualitativas
.venv/bin/flowscope persistencia migrar-performance  # importar/validar/cutover de Performance
.venv/bin/flowscope persistencia migrar-calendario  # importar/validar/cutover do calendário
.venv/bin/flowscope persistencia migrar-cache-metadados  # importar/validar/cutover dos metadados de frescor
.venv/bin/flowscope persistencia housekeeping --dry-run  # simular housekeeping com TTL
.venv/bin/flowscope persistencia housekeeping  # remover arquivos legados elegíveis após o TTL
.venv/bin/flowscope persistencia diagnostico  # diagnóstico operacional read-only (JSON)
.venv/bin/flowscope persistencia integridade  # verificar integridade do banco principal
.venv/bin/flowscope persistencia integridade --arquivo backup.db  # validar candidato isolado
.venv/bin/flowscope persistencia backup --rotulo manual  # gerar backup verificado
.venv/bin/flowscope persistencia restaurar backup.db --confirmar  # restaurar sob confirmação
.venv/bin/flowscope persistencia manutencao otimizar  # executar PRAGMA optimize
.venv/bin/flowscope persistencia manutencao checkpoint  # checkpoint truncado do WAL
.venv/bin/flowscope persistencia manutencao vacuum --confirmar  # VACUUM explícito com backup
.venv/bin/flowscope persistencia retencao --dry-run  # simular retenção por allowlist
.venv/bin/flowscope --help                  # exibir ajuda com todos os parâmetros
.venv/bin/flowscope --version               # exibir versão

.venv/bin/python -m flowscope               # equivalente via módulo
```

A partir do executável gerado pelo Makefile:

```bash
dist/flowscope                              # interface gráfica
dist/flowscope --gui                        # interface gráfica
dist/flowscope --create-shortcut            # criar atalho no desktop (Linux)
dist/flowscope mcp                          # servidor MCP (stdio)
dist/flowscope nav listar /noticias/grupos  # navegar a árvore de conhecimento
dist/flowscope --help                       # exibir ajuda com todos os parâmetros
dist/flowscope --version                    # exibir versão
```

Outros comandos de leitura e atualização estão documentados no [README](README.md) e em [Servidor MCP e subcomandos `nav`](docs/misc/mcp.md).

### CI/CD

O workflow `.github/workflows/ci.yml` executa:

- **Push em branch** (exceto `main` e branches `release-please--*`; ignora envios de tags e deleções):
  - `branch-quality` em Python 3.12: lint e complexidade;
  - `branch-tests` em Python 3.12 e 3.13: testes, dependendo de `branch-quality`.
- **Pull request para `main`**:
  - `commit-lint`: validação do título e do corpo do PR, dos commits e dos trailers;
  - `quality-gate` em Python 3.12: instala as ferramentas de qualidade e executa `make quality-gate`;
  - `quality-gate` em Python 3.13: somente `make test`, sem instalar ferramentas de qualidade desnecessárias;
  - `quality-gate` depende de `commit-lint`.

Todas as actions são fixadas por SHA completo, com permissões explícitas e mínimas nos workflows, conforme o [ADR-004](docs/adrs/ADR-004.md).

---

## Fluxo de contribuição

1. Atualize a `main` local e crie uma branch nova a partir de `origin/main`:

   ```bash
   git fetch --prune origin
   git switch main
   git pull --ff-only origin main
   git switch -c <tipo>/<assunto-curto> origin/main
   ```

   Use um assunto curto em kebab-case, por exemplo `docs/readme-contributing` ou `fix/erro-na-tabela`.

2. Faça as alterações e os testes relacionados na branch.
3. Envie a branch e abra um pull request para `main`:

   ```bash
   git push -u origin <branch>
   ```

4. Aguarde os checks obrigatórios e faça o merge manualmente com **Squash and Merge**.

### Regras da `main` e das tags

- A `main` exige pull request, com 0 aprovações obrigatórias (mantenedor único; o `CODEOWNERS` não é exigido como revisão).
- O único método de merge permitido é **Squash and Merge** e o histórico da `main` permanece linear.
- Push direto na `main`, deleção da branch e non-fast-forward são bloqueados.
- O auto-merge fica desabilitado; o merge é manual.
- Não há bypass actors para o GitHub App, mantenedor ou integrações.
- Os checks obrigatórios são `commit-lint`, `quality-gate (3.12)` e `quality-gate (3.13)`.
- Tags `v*` têm proteção contra deleção e reescrita sem bypass; a criação de tags de release é permitida apenas pelo GitHub App de release.

Não reutilize uma branch cujo PR já foi integrado por squash. Crie sempre uma branch nova a partir da `main` atualizada.

---

## Convenções de commit e pull request

O título do pull request vira o assunto do commit squash na `main`, por isso ele também precisa seguir Conventional Commits. Todos os commits da branch também são validados; commits de merge são ignorados.

### Conventional Commits

Use o formato:

```text
<tipo>(<escopo opcional>)!: <descrição>
```

O assunto deve ter no máximo 72 caracteres. Tipos aceitos: `feat`, `fix`, `docs`, `refactor`, `test`, `ci`, `build`, `chore`, `perf`, `style` e `revert`.

Exemplos:

```text
feat: adicionar filtro de período na tabela de fundamentos
fix: corrigir cálculo de proventos em dias sem pregão
docs: simplificar seção de funcionalidades do README
```

O check `commit-lint` valida o título, o corpo do PR e todos os commits do PR. Commits de release gerados pelo release-please são aceitos com o trailer de bot permitido apenas nesse contexto.

Valide a mensagem localmente com:

```bash
.venv/bin/python -m scripts.check_commit_message --message "feat: minha mudança"
```

O script também aceita `--title`, `--body` e `--range`.

### Semantic Versioning

O projeto segue [Semantic Versioning](https://semver.org/) (`vMAJOR.MINOR.PATCH`). O tipo do commit orienta a próxima versão calculada pelo release-please:

- breaking change (`!` no tipo/escopo ou rodapé `BREAKING CHANGE:`) incrementa `MAJOR`;
- `feat` incrementa `MINOR`;
- `fix` incrementa `PATCH`;
- commits que não representam mudança de comportamento ou correção, como `docs`, `chore`, `ci`, `test`, `refactor`, `build` e `style`, não geram release por si sós.

### Trailers de autoria

- `Co-authored-by: Nome <email>` somente para coautores humanos;
- `Assisted-by: <ferramenta-ou-agente>` para ferramentas e agentes de IA, com valor não vazio.

Ferramentas e agentes de IA nunca devem aparecer em `Co-authored-by`. Exceção: em commits automáticos de release gerados pelo release-please, o GitHub pode adicionar `Co-authored-by: github-actions[bot] <41898282+github-actions[bot]@users.noreply.github.com>`. A validação aceita esse trailer de bot apenas em commits de release reconhecidos; a automação é creditada com `Assisted-by: release-please`.

O template de pull request em `.github/pull_request_template.md` traz o checklist esperado.

---

## Estratégia de release: release-please e Keep a Changelog

O projeto usa o [release-please](https://github.com/googleapis/release-please) como única fonte de versão, changelog, tag e GitHub Release. O `CHANGELOG.md` é mantido automaticamente no formato padrão do release-please, derivado dos Conventional Commits e alinhado aos princípios de [Keep a Changelog](https://keepachangelog.com/), e não deve ser editado à mão. O histórico anterior à adoção do release-please está em `CHANGELOG-ARCHIVE.md`.

A configuração fica em `release-please-config.json` e `.release-please-manifest.json`, com pacote `flowscope`, tag `vX.Y.Z` sem componente e footer de PR `Assisted-by: release-please`.

### Fluxo automatizado

1. O merge de um PR na `main` dispara o workflow `.github/workflows/release-please.yml`.
2. O release-please calcula a próxima versão SemVer e abre ou atualiza um release PR com título Conventional Commits e footer `Assisted-by: release-please`. O PR atualiza `pyproject.toml`, `src/flowscope/__init__.py` (`__version__` e `__release_date__` por anotações do updater generic), `flowscope.spec`, `.release-please-manifest.json` e `CHANGELOG.md`.
3. O mantenedor revisa e faz o merge manual do release PR com Squash and Merge.
4. O release-please cria a tag `vX.Y.Z` e a GitHub Release correspondente.
5. A publicação da GitHub Release dispara o `.github/workflows/release-build.yml`, que também pode ser executado manualmente via `workflow_dispatch` com uma tag `vX.Y.Z`. O workflow valida formato, existência e ancestralidade da tag em `origin/main`, compila os binários em Linux, Windows e macOS com Python 3.12 e anexa os artefatos à release com `gh release upload` (`flowscope-linux`, `flowscope-windows.exe` e `flowscope-macos`).

O workflow `release-please.yml` usa o GitHub App `flowscope-release` no ambiente `release-automation` (variáveis `RELEASE_APP_CLIENT_ID` e `RELEASE_APP_ID`, secret `RELEASE_APP_PRIVATE_KEY`), com token mascarado via `::add-mask::`. Não é usado PAT e contribuidores não precisam de segredos para abrir PRs comuns.

### Regras para contribuidores

- Não altere versão manualmente, não edite `CHANGELOG.md` e não crie tags, branches `release/vX.Y.Z` ou releases manualmente.
- Não faça force-push nem edite manualmente a branch `release-please--*`; o release PR é propriedade da automação.
- Não habilite auto-merge; o merge de qualquer PR, inclusive o release PR, é manual pelo mantenedor.
- O workflow de release não repete o quality gate: a barreira de qualidade são os checks obrigatórios do PR que originou a mudança.

Detalhes das decisões estão em [ADR-004](docs/adrs/ADR-004.md) e [ADR-003](docs/adrs/ADR-003.md).

---

## OpenSpec e documentação

Mudanças de comportamento devem ser registradas e validadas com OpenSpec. As especificações duráveis ficam em `openspec/specs/` e as mudanças em andamento em `openspec/changes/` (arquivadas em `openspec/changes/archive/` após a conclusão):

```bash
openspec validate <change>
openspec validate --specs
```

As specs do projeto são escritas em português e usam "DEVE" como termo normativo; a validação sem `--strict` é suficiente. Documentação de funcionalidades:

- [Painéis da interface](docs/misc/panels.md)
- [Indicadores calculados](docs/misc/indicators.md)
- [Fontes de dados](docs/misc/datasources.md)
- [Persistência local em SQLite](docs/misc/persistence.md)
- [Servidor MCP e subcomandos `nav`](docs/misc/mcp.md)
- [Payloads de LLM](docs/misc/llm-payloads.md)
