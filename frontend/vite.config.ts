import { defineConfig, loadEnv } from 'vite';
import react from '@vitejs/plugin-react';

// В режиме разработки Vite проксирует /api на бэкенд, поэтому фронтенд
// и бэкенд выглядят для браузера как один сервер (нет проблем с CORS).
// В продакшене собранную папку dist/ отдаёт сам бэкенд — прокси не нужен.
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, '.', '');
  return {
    plugins: [react()],
    server: {
      port: 5173,
      proxy: {
        '/api': {
          target: env.VITE_API_PROXY_TARGET || 'http://localhost:8000',
          changeOrigin: true,
        },
      },
    },
    build: {
      outDir: 'dist',
      sourcemap: true,
    },
  };
});
