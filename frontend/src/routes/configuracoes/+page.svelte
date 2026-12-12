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
</script>

<svelte:head>
	<title>Configurações | UniLaunch</title>
	<meta
		name="description"
		content="Ajuste a aparência, escolha as notificações que recebe, troque a senha e consulte o e-mail da conta."
	/>
</svelte:head>

<main class="min-h-[calc(100vh-4.4rem)] bg-background px-4 py-10 text-foreground sm:px-6">
	<div class="mx-auto flex w-full max-w-4xl flex-col gap-6">
		<header>
			<p class="text-[0.7rem] font-bold uppercase tracking-[0.2em] text-accent">Conta</p>
			<h1 class="mt-1 text-3xl font-extrabold tracking-tight sm:text-4xl">Configurações</h1>
			<p class="mt-2 max-w-2xl text-sm text-muted-foreground">
				Ajuste a aparência, escolha quais notificações receber, troque sua senha e consulte o e-mail
				da conta.
			</p>
		</header>

		{#if data.indisponivel}
			<section
				class="rounded-2xl border border-destructive/30 bg-card/80 p-6"
				role="alert"
				aria-labelledby="configuracoes-indisponivel"
			>
				<h2 id="configuracoes-indisponivel" class="text-lg font-bold">
					Não foi possível carregar suas Configurações
				</h2>
				<p class="mt-1 text-sm text-muted-foreground">
					O serviço de preferências está indisponível no momento. Sua conta e sua senha
					continuam disponíveis abaixo.
				</p>
				<form method="POST" action="?/recarregar" class="mt-4">
					<Button type="submit" variant="outline">Tentar novamente</Button>
				</form>
			</section>
		{:else}
			<section
				class="rounded-2xl border border-border bg-card/80 p-5 sm:p-7"
				aria-labelledby="aparencia-titulo"
			>
				<p class="text-[0.7rem] font-bold uppercase tracking-[0.18em] text-accent">Aparência</p>
				<h2 id="aparencia-titulo" class="mt-1 text-xl font-bold">Tema da interface</h2>
				<p class="mt-1 text-sm text-muted-foreground">
					O tema vale para todos os navegadores em que você entrar.
				</p>

				<form method="POST" action="?/tema" use:enhance={salvarTema} class="mt-5">
					<input
						type="hidden"
						name="notificar_interacoes"
						value={preferencias.notificar_interacoes}
					/>
					<input type="hidden" name="notificar_badges" value={preferencias.notificar_badges} />
					<input type="hidden" name="notificar_tarefas" value={preferencias.notificar_tarefas} />

					<fieldset>
						<legend class="sr-only">Tema da interface</legend>
						<div class="grid gap-3 sm:grid-cols-3">
							{#each TEMAS as opcao (opcao.valor)}
								<label
									class="flex cursor-pointer flex-col gap-1 rounded-xl border border-border bg-input-background p-4 transition-colors hover:border-accent has-[:checked]:border-primary has-[:checked]:bg-primary/10 has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-ring has-[:focus-visible]:ring-offset-2"
								>
									<input
										class="sr-only"
										type="radio"
										name="tema"
										value={opcao.valor}
										checked={preferencias.tema === opcao.valor}
									/>
									<span class="text-sm font-bold text-foreground">{opcao.rotulo}</span>
									<span class="text-xs text-muted-foreground">{opcao.descricao}</span>
								</label>
							{/each}
						</div>
					</fieldset>

					<FormAlert
						class="mt-4"
						variant="error"
						message={resultadoTema?.erro}
					/>
					<FormAlert class="mt-4" variant="success" message={resultadoTema?.sucesso} />

					<FormButton submitting={salvandoTema} loadingText="Salvando aparência…">
						Salvar aparência
					</FormButton>
				</form>
			</section>

			<section
				class="rounded-2xl border border-border bg-card/80 p-5 sm:p-7"
				aria-labelledby="notificacoes-titulo"
			>
				<p class="text-[0.7rem] font-bold uppercase tracking-[0.18em] text-accent">
					Notificações
				</p>
				<h2 id="notificacoes-titulo" class="mt-1 text-xl font-bold">Quais notificações receber</h2>
				<p class="mt-1 text-sm text-muted-foreground">
					A escolha vale para novas notificações. As que já existem continuam na sua lista até
					serem lidas ou removidas.
				</p>

				<form
					method="POST"
					action="?/notificacoes"
					use:enhance={salvarNotificacoes}
					class="mt-5"
				>
					<input type="hidden" name="tema" value={preferencias.tema} />

					<fieldset class="flex flex-col gap-3">
						<legend class="sr-only">Grupos de notificação</legend>
						{#each NOTIFICACOES as notificacao (notificacao.campo)}
							<div class="rounded-xl border border-border bg-input-background p-4">
								<FormCheckbox
									id={`notificacao-${notificacao.campo}`}
									name={notificacao.campo}
									checked={preferencias[notificacao.campo]}
								>
									<span class="block text-sm font-bold text-foreground">{notificacao.rotulo}</span>
									<span class="block text-xs font-normal text-muted-foreground">
										{notificacao.descricao}
									</span>
								</FormCheckbox>
							</div>
						{/each}
					</fieldset>

					<FormAlert class="mt-4" variant="error" message={resultadoNotificacoes?.erro} />
					<FormAlert class="mt-4" variant="success" message={resultadoNotificacoes?.sucesso} />

					<FormButton submitting={salvandoNotificacoes} loadingText="Salvando notificações…">
						Salvar notificações
					</FormButton>
				</form>
			</section>
		{/if}

		<section
			class="rounded-2xl border border-border bg-card/80 p-5 sm:p-7"
			aria-labelledby="seguranca-titulo"
		>
			<p class="text-[0.7rem] font-bold uppercase tracking-[0.18em] text-accent">Segurança</p>
			<h2 id="seguranca-titulo" class="mt-1 text-xl font-bold">Trocar senha</h2>
			<p class="mt-1 text-sm text-muted-foreground">
				Informe a senha atual para confirmar a troca. A nova senha precisa ter pelo menos
				{SENHA_MINIMA} caracteres e ser diferente da atual.
			</p>

			<form
				method="POST"
				action="?/senha"
				use:enhance={alterarSenha}
				class="mt-5 flex flex-col gap-4"
			>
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

				<div class="rounded-xl border border-border bg-surface-soft/60 p-4 text-sm">
					<p class="font-semibold text-foreground">Outras sessões continuam válidas</p>
					<p class="mt-1 text-muted-foreground">
						Trocar a senha não encerra sessões abertas. Elas, inclusive a do Platform
						Companion, permanecem ativas até o token expirar, em cerca de sete dias.
					</p>
				</div>

				<FormAlert variant="error" message={resultadoSenha?.erro} />
				<FormAlert variant="success" message={resultadoSenha?.sucesso} />

				<FormButton submitting={salvandoSenha} loadingText="Alterando senha…">
					Alterar senha
				</FormButton>
			</form>
		</section>

		<section
			class="rounded-2xl border border-border bg-card/80 p-5 sm:p-7"
			aria-labelledby="conta-titulo"
		>
			<p class="text-[0.7rem] font-bold uppercase tracking-[0.18em] text-accent">Conta</p>
			<h2 id="conta-titulo" class="mt-1 text-xl font-bold">E-mail cadastrado</h2>
			<p class="mt-1 text-sm text-muted-foreground">
				O e-mail identifica sua conta e por isso é somente leitura.
			</p>

			<div class="mt-5 max-w-md">
				<FormField
					id="conta-email"
					label="E-mail"
					type="email"
					readonly
					value={data.email}
					description="Para trocar o e-mail, fale com o suporte."
				/>
			</div>

			<p class="mt-3 text-sm text-muted-foreground">
				Fale com o suporte em
				<a class="font-semibold text-accent hover:underline" href="mailto:unilaunchorg@gmail.com">
					unilaunchorg@gmail.com
				</a>
				para atualizar o endereço.
			</p>
		</section>
	</div>
</main>
