<p align="center">
  <img src="docs/assets/Logo primária.png" alt="Platform" width="full" />
</p>

<h1 align="center">Platform</h1>

<p align="center">
  <strong>Experiência real para quem ainda não teve a primeira oportunidade.</strong>
</p>

<p align="center">
  <a href="https://github.com/unilaunch-jacarei/platform/stargazers"><img src="https://img.shields.io/github/stars/unilaunch-jacarei/platform?style=flat-square" alt="GitHub stars" /></a>
  <a href="https://github.com/unilaunch-jacarei/platform/issues"><img src="https://img.shields.io/github/issues/unilaunch-jacarei/platform?style=flat-square" alt="GitHub issues" /></a>
  <img src="https://img.shields.io/badge/backend-FastAPI%20%2F%20Python-009688?style=flat-square&logo=fastapi" alt="FastAPI" />
  <img src="https://img.shields.io/badge/frontend-SvelteKit-ff3e00?style=flat-square&logo=svelte" alt="SvelteKit" />
  <img src="https://img.shields.io/badge/database-PostgreSQL-336791?style=flat-square&logo=postgresql" alt="PostgreSQL" />
  <img src="https://img.shields.io/badge/license-Source--Available%20Non--Commercial-blue?style=flat-square" alt="Source-Available Non-Commercial" />
</p>

<p align="center">
  <a href="#o-paradoxo-do-desenvolvedor-júnior">O problema</a> ·
  <a href="#como-funciona">Como funciona</a> ·
  <a href="#por-que-patrocinar">Patrocínio</a> ·
  <a href="docs/">Documentação técnica</a>
</p>

## O paradoxo do desenvolvedor júnior

O mercado de tecnologia exige experiência para contratar, mas não contrata para dar experiência. Ao mesmo tempo, milhares de estudantes precisam comprovar horas de estágio obrigatório para se formar.

Para quem trabalha em outra área durante o dia para sustentar a família, estagiar pode ser inviável. O sistema acadêmico e o mercado acabam fechando as portas para essas pessoas.

**Nós decidimos construir a nossa própria porta.**

## O que é o UniLaunch Platform?

O UniLaunch Platform é o motor do nosso movimento estudantil, nascido na [Fatec Jacareí](https://fatecjacarei.cps.sp.gov.br/). Criamos um ecossistema em que estudantes ganham sua primeira experiência profissional real construindo e mantendo software para ONGs, causas sociais e pequenos projetos locais.

Não é bootcamp. Não é um projeto de lista de tarefas. É engenharia de software aplicada ao mundo real.

## Como funciona

### Voluntariado de impacto

O estudante entra na plataforma e escolhe tasks em projetos sociais reais que precisam de apoio técnico.

### Currículo vivo

Cada pull request aprovado e task concluída gera horas e proficiência contabilizadas. O estudante constrói um portfólio baseado em evidências reais: colaboração, prazos, qualidade e valor entregue.

### Estágio validado

A plataforma gera relatórios com assinaturas e evidências das tasks concluídas, permitindo que a carga horária seja apresentada à instituição de ensino para abatimento do estágio obrigatório, conforme as regras aplicáveis.

### Editais B2B e contratação

Quando o UniLaunch fecha projetos B2B, abrimos editais internos. Os critérios são baseados no histórico real da plataforma: por exemplo, experiência em backend Java ou número de tasks concluídas com Spring.

Quem provou sua capacidade em projetos sociais passa a ter acesso a oportunidades remuneradas — e clientes podem descobrir talentos júnior já preparados para trabalhar em equipe.

### Platform Companion

Para quem desenvolve, criamos o **Platform Companion**: um aplicativo desktop leve em **Rust/Tauri**, com a mesma conta do Platform. Ele lista os projetos do desenvolvedor e apenas as tarefas atribuídas a ele que estão em andamento, inicia um cronômetro contabilizado pelo servidor e envia capturas periódicas da tela enquanto o trabalho acontece.

As evidências nunca aparecem na interface comum: são referência de auditoria, acessíveis somente ao Moderador em `/auditoria/evidencias`, e o cliente/projeto acompanha apenas o tempo do Companion por tarefa. As capturas são criptografadas em repouso e nunca ficam públicas.

Saiba mais em [docs/COMPANION.md](docs/COMPANION.md).

## Engenharia de sobrevivência

Somos um projeto sem fins lucrativos e sem financiamento de risco. Para nós, alta performance não é luxo: é condição de existência.

Por isso construímos o UniLaunch Platform com **Python (FastAPI) no backend** e **SvelteKit no frontend**. A arquitetura enxuta reduz o custo da infraestrutura e permite que mais recursos sejam direcionados aos estudantes e às organizações atendidas.

Nosso objetivo técnico é provar que arquitetura inteligente e software eficiente também podem ser ferramentas de transformação social.

## Por que patrocinar?

O código é eficiente, mas manter a operação viva exige recursos. O patrocínio será direcionado para:

- **Infraestrutura cloud e domínios:** VPSs, bancos gerenciados e domínios do Platform e das ONGs hospedadas gratuitamente.
- **Regularização e burocracia:** custos contábeis e jurídicos para manter o projeto oficializado e validado junto às instituições de ensino.
- **Expansão da plataforma:** suporte a novos estudantes e expansão para outras universidades além da Fatec.

## Níveis de patrocínio

| Tier                | Valor mensal | Impacto e reconhecimento                                                                                         |
| ------------------- | -----------: | ---------------------------------------------------------------------------------------------------------------- |
| 🥉 **Seed**         |    **R$ 15** | Ajuda a manter a infraestrutura enxuta. Nome no arquivo `SPONSORS.md`.                                           |
| 🥈 **Commit**       |    **R$ 50** | Ajuda a manter aplicações sociais no ar. Acesso ao canal exclusivo do Discord para acompanhar o desenvolvimento. |
| 🥇 **Tech Partner** |   **R$ 150** | Nome ou logo na página principal como parceiro do projeto.                                                       |
| 🚀 **Corporate**    |  **R$ 500+** | Destaque máximo e possibilidade de conexão com talentos validados para oportunidades júnior.                     |

> Página de patrocínio: **[GitHub Sponsors — configurar no perfil da organização](https://github.com/sponsors/unilaunch-jacarei)**

## Colaboradores

Conheça as pessoas que constroem o UniLaunch. Os links abaixo são mantidos pelos próprios colaboradores:

| Colaborador                    | Papel                       | LinkedIn                                                                                            |
| ------------------------------ | --------------------------- | --------------------------------------------------------------------------------------------------- |
| Otávio Abreu dos Santos Silva  | CEO & Founder               | [linkedin.com/in/o-abreu](https://www.linkedin.com/in/o-abreu/)                                     |
| Luis Eduardo da Silva Moraes   | Founder & Developer         | [linkedin.com/in/eduardo-moraes-339699285](https://www.linkedin.com/in/eduardo-moraes-339699285/)   |
| Aliceu Donizete Fontana Junior | Product Owner               | [linkedin.com/in/aliceujunior](https://www.linkedin.com/in/aliceujunior/)                           |
| Murilo Gomes                   | Developer & User Researcher | [linkedin.com/in/muril0gomes](https://www.linkedin.com/in/muril0gomes/)                             |
| Larissa Candido                | Design & Developer          | [linkedin.com/in/larissa-candido-70b199298](https://www.linkedin.com/in/larissa-candido-70b199298/) |
| Lucas Roberto                  | Developer & Designer        | [linkedin.com/in/lucasrmc](https://www.linkedin.com/in/lucasrmc/)                                   |
| Barbara Campos                 | Brand Manager               | [linkedin.com/in/barbaraocampos](https://www.linkedin.com/in/barbaraocampos/)                       |

Quer colaborar? Abra uma issue, participe das discussões ou entre em contato pelo canal oficial do projeto.

## Contato e comunidade

- GitHub: [UniLaunch Platform](https://github.com/unilaunch-jacarei/platform)
- Issues: [propor uma ideia ou reportar um problema](https://github.com/unilaunch-jacarei/platform/issues)
- Discussões: [participar da comunidade](https://github.com/unilaunch-jacarei/platform/discussions)
- E-mail: [unilaunchorg@gmail.com](mailto:unilaunchorg@gmail.com)
- Discord: [venha conversar conosco](https://discord.gg/z3gduq7uyr)

## Documentação técnica

- [Como executar localmente](docs/DEVELOPMENT.md)
- [Arquitetura e fluxo de autenticação](docs/ARCHITECTURE.md)
- [Segurança](docs/SECURITY.md)
- [Roadmap e sprints](docs/ROADMAP.md)

## Licença e responsável legal

O UniLaunch Platform é **Source-Available**, não Open Source. O código pode ser estudado, adaptado privadamente e executado para fins educacionais ou sociais sem fins lucrativos, conforme os termos do arquivo [`LICENSE`](LICENSE).

É proibido uso comercial, revenda, SaaS, redistribuição pública de versões modificadas ou exploração para benefício comercial sem uma autorização escrita separada.

A Stackvize e colaboradores formalmente autorizados podem utilizar, modificar e operar o software em projetos oficiais, inclusive projetos B2B remunerados. A licença não define vínculo, remuneração ou divisão de receita; essas condições devem estar em contratos separados.

Os forks técnicos podem existir por causa das regras do GitHub, mas não recebem autorização adicional de uso ou exploração comercial.

O responsável legal pelo projeto é a **Stackvize**:

- Site: [stackvize.org](https://stackvize.org)
- E-mail: [contato.stackvize@gmail.com](mailto:contato.stackvize@gmail.com)

O UniLaunch existe para que mais pessoas possam provar o que sabem fazer antes de terem o primeiro cargo no currículo.

**Apoiar o UniLaunch é investir em engenheiros de software mais conscientes, resilientes e preparados enquanto resolvemos problemas reais da sociedade.**
