from typing import Any
import yaml

from app.schemas.pipeline import PINNED_ACTIONS, PipelineConfigDocument


class SafePipelineYAMLError(Exception):
    """Raised when pipeline YAML fails safe parsing or schema validation."""


class _StrictSafeLoader(yaml.SafeLoader):
    """Safe YAML loader that rejects duplicate keys and YAML aliases/anchors."""


def _strict_mapping(loader: yaml.SafeLoader, node: yaml.MappingNode, deep: bool = False) -> dict[Any, Any]:
    mapping: dict[Any, Any] = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if key in mapping:
            raise SafePipelineYAMLError(f"Duplicate YAML key detected: '{key}'.")
        mapping[key] = loader.construct_object(value_node, deep=deep)
    return mapping


_StrictSafeLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG,
    _strict_mapping,
)


def parse_and_validate_pipeline_yaml(raw_yaml: str) -> PipelineConfigDocument:
    if len(raw_yaml) > 65536:
        raise SafePipelineYAMLError("Pipeline YAML exceeds maximum 64 KiB size limit.")

    try:
        for token in yaml.scan(raw_yaml, Loader=yaml.SafeLoader):
            if isinstance(token, (yaml.AliasToken, yaml.AnchorToken)):
                raise SafePipelineYAMLError("YAML anchors and aliases are not permitted.")
    except yaml.YAMLError as exc:
        raise SafePipelineYAMLError(f"Invalid YAML syntax: {exc}") from exc

    try:
        parsed = yaml.load(raw_yaml, Loader=_StrictSafeLoader)
    except SafePipelineYAMLError:
        raise
    except yaml.YAMLError as exc:
        raise SafePipelineYAMLError(f"Invalid YAML syntax: {exc}") from exc

    if not isinstance(parsed, dict):
        raise SafePipelineYAMLError("Pipeline YAML root must be a mapping.")

    try:
        return PipelineConfigDocument.model_validate(parsed)
    except Exception as exc:
        raise SafePipelineYAMLError(str(exc)) from exc


def dump_pipeline_config_yaml(config: PipelineConfigDocument) -> str:
    data = config.model_dump(mode="json", by_alias=True, exclude_none=True)
    return yaml.safe_dump(data, sort_keys=False, default_flow_style=False)


def generate_github_actions_workflow(
    pipeline_id: str,
    config: PipelineConfigDocument,
    *,
    allowed_secret_names: set[str] | None = None,
) -> str:
    for stage in config.stages:
        for job in stage.jobs:
            for ref in job.secret_refs:
                if allowed_secret_names is not None and ref not in allowed_secret_names:
                    raise SafePipelineYAMLError(
                        f"Secret reference '{ref}' is not an approved DEPLOYFLOW secret in this organization."
                    )

    triggers: dict[str, Any] = {}
    if config.triggers.push:
        triggers["push"] = {"branches": config.triggers.push.branches}
    if config.triggers.pull_request:
        triggers["pull_request"] = {"branches": config.triggers.pull_request.branches}
    if config.triggers.manual:
        triggers["workflow_dispatch"] = {}

    jobs_dict: dict[str, Any] = {}
    stage_last_job: dict[str, list[str]] = {}

    for stage in config.stages:
        stage_job_ids: list[str] = []
        needs_job_ids: list[str] = []
        for dep_stage in stage.needs:
            needs_job_ids.extend(stage_last_job.get(dep_stage, []))

        for job in stage.jobs:
            gh_job_id = f"{stage.name}__{job.name}".replace("-", "_")
            stage_job_ids.append(gh_job_id)

            steps_list: list[dict[str, Any]] = []
            for step in job.steps:
                s: dict[str, Any] = {}
                if step.name:
                    s["name"] = step.name
                if step.uses:
                    pinned = PINNED_ACTIONS.get(step.uses, step.uses)
                    s["uses"] = pinned
                    with_dict = dict(step.with_params or {})
                    if pinned.startswith("actions/checkout@") and "persist-credentials" not in with_dict:
                        with_dict["persist-credentials"] = False
                    if with_dict:
                        s["with"] = with_dict
                elif step.run:
                    s["run"] = step.run
                if step.env:
                    s["env"] = step.env
                steps_list.append(s)

            job_def: dict[str, Any] = {
                "runs-on": job.runner,
                "timeout-minutes": job.timeout_minutes,
            }
            if needs_job_ids:
                job_def["needs"] = needs_job_ids

            env_map = dict(job.env)
            for ref in job.secret_refs:
                env_map[ref] = f"${{{{ secrets.{ref} }}}}"
            if env_map:
                job_def["env"] = env_map
            if job.secret_refs and config.triggers.pull_request:
                job_def["if"] = (
                    "github.event_name != 'pull_request' || "
                    "github.event.pull_request.head.repo.full_name == github.repository"
                )

            job_def["steps"] = steps_list
            jobs_dict[gh_job_id] = job_def

        stage_last_job[stage.name] = stage_job_ids

    workflow = {
        "name": f"DEPLOYFLOW: {config.name}",
        "on": triggers,
        "permissions": {"contents": "read"},
        "jobs": jobs_dict,
    }

    header = (
        f"# Managed by DEPLOYFLOW (pipeline_id={pipeline_id})\n"
        f"# Do not edit manually; changes will be overwritten on next publish.\n"
    )
    return header + yaml.safe_dump(workflow, sort_keys=False, default_flow_style=False)
