# Proposal

## Why

Na sub-aba "Fundamentos" a tabela não permite ordenar as linhas, dificultando comparar ativos por qualquer métrica (dividend yield, P/VP, patrimônio, datas de data-com etc.). Além disso, o duplo clique em uma linha sempre força a sub-aba "Evolução dos Fundamentos", retirando o usuário da sub-aba da "Análise do Ticker" em que ele estava trabalhando (por exemplo, Documentos ou Fluxo Financeiro).

## What Changes

- Permitir ordenar as linhas da tabela de Fundamentos clicando no título de qualquer coluna, alternando entre ordem crescente e decrescente na mesma coluna, com indicador visual da coluna/direção ativa.
- Aplicar a ordenação aos dois painéis sincronizados da tabela (colunas congeladas e roláveis), preservando a seleção do ticker e mantendo a ordenação em recargas/filtros enquanto a sessão estiver aberta.
- Ordenar cada coluna pela natureza do seu conteúdo: valores numéricos formatados numericamente, datas cronologicamente, classificações ordinais pela ordem semântica do domínio e textos sem diferenciar maiúsculas/minúsculas, deixando `N/A` sempre ao final.
- Alterar o duplo clique em uma linha da tabela de Fundamentos para selecionar o ticker e mudar o foco para a aba "Análise do Ticker", preservando a sub-aba que já estava ativa nela em vez de ativar "Evolução dos Fundamentos".
- Não alterar a ordem do CSV copiado pela ação de copiar dados da tabela, que permanece na ordem da watchlist.

## Capabilities

### New Capabilities

- `ordenar-fundamentos`: ordenação das linhas da tabela da sub-aba Fundamentos por clique no título da coluna, com ciclo crescente/decrescente, chaves de ordenação por tipo de coluna, tratamento de `N/A` e preservação da ordenação e da seleção.

### Modified Capabilities

- `gui-interface`: o requisito de duplo clique na tabela de Fundamentos passa a exigir que a aba "Análise do Ticker" seja focada preservando a sub-aba nela já ativa, sem forçar "Evolução dos Fundamentos".

## Impact

- Apresentação: `src/flowscope/presentation/gui/charts/fundamental_table.py` (headings, reordenação dos `Treeview`, indicador visual, guarda de região no duplo clique) e `src/flowscope/presentation/gui/app_tab_actions.py` (navegação do duplo clique).
- Aplicação: novo módulo puro de chaves/ordenação em `src/flowscope/application/fundamental/`, reutilizando a interpretação numérica pt-BR existente.
- Testes: novos testes headless da lógica de ordenação em `tests/test_application`; atualização dos testes de apresentação existentes de Fundamentos e do duplo clique, sem aumentar o orçamento de testes de UI.
- Specs: nova capability `ordenar-fundamentos` e delta em `gui-interface`. Nenhuma alteração de dependências, infraestrutura, persistência de preferências ou exportação CSV.
