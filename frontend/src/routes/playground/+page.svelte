<!-- src/routes/playground/+page.svelte — style guide vivo (#174) -->
<script lang="ts">
  import { onMount } from "svelte";

  // Layouts
  import Card from "#lib/components/layouts/Card/Card.svelte";
  import CenteredContent from "#lib/components/layouts/CenteredContent/CenteredContent.svelte";

  // Átomos
  import Typography from "#lib/components/atoms/Typography/Typography.svelte";
  import Button from "#lib/components/atoms/Button/Button.svelte";
  import Input from "#lib/components/atoms/Input/Input.svelte";
  import Checkbox from "#lib/components/atoms/Checkbox/Checkbox.svelte";
  import BrandIcon from "#lib/components/atoms/BrandIcon/BrandIcon.svelte";
  import ThemeToggle from "#lib/components/atoms/ThemeToggle/ThemeToggle.svelte";

  // Moléculas
  import FormField from "#lib/components/molecules/FormField/FormField.svelte";
  import FormHeader from "#lib/components/molecules/FormHeader/FormHeader.svelte";
  import FormFooter from "#lib/components/molecules/FormFooter/FormFooter.svelte";
  import FormCheckbox from "#lib/components/molecules/FormCheckbox/FormCheckbox.svelte";
  import BrandHeader from "#lib/components/molecules/BrandHeader/BrandHeader.svelte";

  // Organismos
  import LoginForm from "#lib/components/organisms/LoginForm/LoginForm.svelte";
  import RegisterForm from "#lib/components/organisms/RegisterForm/RegisterForm.svelte";
  import BrandLogoSection from "#lib/components/organisms/BrandLogoSection/BrandLogoSection.svelte";

  // Componentes sociais do tema (style guide vivo)
  import Chip from "#lib/components/social/Chip/Chip.svelte";
  import Avatar from "#lib/components/social/Avatar/Avatar.svelte";
  import PresenceDot from "#lib/components/social/PresenceDot/PresenceDot.svelte";
  import ProjectCard from "#lib/components/social/ProjectCard/ProjectCard.svelte";
  import ActivityCard from "#lib/components/social/ActivityCard/ActivityCard.svelte";

  import { getTheme, initTheme, type Theme } from "#lib/theme.ts";

  let checkboxState = $state(true);
  let formCheckboxState = $state(false);
  let inputValue = $state("Valor preenchido");
  let theme = $state<Theme>("dark");

  onMount(() => {
    theme = initTheme();
  });

  // Primitivas (camada 1) e semânticas (camada 2) expostas como amostras.
  const primitiveSwatches: { name: string; token: string }[] = [
    { name: "neutral-950", token: "--ul-neutral-950" },
    { name: "neutral-900", token: "--ul-neutral-900" },
    { name: "neutral-800", token: "--ul-neutral-800" },
    { name: "neutral-700", token: "--ul-neutral-700" },
    { name: "neutral-500", token: "--ul-neutral-500" },
    { name: "neutral-400", token: "--ul-neutral-400" },
    { name: "neutral-200", token: "--ul-neutral-200" },
    { name: "neutral-50", token: "--ul-neutral-50" },
    { name: "white", token: "--ul-white" },
    { name: "violet-300", token: "--ul-violet-300" },
    { name: "violet-400", token: "--ul-violet-400" },
    { name: "violet-500", token: "--ul-violet-500" },
    { name: "violet-600", token: "--ul-violet-600" },
    { name: "violet-700", token: "--ul-violet-700" },
    { name: "green-400", token: "--ul-green-400" },
    { name: "green-700", token: "--ul-green-700" },
    { name: "amber-400", token: "--ul-amber-400" },
    { name: "amber-700", token: "--ul-amber-700" },
    { name: "red-400", token: "--ul-red-400" },
    { name: "red-700", token: "--ul-red-700" },
    { name: "cyan-400", token: "--ul-cyan-400" },
    { name: "cyan-700", token: "--ul-cyan-700" }
  ];

  const semanticSwatches: { name: string; token: string; fg?: string }[] = [
    { name: "surface-page", token: "--surface-page" },
    { name: "surface-card", token: "--surface-card" },
    { name: "surface-panel", token: "--surface-panel" },
    { name: "surface-elevated", token: "--surface-elevated" },
    { name: "border-default", token: "--border-default" },
    { name: "brand", token: "--brand", fg: "--brand-fg" },
    { name: "brand-soft", token: "--brand-soft" },
    { name: "state-success", token: "--state-success" },
    { name: "state-warning", token: "--state-warning" },
    { name: "state-danger", token: "--state-danger" },
    { name: "state-info", token: "--state-info" },
    { name: "rail-bg", token: "--rail-bg" }
  ];

  const textSwatches: { name: string; token: string }[] = [
    { name: "text-strong", token: "--text-strong" },
    { name: "text-body", token: "--text-body" },
    { name: "text-muted", token: "--text-muted" },
    { name: "text-subtle", token: "--text-subtle" }
  ];
</script>

<svelte:head>
  <title>Style Guide | UniLaunch</title>
</svelte:head>

<div class="min-h-screen bg-background text-foreground p-8 space-y-12 max-w-5xl mx-auto">
  <header class="border-b border-border pb-6 flex flex-wrap items-start justify-between gap-4">
    <div>
      <Typography variant="h1">Style Guide — UniLaunch</Typography>
      <Typography variant="caption">
        Tokens em camadas (primitivas → semânticas → tema), componentes e estados do UniLaunch.
        Alterne entre os temas dark (padrão) e light para conferir os dois.
      </Typography>
    </div>
    <div class="flex items-center gap-3">
      <span class="text-xs font-mono text-muted-foreground" data-testid="theme-name">
        tema atual: {theme}
      </span>
      <ThemeToggle />
    </div>
  </header>

  <!-- SEÇÃO 0: TOKENS — PRIMITIVAS -->
  <section class="space-y-4">
    <div class="border-b border-border/50 pb-2">
      <Typography variant="h2">0. Tokens — primitivas</Typography>
    </div>
    <div class="grid gap-3 bg-card/40 p-6 rounded-xl border border-border">
      <p class="text-xs font-mono text-muted-foreground">
        Camada 1 de <code>_themes.css</code>: paleta bruta, nunca usada direto em componente.
      </p>
      <div class="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-3">
        {#each primitiveSwatches as swatch (swatch.token)}
          <div class="flex items-center gap-2 rounded-lg border border-border p-2">
            <span
              class="size-8 shrink-0 rounded-md border border-border"
              style={`background: var(${swatch.token});`}
            ></span>
            <div class="min-w-0">
              <div class="text-xs font-semibold text-foreground truncate">{swatch.name}</div>
              <div class="text-[0.65rem] font-mono text-muted-foreground truncate">{swatch.token}</div>
            </div>
          </div>
        {/each}
      </div>
    </div>
  </section>

  <!-- SEÇÃO 0b: TOKENS — SEMÂNTICAS -->
  <section class="space-y-4">
    <div class="border-b border-border/50 pb-2">
      <Typography variant="h2">0b. Tokens — semânticas</Typography>
    </div>
    <div class="grid gap-4 bg-card/40 p-6 rounded-xl border border-border">
      <p class="text-xs font-mono text-muted-foreground">
        Camada 2: papéis (superfície, texto, borda, acento, estado) que mudam por tema.
      </p>
      <div class="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-3">
        {#each semanticSwatches as swatch (swatch.token)}
          <div class="rounded-lg border border-border overflow-hidden">
            <div
              class="h-14 flex items-end p-2 text-[0.65rem] font-semibold"
              style={`background: var(${swatch.token}); color: var(${swatch.fg ?? "--text-strong"});`}
            >
              {swatch.name}
            </div>
            <div class="px-2 py-1 text-[0.62rem] font-mono text-muted-foreground truncate">
              {swatch.token}
            </div>
          </div>
        {/each}
      </div>
      <div class="border-t border-border/30 pt-4 space-y-2">
        <span class="text-xs font-mono text-muted-foreground block">texto (contraste AA)</span>
        <div class="grid gap-2 sm:grid-cols-2">
          {#each textSwatches as swatch (swatch.token)}
            <div class="rounded-lg border border-border p-3" style={`background: var(--card);`}>
              <div style={`color: var(${swatch.token});`} class="text-sm font-semibold">
                {swatch.name}
              </div>
              <div class="text-[0.65rem] font-mono text-muted-foreground">
                {swatch.token} sobre --card
              </div>
            </div>
          {/each}
        </div>
      </div>
    </div>
  </section>

  <!-- SEÇÃO 1: TYPOGRAPHY VARIANTS -->
  <section class="space-y-4">
    <div class="border-b border-border/50 pb-2">
      <Typography variant="h2">1. Typography</Typography>
    </div>

    <div class="grid gap-3 bg-card/40 p-6 rounded-xl border border-border">
      <div>
        <span class="text-xs text-muted-foreground block mb-1 font-mono">h1</span>
        <Typography variant="h1">Heading 1 — Unilaunch</Typography>
      </div>
      <div>
        <span class="text-xs text-muted-foreground block mb-1 font-mono">h2</span>
        <Typography variant="h2">Heading 2 — Seção Principal</Typography>
      </div>
      <div>
        <span class="text-xs text-muted-foreground block mb-1 font-mono">subtitle</span>
        <Typography variant="subtitle">Subtitle — Bem-vindo de volta</Typography>
      </div>
      <div>
        <span class="text-xs text-muted-foreground block mb-1 font-mono">body</span>
        <Typography variant="body">
          Body — Texto padrão de leitura para parágrafos longos ou descrições principais no sistema.
        </Typography>
      </div>
      <div>
        <span class="text-xs text-muted-foreground block mb-1 font-mono">kicker</span>
        <Typography variant="kicker">Kicker — Categoria / Overline</Typography>
      </div>
      <div>
        <span class="text-xs text-muted-foreground block mb-1 font-mono">label</span>
        <Typography variant="label">Label — Nome de Campo</Typography>
      </div>
      <div>
        <span class="text-xs text-muted-foreground block mb-1 font-mono">caption</span>
        <Typography variant="caption">
          Caption — Texto secundário ou de apoio para detalhes pequenos.
        </Typography>
      </div>
      <div>
        <span class="text-xs text-muted-foreground block mb-1 font-mono">link</span>
        <div>
          <Typography variant="link" href="https://example.com">
            Link — Clique aqui para saber mais
          </Typography>
        </div>
      </div>
      <div>
        <span class="text-xs text-muted-foreground block mb-1 font-mono">form-footer</span>
        <Typography variant="form-footer">
          Form Footer — Já tem uma conta?
          <a href="https://example.com" target="_blank" rel="noopener noreferrer" class="underline font-bold">
            Entrar
          </a>
        </Typography>
      </div>
    </div>
  </section>

  <!-- SEÇÃO 2: BUTTONS -->
  <section class="space-y-4">
    <div class="border-b border-border/50 pb-2">
      <Typography variant="h2">2. Buttons</Typography>
    </div>

    <div class="flex flex-wrap gap-4 items-center bg-card/40 p-6 rounded-xl border border-border">
      <div class="space-y-1">
        <span class="text-xs text-muted-foreground block font-mono">default / lg</span>
        <Button size="lg">Entrar →</Button>
      </div>
      <div class="space-y-1">
        <span class="text-xs text-muted-foreground block font-mono">destructive</span>
        <Button variant="destructive">Excluir</Button>
      </div>
      <div class="space-y-1">
        <span class="text-xs text-muted-foreground block font-mono">outline</span>
        <Button variant="outline">Outline</Button>
      </div>
      <div class="space-y-1">
        <span class="text-xs text-muted-foreground block font-mono">secondary</span>
        <Button variant="secondary">Secondary</Button>
      </div>
      <div class="space-y-1">
        <span class="text-xs text-muted-foreground block font-mono">ghost</span>
        <Button variant="ghost">Ghost</Button>
      </div>
      <div class="space-y-1">
        <span class="text-xs text-muted-foreground block font-mono">link</span>
        <Button variant="link">Link</Button>
      </div>
      <div class="space-y-1">
        <span class="text-xs text-muted-foreground block font-mono">disabled</span>
        <Button size="lg" disabled>Entrando...</Button>
      </div>
      <div class="space-y-1">
        <span class="text-xs text-muted-foreground block font-mono">full width</span>
        <div class="w-64">
          <Button class="w-full">Botão Largura Total</Button>
        </div>
      </div>
    </div>
  </section>

  <!-- SEÇÃO 3: ÁTOMOS & SOCIAIS -->
  <section class="space-y-4">
    <div class="border-b border-border/50 pb-2">
      <Typography variant="h2">3. Átomos & sociais</Typography>
    </div>

    <div class="grid gap-6 bg-card/40 p-6 rounded-xl border border-border">
      <!-- Chips -->
      <div class="space-y-2">
        <Typography variant="label">Chip</Typography>
        <div class="flex flex-wrap items-center gap-2">
          <Chip tone="neutral">Neutral</Chip>
          <Chip tone="brand">Brand</Chip>
          <Chip tone="success">Concluído</Chip>
          <Chip tone="warning">Pendente</Chip>
          <Chip tone="danger">Bloqueado</Chip>
          <Chip tone="info">Em andamento</Chip>
        </div>
      </div>

      <!-- Avatar + Presença -->
      <div class="grid gap-6 sm:grid-cols-2 border-t border-border/30 pt-4">
        <div class="space-y-2">
          <Typography variant="label">Avatar</Typography>
          <div class="flex items-end gap-4">
            <Avatar name="Ana Souza" size="sm" />
            <Avatar name="Bruno Lima" size="md" />
            <Avatar name="Carla Dias" size="lg" />
          </div>
        </div>
        <div class="space-y-2">
          <Typography variant="label">Avatar com Presença</Typography>
          <div class="flex items-end gap-4">
            <Avatar name="Ana Souza" presence="online" />
            <Avatar name="Bruno Lima" presence="focused" />
            <Avatar name="Carla Dias" presence="invisible" />
            <Avatar name="Diego Reis" presence="offline" />
          </div>
        </div>
        <div class="space-y-2 sm:col-span-2">
          <Typography variant="label">Presença (indicador)</Typography>
          <div class="flex flex-wrap items-center gap-5">
            <PresenceDot state="online" />
            <PresenceDot state="focused" />
            <PresenceDot state="invisible" />
            <PresenceDot state="offline" />
          </div>
        </div>
      </div>

      <!-- Inputs -->
      <div class="grid grid-cols-1 md:grid-cols-2 gap-6 border-t border-border/30 pt-4">
        <div class="space-y-2">
          <Typography variant="label">Input Text Padrão</Typography>
          <Input type="text" placeholder="Digite algo..." />
        </div>
        <div class="space-y-2">
          <Typography variant="label">Input com Bind Value</Typography>
          <Input type="text" bind:value={inputValue} />
        </div>
        <div class="space-y-2">
          <Typography variant="label">Input Password</Typography>
          <Input type="password" placeholder="••••••••" />
        </div>
        <div class="space-y-2">
          <Typography variant="label">Input Estado de Erro (aria-invalid)</Typography>
          <Input type="email" placeholder="email@invalido" aria-invalid={true} />
        </div>
      </div>

      <div class="space-y-2 border-t border-border/30 pt-4">
        <Typography variant="label">BrandIcon (Tamanhos)</Typography>
        <div class="flex items-end gap-6 pt-2">
          <div class="flex flex-col items-center gap-1">
            <span class="text-xs font-mono text-muted-foreground">sm</span>
            <BrandIcon size="sm" />
          </div>
          <div class="flex flex-col items-center gap-1">
            <span class="text-xs font-mono text-muted-foreground">md</span>
            <BrandIcon size="md" />
          </div>
          <div class="flex flex-col items-center gap-1">
            <span class="text-xs font-mono text-muted-foreground">lg</span>
            <BrandIcon size="lg" />
          </div>
        </div>
      </div>

      <div class="space-y-2 border-t border-border/30 pt-4">
        <Typography variant="label">Checkbox Standalone</Typography>
        <div class="flex items-center gap-4">
          <Checkbox id="check-atom" bind:checked={checkboxState} />
          <Typography variant="caption">
            Estado atual: {checkboxState ? "Marcado" : "Desmarcado"}
          </Typography>
        </div>
      </div>
    </div>
  </section>

  <!-- SEÇÃO 4: CARDS SOCIAIS -->
  <section class="space-y-4">
    <div class="border-b border-border/50 pb-2">
      <Typography variant="h2">4. Cards — Projeto & Atividade</Typography>
    </div>

    <div class="grid grid-cols-1 md:grid-cols-2 gap-6 bg-card/40 p-6 rounded-xl border border-border">
      <div class="space-y-2">
        <span class="text-xs text-muted-foreground block font-mono">ProjectCard</span>
        <ProjectCard
          title="Plataforma de Doações"
          description="App de doações recorrentes para ONGs parceiras."
          status="em andamento"
          statusTone="brand"
          progress={64}
          members={["Ana Souza", "Bruno Lima", "Carla Dias"]}
          href="https://example.com"
        />
      </div>
      <div class="space-y-2">
        <span class="text-xs text-muted-foreground block font-mono">ProjectCard (contratando)</span>
        <ProjectCard
          title="Portal do Voluntário"
          description="Cadastro e escalas de voluntários."
          status="contratando"
          statusTone="warning"
          progress={12}
          members={["Diego Reis"]}
          href="https://example.com"
        />
      </div>

      <div class="col-span-full space-y-2 border-t border-border/30 pt-4">
        <span class="text-xs text-muted-foreground block font-mono">ActivityCard</span>
        <div class="grid gap-2">
          <ActivityCard
            actor="Ana Souza"
            action="concluiu a Tarefa"
            target="Configurar deploy"
            source="Projeto"
            sourceTone="brand"
            time="há 12 min"
          />
          <ActivityCard
            actor="Bruno Lima"
            action="registrou Ponto em"
            target="Plataforma de Doações"
            source="Ponto"
            sourceTone="success"
            time="há 1 h"
          />
          <ActivityCard
            actor="Carla Dias"
            action="movimentou"
            target="Revisar contrato"
            source="Projeto"
            sourceTone="info"
            time="há 3 h"
          />
        </div>
      </div>
    </div>
  </section>

  <!-- SEÇÃO 5: MOLÉCULAS -->
  <section class="space-y-4">
    <div class="border-b border-border/50 pb-2">
      <Typography variant="h2">5. Moléculas</Typography>
    </div>

    <div class="grid grid-cols-1 md:grid-cols-2 gap-6 bg-card/40 p-6 rounded-xl border border-border">
      <div class="col-span-full border-b border-border/30 pb-4">
        <span class="text-xs text-muted-foreground block mb-2 font-mono">
          BrandHeader.svelte
        </span>
        <div class="border border-dashed border-border p-4 rounded-lg bg-background/50">
          <BrandHeader title="Unilaunch" subtitle="Plataforma de Colaboração Acadêmica" />
        </div>
      </div>

      <div class="col-span-full border-b border-border/30 pb-4">
        <span class="text-xs text-muted-foreground block mb-2 font-mono">FormHeader.svelte</span>
        <div class="border border-dashed border-border p-4 rounded-lg">
          <FormHeader
            title="Título da Molécula Header"
            description="Descrição complementar para orientar o usuário no formulário."
          />
        </div>
      </div>

      <div class="space-y-1">
        <span class="text-xs text-muted-foreground block font-mono">
          FormField (Text + Required + Description)
        </span>
        <FormField
          id="demo-email"
          label="E-mail Acadêmico"
          type="email"
          placeholder="usuario@universidade.edu.br"
          description="Use o e-mail fornecido pela sua instituição."
          required
        />
      </div>

      <div class="space-y-1">
        <span class="text-xs text-muted-foreground block font-mono">
          FormField (Password + Forgot Link)
        </span>
        <FormField
          id="demo-pass"
          label="Sua Senha"
          type="password"
          placeholder="••••••••"
          forgotPasswordHref="https://example.com"
          required
        />
      </div>

      <div class="space-y-1 col-span-full">
        <span class="text-xs text-muted-foreground block font-mono">
          FormField (Com mensagem de erro tratada)
        </span>
        <FormField
          id="demo-error"
          label="E-mail de Acesso"
          type="email"
          value="email-invalido-sem-arroba"
          error="Formato de e-mail inválido. Certifique-se de incluir o '@'."
          required
        />
      </div>

      <div class="space-y-1">
        <span class="text-xs text-muted-foreground block font-mono">FormCheckbox</span>
        <FormCheckbox
          id="demo-form-check"
          label="Manter minha sessão ativa neste navegador"
          bind:checked={formCheckboxState}
        />
      </div>

      <div class="space-y-1">
        <span class="text-xs text-muted-foreground block font-mono">FormFooter</span>
        <FormFooter
          text="Ainda não possui cadastro?"
          linkLabel="Solicitar acesso"
          linkHref="https://example.com"
        />
      </div>
    </div>
  </section>

  <!-- SEÇÃO 6: LAYOUTS & ORGANISMOS -->
  <section class="space-y-4 pb-12">
    <div class="border-b border-border/50 pb-2">
      <Typography variant="h2">6. Layouts & Organismos</Typography>
    </div>

    <div class="grid grid-cols-1 md:grid-cols-2 gap-8 items-start">
      <div class="space-y-2">
        <span class="text-xs text-muted-foreground block font-mono">Card Layout Container</span>
        <Card>
          <Typography variant="subtitle">Dentro de um Card</Typography>
          <Typography variant="caption" class="block mb-4">
            Este quadrado representa o container base reutilizável de layout.
          </Typography>
          <div
            class="h-20 w-full rounded bg-accent/20 border border-accent/40 flex items-center justify-center text-accent font-semibold text-xs"
          >
            Slot Content / Mock Element
          </div>
        </Card>
      </div>

      <div class="space-y-2">
        <span class="text-xs text-muted-foreground block font-mono">
          CenteredContent Wrapper Preview
        </span>
        <div
          class="min-h-[600px] h-auto w-full rounded-xl border border-dashed border-border flex flex-col items-center justify-center p-6 bg-card/20 overflow-visible"
        >
          <CenteredContent showBrandHeader={false} class="min-h-full w-full">
            <div class="text-center p-6 rounded bg-accent/10 border border-accent/30 w-full max-w-sm">
              <Typography variant="label">Conteúdo Centralizado</Typography>
            </div>
          </CenteredContent>
        </div>
      </div>

      <div class="col-span-full space-y-2">
        <span class="text-xs text-muted-foreground block font-mono">
          BrandLogoSection com subtítulo
        </span>
        <div class="flex justify-center p-8 bg-background rounded-2xl border border-border">
          <BrandLogoSection subtitle="Plataforma de Colaboração Acadêmica" />
        </div>
      </div>

      <div class="col-span-full space-y-2">
        <span class="text-xs text-muted-foreground block font-mono">
          BrandLogoSection sem subtítulo
        </span>
        <div class="flex justify-center p-8 bg-background rounded-2xl border border-border">
          <BrandLogoSection />
        </div>
      </div>

      <div class="col-span-full space-y-2">
        <span class="text-xs text-muted-foreground block font-mono">LoginForm Organism</span>
        <div class="flex justify-center p-8 bg-background rounded-2xl border border-border">
          <LoginForm form={null} />
        </div>
      </div>

      <div class="col-span-full space-y-2">
        <span class="text-xs text-muted-foreground block font-mono">RegisterForm Organism</span>
        <div class="flex justify-center p-8 bg-background rounded-2xl border border-border">
          <RegisterForm form={null} />
        </div>
      </div>
    </div>
  </section>
</div>
