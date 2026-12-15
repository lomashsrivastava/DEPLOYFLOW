# DEPLOYFLOW — Phase 2 Webhook Guide

## 1. Production & Local Setup
- **Production**: Set `GITHUB_WEBHOOK_CALLBACK_URL=https://your-domain.example.com/api/v1/webhooks/github` in `.env`.
- **Local Development**: Keep the API bound to `127.0.0.1:8000` by default. To test live GitHub webhooks locally, run a temporary HTTPS tunnel (e.g., `cloudflared tunnel --url http://127.0.0.1:8000`) and set `GITHUB_WEBHOOK_CALLBACK_URL` to the tunnel's HTTPS URL.
- If `GITHUB_WEBHOOK_CALLBACK_URL` is unset or GitHub returns `403`, DEPLOYFLOW marks the repository `manual_required` and provides manual setup instructions.

## 2. Signature Verification & Idempotency
- Every incoming `POST /api/v1/webhooks/github` request is capped at `1 MiB` (`GITHUB_WEBHOOK_MAX_BODY_SIZE`).
- `X-Hub-Signature-256` is verified against the raw request bytes using `hmac.compare_digest`.
- `X-GitHub-Delivery` is inserted atomically into `webhook_deliveries` (`UNIQUE(repository_id, delivery_id)`). Duplicate deliveries return `{"status": "duplicate"}` without re-processing.
- Supported events: `push`, `pull_request`, `create`, `delete`, `repository`, `ping`. Unsupported events are safely recorded as `ignored`.
