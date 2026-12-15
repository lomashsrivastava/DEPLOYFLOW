# DEPLOYFLOW — Batch 1 Full Regression Test Report

## 1. Backend Regression (`cd backend; ..\.venv\Scripts\pytest.exe -v`)
- **Result**: **37 passed, 0 failed, 1 warning** in 29.65s.
  - `test_auth_rbac_security.py` (Phase 1): 10 passed
  - `test_github_phase2.py` (Phase 2): 6 passed
  - `test_pipelines_phase3.py` (Phase 3): 5 passed
  - `test_builds_images_phase4.py` (Phase 4): 4 passed
  - `test_deployments_phase5.py` (Phase 5): 6 passed
  - `test_releases_phase6.py` (Phase 6): 1 passed
  - `test_terraform_phase7.py` (Phase 7): 1 passed
  - `test_kubernetes_phase8.py` (Phase 8): 1 passed
  - `test_observability_phase9.py` (Phase 9): 1 passed
  - `test_devsecops_phase10.py` (Phase 10 + Security Gate Enforcement + Capabilities): 2 passed

## 2. Frontend Regression (`cd frontend; npm test -- --run`)
- **Result**: **10 test files passed, 27 tests passed** (mocked API boundary).
  - Includes expanded tests for all 7 repaired Phase 7–8 pages (`Phase7Terraform.test.tsx`, `Phase8Kubernetes.test.tsx`).

## 3. Frontend Production Build (`cd frontend; npm run build`)
- **Result**: **Passed** (`tsc && vite build`, `✓ built in 6.91s`, `dist/assets/index-BxxbBltZ.js` 334.48 kB).
