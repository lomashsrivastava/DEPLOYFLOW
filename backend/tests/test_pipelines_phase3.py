import hashlib
import hmac
import json
import uuid

import pytest

from app.database.session import SessionLocal
from app.models.github import GitHubIntegration, Repository
from app.models.identity import User
from app.models.pipeline import Pipeline
from app.security.crypto import encrypt_secret
from app.services import pipeline_execution_service, pipeline_service
from app.services.github_client import GitHubAPIError
from app.services.pipeline_yaml_service import (
    SafePipelineYAMLError,
    generate_github_actions_workflow,
    parse_and_validate_pipeline_yaml,
)


def _unique_email(prefix: str = "pl") -> str:
    return f"{prefix}.{uuid.uuid4().hex[:8]}@example.com"


def _setup_org_repo(client, prefix: str = "pl"):
    email = _unique_email(prefix)
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": f"{prefix} User", "password": "Password123!"},
    ).json()
    tokens = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "Password123!"},
    ).json()
    hdr = {"Authorization": f"Bearer {tokens['access_token']}"}
    org_id = client.get("/api/v1/organizations", headers=hdr).json()[0]["id"]

    gh_repo_id = int(uuid.uuid4().int % 1_000_000_000)
    with SessionLocal() as db:
        integ = GitHubIntegration(
            organization_id=uuid.UUID(org_id),
            user_id=uuid.UUID(reg["id"]),
            github_user_id=int(uuid.uuid4().int % 1_000_000),
            github_account_login="ci-bot",
            encrypted_access_token=encrypt_secret("gho_ci_secret_token"),
            status="connected",
        )
        db.add(integ)
        db.flush()
        repo = Repository(
            organization_id=uuid.UUID(org_id),
            integration_id=integ.id,
            github_repo_id=gh_repo_id,
            full_name="acme/backend-ci",
            default_branch="main",
            is_private=True,
            encrypted_webhook_secret=encrypt_secret("wh_secret_123"),
            webhook_status="registered",
        )
        db.add(repo)
        db.commit()
        repo_id = str(repo.id)
    return reg, hdr, org_id, repo_id, gh_repo_id


class FakeActionsGitHubClient:
    def __init__(self, *, fail_publish_403=False, empty_runs=False):
        self.fail_publish_403 = fail_publish_403
        self.empty_runs = empty_runs
        self.run_status = "in_progress"
        self.run_conclusion = None

    def get_file_contents(self, access_token: str, **kwargs):
        return None

    def create_or_update_file(self, access_token: str, **kwargs):
        if self.fail_publish_403:
            raise GitHubAPIError(403, "Resource not accessible by integration")
        return {"commit": {"sha": "deadbeef1234567890"}}

    def list_workflows(self, access_token: str, **kwargs):
        return [{"id": 555001, "path": ".github/workflows/deployflow-test.yml"}]

    def dispatch_workflow(self, access_token: str, **kwargs):
        return None

    def list_workflow_runs(self, access_token: str, **kwargs):
        if self.empty_runs:
            return []
        return [
            {
                "id": 888001,
                "run_attempt": 1,
                "head_sha": "abc123",
                "html_url": "https://github.com/acme/backend-ci/actions/runs/888001",
                "status": self.run_status,
                "conclusion": self.run_conclusion,
            }
        ]

    def get_workflow_run(self, access_token: str, **kwargs):
        return {
            "id": 888001,
            "status": "completed",
            "conclusion": "success",
            "head_sha": "abc123",
            "html_url": "https://github.com/acme/backend-ci/actions/runs/888001",
            "run_started_at": "2026-12-14T10:00:00Z",
            "updated_at": "2026-12-14T10:02:00Z",
        }

    def list_workflow_run_jobs(self, access_token: str, **kwargs):
        return [
            {
                "id": 999001,
                "name": "lint__code_lint",
                "runner_name": "ubuntu-latest",
                "status": "completed",
                "conclusion": "success",
                "html_url": "https://github.com/acme/backend-ci/actions/runs/888001/job/999001",
                "started_at": "2026-12-14T10:00:05Z",
                "completed_at": "2026-12-14T10:01:00Z",
            }
        ]

    def get_job_logs(self, access_token: str, **kwargs):
        return "Running step...\nAuthorization: Bearer ghp_secret1234567890\nDone!"

    def cancel_workflow_run(self, access_token: str, **kwargs):
        return None

    def rerun_workflow_run(self, access_token: str, **kwargs):
        return None


def test_safe_yaml_rejects_duplicates_anchors_cycles_bad_runners_and_actions():
    dup_yaml = """
version: "1"
name: "Dup"
name: "Dup2"
repository: {id: "r1", branch: "main"}
stages:
  - name: lint
    jobs:
      - name: j1
        steps:
          - run: echo ok
"""
    with pytest.raises(SafePipelineYAMLError, match="Duplicate YAML key"):
        parse_and_validate_pipeline_yaml(dup_yaml)

    anchor_yaml = """
version: "1"
name: "Anchor"
repository: &repo {id: "r1", branch: "main"}
stages:
  - name: lint
    jobs:
      - name: j1
        steps:
          - run: echo ok
"""
    with pytest.raises(SafePipelineYAMLError, match="anchors and aliases"):
        parse_and_validate_pipeline_yaml(anchor_yaml)

    cycle_yaml = """
version: "1"
name: "Cycle"
repository: {id: "r1", branch: "main"}
stages:
  - name: a
    needs: [b]
    jobs:
      - name: j1
        steps: [{run: echo a}]
  - name: b
    needs: [a]
    jobs:
      - name: j2
        steps: [{run: echo b}]
"""
    with pytest.raises(SafePipelineYAMLError, match="Cyclic dependency"):
        parse_and_validate_pipeline_yaml(cycle_yaml)

    bad_runner = """
version: "1"
name: "BadRunner"
repository: {id: "r1", branch: "main"}
stages:
  - name: lint
    jobs:
      - name: j1
        runner: self-hosted-evil
        steps: [{run: echo ok}]
"""
    with pytest.raises(SafePipelineYAMLError, match="not allowed"):
        parse_and_validate_pipeline_yaml(bad_runner)

    bad_action = """
version: "1"
name: "BadAction"
repository: {id: "r1", branch: "main"}
stages:
  - name: lint
    jobs:
      - name: j1
        steps:
          - uses: evil/backdoor@v1
"""
    with pytest.raises(SafePipelineYAMLError, match="not in the approved actions allowlist"):
        parse_and_validate_pipeline_yaml(bad_action)


def test_deterministic_workflow_generation_and_pinned_shas():
    valid_yaml = """
version: "1"
name: "Backend CI"
repository: {id: "r1", branch: "main"}
stages:
  - name: lint
    jobs:
      - name: python_lint
        runner: ubuntu-latest
        steps:
          - uses: actions/checkout@v4
          - run: pytest
"""
    cfg = parse_and_validate_pipeline_yaml(valid_yaml)
    wf1 = generate_github_actions_workflow("pid-1", cfg)
    wf2 = generate_github_actions_workflow("pid-1", cfg)
    assert wf1 == wf2
    assert "contents: read" in wf1
    assert "persist-credentials: false" in wf1
    assert "actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683" in wf1


def test_pipeline_crud_validation_and_cross_org_idor(client):
    user, hdr, org_id, repo_id, _ = _setup_org_repo(client, "crud")
    _, outsider_hdr, _, _, _ = _setup_org_repo(client, "out")

    create_res = client.post(
        f"/api/v1/pipelines?org_id={org_id}",
        json={"name": "API CI", "repository_id": repo_id, "branch": "main", "pipeline_type": "ci"},
        headers=hdr,
    )
    assert create_res.status_code == 201
    pid = create_res.json()["id"]
    assert create_res.json()["workflow_status"] == "draft"

    prev = client.get(f"/api/v1/pipelines/{pid}/yaml-preview?org_id={org_id}", headers=hdr)
    assert prev.status_code == 200
    assert "DEPLOYFLOW: API CI" in prev.text

    upd = client.patch(
        f"/api/v1/pipelines/{pid}?org_id={org_id}",
        json={"name": "API CI v2"},
        headers=hdr,
    )
    assert upd.status_code == 200
    assert upd.json()["name"] == "API CI v2"

    assert client.get(f"/api/v1/pipelines/{pid}?org_id={org_id}", headers=outsider_hdr).status_code == 403
    assert client.delete(f"/api/v1/pipelines/{pid}?org_id={org_id}", headers=hdr).status_code == 204


def test_publish_dispatch_sync_logs_cancel_and_rerun(client):
    user, hdr, org_id, repo_id, _ = _setup_org_repo(client, "exec")
    create_res = client.post(
        f"/api/v1/pipelines?org_id={org_id}",
        json={"name": "Exec CI", "repository_id": repo_id, "branch": "main", "pipeline_type": "ci"},
        headers=hdr,
    )
    pid = create_res.json()["id"]

    with SessionLocal() as db:
        actor = db.get(User, uuid.UUID(user["id"]))
        fake_gh = FakeActionsGitHubClient()

        published = pipeline_service.publish_pipeline_workflow(
            db,
            organization_id=uuid.UUID(org_id),
            pipeline_id=uuid.UUID(pid),
            actor=actor,
            github_client=fake_gh,
        )
        assert published.workflow_status == "published"
        assert published.workflow_commit_sha == "deadbeef1234567890"

        run = pipeline_execution_service.dispatch_pipeline_run(
            db,
            organization_id=uuid.UUID(org_id),
            pipeline_id=uuid.UUID(pid),
            branch="main",
            inputs={},
            actor=actor,
            github_client=fake_gh,
        )
        assert run.status == "in_progress"
        assert run.github_run_id == 888001

        synced = pipeline_execution_service.sync_execution_status(
            db,
            organization_id=uuid.UUID(org_id),
            run_id=run.id,
            github_client=fake_gh,
        )
        assert synced.status == "success"
        jobs = pipeline_execution_service.list_execution_jobs(
            db, organization_id=uuid.UUID(org_id), run_id=run.id
        )
        assert len(jobs) == 1

        logs = pipeline_execution_service.get_job_logs_redacted(
            db, organization_id=uuid.UUID(org_id), job_record_id=jobs[0].id, github_client=fake_gh
        )
        assert "ghp_secret1234567890" not in logs["logs"]
        assert "[REDACTED]" in logs["logs"]

        rerun = pipeline_execution_service.rerun_execution(
            db,
            organization_id=uuid.UUID(org_id),
            run_id=run.id,
            actor=actor,
            github_client=fake_gh,
        )
        assert rerun.github_run_attempt == 2
        assert rerun.status == "pending"

        cancelled = pipeline_execution_service.cancel_execution(
            db,
            organization_id=uuid.UUID(org_id),
            run_id=rerun.id,
            actor=actor,
            github_client=fake_gh,
        )
        assert cancelled.status == "cancelled"


def test_webhook_workflow_run_and_job_sync(client):
    user, hdr, org_id, repo_id, gh_repo_id = _setup_org_repo(client, "wh3")
    create_res = client.post(
        f"/api/v1/pipelines?org_id={org_id}",
        json={"name": "WH CI", "repository_id": repo_id, "branch": "main", "pipeline_type": "ci"},
        headers=hdr,
    )
    pid = create_res.json()["id"]

    with SessionLocal() as db:
        p = db.get(Pipeline, uuid.UUID(pid))
        p.github_workflow_id = 333444
        p.workflow_status = "published"
        db.commit()

    wf_run_payload = json.dumps(
        {
            "action": "completed",
            "repository": {"id": gh_repo_id, "full_name": "acme/backend-ci"},
            "workflow_run": {
                "id": 999111,
                "workflow_id": 333444,
                "run_attempt": 1,
                "head_branch": "main",
                "head_sha": "sha111",
                "event": "push",
                "status": "completed",
                "conclusion": "success",
                "html_url": "https://github.com/acme/backend-ci/actions/runs/999111",
            },
        }
    ).encode("utf-8")
    sig = "sha256=" + hmac.new(b"wh_secret_123", wf_run_payload, hashlib.sha256).hexdigest()

    res = client.post(
        "/api/v1/webhooks/github",
        content=wf_run_payload,
        headers={
            "X-GitHub-Event": "workflow_run",
            "X-GitHub-Delivery": str(uuid.uuid4()),
            "X-Hub-Signature-256": sig,
        },
    )
    assert res.status_code == 200
    assert res.json()["status"] == "processed"

    runs = client.get(f"/api/v1/pipelines/{pid}/runs?org_id={org_id}", headers=hdr).json()
    assert len(runs) == 1
    assert runs[0]["status"] == "success"
