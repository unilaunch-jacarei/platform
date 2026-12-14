import { fileURLToPath } from 'node:url';
import { defineConfig } from 'vite';
import { svelte } from '@sveltejs/vite-plugin-svelte';

export default defineConfig({
	plugins: [svelte()],
	resolve: { dedupe: ['svelte'] },
	optimizeDeps: { exclude: ['@unilaunch/ui'] },
	clearScreen: false,
	server: {
		host: '127.0.0.1',
		port: 5174,
		strictPort: true,
		fs: {
			allow: [fileURLToPath(new URL('..', import.meta.url))]
		}
	},
	envPrefix: ['VITE_', 'TAURI_'],
	build: {
		target: 'es2021',
		sourcemap: false
	}
});
