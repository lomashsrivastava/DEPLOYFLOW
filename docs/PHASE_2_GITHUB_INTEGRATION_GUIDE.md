# DEPLOYFLOW — Phase 2 GitHub Integration Guide

## 1. Required OAuth Scopes
DEPLOYFLOW requests the minimum scopes needed for Phase 2–3:
- `read:user`: Reads the authenticated GitHub user's numeric ID and login name.
- `repo`: Discovers authorized public/private repositories and registers repository webhooks.

## 2. GitHub OAuth App Setup
1. In GitHub → **Settings → Developer settings → OAuth Apps → New OAuth App**:
   - **Homepage URL**: `http://127.0.0.1:5173`
   - **Authorization callback URL**: `http://127.0.0.1:8000/api/v1/integrations/github/callback`
2. Set `GITHUB_CLIENT_ID` and `GITHUB_CLIENT_SECRET` in `.env` (never commit `.env`).
3. Restart the backend API.

## 3. Repository Synchronization
- Click **Connect GitHub** on the **Repositories** page (requires `owner` or `admin` role).
- Click **Sync Repositories** to paginate `/user/repos`, upsert metadata by `(organization_id, github_repo_id)`, detect archived repos, and soft-mark removed repos as `inaccessible` without deleting history.
