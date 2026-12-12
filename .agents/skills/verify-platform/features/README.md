# Mapa de verificação do Platform

Este diretório é a fonte mantida para provar o comportamento visível ao usuário do web app do Platform. Leia o índice, suba a instância com o `launch.sh` e use o arquivo da feature como receita.

## Precondições de linha de base

- Rode tudo da raiz do repositório, no commit que será provado.
- `bash .agents/skills/verify-platform/helpers/launch.sh <id>` sobe backend, frontend e Chromium com banco vazio.
- `bash .agents/skills/verify-platform/helpers/doctor.sh` precisa responder `GO` antes de dirigir.
- A conta de teste é criada pela jornada de cadastro, com e-mail único (`verify+<id>@example.com`), e vive só no SQLite descartável.
- Nunca dirija uma instância que esta execução não subiu. Se `launch.sh` recusar a porta, rode `stop.sh` em vez de reutilizar o processo.

## Convenções para dirigir

- Comece cada receita do estado de linha de base, salvo indicação em contrário.
- Prefira `id` de formulário, rótulos acessíveis e texto exato de botão a posição no DOM.
- Trate cada comando como literal. Não troque nomes de campo nem textos de botão.
- Nos arquivos de feature, `drive.ts` é abreviação de `bun .agents/skills/verify-platform/helpers/drive.ts`; ele reconecta à mesma aba a cada comando, então a sessão persiste.
- O app exige sessão para `/`, `/comunidade`, `/conquistas` e `/acompanhamento`; sem cookie, essas rotas redirecionam para `/login`.

## Prova e relato de falha

- Capture a ação e o estado resultante, não só a tela final.
- A prova de UI é um `snapshot` antes da ação e um `shot` depois, com a identidade do app visível.
- Toda mutação precisa de uma segunda visão de leitura: recarregar `/comunidade`, voltar para `/` ou abrir `/conquistas`.
- Registre o id da feature e a rota usada em cada artefato.
- Uma pré-condição ausente é falha da jornada, não motivo para enfraquecer a receita; registre o motivo em `Gotchas`.
- Um caminho não alcançado não pode ser relatado como verificado por outro caminho.

## Contrato de cada arquivo de feature

H1 com o nome da jornada e um parágrafo do comportamento visível. Depois, exatamente quatro H2 nesta ordem: `Sub-features`, `How to get to it (user POV)`, `Driving it with drive.ts` e `Gotchas`. Fora do mapa ficam detalhes de implementação: só caminhos de usuário, identificadores estáveis, estado necessário, comandos e prova observável.

## Features

- [Cadastro](./cadastro.md) cobre a criação de conta com login automático e a conta repetida.
- [Login e logout](./login.md) cobre autenticação, sessão lembrada e saída.
- [Comunidade](./comunidade.md) cobre publicar, ver no feed, curtir e filtrar.
- [Conquistas](./conquistas.md) cobre a coleção vazia, os marcos disponíveis e o certificado.
- [Captura de lead](./captura-lead.md) cobre o formulário público `Fale com a UniLaunch` e a confirmação de envio.
