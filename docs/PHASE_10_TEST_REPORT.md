# DEPLOYFLOW — Phase 10 Test Report

## 1. Backend Test Results
- Command: `cd backend; ..\.venv\Scripts\pytest.exe -v`
- Result: **36 passed, 0 failed** (Phases 1–10 full regression).
- Phase 10 suite (`backend/tests/test_devsecops_phase10.py`):
  - Simulated Trivy, Gitleaks, Semgrep, and Checkov scans (`simulate_findings` / mocked CLI fallback).
  - Secret redaction verified (`ghp_...` redacted in persisted scan findings).
  - Vulnerability deduplication verified across repeated Trivy scans.
  - Blocking `SecurityPolicy` & `evaluate_security_gate` verified.
  - Release promotion blocked when critical vulnerabilities or missing signature violate policy.
  - Cosign image signing + time-bounded `SecurityPolicyException` verified to unblock gate & promotion.
  - Notification cooldown deduplication (`sent` -> `deduplicated`) verified.
  - Cross-organization IDOR (`404`) verified.

## 2. Frontend Test Results
- Command: `cd frontend; npm test -- --run`
- Result: **10 test files passed, 25 tests passed** (including `src/test/Phase10Security.test.tsx`).
- Production build (`npm run build`): verified.

> Note: Scanner CLIs (`trivy`, `gitleaks`, `semgrep`, `checkov`, `cosign`) and external Slack/Teams/SMTP webhooks were tested via deterministic simulated mode and never claimed as live external executions.
