# DEPLOYFLOW — Phase 10 API Reference

All endpoints are scoped by `org_id` and enforce organization-level RBAC:

- `GET /api/v1/security/dashboard` (viewer)
- `GET /api/v1/security/scans` (viewer)
- `POST /api/v1/security/scans` (developer)
- `GET /api/v1/security/vulnerabilities` (viewer)
- `PATCH /api/v1/security/vulnerabilities/{vulnerability_id}` (admin)
- `GET /api/v1/security/policies` (viewer)
- `POST /api/v1/security/policies` (admin)
- `GET /api/v1/security/exceptions` (viewer)
- `POST /api/v1/security/exceptions` (admin)
- `POST /api/v1/security/images/{image_id}/sign` (developer)
- `GET /api/v1/security/images/{image_id}/verify` (viewer)
- `POST /api/v1/security/gates/evaluate` (developer)
- `GET /api/v1/security/notifications` (viewer)
- `POST /api/v1/security/notifications` (developer)
- `GET /api/v1/security/notification-preferences` (viewer)
- `PUT /api/v1/security/notification-preferences` (admin)
