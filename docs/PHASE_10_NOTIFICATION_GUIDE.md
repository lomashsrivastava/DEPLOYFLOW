# DEPLOYFLOW — Notification & Cooldown Deduplication Guide

- **Preferences**: `PUT /api/v1/security/notification-preferences?org_id=<uuid>` configures `channel` (`email`, `slack`, `teams`), `min_severity` (`info`, `warning`, `critical`), and `cooldown_seconds`.
- **Dispatch**: `POST /api/v1/security/notifications?org_id=<uuid>` checks recent `"sent"` notifications for `(organization_id, channel, event_type, recipient)` within `cooldown_seconds`; duplicates are recorded with `status = "deduplicated"`.
