# DEPLOYFLOW — Production Security Checklist

See [docs/PRODUCTION_SECURITY_CHECKLIST.md](docs/PRODUCTION_SECURITY_CHECKLIST.md) for the complete control checklist, plus:
- [x] `backend/Dockerfile` runs as non-root user `deployflow`
- [x] `frontend/Dockerfile` runs as non-root UID `101` (`nginxinc/nginx-unprivileged`)
- [x] `.dockerignore` files exclude `.env`, `.git`, `.venv`, `node_modules`, `data/`, `backups/`
- [x] Zero `VITE_*` backend secrets in Netlify configuration
