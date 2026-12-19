import { defineConfig } from 'vite';
import { resolve } from 'path';
// two pages: the original VELORA GT (index.html) and the M5 page (m5.html)
export default defineConfig({ base: './', build: { chunkSizeWarningLimit: 900, target: 'es2020', rollupOptions: { input: { main: resolve(__dirname, 'index.html'), m5: resolve(__dirname, 'm5.html') } } } });
