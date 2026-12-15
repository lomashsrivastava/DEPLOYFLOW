# DEPLOYFLOW — Phase 1 Test Report

## 1. Backend & Integration Tests (`pytest`)
Command: `..\.venv\Scripts\pytest.exe -v` (in `backend/`)  
Result: **10 passed, 0 failed** in `4.20s`

| Test Case | Scope | Result |
| :--- | :--- | :--- |
| `test_health_and_readiness_postgres_redis` | Live PostgreSQL 16 + Redis 7 connectivity | **PASSED** |
| `test_all_23_tables_present_and_alembic_current` | Verifies all 23 tables exist in `public` schema | **PASSED** |
| `test_registration_and_duplicate_email_rejection` | User registration + `409 Conflict` duplicate email | **PASSED** |
| `test_login_invalid_password_and_invalid_input` | Wrong password (`401`) + invalid payload (`422`) | **PASSED** |
| `test_access_token_validation_and_expired_rejection` | Valid JWT `/auth/me` + expired JWT (`401`) | **PASSED** |
| `test_refresh_rotation_and_reuse_detection` | Rotation + reuse revokes entire token family | **PASSED** |
| `test_organization_rbac_and_cross_org_idor_prevention` | Viewer write rejection (`403`) + outsider IDOR (`403`) | **PASSED** |
| `test_cross_organization_database_fk_violation` | PostgreSQL `IntegrityError` on cross-org FK insert | **PASSED** |
| `test_audit_event_ownership` | Global vs organization-scoped `audit_events` | **PASSED** |
| `test_multifernet_encryption_rotation_and_log_redaction` | `MultiFernet` encrypt/decrypt/rotate + `redact_secrets` | **PASSED** |

## 2. Frontend Component Tests (`vitest`)
Command: `npm test` (in `frontend/`)  
Result: **5 passed, 0 failed** in `4.40s`

| Test Case | Result |
| :--- | :--- |
| Redirects unauthenticated users from protected route to `/login` | **PASSED** |
| Renders registration form and validates password length | **PASSED** |
| Displays API error on failed login (`401`) | **PASSED** |
| Renders dashboard with API data and sidebar navigation | **PASSED** |
| Renders empty state for future-phase placeholder pages | **PASSED** |

## 3. Frontend Type-Check & Production Build
Command: `npm run build` (`tsc && vite build`)  
Result: **PASSED** (`dist/` built in `5.16s`, 0 TypeScript errors).
