import adapter from '@sveltejs/adapter-node';
import { sveltekit } from "@sveltejs/kit/vite";
import { defineConfig } from "vite";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig({
  plugins: [
    tailwindcss(),
    sveltekit({
      compilerOptions: {
        runes: ({ filename }) => filename.split(/[/\\]/).includes('node_modules') ? undefined : true
      },
      adapter: adapter()
    })
  ],
  ssr: {
    noExternal: ['@unilaunch/ui']
  },
  optimizeDeps: {
    exclude: ['@unilaunch/ui']
  }
});
