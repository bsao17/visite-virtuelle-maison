import { defineConfig } from 'vite';

export default defineConfig({
  // GitHub Pages serves project sites below /<repository-name>/.
  base: process.env.VITE_BASE_PATH || '/',
});
