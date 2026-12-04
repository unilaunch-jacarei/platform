# ADR 0001 — Contagem de horas entre Ponto e Companion

- **Status:** substituído por [ADR 0002](0002-companion-fonte-unica-de-horas.md)
- **Data:** 2026-12-04
- **Contexto relacionado:** [ARCHITECTURE.md](../ARCHITECTURE.md#responsabilidades-dos-domínios)

## Contexto

Existem duas fontes de tempo na plataforma:

| Fonte | Tabela | Granularidade | Ciclo de vida |
| --- | --- | --- | --- |
| Ponto | `time_entries` | projeto (`board_id`) | aberto até encerramento explícito |
| Companion | `work_sessions` | tarefa (`task_id`) | heartbeat, encerra por inatividade ou `stop` |

Os dois fluxos são independentes e **podem ficar ativos ao mesmo tempo para o mesmo usuário**. Ponto registra horas por projeto; Companion registra horas por tarefa. Somar as duas fontes diretamente conta o mesmo período duas vezes — em relatórios, dashboards e critérios automáticos de conquistas.

Hoje nenhuma superfície soma as duas fontes: o total de Ponto agrega apenas `time_entries` e o de Companion apenas `work_sessions`. O risco é latente e cresce quando relatórios e Badges automáticos forem implementados.

## Decisão

1. **Nunca somar as fontes.** Nenhum endpoint, tela ou relatório expõe `ponto + companion` como um único total. Cada superfície declara de qual fonte o número vem.
2. **Horas de projeto/faturamento usam Ponto.** Horas por tarefa/produtividade usam Companion. Um mesmo período pode aparecer nas duas visões, mas com rótulos diferentes e sem agregação conjunta.
3. **Conquistas automáticas escolhem uma fonte por critério.** Um critério de tempo declara explicitamente `ponto` ou `companion`; não existe critério "soma".
4. **Alvo futuro:** um read model `work_intervals` — união dos intervalos por usuário/board com merge de sobreposição. Dentro de um intervalo sobreposto, o Companion mantém a atribuição de tarefa e o Ponto preenche as lacunas sem tarefa. Relatórios e Badges passam a ler esse read model.
5. Se a complexidade crescer, evoluir para um **ledger único** (`time_entries` com `task_id` nullable e `source`), preservando as regras de ciclo de vida de cada fluxo.

## Consequências

- Relatórios e dashboards precisam rotular a fonte ("horas de projeto" vs. "horas em tarefa").
- Testes devem impedir a criação de totais combinados (ex.: garantir que os endpoints de listagem somem apenas a própria tabela).
- Badges existentes (concessão manual) permanecem inalterados até a implementação de critérios automáticos.
- Novas telas que precisem de "horas trabalhadas" devem consumir `work_intervals` quando ele existir, e não somar as duas APIs.

## Alternativas rejeitadas

- **Somar as fontes:** dupla contagem silenciosa, especialmente em períodos em que o usuário mantém Ponto e Companion ativos.
- **Proibir Ponto e Companion simultâneos:** quebra os dois fluxos, que têm propósitos diferentes (faturamento por projeto vs. acompanhamento por tarefa).
- **Escolher uma única fonte para tudo:** perde a atribuição por tarefa (Companion) ou a visão por projeto (Ponto).
