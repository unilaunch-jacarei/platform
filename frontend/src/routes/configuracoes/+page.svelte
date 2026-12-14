<script lang="ts">
	import { enhance, type SubmitFunction } from '$app/forms';
	import Button from '#lib/components/atoms/Button/Button.svelte';
	import FormAlert from '#lib/components/molecules/FormAlert/FormAlert.svelte';
	import FormButton from '#lib/components/molecules/FormButton/FormButton.svelte';
	import FormCheckbox from '#lib/components/molecules/FormCheckbox/FormCheckbox.svelte';
	import FormField from '#lib/components/molecules/FormField/FormField.svelte';
	import {
		normalizarTema,
		preferenciasPadrao,
		SENHA_MINIMA,
		type Preferencias,
		type SenhaFormValues,
		type Tema
	} from '#lib/preferencias.ts';
	import type { ActionData, PageData } from './$types';

	let { data, form }: { data: PageData; form: ActionData } = $props();

	const TEMAS: { valor: Tema; rotulo: string; descricao: string }[] = [
		{ valor: 'light', rotulo: 'Claro', descricao: 'Fundo claro, para ambientes iluminados.' },
		{ valor: 'dark', rotulo: 'Escuro', descricao: 'Fundo escuro, o padrão da plataforma.' },
		{ valor: 'system', rotulo: 'Sistema', descricao: 'Segue a preferência do seu dispositivo.' }
	];

	const NOTIFICACOES: { campo: 'notificar_interacoes' | 'notificar_badges' | 'notificar_tarefas'; rotulo: string; descricao: string }[] = [
		{
			campo: 'notificar_interacoes',
			rotulo: 'Interações',
			descricao: 'Comentários, respostas e curtidas nas suas publicações.'
		},
		{
			campo: 'notificar_badges',
			rotulo: 'Conquistas',
			descricao: 'Conquistas desbloqueadas por você na plataforma.'
		},
		{
			campo: 'notificar_tarefas',
			rotulo: 'Tarefas',
			descricao: 'Tarefas atribuídas a você e tarefas concluídas.'
		}
	];

	type ResultadoAcao = {
		secao?: 'tema' | 'notificacoes' | 'senha';
		sucesso?: string;
		erro?: string;
		erros?: Record<string, string | undefined>;
		values?: SenhaFormValues;
		preferencias?: Preferencias;
		tema?: Tema;
	};

	let resultado = $derived((form ?? null) as ResultadoAcao | null);
	let preferencias = $derived(resultado?.preferencias ?? data.preferencias ?? preferenciasPadrao());
	let resultadoTema = $derived(resultado?.secao === 'tema' ? resultado : null);
	let resultadoNotificacoes = $derived(resultado?.secao === 'notificacoes' ? resultado : null);
	let resultadoSenha = $derived(resultado?.secao === 'senha' ? resultado : null);
	let valoresSenha = $derived(resultadoSenha?.values ?? { senha_atual: '', senha_nova: '' });
	let errosSenha = $derived(resultadoSenha?.erros ?? {});

	let formTema = $state<HTMLFormElement | null>(null);
	let formNotificacoes = $state<HTMLFormElement | null>(null);
	let salvandoTema = $state(false);
	let salvandoNotificacoes = $state(false);
	let salvandoSenha = $state(false);

	const salvarTema: SubmitFunction = () => {
		salvandoTema = true;
		return async ({ result, update }) => {
			try {
				if (result.type === 'success') {
					const dados = result.data as { tema?: unknown } | null | undefined;
					document.documentElement.dataset.tema = normalizarTema(dados?.tema);
				}
				await update();
			} finally {
				salvandoTema = false;
			}
		};
	};

	const salvarNotificacoes: SubmitFunction = () => {
		salvandoNotificacoes = true;
		return async ({ update }) => {
			try {
				await update();
			} finally {
				salvandoNotificacoes = false;
			}
		};
	};

	const alterarSenha: SubmitFunction = () => {
		salvandoSenha = true;
		return async ({ update }) => {
			try {
				await update();
			} finally {
				salvandoSenha = false;
			}
		};
	};

	function mudarTema() {
		if (formTema) formTema.requestSubmit();
	}

	function mudarNotificacoes() {
		if (formNotificacoes) formNotificacoes.requestSubmit();
	}
</script>

<svelte:head>
	<title>Configurações | UniLaunch</title>
	<meta
		name="description"
		content="Ajuste a aparência, escolha as notificações que recebe, troque a senha e consulte o e-mail da conta."
	/>
</svelte:head>

<main class="settings-page">
	<header class="page-head">
		<h1>Configurações</h1>
		<p>Ajuste a aparência, escolha quais notificações receber, troque sua senha e consulte o e-mail da conta.</p>
	</header>

	<div class="settings-layout">
		<nav class="settings-nav" aria-label="Seções das Configurações">
			<a href="#aparencia">Aparência</a>
			<a href="#notificacoes">Notificações</a>
			<a href="#seguranca">Segurança</a>
			<a href="#conta">Conta</a>
		</nav>

		<div class="settings-content">
			{#if data.indisponivel}
				<section class="notice alert" role="alert" aria-labelledby="configuracoes-indisponivel">
					<h2 id="configuracoes-indisponivel">Não foi possível carregar suas Configurações</h2>
					<p>
						O serviço de preferências está indisponível no momento. Sua conta e sua senha
						continuam disponíveis abaixo.
					</p>
					<form method="POST" action="?/recarregar">
						<Button type="submit" variant="outline">Tentar novamente</Button>
					</form>
				</section>
			{:else}
				<section class="section" id="aparencia" aria-labelledby="aparencia-titulo">
					<header class="section-head">
						<div>
							<h2 id="aparencia-titulo">Tema da interface</h2>
							<p>O tema vale para todos os navegadores em que você entrar.</p>
						</div>
						<span class="save-status" role="status">
							{salvandoTema ? 'Salvando…' : (resultadoTema?.sucesso ?? '')}
						</span>
					</header>

					<form method="POST" action="?/tema" use:enhance={salvarTema} bind:this={formTema}>
						<input
							type="hidden"
							name="notificar_interacoes"
							value={preferencias.notificar_interacoes}
						/>
						<input type="hidden" name="notificar_badges" value={preferencias.notificar_badges} />
						<input type="hidden" name="notificar_tarefas" value={preferencias.notificar_tarefas} />

						<fieldset>
							<legend class="sr-only">Tema da interface</legend>
							<div class="theme-options">
								{#each TEMAS as opcao (opcao.valor)}
									<label class="theme-option">
										<input
											class="sr-only"
											type="radio"
											name="tema"
											value={opcao.valor}
											checked={preferencias.tema === opcao.valor}
											onchange={mudarTema}
										/>
										<span class="theme-dot" aria-hidden="true"></span>
										<span class="theme-copy">
											<span class="theme-name">{opcao.rotulo}</span>
											<span class="theme-description">{opcao.descricao}</span>
										</span>
									</label>
								{/each}
							</div>
						</fieldset>

						<FormAlert class="mt-4" variant="error" message={resultadoTema?.erro} />
					</form>
				</section>

				<section class="section" id="notificacoes" aria-labelledby="notificacoes-titulo">
					<header class="section-head">
						<div>
							<h2 id="notificacoes-titulo">Quais notificações receber</h2>
							<p>
								A escolha vale para novas notificações. As que já existem continuam na sua
								lista até serem lidas.
							</p>
						</div>
						<span class="save-status" role="status">
							{salvandoNotificacoes ? 'Salvando…' : (resultadoNotificacoes?.sucesso ?? '')}
						</span>
					</header>

					<form
						method="POST"
						action="?/notificacoes"
						use:enhance={salvarNotificacoes}
						bind:this={formNotificacoes}
					>
						<input type="hidden" name="tema" value={preferencias.tema} />

						<fieldset>
							<legend class="sr-only">Grupos de notificação</legend>
							<div class="toggle-list">
								{#each NOTIFICACOES as notificacao (notificacao.campo)}
									<FormCheckbox
										id={`notificacao-${notificacao.campo}`}
										name={notificacao.campo}
										class="toggle-row"
										checked={preferencias[notificacao.campo]}
										onchange={mudarNotificacoes}
									>
										<span class="toggle-name">{notificacao.rotulo}</span>
										<span class="toggle-description">{notificacao.descricao}</span>
									</FormCheckbox>
								{/each}
							</div>
						</fieldset>

						<FormAlert class="mt-4" variant="error" message={resultadoNotificacoes?.erro} />
					</form>
				</section>
			{/if}

			<section class="section" id="seguranca" aria-labelledby="seguranca-titulo">
				<header class="section-head">
					<div>
						<h2 id="seguranca-titulo">Trocar senha</h2>
						<p>
							Informe a senha atual para confirmar a troca. A nova senha precisa ter pelo menos
							{SENHA_MINIMA} caracteres e ser diferente da atual.
						</p>
					</div>
				</header>

				<form method="POST" action="?/senha" use:enhance={alterarSenha} class="password-form">
					<FormField
						id="senha-atual"
						name="senha_atual"
						label="Senha atual"
						type="password"
						autocomplete="current-password"
						required
						error={errosSenha.senha_atual}
						value={valoresSenha.senha_atual}
					/>
					<FormField
						id="senha-nova"
						name="senha_nova"
						label="Nova senha"
						type="password"
						autocomplete="new-password"
						required
						description={`Mínimo de ${SENHA_MINIMA} caracteres.`}
						error={errosSenha.senha_nova}
						value={valoresSenha.senha_nova}
					/>

					<div class="notice">
						<p class="notice-title">Outras sessões continuam válidas</p>
						<p>
							Trocar a senha não encerra sessões abertas. Elas, inclusive a do Platform
							Companion, permanecem ativas até o token expirar, em cerca de sete dias.
						</p>
					</div>

					<FormAlert variant="error" message={resultadoSenha?.erro} />
					<FormAlert variant="success" message={resultadoSenha?.sucesso} />

					<div class="form-actions">
						<FormButton submitting={salvandoSenha} loadingText="Alterando senha…">
							Alterar senha
						</FormButton>
					</div>
				</form>
			</section>

			<section class="section" id="conta" aria-labelledby="conta-titulo">
				<header class="section-head">
					<div>
						<h2 id="conta-titulo">E-mail cadastrado</h2>
						<p>O e-mail identifica sua conta e por isso é somente leitura.</p>
					</div>
				</header>

				<div class="readonly-row">
					<span>E-mail</span>
					<strong>{data.email}</strong>
				</div>

				<p class="account-note">
					Fale com o suporte em
					<a href="mailto:unilaunchorg@gmail.com">unilaunchorg@gmail.com</a>
					para atualizar o endereço.
				</p>
			</section>
		</div>
	</div>
</main>

<style>
	.settings-page {
		min-height: calc(100vh - 4rem);
		box-sizing: border-box;
		max-width: 78rem;
		margin: 0 auto;
		padding: 2.75rem clamp(1rem, 5vw, 5rem) 5rem;
		background: var(--background);
		color: var(--foreground);
	}

	.page-head {
		padding-bottom: 1.5rem;
		border-bottom: 1px solid var(--border);
	}

	h1 {
		margin: 0;
		font: 700 clamp(2rem, 4vw, 2.75rem) var(--app-font-display);
		letter-spacing: -0.045em;
		line-height: 1.05;
	}

	.page-head p {
		max-width: 42rem;
		margin: 0.5rem 0 0;
		color: var(--muted-foreground);
		font-size: 0.92rem;
		line-height: 1.55;
	}

	.settings-layout {
		display: grid;
		grid-template-columns: 11rem minmax(0, 1fr);
		gap: 3rem;
		margin-top: 1.5rem;
	}

	.settings-nav {
		position: sticky;
		top: 1.5rem;
		display: flex;
		flex-direction: column;
		align-self: start;
		gap: 0.1rem;
	}

	.settings-nav a {
		border-left: 2px solid transparent;
		padding: 0.35rem 0 0.35rem 0.75rem;
		color: var(--muted-foreground);
		font-size: 0.82rem;
		font-weight: 600;
		text-decoration: none;
	}

	.settings-nav a:hover {
		color: var(--foreground);
	}

	.settings-nav a:focus-visible {
		outline: 2px solid var(--primary);
		outline-offset: 2px;
	}

	.settings-content {
		min-width: 0;
	}

	.section {
		border-top: 1px solid var(--border);
		padding: 1.5rem 0 2rem;
		scroll-margin-top: 1.5rem;
	}

	.section:first-child {
		border-top: 0;
		padding-top: 0;
	}

	.section-head {
		display: flex;
		align-items: flex-start;
		justify-content: space-between;
		gap: 1rem;
		margin-bottom: 1.1rem;
	}

	.section-head h2 {
		margin: 0;
		font: 700 1.15rem var(--app-font-display);
		letter-spacing: -0.02em;
	}

	.section-head p {
		max-width: 44rem;
		margin: 0.25rem 0 0;
		color: var(--muted-foreground);
		font-size: 0.84rem;
		line-height: 1.55;
	}

	.save-status {
		min-width: 4.5rem;
		color: var(--muted-foreground);
		font-size: 0.74rem;
		text-align: right;
	}

	.theme-options {
		display: grid;
		grid-template-columns: repeat(3, minmax(0, 1fr));
		gap: 0.6rem;
	}

	.theme-option {
		display: flex;
		align-items: flex-start;
		gap: 0.6rem;
		border: 1px solid var(--border);
		border-radius: 0.4rem;
		padding: 0.7rem 0.8rem;
		cursor: pointer;
	}

	.theme-option:hover {
		border-color: var(--border-strong);
	}

	.theme-option:has(:checked) {
		border-color: var(--primary);
		background: var(--accent-soft);
	}

	.theme-option:has(:focus-visible) {
		outline: 2px solid var(--primary);
		outline-offset: 2px;
	}

	.theme-dot {
		width: 0.65rem;
		height: 0.65rem;
		flex: 0 0 auto;
		margin-top: 0.25rem;
		border: 1px solid var(--border-strong);
		border-radius: 50%;
	}

	.theme-option:has(:checked) .theme-dot {
		border-color: var(--primary);
		background: var(--primary);
		box-shadow: inset 0 0 0 2px var(--card);
	}

	.theme-copy {
		min-width: 0;
	}

	.theme-name {
		display: block;
		font-size: 0.84rem;
		font-weight: 600;
	}

	.theme-description {
		display: block;
		color: var(--muted-foreground);
		font-size: 0.74rem;
		line-height: 1.4;
	}

	.toggle-list {
		border-top: 1px solid var(--border);
	}

	.toggle-list :global(.toggle-row) {
		display: flex;
		align-items: flex-start;
		width: 100%;
		border-bottom: 1px solid var(--border);
		padding: 0.8rem 0;
	}

	.toggle-list :global(.toggle-row label) {
		align-items: flex-start;
		width: 100%;
	}

	.toggle-name {
		display: block;
		font-size: 0.86rem;
		font-weight: 600;
	}

	.toggle-description {
		display: block;
		margin-top: 0.1rem;
		color: var(--muted-foreground);
		font-size: 0.76rem;
		line-height: 1.45;
	}

	.password-form {
		display: grid;
		gap: 1rem;
		max-width: 30rem;
	}

	.form-actions {
		display: flex;
		justify-content: flex-start;
	}

	.notice {
		border-left: 2px solid var(--primary);
		padding: 0.8rem 1rem;
		background: var(--surface-soft);
	}

	.notice-title {
		margin: 0;
		font-size: 0.82rem;
		font-weight: 600;
	}

	.notice p {
		margin: 0;
		color: var(--muted-foreground);
		font-size: 0.78rem;
		line-height: 1.5;
	}

	.notice p + p {
		margin-top: 0.2rem;
	}

	.alert {
		border-left-color: var(--destructive);
	}

	.alert h2 {
		color: var(--destructive);
	}

	.alert form {
		margin-top: 0.75rem;
	}

	.readonly-row {
		display: flex;
		align-items: baseline;
		gap: 1rem;
		border-top: 1px solid var(--border);
		border-bottom: 1px solid var(--border);
		padding: 0.7rem 0;
	}

	.readonly-row span {
		color: var(--muted-foreground);
		font-size: 0.8rem;
	}

	.readonly-row strong {
		font-size: 0.88rem;
		font-weight: 600;
	}

	.account-note {
		margin: 0.75rem 0 0;
		color: var(--muted-foreground);
		font-size: 0.82rem;
	}

	.account-note a {
		color: var(--primary-text);
		font-weight: 600;
		text-decoration: none;
	}

	.account-note a:hover {
		text-decoration: underline;
	}

	@media (max-width: 900px) {
		.settings-layout {
			grid-template-columns: minmax(0, 1fr);
			gap: 1rem;
		}

		.settings-nav {
			position: static;
			flex-direction: row;
			flex-wrap: wrap;
			gap: 0.2rem 1rem;
			overflow-x: auto;
		}

		.settings-nav a {
			border-left: 0;
			border-bottom: 2px solid transparent;
			padding: 0.2rem 0;
		}

		.settings-nav a:hover {
			border-bottom-color: var(--border-strong);
		}
	}

	@media (max-width: 620px) {
		.theme-options {
			grid-template-columns: minmax(0, 1fr);
		}
	}
</style>
