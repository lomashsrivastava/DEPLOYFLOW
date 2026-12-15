# DEPLOYFLOW — Netlify Deployment Configuration

- **GitHub Repository:** `https://github.com/lomashsrivastava/DEPLOYFLOW`
- **Branch:** `release/v1.0.0`
- **Base Directory:** `frontend`
- **Build Command:** `npm run build`
- **Publish Directory:** `dist`
- **Node Version:** `24` (configured in `netlify.toml`)
- **SPA Fallback:** Configured in `netlify.toml` (`/* -> /index.html` status `200`)

## Environment Variables (Netlify Dashboard)
| Key | Value | Secret? |
|---|---|---|
| `VITE_API_BASE_URL` | `https://<your-render-backend>.onrender.com` | No (public) |

*Never place backend secrets (`JWT_SECRET_KEY`, `ENCRYPTION_KEYS`, `GITHUB_CLIENT_SECRET`, `DATABASE_URL`) in Netlify `VITE_*` variables.*

## Post-Deployment Verification
1. Open `https://<your-site>.netlify.app/login` and verify login/register calls target `https://<your-render-backend>.onrender.com/api/v1/...`.
2. Refresh `/pipelines` or `/catalog` directly in the browser to confirm SPA routing returns `index.html` (`200`).
