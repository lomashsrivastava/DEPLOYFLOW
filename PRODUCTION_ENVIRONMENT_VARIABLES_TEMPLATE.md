# DEPLOYFLOW — Production Environment Variables Template

| Variable | Service | Required | Secret | Format / Source |
|---|---|---|---|---|
| `VITE_API_BASE_URL` | Netlify | Yes | No | `https://<render-api>.onrender.com` |
| `APP_ENV` | Render API/Worker | Yes | No | `production` |
| `DEBUG` | Render API | Yes | No | `false` |
| `DATABASE_URL` | Render API/Worker | Yes | Yes | Render PostgreSQL Internal URL (`postgresql+psycopg://...`) |
| `REDIS_URL` | Render API/Worker/Beat | Yes | Yes | Render Key Value Internal URL (`redis://...`) |
| `JWT_SECRET_KEY` | Render API | Yes | Yes | 64+ random chars (`openssl rand -hex 32`) |
| `ENCRYPTION_KEYS` | Render API/Worker | Yes | Yes | Comma-separated Fernet keys (`Fernet.generate_key()`) |
| `CORS_ORIGINS` | Render API | Yes | No | `https://<site>.netlify.app` |
| `FRONTEND_URL` | Render API | Yes | No | `https://<site>.netlify.app` |
| `GITHUB_CLIENT_ID` | Render API | Optional | No | GitHub OAuth App |
| `GITHUB_CLIENT_SECRET` | Render API | Optional | Yes | GitHub OAuth App |
| `GITHUB_OAUTH_CALLBACK_URL` | Render API | Optional | No | `https://<render-api>.onrender.com/api/v1/integrations/github/callback` |
| `GITHUB_WEBHOOK_CALLBACK_URL` | Render API | Optional | No | `https://<render-api>.onrender.com/api/v1/webhooks/github` |
| `GHCR_TOKEN` / `GHCR_USERNAME` | Render Worker | Optional | Yes | GitHub PAT (`write:packages`) |
