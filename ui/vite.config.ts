import {defineConfig} from 'vite';

// Los datos salen de `deskops2 ui` (deskops2/surfaces/http.py), puerto 8091 por defecto.
export default defineConfig({
  oxc: {jsx: {runtime: 'automatic'}},
  server: {proxy: {'/api': 'http://127.0.0.1:8091'}},
});
