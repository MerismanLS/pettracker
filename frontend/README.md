# ПитомецТрекер — фронтенд

React + TypeScript + Vite. Подробное описание архитектуры — в `../ARCHITECTURE-frontend.md`.

## Запуск

```bash
npm install
npm run dev:mock   # без бэкенда, данные в памяти браузера → http://localhost:5173
npm run dev        # с бэкендом на :8000 (адрес меняется в .env, см. .env.example)
npm run build      # сборка в dist/ — её отдаёт бэкенд
npm run typecheck  # только проверка типов
```

Требуется Node.js 18+.
