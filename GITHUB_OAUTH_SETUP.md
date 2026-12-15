# DEPLOYFLOW — GitHub OAuth & Webhook Setup

1. In GitHub → **Settings → Developer settings → OAuth Apps → New OAuth App**:
   - **Homepage URL:** `https://<your-site>.netlify.app`
   - **Authorization callback URL:** `https://<your-render-api>.onrender.com/api/v1/integrations/github/callback`
2. Set `GITHUB_CLIENT_ID` and `GITHUB_CLIENT_SECRET` in Render Web Service environment variables.
3. For repository webhooks, configure Payload URL `https://<your-render-api>.onrender.com/api/v1/webhooks/github` (`application/json`) with HMAC-SHA256 secret and events `push`, `pull_request`, `workflow_run`, `workflow_job`.
