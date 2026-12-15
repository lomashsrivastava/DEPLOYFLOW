# DEPLOYFLOW — Environment Variables Reference

All secrets must be supplied via `.env` (excluded from Git) or your secret manager. Never reuse development secrets in production.

| Variable | Purpose | Required in Prod |
|---|---|---|
| `APP_ENV` | `development` or `production` | Yes (`production`) |
| `DATABASE_URL` | PostgreSQL connection URI | Yes |
| `REDIS_URL` | Redis broker/state URI | Yes |
| `JWT_SECRET_KEY` | HS256 signing key (64+ random chars) | Yes |
| `ENCRYPTION_KEYS` | Comma-separated MultiFernet keys (newest first) | Yes |
| `CORS_ORIGINS` | Comma-separated allowed frontend origins | Yes |
| `GITHUB_CLIENT_ID` / `GITHUB_CLIENT_SECRET` | GitHub OAuth app credentials | Optional (for live OAuth) |
| `GHCR_TOKEN` / `GHCR_USERNAME` | GHCR registry credentials | Optional |
| `OPENAI_API_KEY` / `GEMINI_API_KEY` / `OLLAMA_BASE_URL` | External AI providers | Optional (deterministic fallback active) |
