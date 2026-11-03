import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    proxy: {
      '/auth': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/orders': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/conversations': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/support-cases': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/action-requests': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/approvals': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/policies': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/quotes': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/agent': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/system': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/products': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/customer': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
  },
});
