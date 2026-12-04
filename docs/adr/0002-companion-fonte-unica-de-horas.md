# ADR 0002 — Companion como fonte única de horas trabalhadas

- **Status:** aceito
- **Data:** 2026-12-04
- **Substitui:** [ADR 0001](0001-contagem-de-horas.md)

## Contexto

O ADR 0001 previa duas fontes de tempo: o Ponto (web, por projeto) e o Companion (por tarefa), com a recomendação de nunca somá-las. Na prática:

- a marcação de ponto pelo navegador foi **removida da interface** — o usuário não inicia nem encerra mais horas pelo web;
- a contabilização passa a acontecer **exclusivamente pelo Companion**, que já registra início, heartbeat e encerramento por tarefa, com duração calculada no servidor;
- não há dados de Ponto em produção, então não é necessária migração de histórico.

Isso elimina a ambiguidade de "qual fonte conta": o Companion é a única fonte.

## Decisão

1. **O Companion é a fonte única de horas trabalhadas.** Sessões encerradas (`ended_at != null`) têm `duration_seconds` calculado no servidor e são a base de qualquer total.
2. **Consolidação por usuário e projeto.** O total é a soma de `duration_seconds` das sessões encerradas, agrupada por `board_id`, exposta em `GET /api/v1/companion/hours`. Sessões ativas não entram no acumulado.
3. **Visão do projeto para owner/admin.** `GET /api/v1/companion/boards/{board_id}/hours` devolve o total por membro e o total do projeto. Member, viewer e não membros recebem 403.
4. **O web é somente leitura.** O dashboard exibe os totais consolidados (próprios e, para owner/admin, da equipe); não há ação de iniciar/encerrar horas.
5. **O domínio Ponto fica legado.** Endpoints e tabela continuam no backend por compatibilidade, mas sem uso pela interface e sem novas features. Uma limpeza futura pode removê-los.
6. **Sem total combinado.** Nenhuma superfície soma `time_entries` + `work_sessions`; só `work_sessions` alimenta relatórios e conquistas.

## Consequências

- O índice `ix_work_sessions_user_board_ended` cobre a agregação por usuário/quadro.
- Badges e relatórios que dependam de horas usam o endpoint do Companion ou consultam `work_sessions` diretamente.
- A UI web não consegue mais gerar horas; quem não usa o Companion não acumula horas.
- O ADR 0001 deixa de valer como decisão vigente.

## Alternativas rejeitadas

- **Manter as duas fontes e resolver sobreposição:** sem dados de Ponto em produção e sem UI, não há ganho; só complexidade.
- **Migrar o Ponto para um ledger unificado:** desnecessário no curto prazo; o Companion já é o ledger.
- **Expor a visão do projeto para qualquer membro:** o total por pessoa é informação de gestão; fica restrito a owner/admin.
