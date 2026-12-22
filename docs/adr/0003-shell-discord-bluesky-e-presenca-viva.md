# ADR 0003 — Shell híbrido Discord + Bluesky, Presença ao vivo de terceiros e Currículo Vivo público

Evoluímos o shell social do [ADR 0002](0002-navegacao-social-e-papeis.md) para um layout híbrido **Discord + Bluesky** com paleta em camadas de ardósia ("Ardósia Viva" + Light Mode), **Presença** real de terceiros via heartbeat de 5 minutos com prioridade para **Ponto** ativo e rota pública autenticada `/pessoas/[id]` para o **Currículo Vivo** de colegas. A entrega anterior de 3 colunas genéricas com fundo quase preto, ausência de ícones, avisos técnicos na copy e contatos não-clicáveis produziu sensação de painel administrativo em vez de comunidade viva.

## Considered Options

- **Manter apenas frontend sem presença real nem perfis clicáveis**: evitaria migração de banco, mas manteria **Ativos agora** estático com aviso de "em breve" e pessoas não navegáveis, preservando a sensação de protótipo incompleto.
- **Incorporar o domínio `social` da Sprint 4 (publicações livres, curtidas e comentários)**: aumentaria drasticamente o escopo para um CMS social completo; preferimos manter **Atividade** ancorada em sinais reais dos **Projetos** (`projeto`, `ponto`, `companion`), com ritmo de timeline estilo Bluesky e agrupamento em rajada.
- **3 colunas estilo Bluesky puro sem trilho de Projetos**: simplificaria o rail esquerdo, mas enfraqueceria a troca rápida de contexto entre **Projetos** inspirada no Discord.

## Consequences

- `usuarios` recebe metadados leves de **Presença** (`presenca_atividade`, `presenca_projeto_id`, `presenca_visto_em`) atualizados via heartbeat autenticado; o estado **Invisível** oculta atividade e **Ponto** para terceiros, e a leitura de presença de terceiros fica restrita a **Conexões** e colegas de **Projeto**.
- `/pessoas/[id]` expõe o **Currículo Vivo** (Projetos, **Badges**, entregas e atividade em Projetos visíveis) para participantes autenticados sem nunca expor o e-mail de terceiros; `GET /api/v1/badges/usuarios/{id}` passa a permitir leitura por qualquer participante autenticado.
- O conjunto de ícones vive num componente interno SVG (`Icon.svelte`) sem novas dependências externas; a regra de zero cor literal em `.svelte` e contraste WCAG AA 4.5:1 em Dark e Light continua garantida pelos testes automatizados.
