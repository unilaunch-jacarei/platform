<script lang="ts">
  import { afterNavigate, goto } from "$app/navigation";
  import { legacyPostPermalink } from "#lib/social.ts";
  import CenteredContent from "#lib/components/layouts/CenteredContent/CenteredContent.svelte";
  import BrandLogoSection from "#lib/components/organisms/BrandLogoSection/BrandLogoSection.svelte";
  import LoginForm from "#lib/components/organisms/LoginForm/LoginForm.svelte";

  let { form } = $props();

  afterNavigate(({ to }) => {
    if (!to?.url.hash.startsWith("#post-")) return;
    const { url } = to;
    const next = url.searchParams.get("next");
    if (next !== "/" && next !== "/?aba=publicacoes") return;

    // O navegador mantém a âncora em um redirecionamento HTTP sem fragmento.
    // Converta-a para query para que o servidor a preserve depois do login.
    const target = legacyPostPermalink(new URL(next + url.hash, url.origin));
    if (target) {
      void goto(`/login?next=${encodeURIComponent(target)}`, { replaceState: true });
    }
  });
</script>

<svelte:head>
  <title>Entrar | UniLaunch</title>
  <meta
    name="description"
    content="Entre na sua conta UniLaunch para continuar."
  />
</svelte:head>

<CenteredContent>
  <BrandLogoSection subtitle="Plataforma de Colaboração Acadêmica" />
  <LoginForm {form} />
</CenteredContent>
