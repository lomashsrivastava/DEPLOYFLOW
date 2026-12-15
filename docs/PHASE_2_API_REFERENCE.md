# DEPLOYFLOW — Phase 2 API Reference

All endpoints except `/webhooks/github` and `/integrations/github/callback` require a valid `Authorization: Bearer <access_token>` header and enforce organization-scoped RBAC via `org_id`.

## GitHub OAuth & Integrations
- `GET /api/v1/integrations/github/connect?org_id={uuid}` (`admin`+) — Returns `{ authorization_url, state }`.
- `GET /api/v1/integrations/github/callback?code=...&state=...` — Validates state/PKCE, stores encrypted token, redirects to frontend.
- `GET /api/v1/integrations/github?org_id={uuid}` (`viewer`+) — Lists organization integrations (no tokens).
- `GET /api/v1/integrations/github/{integration_id}?org_id={uuid}` (`viewer`+)
- `POST /api/v1/integrations/github/{integration_id}/validate?org_id={uuid}` (`admin`+)
- `DELETE /api/v1/integrations/github/{integration_id}?org_id={uuid}` (`admin`+) — Revokes stored token & marks `disconnected`.

## Repositories & Webhooks
- `GET /api/v1/repositories?org_id={uuid}&search=&visibility=&archived=&page=1&per_page=20` (`viewer`+)
- `POST /api/v1/repositories/sync?org_id={uuid}` (`developer`+)
- `GET /api/v1/repositories/{repository_id}?org_id={uuid}` (`viewer`+)
- `POST /api/v1/repositories/{repository_id}/sync?org_id={uuid}` (`developer`+)
- `PATCH /api/v1/repositories/{repository_id}?org_id={uuid}` (`admin`+)
- `POST /api/v1/repositories/{repository_id}/webhook?org_id={uuid}` (`admin`+)
- `GET /api/v1/repositories/{repository_id}/webhook?org_id={uuid}` (`viewer`+)
- `DELETE /api/v1/repositories/{repository_id}/webhook?org_id={uuid}` (`admin`+)
- `POST /api/v1/webhooks/github` — Public receiver verified by `X-Hub-Signature-256` & `X-GitHub-Delivery`.
