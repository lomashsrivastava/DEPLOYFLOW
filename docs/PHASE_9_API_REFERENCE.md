# DEPLOYFLOW — Phase 9 API Reference

All endpoints under `/api/v1/observability` with `?org_id=<uuid>`:
- `GET /metrics`, `GET /metrics/prometheus`
- `GET /logs`, `POST /logs`, `GET /traces`
- `GET /alerts/rules`, `POST /alerts/rules`, `GET /alerts/events`, `POST /alerts/fire`, `POST /alerts/events/{id}/acknowledge`, `POST /alerts/events/{id}/resolve`
- `GET /slos`, `POST /slos`
