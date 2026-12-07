# Documentação de domínio

Este repositório tem um único contexto, com `GLOSSARY.md` e `docs/adr/` na raiz.

## Antes de explorar, leia

- `GLOSSARY.md`, para o termo que nomeia cada conceito.
- Os ADRs em `docs/adr/` que tocam a área em que você vai trabalhar.

Quando um arquivo não existir, siga sem ele. O `/domain-modeling` cria o `GLOSSARY.md` quando o primeiro termo é resolvido, e um ADR novo quando uma decisão pede um. Durante o refinamento, esses arquivos vão para a branch da issue, como "A branch da issue" em `refinement-flow.md` descreve.

## Use o vocabulário do glossário

Quando sua saída nomear um conceito de domínio (título de issue, proposta de refactor, hipótese ou nome de teste), use o termo que o `GLOSSARY.md` define e deixe de fora os sinônimos das suas linhas `_Avoid_`. Um conceito que falta no glossário quer dizer que você inventou uma palavra que o projeto não usa, ou que o glossário tem uma lacuna para levar ao `/domain-modeling`.

## Sinalize conflitos com ADRs

Quando sua saída contradiz um ADR, diga isso e dê o motivo para reabri-lo: "Contradiz o ADR 0002 (Companion como fonte única de horas), mas vale reabrir porque…"
