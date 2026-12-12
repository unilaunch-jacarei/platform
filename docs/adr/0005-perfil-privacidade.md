# ADR 0005 — Privacidade do Perfil

- **Status:** aceito
- **Data:** 2026-12-12

## Contexto

A Sprint 5 introduz o **Perfil** em `/perfil` e os **dados acadêmicos** na conta. Horas trabalhadas já existiam no Companion, com uma regra de privacidade: o total por pessoa é informação de gestão, visível só a owner/admin do quadro (ADR 0002). Faltava decidir quem vê o Perfil, quais dados ele expõe e como o e-mail se comporta na edição.

## Decisão

1. **O Perfil é somente do usuário autenticado.** Não existe rota com identificador de usuário nem Perfil de terceiros. `GET /api/v1/usuarios/me/perfil` e `PATCH /api/v1/usuarios/me/perfil` resolvem o usuário pela sessão e nunca aceitam outro identificador.
2. **Horas e dados acadêmicos não são expostos a terceiros.** O Perfil devolve apenas nome, e-mail, curso com identificador e nome, semestre, bio e datas. Horas continuam restritas ao próprio usuário no resumo e no histórico, e a visão por membro segue sendo de owner/admin no quadro, como no ADR 0002.
3. **O e-mail é somente leitura no Perfil.** `PATCH /api/v1/usuarios/me/perfil` aceita somente nome, curso, semestre e bio; campos desconhecidos são recusados. Troca de e-mail, senha e permissões pertencem às Configurações ou ao fluxo de autenticação, não ao Perfil.
4. **A identidade exibida reutiliza o ADR 0003.** O contrato devolve nome e e-mail crus; a interface aplica a mesma regra de nome aparado, fallback de e-mail e inicial da **imagem de perfil**. Nenhuma quarta regra de identidade é criada.
5. **O curso vem do catálogo aprovado.** O Perfil referencia `academic_courses` e recusa curso inexistente ou não aprovado, sem criar curso novo pela rota do Perfil. O semestre aceita 1 a 12 e a bio até 500 caracteres, com os mesmos limites no banco.
6. **Sem backfill e sem Perfil público.** A migration é opcional e simétrica; contas antigas continuam válidas com os campos vazios.

## Consequências

- A leitura e a atualização do Perfil são autenticadas e isoladas por sessão; testes de rota cobrem 401 e isolamento entre usuários.
- Curso e semestre inválidos retornam erro de validação claro, sem gravar estado parcial.
- O Perfil não se torna superfície de gestão: horas de terceiros continuam no quadro, com owner/admin.
- A inclusão futura de Perfil de terceiros exige reabrir este ADR e o ADR 0002.

## Alternativas rejeitadas

- **Perfil público com identificador na rota:** exporia dados acadêmicos e horas sem necessidade de produto e contrariaria o ADR 0002.
- **Permitir trocar e-mail pelo Perfil:** mistura identidade com configuração de conta e reabre o fluxo de verificação de e-mail fora das Configurações.
- **Curso como texto livre:** duplicaria nomes e divergiria do catálogo aprovado usado na captação.
- **Validar limites só na API:** deixaria o banco aceitar dados inválidos vindos de scripts ou migrações futuras.
