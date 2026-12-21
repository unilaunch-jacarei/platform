# UniLaunch Platform

Ecossistema colaborativo em que estudantes ganham experiência profissional real construindo e mantendo software para ONGs, causas sociais e projetos B2B.

## Papéis

**Papel de conta**:
Papel de um participante na plataforma como um todo (**Desenvolvedor**, **Cliente** ou **Gerente**), independente do papel que ele exerce em cada **Projeto**; um **Gerente** pode atuar como **Desenvolvedor** em outro **Projeto**.
_Avoid_: Tipo de usuário, perfil

**Desenvolvedor**:
Participante que executa **Tarefas**, registra tempo no **Ponto** e no **Companion**, e constrói seu **Currículo Vivo**.
_Avoid_: Member, membro comum, aluno

**Cliente**:
Participante que acompanha o progresso de um **Projeto** em que participa, sem alterar o **Quadro**.
_Avoid_: Viewer, observador

**Gerente**:
Participante responsável por lançar **Projetos**, estruturar seu time e acompanhar métricas de progresso, entregas e candidaturas.
_Avoid_: Owner, admin, gestor

**Moderador**:
Participante responsável pelo catálogo global de **Badges** e pela concessão de reconhecimentos; é o único que pode consultar as **Evidências** para fins de auditoria.
_Avoid_: Superuser, superadmin

## Trabalho e Projetos

**Membro do Projeto**:
Participante com um papel em um **Projeto** (owner, admin, member ou viewer), exibido no **Time do projeto**.
_Avoid_: Colaborador, participante

**Projeto**:
Espaço colaborativo que reúne um objetivo de software, seu time, seu **Quadro** e suas **Métricas**, criado por um **Gerente**.
_Avoid_: Board, quadro (quando se referir ao projeto inteiro)

**Estado do Projeto**:
Ciclo de vida de um **Projeto**: `contratando` → `em andamento` → `concluído`; a fase `contratando` é a **Contratação**.
_Avoid_: Fase, status do projeto

**Contratação**:
Fase inicial de um **Projeto** em que o **Gerente** publica **Vagas** com **Constraints** e recebe **Candidaturas** de **Desenvolvedores** para formar o time. A página `/oportunidades` é apenas o rótulo da vitrine de **Vagas**.
_Avoid_: Edital, recrutamento, Oportunidade (como sinônimo de Vaga)

**Vaga**:
Posição aberta em um **Projeto** durante a **Contratação**, com quantidade de pessoas, pagamento por hora, **desafio**, prazo e **Constraints**.
_Avoid_: Slot, Oportunidade

**Constraint**:
Restrição de dedicação exigida por uma **Vaga**, como "dedicação exclusiva de x horas por dia" ou "dedicação exclusiva no horário y nos dias z a b".
_Avoid_: Regra, requisito genérico

**Candidatura**:
Manifestação de um **Desenvolvedor** para uma **Vaga** de um **Projeto** em **Contratação**.
_Avoid_: Inscrição, aplicação

**Quadro**:
Seção do **Projeto** com a visualização em colunas (backlog, em andamento, revisão e concluído) do fluxo de **Tarefas**.
_Avoid_: Kanban (como sinônimo de aba separada)

**Métricas**:
Seção do **Projeto** que reúne progresso, entregas por membro, funil de **Candidaturas** e tempos rotulados por fonte.
_Avoid_: Dashboard

**Tarefa**:
Unidade de trabalho atribuível a um **Desenvolvedor** dentro de um **Projeto**, com prioridade, estado no **Quadro** e histórico de alterações.
_Avoid_: Card, ticket, issue

## Tempo e Evidências

**Ponto**:
Registro manual de horas trabalhadas por um **Desenvolvedor** em um **Projeto**, aberto até encerramento explícito.
_Avoid_: Timer de tarefa, sessão do Companion

**Companion**:
Aplicativo desktop usado pelo **Desenvolvedor** durante uma **Tarefa** em andamento para contabilizar tempo por tarefa e coletar **Evidências**.
_Avoid_: Tracker, app de ponto

**Evidências**:
Capturas de tela periódicas e sessões registradas pelo **Companion** em uma **Tarefa**, mantidas como referência de **Auditoria** e nunca exibidas na interface comum da plataforma.
_Avoid_: prints, screenshots públicos, galeria de capturas

**Auditoria**:
Consulta excepcional das **Evidências** pelo **Moderador**, fora da interface comum.
_Avoid_: painel de evidências, galeria

## Comunidade e Reconhecimento

**Currículo Vivo**:
Portfólio vivo de um participante baseado em seus **Projetos** (incluindo projetos lançados por **Gerentes**), entregas reais, histórico de **Ponto** e **Badges** conquistadas.
_Avoid_: Perfil estático, portfólio manual

**Badge**:
Reconhecimento concedido a um participante por marcos, competências ou contribuições verificáveis na plataforma; cada concessão também credita uma quantidade de **Créditos**.
_Avoid_: Medalha, troféu, conquista (como termo separado)

**Créditos**:
Moeda virtual acumulável e gastável recebida ao conquistar **Badges**, usada exclusivamente na **Loja** para adquirir **Cosméticos**. Distinta de **Ponto** (horas trabalhadas).
_Avoid_: Pontos, moedas, XP, UniCoins

**Loja**:
Vitrine onde participantes usam seus **Créditos** para comprar e equipar **Cosméticos** de personalização de perfil (molduras de avatar, capas, efeitos de card e títulos).
_Avoid_: Store, mercado, catálogo de prêmios

**Cosmético**:
Item visual adquirível na **Loja** com **Créditos** que personaliza o **Currículo Vivo** e o **Card de Perfil** de um participante sem alterar permissões nem métricas.
_Avoid_: Skin, item de perfil, acessório

**Card de Perfil**:
Prévia flutuante exibida ao passar o mouse ou focar um participante na interface, mostrando sua **Presença**, até três **Badges** fixadas e os **Cosméticos** equipados.
_Avoid_: Tooltip de usuário, popup de perfil

**Presença**:
Indicador ao vivo do que um participante está fazendo na plataforma (como trabalhar no **Ponto**, navegar em um **Projeto** ou explorar o início), exibido para suas **Conexões** — inspirado no rich presence do Discord.
_Avoid_: Status online genérico

**Atividade**:
Linha do tempo social que reúne publicações da comunidade (com curtidas, salvamentos e respostas) e sinais reais dos **Projetos** — entregas, movimentações e **Ponto** — exibida na coluna central da página inicial.
_Avoid_: Feed genérico, mural

**Ativos agora**:
Seção lateral do Início que exibe as **Conexões** e colegas de **Projeto** com **Presença** ativa no momento.
_Avoid_: Online agora

**Conexão**:
Vínculo social assimétrico entre participantes: qualquer membro segue outro para acompanhar sua **Presença** e **Atividade**, e colegas do mesmo **Projeto** são conexões naturais.
_Avoid_: Amigo, seguidor
