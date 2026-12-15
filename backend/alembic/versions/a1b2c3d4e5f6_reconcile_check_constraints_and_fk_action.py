"""reconcile_check_constraints_and_fk_action

Revision ID: a1b2c3d4e5f6
Revises: f9b07778a95a
Create Date: 2026-12-15 20:15:00.000000

"""
from typing import Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a1b2c3d4e5f6"
down_revision: Union[str, None] = "f9b07778a95a"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _replace_check(table: str, name: str, expr: str) -> None:
    op.execute(f"ALTER TABLE {table} DROP CONSTRAINT IF EXISTS {name}")
    op.execute(f"ALTER TABLE {table} ADD CONSTRAINT {name} CHECK ({expr})")


def upgrade() -> None:
    op.execute("ALTER TABLE deployment_environments DROP CONSTRAINT IF EXISTS ck_env_name")
    _replace_check(
        "deployment_environments",
        "ck_env_type",
        "env_type IN ('development', 'testing', 'staging', 'production', 'custom')",
    )

    _replace_check(
        "deployments",
        "ck_deployment_approval_status",
        "approval_status IN ('not_required', 'pending_approval', 'approved', 'rejected', 'expired', 'cancelled')",
    )
    _replace_check(
        "deployments",
        "ck_deployment_rollout_strategy",
        "rollout_strategy IN ('single', 'sequential', 'bounded_parallel')",
    )
    _replace_check(
        "deployments",
        "ck_deployment_status",
        "status IN ('queued', 'pending_approval', 'approved', 'running', 'deploying', 'succeeded', 'partially_succeeded', 'healthy', 'failed', 'cancelled', 'rolled_back')",
    )
    _replace_check(
        "deployments",
        "ck_deployment_target_type",
        "target_type IN ('github_actions', 'container_platform', 'remote_agent', 'kubernetes_adapter', 'mock_sandbox', 'docker_compose', 'linux', 'kubernetes', 'helm', 'multi_target')",
    )

    _replace_check(
        "pipelines",
        "ck_pipeline_type",
        "pipeline_type IN ('ci', 'cd_ready', 'ci_cd_ready', 'custom')",
    )
    _replace_check(
        "pipelines",
        "ck_pipeline_workflow_status",
        "workflow_status IN ('draft', 'published', 'out_of_sync', 'error')",
    )

    _replace_check(
        "deployment_approvals",
        "ck_approval_decision",
        "decision IN ('approved', 'rejected', 'cancelled', 'expired')",
    )

    _replace_check(
        "infrastructure_plans",
        "ck_infra_action",
        "action IN ('fmt', 'validate', 'plan', 'apply', 'destroy')",
    )
    _replace_check(
        "infrastructure_plans",
        "ck_infra_status",
        "status IN ('pending_approval', 'approved', 'rejected', 'succeeded', 'failed')",
    )

    _replace_check(
        "pipeline_executions",
        "ck_exec_status",
        "status IN ('queued', 'dispatching', 'pending', 'in_progress', 'running', 'success', 'failure', 'failed', 'cancelled', 'timed_out', 'action_required', 'unknown')",
    )
    _replace_check(
        "pipeline_executions",
        "ck_exec_trigger_type",
        "trigger_type IN ('manual', 'workflow_dispatch', 'webhook_push', 'webhook_pr', 'retry')",
    )

    _replace_check(
        "pipeline_stage_executions",
        "ck_stage_exec_status",
        "status IN ('pending', 'queued', 'in_progress', 'running', 'success', 'failure', 'failed', 'skipped', 'cancelled', 'timed_out')",
    )

    op.execute("ALTER TABLE terraform_state_records DROP CONSTRAINT IF EXISTS fk_tf_state_plan_org")
    op.execute(
        "ALTER TABLE terraform_state_records ADD CONSTRAINT fk_tf_state_plan_org "
        "FOREIGN KEY (plan_id, organization_id) REFERENCES infrastructure_plans (id, organization_id) "
        "ON DELETE RESTRICT"
    )


def downgrade() -> None:
    pass
