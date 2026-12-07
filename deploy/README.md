# Deploy e migrações

O serviço `migrate` roda `alembic upgrade head` antes do backend
(`deploy/compose.production.yml`). As revisões mais novas que a imagem em uso
precisam existir nessa imagem; uma imagem anterior não conhece as revisões
adicionadas depois dela.

## Rollback

Ao voltar para a imagem anterior, o `migrate` dela falha com
`Can't locate revision identified by ...` e o backend não sobe. Antes de
reverter, rode o downgrade com a imagem nova:

```bash
docker compose -f deploy/compose.production.yml run --rm migrate \
  alembic downgrade 0019_comment_likes
```

O downgrade de `0020_activity_event_unique` preserva as publicações e o de
`0021_post_visibility` remove a coluna nova. Para subir a imagem anterior sem
migrar, inicie apenas o serviço do backend, sem a dependência do `migrate`.

## Janela de visibilidade do feed

A restrição de publicações de projeto vale no código novo. Durante um deploy
gradual, pods antigos ainda servem a timeline sem o filtro; conclua a troca de
todos os pods antes de abrir o feed para usuários fora dos projetos.
