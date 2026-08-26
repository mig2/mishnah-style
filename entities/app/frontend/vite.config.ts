import { defineConfig } from 'vite';

export default defineConfig({
  server: {
    // Listen on all interfaces so the tailnet can reach the dev server.
    // The backend stays on loopback — it is only ever reached via the proxy below.
    host: true,
    allowedHosts: ['matts-macbook-pro-2.tailb9f0ce.ts.net'],
    proxy: {
      '/api': 'http://localhost:8000',
      // the rendered entity site and the masechot it links to
      '/site': 'http://localhost:8000',
      '/masechot': 'http://localhost:8000',
    },
  },
});
