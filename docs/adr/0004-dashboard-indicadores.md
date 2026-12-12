# ADR 0004 — Janelas e semântica dos indicadores do Dashboard

- **Status:** aceito
- **Data:** 2026-12-12
- **Relacionado:** issue #143 (Sprint 5 — Dashboard), ticket #126
- **Contexto relacionado:** [ADR 0002](0002-companion-fonte-unica-de-horas.md), [ADR 0003](0003-publicacoes-automaticas.md)

## Contexto

O Dashboard consolida, para o usuário autenticado, números que hoje vivem em
quatro módulos: Boards (quadros, colunas e tarefas), Companion (horas), Badges
(conquistas) e Comunidade (publicações). Cada módulo tem sua própria noção de
tempo e de conclusão, e um indicador só é legível se a janela e a definição
forem as mesmas em todos os lugares.

As decisões abaixo valem para o read model entregue na #126, para a rota e para
a interface que o consomem. Elas não criam dados novos: tudo é consultado das
tabelas existentes.

## Decisão

1. **Read model sem estado.** O Dashboard agrega Boards, Companion, Badges e
   Comunidade em cada leitura. Não tem tabela, migration, escrita, polling nem
   cache compartilhado. A única estrutura persistida é a coluna
   `tasks.completed_at` e os índices de consolidação da migration
   `0022_dashboard_indicators`.
2. **Fuso de negócio.** Toda janela é calculada em `America/Sao_Paulo` e
   convertida para UTC antes do filtro, porque as colunas de instante são UTC.
   As datas expostas continuam em UTC (ou como dia local no gráfico semanal) e
   são formatadas em pt-BR no cliente. Não existe fuso por usuário no modelo.
3. **Semana segunda a domingo.** A janela semanal começa na segunda-feira
   00:00 local e termina na segunda-feira seguinte 00:00 local. Os instantes
   que caem fora desse intervalo ficam de fora do indicador, mesmo que estejam
   na mesma semana UTC.
4. **Mês calendário.** A janela mensal começa no dia 1 às 00:00 local e termina
   no dia 1 do mês seguinte. Não é uma janela móvel de 30 dias.
5. **Horas.** `hours_total_seconds` e `hours_week_seconds` somam
   `duration_seconds` apenas de sessões do Companion encerradas
   (`ended_at IS NOT NULL`) do usuário autenticado. A semana filtra por
   `ended_at`. Sessões ativas e o Ponto legado nunca entram, como o
   [ADR 0002](0002-companion-fonte-unica-de-horas.md) determina.
6. **Projeto ativo.** Quadro acessível que não está concluído. Quadro sem
   tarefas é **projeto ativo**, porque ainda não tem nada concluído.
7. **Projeto concluído.** Quadro acessível com pelo menos uma tarefa e todas
   as tarefas em coluna com status `done`. Quadro vazio nunca é concluído.
8. **Progresso médio.** Média arredondada da razão entre tarefas concluídas e
   total de tarefas de cada **projeto ativo** que tem tarefas. Projetos
   concluídos e vazios ficam fora da média, e cada projeto pesa igual,
   independentemente do número de tarefas.
9. **Tarefa concluída.** Tarefa atribuída ao usuário autenticado que está em
   coluna com status `done`, em quadro acessível. O total usa o status da
   coluna; a semana usa `completed_at`. Tarefa em coluna `done` sem instante de
   conclusão conta no total e não na semana.
10. **Conquista recebida.** Concessão (`user_badges`) do usuário autenticado. A
    janela mensal usa `awarded_at`.
11. **Escopo.** Tarefas, progresso e atividades de projeto vêm só de quadros
    acessíveis ao usuário; superusuário agrega todos os quadros. Horas e
    conquistas são sempre do usuário autenticado, nunca da equipe.
12. **Atividade semanal.** Exatamente sete pontos, de segunda a domingo, com
    zero nos dias sem horas.
13. **Atividade recente.** Une auditoria de tarefas, concessões e publicações
    escritas pelo usuário, ordenada pelo instante decrescente. A descrição é
    montada pelo servidor: nunca expõe o texto técnico cru da auditoria nem o
    conteúdo inteiro da publicação.

## Consequências

- Os indicadores são reproduzíveis: dois carregamentos no mesmo instante
  devolvem os mesmos números, porque não há cache nem estado intermediário.
- Usuário novo vê zeros e sete dias de gráfico, em vez de erro.
- O backfill da `0022_dashboard_indicators` marca `completed_at` de tarefas já
  em coluna `done` com o `updated_at`, então a semana de uma tarefa antiga
  pode não refletir a data real de conclusão. O total continua correto.
- Mudar a janela ou o fuso é mudança de produto e exige novo ADR, porque
  altera números históricos vistos na interface.
- Um fuso por usuário exigiria coluna em `usuarios` e migration; hoje o
  Dashboard é sempre `America/Sao_Paulo`.

## Alternativas rejeitadas

- **Semana em UTC:** cortaria a noite de domingo e a madrugada de segunda no
  horário de Brasília, justamente quando parte do trabalho acontece.
- **Janela móvel de sete ou trinta dias:** não alinha com o calendário que o
  usuário usa para planejar a semana e o mês.
- **Contar projeto ativo só quando há tarefa em andamento:** esconderia
  quadros recém-criados, que são justamente os que o usuário quer acompanhar.
- **Progresso ponderado pelo total de tarefas:** daria mais peso a projetos
  grandes e esconderia projetos pequenos quase prontos.
- **Definir tarefa concluída por `completed_at`:** tarefas antigas sem o
  instante (ou com backfill aproximado) desapareceriam do total.
- **Tabela ou view materializada de indicadores:** custo de escrita e de
  invalidação sem ganho no volume atual.
