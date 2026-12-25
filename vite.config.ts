import { defineConfig } from 'vite';

// Static-only PoC: relative base so the bundle also runs from a GitHub Pages
// project subpath (https://<user>.github.io/PKPilot0023/) without a server.
export default defineConfig({
  base: './',
  server: { host: '127.0.0.1', port: 5183, strictPort: false },
  preview: { host: '127.0.0.1', port: 4183, strictPort: true },
  build: {
    target: 'es2020',
    assetsInlineLimit: 0,
    sourcemap: false,
    cssCodeSplit: false,
    rollupOptions: {
      input: {
        main: 'index.html',
        inspector: 'inspector.html',
        studio: 'studio.html',
      },
    },
  },
});
