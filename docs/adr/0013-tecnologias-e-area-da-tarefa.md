# ADR 0013 — Área e Tecnologias da Tarefa

- **Status:** aceito
- **Data:** 2026-12-14
- **Relacionado:** issue #167, ticket #168

## Contexto

A **Tarefa** não registrava que tipo de trabalho é nem quais tecnologias usa, o que impedia classificar o trabalho, filtrar o **Quadro** e dar base para conquistas futuras por tecnologia. O catálogo de áreas de interesse já existia em Leads, mas não estava ligado à **Tarefa**; não havia catálogo de tecnologias.

## Decisão

1. **Área reutiliza o catálogo existente.** `tasks.area_id` é opcional, com chave estrangeira `RESTRICT` para `interest_areas.id`. Não há cópia do catálogo de áreas nem campo de texto livre; a **Área** é única por **Tarefa** e sai na leitura como identificador e nome.
2. **Catálogo próprio de Tecnologias normalizado.** `technologies` tem identificador estável (UUID v5 determinístico para o seed), nome, nome normalizado único, status `pending`/`approved`/`merged`, referência de mesclagem `merged_into_id` sem auto-mesclagem, auditoria de revisão (`reviewed_by_id`, `reviewed_at`) e timestamps. A migration semeia tecnologias comuns já aprovadas para o formulário funcionar no primeiro uso. A aprovação e a mesclagem administrativas seguem o padrão dos catálogos de Leads em ticket próprio.
3. **Relação N:N em tabela própria.** `task_technologies` liga **Tarefa** e **Tecnologia** com unicidade por par (chave primária composta), exclusão em cascata ao apagar a **Tarefa**, `RESTRICT` ao apagar a **Tecnologia** e índices por `task_id` e por `technology_id`. A migration `0033_tecnologias_da_tarefa` encadeia após `0032_ultima_movimentacao` com downgrade simétrico.
4. **Contrato da Tarefa.** Criação e atualização aceitam `area_id` e `technology_ids` opcionais, com duplicatas deduplicadas e limite de 10 tecnologias; área inexistente ou inativa e tecnologia inexistente ou não aprovada são recusadas com erro de validação. No `PATCH`, campo omitido preserva, lista vazia limpa as tecnologias e `area_id` nulo limpa a **Área**. `viewer` lê e não altera; `member+` edita, como nos demais campos, com auditoria e atividade registradas. O **Quadro** e o detalhe expõem `area` (`id` e `nome`) e `technologies` (`id` e `nome`). O catálogo tem busca autenticada por nome normalizado retornando apenas tecnologias aprovadas.
5. **Prontidão para medalhas por tecnologia.** O identificador estável da **Tecnologia** e o índice por `technology_id` permitem que uma conquista futura conte tarefas concluídas (coluna `done` e `completed_at`) ou some `duration_seconds` das sessões do Companion dessas tarefas fazendo join com `task_technologies`, sem depender de texto livre. Nenhum código de medalha entra nesta fatia.

## Consequências

- A classificação usa identificadores estáveis em vez de texto, então renomear uma **Tecnologia** não quebra filtros nem conquistas futuras.
- O formulário precisa do catálogo de áreas existente e da busca de tecnologias pelo BFF, mas não altera as rotas públicas de Leads.
- A **Tarefa** continua sem classificação obrigatória: **Área** e **Tecnologias** vazias são válidas e o chip do cartão fica oculto.
- Se o acoplamento com `interest_areas` de Leads incomodar, a área pode migrar para um catálogo compartilhado sem mudar o contrato da **Tarefa**, que já fala em identificador e nome.

## Alternativas rejeitadas

- **Tecnologias como texto livre:** duplicaria nomes, impediria busca normalizada e deixaria conquistas futuras dependentes de texto.
- **Duplicar o catálogo de áreas em Boards:** criaria duas taxonomias divergentes; reutilizar o catálogo de áreas de interesse evita isso.
- **Tecnologias como coluna JSON na Tarefa:** dificultaria a unicidade por par, o índice por tecnologia e a consulta futura de medalhas por horas ou tarefas concluídas.
- **Limitar a uma tecnologia por Tarefa:** não representa tarefas que misturam, por exemplo, Spring e PostgreSQL.
