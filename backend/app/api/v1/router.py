from fastapi import APIRouter

from app.api.v1 import (
    ai,
    analytics,
    auth,
    builds_images,
    catalog,
    deployments,
    environments,
    github_integrations,
    gitops,
    governance,
    health,
    kubernetes,
    observability,
    organizations,
    pipelines,
    previews,
    progressive,
    releases,
    repositories,
    security,
    supply_chain,
    terraform,
    webhooks,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(organizations.router)
api_router.include_router(github_integrations.router)
api_router.include_router(repositories.router)
api_router.include_router(pipelines.router)
api_router.include_router(builds_images.router)
api_router.include_router(environments.router)
api_router.include_router(deployments.router)
api_router.include_router(releases.router)
api_router.include_router(terraform.router)
api_router.include_router(kubernetes.router)
api_router.include_router(observability.router)
api_router.include_router(gitops.router)
api_router.include_router(governance.router)
api_router.include_router(analytics.router)
api_router.include_router(ai.router)
api_router.include_router(catalog.router)
api_router.include_router(progressive.router)
api_router.include_router(previews.router)
api_router.include_router(security.router)
api_router.include_router(supply_chain.router)
api_router.include_router(webhooks.router)
