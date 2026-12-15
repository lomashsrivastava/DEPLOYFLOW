# DEPLOYFLOW — Phase 9 Alerting Guide

Create alert rules (`POST /observability/alerts/rules`), fire deduplicated alerts (`POST /observability/alerts/fire`), and acknowledge/resolve via `/observability/alerts/events/{id}/acknowledge|resolve`. External Slack/Teams/Email delivery requires configured webhook/SMTP credentials.
