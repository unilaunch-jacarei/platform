import {
	AdditiveBlending, Camera, Color, DataTexture, HalfFloatType, LinearFilter,
	Mesh, NoBlending, PlaneGeometry, RawShaderMaterial, RGBAFormat, Scene,
	Vector2, Vector4, WebGLRenderer, WebGLRenderTarget
} from 'three';
import plano from './plano.glsl?raw';
import ponteiro from './ponteiro.glsl?raw';
import adveccao from './adveccao.glsl?raw';
import impulso from './impulso.glsl?raw';
import divergencia from './divergencia.glsl?raw';
import poisson from './poisson.glsl?raw';
import pressao from './pressao.glsl?raw';
import cor from './cor.glsl?raw';

export function iniciarSimulacao(elemento: HTMLElement, painel: boolean) {
	const tela = document.createElement('canvas');
	const contexto = tela.getContext('webgl2', { alpha: true, antialias: false, depth: false });
	if (!contexto?.getExtension('EXT_color_buffer_float')) {
		contexto?.getExtension('WEBGL_lose_context')?.loseContext();
		return;
	}
	const motor = new WebGLRenderer({ canvas: tela, context: contexto, alpha: true });
	motor.autoClear = false;
	motor.setClearColor(0, 0);
	motor.setPixelRatio(Math.min(devicePixelRatio, 2));

	const cena = new Scene();
	const camera = new Camera();
	const geometria = new PlaneGeometry(2, 2);
	const pincel = new PlaneGeometry(1, 1);
	const malha = new Mesh(geometria, new RawShaderMaterial());
	malha.frustumCulled = false;
	cena.add(malha);
	malha.material.dispose();

	const dimensoes = new Vector2();
	const pixel = new Vector2();
	const posicao = new Vector2();
	const anterior = new Vector2();
	const forca = new Vector2();
	const centro = new Vector2();
	const alvo = new Vector2();
	const direcao = new Vector2();
	const raio = painel ? 100 : 120;

	function superficie() {
		return new WebGLRenderTarget(1, 1, {
			type: HalfFloatType, minFilter: LinearFilter, magFilter: LinearFilter, depthBuffer: false
		});
	}
	const velocidade = superficie();
	const transporte = superficie();
	const divergente = superficie();
	const pressoes = [superficie(), superficie()];
	const superficies = [velocidade, transporte, divergente, ...pressoes];

	const cores = ['#5227FF', '#FF9FFC', '#B497CF'].flatMap(hex => {
		const { r, g, b } = new Color(hex);
		return [r, g, b, 1].map(valor => Math.round(255 * valor));
	});
	const paleta = new DataTexture(new Uint8Array(cores), 3, 1, RGBAFormat);
	paleta.minFilter = paleta.magFilter = LinearFilter;
	paleta.needsUpdate = true;

	function material(fragmentShader: string, valores: Record<string, unknown>, vertexShader = plano) {
		const parametros = { px: pixel, boundarySpace: pixel, dt: 0.014, ...valores };
		return new RawShaderMaterial({
			vertexShader, fragmentShader, depthTest: false, depthWrite: false,
			blending: NoBlending,
			uniforms: Object.fromEntries(Object.entries(parametros).map(([nome, value]) => [nome, { value }]))
		});
	}
	const transportar = material(adveccao, { velocity: velocidade.texture, isBFECC: true, fboSize: dimensoes });
	const injetar = material(impulso, { center: centro, force: forca, scale: new Vector2(raio, raio) }, ponteiro);
	injetar.transparent = true;
	injetar.blending = AdditiveBlending;
	const divergir = material(divergencia, { velocity: transporte.texture });
	const resolver = material(poisson, { pressure: pressoes[0].texture, divergence: divergente.texture });
	const projetar = material(pressao, { pressure: pressoes[0].texture, velocity: transporte.texture });
	const colorir = material(cor, {
		velocity: velocidade.texture, palette: paleta, bgColor: new Vector4(0, 0, 0, 0), boundarySpace: new Vector2()
	});

	function renderizar(etapa: RawShaderMaterial, destino: WebGLRenderTarget | null) {
		malha.material = etapa;
		malha.geometry = etapa === injetar ? pincel : geometria;
		motor.setRenderTarget(destino);
		motor.render(cena, camera);
	}

	function redimensionar() {
		const largura = Math.max(1, elemento.clientWidth);
		const altura = Math.max(1, elemento.clientHeight);
		motor.setSize(largura, altura, false);
		dimensoes.set(Math.max(1, Math.round(largura / 2)), Math.max(1, Math.round(altura / 2)));
		pixel.set(1 / dimensoes.x, 1 / dimensoes.y);
		for (const superficie of superficies) superficie.setSize(dimensoes.x, dimensoes.y);
	}

	let ultimaInteracao = performance.now();
	let ultimoQuadro = ultimaInteracao;
	let dentro = false;
	let automatico = false;
	let inicioAutomatico = ultimoQuadro;
	let visivel = false;
	let quadro = 0;

	function mover(evento: PointerEvent) {
		const area = tela.getBoundingClientRect();
		dentro = evento.clientX >= area.left && evento.clientX <= area.right &&
			evento.clientY >= area.top && evento.clientY <= area.bottom;
		if (!dentro) return;
		ultimaInteracao = performance.now();
		posicao.set(2 * (evento.clientX - area.left) / area.width - 1, 1 - 2 * (evento.clientY - area.top) / area.height);
	}
	function sair() { dentro = false; }

	function animar(agora: number) {
		const intervalo = Math.min((agora - ultimoQuadro) / 1000, 0.05);
		ultimoQuadro = agora;
		const repouso = !dentro && agora - ultimaInteracao >= (painel ? 3000 : 1000);
		if (repouso) {
			if (!automatico) inicioAutomatico = agora;
			if (!automatico || posicao.distanceTo(alvo) < 0.01) alvo.random().multiplyScalar(1.6).subScalar(0.8);
			const rampa = Math.min(1, (agora - inicioAutomatico) / 600);
			const passo = intervalo * (painel ? 0.5 : 0.7) * rampa * rampa * (3 - 2 * rampa);
			direcao.subVectors(alvo, posicao);
			posicao.addScaledVector(direcao.normalize(), Math.min(passo, posicao.distanceTo(alvo)));
		}
		automatico = repouso;
		forca.subVectors(posicao, anterior).multiplyScalar(painel ? 10 : 15);
		if (automatico) forca.multiplyScalar(painel ? 2.2 : 3);
		anterior.copy(posicao);
		const limiteX = Math.max(0, 1 - (raio + 2) * pixel.x);
		const limiteY = Math.max(0, 1 - (raio + 2) * pixel.y);
		centro.set(Math.max(-limiteX, Math.min(limiteX, posicao.x)), Math.max(-limiteY, Math.min(limiteY, posicao.y)));
		renderizar(transportar, transporte);
		renderizar(injetar, transporte);
		renderizar(divergir, divergente);
		for (let i = 0; i < 32; i++) {
			resolver.uniforms.pressure.value = pressoes[i % 2].texture;
			renderizar(resolver, pressoes[(i + 1) % 2]);
		}
		renderizar(projetar, velocidade);
		renderizar(colorir, null);
		quadro = requestAnimationFrame(animar);
	}

	function atualizarAtividade() {
		cancelAnimationFrame(quadro);
		if (visivel && !document.hidden && !contexto?.isContextLost()) {
			ultimoQuadro = performance.now();
			quadro = requestAnimationFrame(animar);
		}
	}
	const tamanho = new ResizeObserver(redimensionar);
	const intersecao = new IntersectionObserver(([entrada]) => {
		visivel = entrada.isIntersecting;
		atualizarAtividade();
	});
	elemento.append(tela);
	redimensionar();
	tamanho.observe(elemento);
	intersecao.observe(elemento);
	window.addEventListener('pointermove', mover);
	window.addEventListener('pointerdown', mover);
	window.addEventListener('pointerup', fimDoToque);
	window.addEventListener('pointercancel', sair);
	document.documentElement.addEventListener('pointerleave', sair);
	document.addEventListener('visibilitychange', atualizarAtividade);
	tela.addEventListener('webglcontextlost', atualizarAtividade);
	function fimDoToque(evento: PointerEvent) { if (evento.pointerType !== 'mouse') sair(); }

	return () => {
		cancelAnimationFrame(quadro);
		tamanho.disconnect();
		intersecao.disconnect();
		window.removeEventListener('pointermove', mover);
		window.removeEventListener('pointerdown', mover);
		window.removeEventListener('pointerup', fimDoToque);
		window.removeEventListener('pointercancel', sair);
		document.documentElement.removeEventListener('pointerleave', sair);
		document.removeEventListener('visibilitychange', atualizarAtividade);
		tela.removeEventListener('webglcontextlost', atualizarAtividade);
		for (const superficie of superficies) superficie.dispose();
		for (const etapa of [transportar, injetar, divergir, resolver, projetar, colorir]) etapa.dispose();
		paleta.dispose();
		pincel.dispose();
		geometria.dispose();
		motor.dispose();
		motor.forceContextLoss();
		tela.remove();
	};
}
