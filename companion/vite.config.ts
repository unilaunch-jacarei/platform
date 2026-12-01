import { fileURLToPath } from 'node:url';
import { defineConfig } from 'vite';
import { svelte } from '@sveltejs/vite-plugin-svelte';

export default defineConfig({
	plugins: [svelte()],
	resolve: { dedupe: ['svelte'] },
	clearScreen: false,
	server: {
		host: '127.0.0.1',
		port: 5174,
		strictPort: true,
		fs: {
			allow: [
				fileURLToPath(new URL('.', import.meta.url)),
				fileURLToPath(new URL('../frontend/src/lib/assets', import.meta.url)),
				fileURLToPath(new URL('../frontend/src/lib/styles/0-settings', import.meta.url)),
				fileURLToPath(new URL('../frontend/src/lib/components/atoms/BrandIcon', import.meta.url))
			]
		}
	},
	envPrefix: ['VITE_', 'TAURI_'],
	build: {
		target: 'es2021',
		sourcemap: false
	}
});
