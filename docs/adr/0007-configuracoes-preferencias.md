# ADR 0007 — Configurações: preferências tipadas, tema sem piscar e troca de senha

- **Status:** aceito
- **Data:** 2026-12-12
- **Relacionado:** issues #146 (spec) e #135 (estrutura)

## Contexto

A plataforma não tinha **Configuração**: o **tema** era fixo no escuro, não havia como desligar grupos de notificação e a senha podia ser alterada por `PATCH /api/v1/usuarios/me` sem pedir a senha atual e sem limite de tentativas. A Sprint 5 cria a página `/configuracoes` e precisa decidir onde as **preferências** ficam guardadas, como o **tema** chega à primeira renderização e como a troca de senha se protege.

## Decisão

1. **Preferências em colunas tipadas, não em JSON.** Uma tabela própria, `usuario_preferencias`, em relação um para um com a conta: `user_id` com restrição de unicidade e FK `ON DELETE CASCADE`, `tema` com `CheckConstraint` para `light`, `dark` e `system`, os booleanos `notificar_interacoes`, `notificar_badges` e `notificar_tarefas` com padrão ligado, e timestamps. O projeto não tinha nenhuma coluna JSON; um campo JSON perderia validação no banco e quebraria o padrão de enum com `CheckConstraint`.
2. **A ausência de linha significa preferências padrão.** O registro do usuário não cria linha e a leitura devolve os padrões (tema escuro, notificações ligadas) sem gravar nada. A escrita cria ou substitui a linha inteira e é idempotente; repetir a mesma escrita não duplica registro.
3. **O tema é aplicado antes do primeiro desenho.** A preferência é lida na sessão do servidor e injetada no documento, sem `localStorage` e sem cookie de tema. `light` aplica a paleta clara, `dark` mantém a paleta atual e `system` não força classe: a consulta de mídia `prefers-color-scheme` decide, sem JavaScript.
4. **Troca de senha em contrato dedicado.** `PUT /api/v1/usuarios/me/senha` exige a senha atual, verificada pelo mesmo mecanismo de hash do login, recusa a nova senha fora do tamanho mínimo ou igual à atual e tem limite de tentativas por usuário. Os tokens existentes continuam válidos até expirarem — o JWT é stateless e dura sete dias —, e a página avisa que outras sessões, inclusive a do Companion, seguem ativas.

## Consequências

- A geração de notificações consulta os três booleanos: desligar um grupo impede novas notificações dele e não apaga as existentes.
- Quem lê preferências trata a ausência de linha como padrão; criar linha na leitura deixaria de respeitar a semântica "nunca salvou".
- A migração não faz backfill: contas existentes continuam lendo os padrões.
- Um novo campo de preferência exige coluna e restrição novas em migração, em vez de mudar o formato de um JSON.
- A troca de senha não encerra sessões; encerrar exigiria revogação de tokens, que a plataforma não tem.

## Alternativas rejeitadas

- **Um campo JSON com todas as preferências:** sem validação no banco, sem precedente no projeto e com risco de drift entre SQLite e PostgreSQL no `alembic check`.
- **Tema em cookie ou `localStorage`:** não vale entre navegadores e provoca piscar de cor no primeiro desenho.
- **Criar a linha de preferências no registro:** escrita inútil para quem nunca altera nada e perda da semântica "ausência de linha = padrão".
- **Reaproveitar `PATCH /usuarios/me` para trocar a senha:** aceita a troca sem a senha atual e sem limite de tentativas.
