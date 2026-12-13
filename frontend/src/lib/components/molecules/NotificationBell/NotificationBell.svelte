<script lang="ts">
  import BellIcon from '#lib/components/atoms/BellIcon/BellIcon.svelte';
  import { notificationBellLabel } from '#lib/notificacoes.ts';

  let { unread, active = false }: { unread: number | null; active?: boolean } = $props();

  let rotulo = $derived(notificationBellLabel(unread));
  let contador = $derived(
    unread !== null && unread > 99 ? '99+' : unread !== null && unread > 0 ? String(unread) : ''
  );
</script>

<a
  class="indicador-de-notificacoes"
  href="/notificacoes"
  aria-label={rotulo}
  aria-current={active ? 'page' : undefined}
  title={rotulo}
>
  <BellIcon class="size-[1.15rem]" />
  {#if contador}
    <span class="contador" aria-hidden="true">{contador}</span>
  {/if}
</a>

<style>
  .indicador-de-notificacoes {
    position: relative;
    display: grid;
    width: 2.5rem;
    height: 2.5rem;
    place-items: center;
    border: 1px solid transparent;
    border-radius: 0.5rem;
    color: var(--muted-foreground);
  }

  .indicador-de-notificacoes:hover,
  .indicador-de-notificacoes[aria-current="page"] {
    border-color: var(--primary);
    background: var(--accent-soft);
    color: var(--foreground);
  }

  .indicador-de-notificacoes:focus-visible {
    outline: 2px solid var(--primary);
    outline-offset: 2px;
  }

  .contador {
    position: absolute;
    top: -0.2rem;
    right: -0.3rem;
    display: grid;
    min-width: 1.1rem;
    height: 1.1rem;
    box-sizing: border-box;
    place-items: center;
    border-radius: 999px;
    padding: 0 0.25rem;
    background: var(--primary);
    color: var(--primary-foreground);
    font: 600 0.62rem/1 var(--app-font-body);
  }
</style>
