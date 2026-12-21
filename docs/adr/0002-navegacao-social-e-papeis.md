# ADR 0002 — Navegação social, papéis e contratação de projetos

- **Status:** aceito
- **Data:** 2026-12-21
- **Contexto relacionado:** [GLOSSARY.md](../../GLOSSARY.md), [ADR 0001](0001-contagem-de-horas.md), [ARCHITECTURE.md](../ARCHITECTURE.md)

## Contexto

O frontend autenticado era um Kanban com duas abas globais (`Kanban`, `Acompanhamento`), sem comunidade, sem papéis de conta e sem fluxo de lançamento/contratação. O produto precisa passar a ser uma comunidade viva de construção de software, com navegação implícita guiada por entidades (Projeto, Tarefa, Pessoa), papéis claros (**Desenvolvedor**, **Cliente**, **Gerente**) e presença ao vivo — sem abrir mão do BFF zero-trust do SvelteKit, do caráter privado do **Companion** e da regra de que **Ponto e Companion nunca são somados** (ADR 0001).

## Decisão

1. **Shell de 3 zonas no desktop** (`+layout.svelte`), saindo da topbar com abas:
   - **Esquerda**: rail pessoal (mini-card com presença/Ponto, destinos **Início**, **Currículo Vivo**, **Meus projetos**, **Oportunidades**, lista direta dos **Projetos**).
   - **Centro**: em `/` o **Feed de Atividade**; nas demais rotas o contexto da entidade clicada.
   - **Direita**: painel contextual — **Ativos agora** no Início; **Time do projeto** e pulso no Projeto.
   - **Mobile**: barra inferior mínima (Início, Oportunidades, Perfil; dentro do Projeto: Quadro e Métricas) e drawer de Tarefa como bottom sheet.
2. **Rotas e idioma**:
   - `/` — **Atividade** (sinais reais dos Projetos: entregas, movimentações e Ponto).
   - `/projetos/{id}` — Projeto; abre em **Quadro** para Gerente/Desenvolvedor e em **Métricas** para Cliente.
   - `/projetos/{id}/quadro` e `/projetos/{id}/metricas` — as duas únicas seções do **Projeto**.
   - `/perfil` — **Currículo Vivo**; para Gerente inclui **"Meus projetos lançados"** com resumo consolidado.
   - `/oportunidades` — vitrine de **Vagas** em **Contratação** (cards com Constraints; candidatura).
   - `/auditoria/evidencias` — **Moderador** apenas.
   - `/acompanhamento` — rota legada; redireciona para `/projetos/{id}/metricas`.
   - **Tarefa** abre em **drawer** na página do Quadro, nunca em página própria.
3. **Papéis**: existe **papel de conta** (`desenvolvedor` | `cliente` | `gerente`) no usuário, distinto do **papel por Projeto** (`owner`/`admin`/`member`/`viewer`). O papel de conta governa o que a pessoa faz na plataforma; o papel por Projeto governa o que ela faz dentro daquele Projeto (um Gerente pode ser Desenvolvedor em outro Projeto).
4. **Lançamento e Contratação**: um **Gerente** lança um **Projeto** que nasce em **Estado do Projeto** `contratando` (**Contratação**) com **Vagas** (quantidade de pessoas, pagamento por hora, **desafio**, prazo) e **Constraints** (ex.: dedicação exclusiva de x h/dia; horário fixo y nos dias z a b). Desenvolvedores se candidatam; o Gerente seleciona candidatos e forma o time. O modelo (Vaga, Constraint, Candidatura) e o fluxo de tela entram já nesta entrega, com mudança de backend.
5. **Conexões**: grafo social **assimétrico** (estilo Bluesky): qualquer membro segue outro sem aprovação; colegas de Projeto são conexões naturais. Persistência real nesta entrega.
6. **Presença**: **Presença** própria ao vivo derivada de dados reais (Ponto ativo + rota; Companion na descrição quando houver Ponto) com seletor **Online / Focado / Invisível** persistido localmente; **Ativos agora** lista Conexões com estados neutros até existir o endpoint de presença de terceiros.
7. **Evidências**: **nunca visíveis na interface comum** a membros ou Cliente — são referência de **Auditoria** acessível somente ao **Moderador** em `/auditoria/evidencias`. Métricas exibem apenas o **tempo do Companion por tarefa** (sem imagem), rotulado separadamente do Ponto.
8. **Tema**: **Dark Mode neutro** (superfícies grafite/ardósia, bordas finas, roxo UniLaunch como acento cirúrgico) como padrão, com **toggle funcional para Light Mode** no rodapé do rail e no menu mobile (persistido em `localStorage`); telas públicas (`/login`, `/cadastro`, `/captura-lead`, recuperação de senha) ficam fora deste escopo. Cores vivem em **tokens em camadas** em `_themes.css` (primitivas → semânticas → tema), sem hex solto em componentes; teste de lint garante a regra.

## Alternativas rejeitadas

- **Manter as abas globais** `Kanban`/`Acompanhamento`: cara de projeto acadêmico; a navegação passa a ser guiada por entidade.
- **Papel único do usuário** sem papel por Projeto: um Gerente nunca poderia atuar como Desenvolvedor.
- **Backend inalterado**: contratação, conexões e presença de terceiros não teriam onde persistir; a decisão de produto exigiu incluir o backend destes fluxos.
- **Exibir as Evidências ao Cliente**: contradiz o caráter de auditoria; o Cliente acompanha progresso e tempo por tarefa sem imagens.
- **Rota `/acompanhamento` como área da UI**: "Evidências" é o termo único e a rota vira apenas redirecionamento.

## Consequências

- O backend ganha os domínios de **papel de conta**, **Contratação** (Vaga, Constraint, Candidatura) e **Conexão**; o endpoint de capturas deixa de atender a UI comum e passa a atender o **Moderador**.
- `docs/COMPANION.md` precisa ser corrigido: as capturas deixam de ser um "painel do cliente" e passam a ser **Auditoria** do Moderador.
- `GLOSSARY.md` é a linguagem ubíqua: "Kanban" e "Acompanhamento" ficam em _Avoid_; "Projeto" tem só **Quadro** e **Métricas**.
- Teste de lint de tokens impede hex solto em componentes; a paleta fica num único lugar.
