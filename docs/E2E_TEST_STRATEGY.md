# DEPLOYFLOW — E2E Test Strategy

- **Backend E2E**: `pytest` with FastAPI `TestClient` against PostgreSQL 16 & Redis 7 (`core` Compose profile), using isolated per-test organizations/users and controlled doubles at external GitHub/scanner/cluster boundaries.
- **Frontend E2E**: Vitest + React Testing Library user-journey tests mocking `apiRequest` at the HTTP boundary and verifying production Vite builds (`tsc && vite build`).
