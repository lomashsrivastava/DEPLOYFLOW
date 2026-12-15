# DEPLOYFLOW — Release Tag Integrity Report

**Audit Date:** 2026-12-15  
**Mode:** Strictly Read-Only

## 1. Git References Observed

- **Current `HEAD` Commit:** `840b226cc11c5eaf12a0a494eaefb735bff91cc1` (`docs: add portfolio release documentation, demo walkthrough, and 17-step E2E demo`)
- **`v1.0.0-rc1` Tagged Commit:** `b275c0ba4a755ed5a7b109acb5f43aa6507f847a` (`fix: restore OIDC callback schema fields and HTTP security headers`)
- **`v1.0.0-rc1` Tag Object:** `a57659bb29a84c8d57c74cd00a96d40ba345d761` (`refs/tags/v1.0.0-rc1`)
- **Portfolio Documentation/Demo Commit (`840b226`) Ancestor of `v1.0.0-rc1`:** **`False`** (`v1.0.0-rc1` points to `HEAD~1`, before the portfolio documentation and demo commit).

## 2. Working Tree Status (`git status --short`)

The working tree is currently **dirty** (`10` modified files):
- `M docs/ARCHITECTURE.md`
- `M docs/DEMO_GUIDE.md`
- `M docs/DEMO_WALKTHROUGH.md`
- `M docs/FINAL_RELEASE_CHECKLIST.md`
- `M docs/INSTALLATION_GUIDE.md`
- `M docs/KNOWN_LIMITATIONS.md`
- `M docs/PORTFOLIO_RELEASE_REPORT.md`
- `M docs/REAL_VS_SIMULATED_INTEGRATIONS.md`
- `M docs/SECURITY_MODEL.md`
- `M scripts/run_portfolio_demo.py`

## 3. Required Files Presence in `v1.0.0-rc1` (`b275c0b`)

| File Path | Present in `v1.0.0-rc1` |
|---|---|
| `README.md` | `True` (older pre-portfolio version) |
| `docs/ARCHITECTURE.md` | `True` (older version) |
| `docs/PORTFOLIO_RELEASE_REPORT.md` | `False` |
| `docs/DEMO_GUIDE.md` | `False` |
| `docs/DEMO_WALKTHROUGH.md` | `False` |
| `docs/SECURITY_MODEL.md` | `False` |
| `docs/KNOWN_LIMITATIONS.md` | `False` |
| `scripts/run_portfolio_demo.py` | `False` |

## 4. Assessment & Recommended Release Action

- **`v1.0.0-rc1` does NOT contain** the final portfolio documentation or `scripts/run_portfolio_demo.py`, and the working tree currently has 10 modified files.
- **Do NOT move or overwrite `v1.0.0-rc1`.**
- **Recommended Action:**
  1. Inspect/commit (or restore, if unintentional) the 10 modified files in the working tree so `git status` is clean, and include `docs/RELEASE_TAG_INTEGRITY_REPORT.md`.
  2. Re-verify `pytest -v`, `vitest`, `tsc --noEmit`, `vite build`, and `scripts/run_portfolio_demo.py` on that clean `HEAD`.
  3. Create a new annotated tag **`v1.0.0-rc2`** pointing to the clean verified `HEAD` commit.
