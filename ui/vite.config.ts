import {defineConfig} from 'vite';
import stylex from '@stylexjs/unplugin';

// Los datos salen de `deskops2 ui` (deskops2/surfaces/http.py), puerto 8091 por defecto.
// El plugin de StyleX compila los `stylex.create` de las plantillas de Astryx (solo nuestro src/).
export default defineConfig({
  plugins: [stylex.vite({useCSSLayers: true})],
  oxc: {jsx: {runtime: 'automatic'}},
  server: {proxy: {'/api': 'http://127.0.0.1:8091'}},
});
