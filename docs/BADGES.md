# Conquistas (Badges)

As conquistas são certificados: cada concessão gera uma instância **assinada** para um usuário, com autoria, justificativa e data.

## Formas de concessão

| Tipo | Quem cria | Como é concedida | Justificativa |
| --- | --- | --- | --- |
| `automatic` | Moderador (superusuário) | Critério mensurável (ex.: `hours_worked >= 200`) | Não aceita |
| `merit` | Moderador (global) ou owner/admin do projeto (quando `board_id` é informado) | Manual, com seleção do usuário | Obrigatória |

A avaliação automática dos critérios ainda não roda em background; o modelo e a assinatura já estão prontos para receber essa rotina.

## Escopo

- **Global** (`badges.board_id = null`): catálogo da plataforma. Criação, edição, remoção e concessão restritas ao **superusuário**.
- **De projeto** (`badges.board_id = <board>`): criada e gerenciada pelo **owner/admin** do quadro. O beneficiário precisa ser **membro do projeto**.
- Nome é único por escopo: dois projetos podem ter uma badge "MVP", mas não duas com o mesmo nome no mesmo projeto (nem duas globais).

## Fluxo de mérito

1. O gestor escolhe a badge do catálogo (global ou do seu projeto).
2. Seleciona o usuário.
3. Informa a justificativa (até 1000 caracteres).
4. O servidor grava `awarded_by_id` (responsável), `justification` e `awarded_at`, e assina o certificado.

Permissões:

```text
badge global  -> apenas superusuário concede
badge projeto -> owner/admin do quadro concede; alvo precisa ser membro
```

## Assinatura e verificação

- Algoritmo: **Ed25519**. A chave privada fica em `BADGE_SIGNING_KEY` (base64 de 32 bytes).
- O payload canônico (JSON com chaves ordenadas) amarra:
  `award_id`, `user_id`, `badge_id`, `board_id`, `grant_type`, `awarded_at`, `awarded_by_id`, `justification`, `version`.
- A assinatura é armazenada em `user_badges.signature`, junto de `signature_algorithm` e `signature_key_id` (hash curto da chave pública).
- Qualquer alteração no registro (ex.: justificativa) invalida a assinatura.

Endpoints:

```text
GET /api/v1/badges/public-key                      # algoritmo, key_id e chave pública
GET /api/v1/badges/concessoes/{award_id}/certificado
                                                   # payload, assinatura, chave e `valid`
```

A consulta ao certificado é permitida ao próprio usuário, ao superusuário e ao owner/admin do projeto da badge. A verificação também pode ser feita fora da API com a chave pública e o payload retornados.

## Rotação de chave

O `key_id` acompanha cada certificado. Hoje há **uma única chave ativa**: ao trocar `BADGE_SIGNING_KEY`, os certificados antigos passam a retornar `valid: false` no endpoint atual. Guarde a chave pública anterior e o `key_id` para verificação externa antes de rotacionar.

Concessões anteriores à assinatura (sem `signature`) retornam `valid: false`; novas concessões são sempre assinadas.

## Configuração

```env
# base64 de 32 bytes; gere com: openssl rand -base64 32
BADGE_SIGNING_KEY=...
```

Staging e produção rejeitam a chave de desenvolvimento padrão.
