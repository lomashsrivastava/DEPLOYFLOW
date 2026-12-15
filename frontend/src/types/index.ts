export interface User {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  is_superuser: boolean;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
}

export interface Organization {
  id: string;
  name: string;
  slug: string;
  owner_id: string;
  created_at: string;
  role: string | null;
}

export interface OrganizationMember {
  id: string;
  organization_id: string;
  user_id: string;
  email: string;
  full_name: string;
  role: "owner" | "admin" | "developer" | "viewer";
  created_at: string;
}

export interface AuditEvent {
  id: string;
  organization_id: string | null;
  actor_user_id: string | null;
  action: string;
  resource_type: string;
  resource_id: string | null;
  ip_address: string | null;
  metadata_json: Record<string, unknown> | null;
  created_at: string;
}

export interface DashboardSummary {
  organization_id: string;
  organization_name: string;
  member_count: number;
  repository_count: number;
  pipeline_count: number;
  execution_count: number;
  environment_count: number;
  deployment_count: number;
  recent_audit_events: AuditEvent[];
}

export interface GitHubIntegration {
  id: string;
  organization_id: string;
  user_id: string;
  github_user_id: number | null;
  github_account_login: string;
  avatar_url: string | null;
  token_scopes: string | null;
  status: "connected" | "invalid" | "disconnected";
  last_validated_at: string | null;
  last_error: string | null;
  created_at: string;
  updated_at: string;
}

export interface ObservabilityMetricsSummary {
  pipeline_executions_total: number;
  pipeline_success_rate: number;
  builds_total: number;
  builds_verified_total: number;
  deployments_total: number;
  deployment_success_rate: number;
  rollbacks_total: number;
  alerts_firing_total: number;
}

export interface ObservabilityLogEntry {
  id: string;
  organization_id: string;
  correlation_id: string;
  trace_id: string | null;
  span_id: string | null;
  service_name: string;
  severity: string;
  message: string;
  execution_id: string | null;
  deployment_id: string | null;
  created_at: string;
}

export interface AlertEventEntry {
  id: string;
  organization_id: string;
  rule_id: string | null;
  event_type: string;
  severity: string;
  title: string;
  summary: string;
  dedup_key: string;
  status: string;
  acknowledged_by: string | null;
  resolved_at: string | null;
  created_at: string;
}

export interface SLODefinitionEntry {
  id: string;
  organization_id: string;
  name: string;
  service_name: string;
  sli_type: string;
  target_percentage: number;
  window_days: number;
  good_events: number;
  total_events: number;
  error_budget_remaining: number;
  breached: boolean;
  created_at: string;
  updated_at: string;
}

export interface Repository {
  id: string;
  organization_id: string;
  integration_id: string | null;
  github_repo_id: number;
  owner_login: string | null;
  name: string | null;
  full_name: string;
  html_url: string | null;
  description: string | null;
  language: string | null;
  default_branch: string;
  is_private: boolean;
  is_archived: boolean;
  is_active: boolean;
  pushed_at: string | null;
  sync_status: string;
  sync_error: string | null;
  webhook_id: number | null;
  webhook_status: string;
  webhook_error: string | null;
  last_delivery_at: string | null;
  last_delivery_status: string | null;
  last_synced_at: string | null;
}

export interface RepositoryListResponse {
  items: Repository[];
  total: number;
  page: number;
  per_page: number;
}

export interface RepositorySyncResult {
  synced_count: number;
  created_count: number;
  updated_count: number;
  archived_count: number;
  inaccessible_count: number;
  errors: string[];
}

export interface WebhookStatus {
  repository_id: string;
  webhook_id: number | null;
  webhook_status: string;
  webhook_error: string | null;
  last_delivery_at: string | null;
  last_delivery_status: string | null;
  callback_url_configured: boolean;
  manual_setup_instructions?: string | null;
}

export interface ContainerImage {
  id: string;
  organization_id: string;
  repository_id: string | null;
  pipeline_id: string | null;
  repository_name: string;
  image_name: string;
  tag: string;
  commit_sha: string;
  digest: string;
  registry: string;
  build_status: string;
  dockerfile_path: string;
  context_path: string;
  target_stage: string | null;
  platform: string;
  additional_tags_json: string[] | null;
  canonical_ref: string | null;
  digest_verified: boolean;
  size_bytes: number | null;
  vulnerability_status: string;
  error_summary: string | null;
  sbom_format: string | null;
  sbom_tool: string | null;
  sbom_tool_version: string | null;
  sbom_generated_at: string | null;
  created_at: string;
}

export interface GhcrStatus {
  registry: string;
  configured: boolean;
  authenticated: boolean;
  account_login: string | null;
  message: string;
}

export interface PipelineStepConfig {
  uses?: string;
  run?: string;
  with?: Record<string, string>;
}

export interface PipelineJobConfig {
  name: string;
  runner: string;
  timeout_minutes?: number;
  env?: Record<string, string>;
  secret_refs?: string[];
  steps: PipelineStepConfig[];
}

export interface PipelineStageConfig {
  name: string;
  needs?: string[];
  jobs: PipelineJobConfig[];
}

export interface PipelineConfig {
  version: string;
  name: string;
  pipeline_type?: string;
  retry_attempts?: number;
  repository: { id: string; branch: string };
  triggers?: Record<string, unknown>;
  stages: PipelineStageConfig[];
}

export interface Pipeline {
  id: string;
  organization_id: string;
  repository_id: string;
  name: string;
  pipeline_type: string;
  branch: string;
  is_active: boolean;
  config_json: PipelineConfig | null;
  yaml_config: string | null;
  workflow_file_path: string | null;
  workflow_path?: string | null;
  workflow_status?: string;
  created_at: string;
  updated_at: string;
}

export interface ObservabilityMetricsSummary {
  pipeline_executions_total: number;
  pipeline_success_rate: number;
  builds_total: number;
  builds_verified_total: number;
  deployments_total: number;
  deployment_success_rate: number;
  rollbacks_total: number;
  alerts_firing_total: number;
}

export interface ObservabilityLogEntry {
  id: string;
  organization_id: string;
  correlation_id: string;
  trace_id: string | null;
  span_id: string | null;
  service_name: string;
  severity: string;
  message: string;
  execution_id: string | null;
  deployment_id: string | null;
  created_at: string;
}

export interface AlertEventEntry {
  id: string;
  organization_id: string;
  rule_id: string | null;
  event_type: string;
  severity: string;
  title: string;
  summary: string;
  dedup_key: string;
  status: string;
  acknowledged_by: string | null;
  resolved_at: string | null;
  created_at: string;
}

export interface SLODefinitionEntry {
  id: string;
  organization_id: string;
  name: string;
  service_name: string;
  sli_type: string;
  target_percentage: number;
  window_days: number;
  good_events: number;
  total_events: number;
  error_budget_remaining: number;
  breached: boolean;
  created_at: string;
  updated_at: string;
}

export interface PipelineExecution {
  id: string;
  pipeline_id: string;
  organization_id: string;
  repository_id: string;
  github_run_id: number | null;
  github_run_attempt?: number;
  branch: string;
  commit_sha: string | null;
  trigger_type: string;
  status: string;
  workflow_url: string | null;
  started_at: string | null;
  finished_at: string | null;
  created_at: string;
}

export interface PipelineJob {
  id: string;
  execution_id: string;
  github_job_id: number | null;
  name?: string;
  job_name?: string;
  stage_name?: string;
  status: string;
  conclusion: string | null;
  started_at: string | null;
  completed_at: string | null;
}

export interface PipelineSummary {
  total_pipelines: number;
  active_pipelines: number;
  published_workflows?: number;
  total_runs: number;
  active_runs?: number;
  successful_runs: number;
  failed_runs: number;
  in_progress_runs: number;
}

export type EnvType = "development" | "testing" | "staging" | "production" | "custom";
export type TargetType =
  | "github_actions"
  | "container_platform"
  | "remote_agent"
  | "kubernetes_adapter"
  | "mock_sandbox";
export type RolloutStrategy = "single" | "sequential" | "bounded_parallel";

export interface DeploymentEnvironment {
  id: string;
  organization_id: string;
  name: string;
  env_type: EnvType | string;
  url: string | null;
  health_check_url: string | null;
  requires_approval: boolean;
  allow_self_approval: boolean;
  is_archived: boolean;
  max_concurrent_deployments: number;
  variables_json: Record<string, string> | null;
  created_at: string;
  updated_at: string;
}

export interface ObservabilityMetricsSummary {
  pipeline_executions_total: number;
  pipeline_success_rate: number;
  builds_total: number;
  builds_verified_total: number;
  deployments_total: number;
  deployment_success_rate: number;
  rollbacks_total: number;
  alerts_firing_total: number;
}

export interface ObservabilityLogEntry {
  id: string;
  organization_id: string;
  correlation_id: string;
  trace_id: string | null;
  span_id: string | null;
  service_name: string;
  severity: string;
  message: string;
  execution_id: string | null;
  deployment_id: string | null;
  created_at: string;
}

export interface AlertEventEntry {
  id: string;
  organization_id: string;
  rule_id: string | null;
  event_type: string;
  severity: string;
  title: string;
  summary: string;
  dedup_key: string;
  status: string;
  acknowledged_by: string | null;
  resolved_at: string | null;
  created_at: string;
}

export interface SLODefinitionEntry {
  id: string;
  organization_id: string;
  name: string;
  service_name: string;
  sli_type: string;
  target_percentage: number;
  window_days: number;
  good_events: number;
  total_events: number;
  error_budget_remaining: number;
  breached: boolean;
  created_at: string;
  updated_at: string;
}

export interface EnvironmentSecretMeta {
  id: string;
  environment_id: string;
  key_name: string;
  key_version: number;
  masked_preview: string;
  updated_by: string | null;
  updated_at: string;
}

export interface DeploymentTarget {
  id: string;
  organization_id: string;
  environment_id: string;
  name: string;
  target_type: TargetType | string;
  is_enabled: boolean;
  connection_status: string;
  config_json: Record<string, unknown> | null;
  last_health_check_at: string | null;
  last_deployed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface ObservabilityMetricsSummary {
  pipeline_executions_total: number;
  pipeline_success_rate: number;
  builds_total: number;
  builds_verified_total: number;
  deployments_total: number;
  deployment_success_rate: number;
  rollbacks_total: number;
  alerts_firing_total: number;
}

export interface ObservabilityLogEntry {
  id: string;
  organization_id: string;
  correlation_id: string;
  trace_id: string | null;
  span_id: string | null;
  service_name: string;
  severity: string;
  message: string;
  execution_id: string | null;
  deployment_id: string | null;
  created_at: string;
}

export interface AlertEventEntry {
  id: string;
  organization_id: string;
  rule_id: string | null;
  event_type: string;
  severity: string;
  title: string;
  summary: string;
  dedup_key: string;
  status: string;
  acknowledged_by: string | null;
  resolved_at: string | null;
  created_at: string;
}

export interface SLODefinitionEntry {
  id: string;
  organization_id: string;
  name: string;
  service_name: string;
  sli_type: string;
  target_percentage: number;
  window_days: number;
  good_events: number;
  total_events: number;
  error_budget_remaining: number;
  breached: boolean;
  created_at: string;
  updated_at: string;
}

export interface DeploymentTargetExecution {
  id: string;
  deployment_id: string;
  target_id: string;
  target_name: string;
  target_type: string;
  status: string;
  execution_order: number;
  logs: string | null;
  error_summary: string | null;
  started_at: string | null;
  finished_at: string | null;
}

export interface DeploymentApproval {
  id: string;
  organization_id: string;
  deployment_id: string;
  reviewer_id: string;
  decision: string;
  comment: string | null;
  expires_at: string | null;
  decided_at: string;
}

export interface Deployment {
  id: string;
  organization_id: string;
  environment_id: string;
  image_id: string;
  pipeline_id: string | null;
  target_type: string;
  status: string;
  image_digest: string | null;
  canonical_image_ref: string | null;
  approval_status: string;
  approval_expires_at: string | null;
  rollout_strategy: string;
  idempotency_key: string | null;
  approved_by: string | null;
  deployed_by: string;
  started_at: string | null;
  finished_at: string | null;
  failure_reason: string | null;
  created_at: string;
  updated_at: string;
  target_executions: DeploymentTargetExecution[];
}

export interface DeploymentLogs {
  deployment_id: string;
  status: string;
  logs: string;
  target_logs: Array<{
    target_id: string;
    target_name: string;
    status: string;
    logs: string | null;
    error_summary: string | null;
  }>;
}

export interface Release {
  id: string;
  organization_id: string;
  environment_id: string | null;
  deployment_id: string | null;
  repository_id: string | null;
  pipeline_execution_id: string | null;
  image_id: string | null;
  version_tag: string;
  image_digest: string;
  canonical_image_ref: string | null;
  commit_sha: string | null;
  release_notes: string | null;
  status: string;
  sbom_verified: boolean;
  is_current: boolean;
  promoted_from_release_id: string | null;
  created_by: string | null;
  created_at: string;
  updated_at: string;
}

export interface ObservabilityMetricsSummary {
  pipeline_executions_total: number;
  pipeline_success_rate: number;
  builds_total: number;
  builds_verified_total: number;
  deployments_total: number;
  deployment_success_rate: number;
  rollbacks_total: number;
  alerts_firing_total: number;
}

export interface ObservabilityLogEntry {
  id: string;
  organization_id: string;
  correlation_id: string;
  trace_id: string | null;
  span_id: string | null;
  service_name: string;
  severity: string;
  message: string;
  execution_id: string | null;
  deployment_id: string | null;
  created_at: string;
}

export interface AlertEventEntry {
  id: string;
  organization_id: string;
  rule_id: string | null;
  event_type: string;
  severity: string;
  title: string;
  summary: string;
  dedup_key: string;
  status: string;
  acknowledged_by: string | null;
  resolved_at: string | null;
  created_at: string;
}

export interface SLODefinitionEntry {
  id: string;
  organization_id: string;
  name: string;
  service_name: string;
  sli_type: string;
  target_percentage: number;
  window_days: number;
  good_events: number;
  total_events: number;
  error_budget_remaining: number;
  breached: boolean;
  created_at: string;
  updated_at: string;
}

export interface ReleasePromotion {
  id: string;
  organization_id: string;
  release_id: string;
  source_environment_id: string | null;
  target_environment_id: string;
  deployment_id: string | null;
  image_digest: string;
  status: string;
  comment: string | null;
  promoted_by: string;
  approved_by: string | null;
  created_at: string;
}

export interface HealthCheckConfig {
  id: string;
  organization_id: string;
  environment_id: string;
  name: string;
  check_type: string;
  target_url: string | null;
  tcp_host: string | null;
  tcp_port: number | null;
  timeout_seconds: number;
  retry_interval_seconds: number;
  failure_threshold: number;
  success_threshold: number;
  auto_rollback_enabled: boolean;
  stabilization_window_seconds: number;
  is_enabled: boolean;
  created_at: string;
  updated_at: string;
}

export interface ObservabilityMetricsSummary {
  pipeline_executions_total: number;
  pipeline_success_rate: number;
  builds_total: number;
  builds_verified_total: number;
  deployments_total: number;
  deployment_success_rate: number;
  rollbacks_total: number;
  alerts_firing_total: number;
}

export interface ObservabilityLogEntry {
  id: string;
  organization_id: string;
  correlation_id: string;
  trace_id: string | null;
  span_id: string | null;
  service_name: string;
  severity: string;
  message: string;
  execution_id: string | null;
  deployment_id: string | null;
  created_at: string;
}

export interface AlertEventEntry {
  id: string;
  organization_id: string;
  rule_id: string | null;
  event_type: string;
  severity: string;
  title: string;
  summary: string;
  dedup_key: string;
  status: string;
  acknowledged_by: string | null;
  resolved_at: string | null;
  created_at: string;
}

export interface SLODefinitionEntry {
  id: string;
  organization_id: string;
  name: string;
  service_name: string;
  sli_type: string;
  target_percentage: number;
  window_days: number;
  good_events: number;
  total_events: number;
  error_budget_remaining: number;
  breached: boolean;
  created_at: string;
  updated_at: string;
}

export interface HealthCheckResult {
  id: string;
  organization_id: string;
  config_id: string;
  environment_id: string;
  deployment_id: string | null;
  status: string;
  status_code: number | null;
  latency_ms: number | null;
  consecutive_failures: number;
  consecutive_successes: number;
  error_summary: string | null;
  checked_at: string;
}

export interface RollbackRecord {
  id: string;
  organization_id: string;
  environment_id: string;
  failed_deployment_id: string;
  restored_release_id: string;
  restored_deployment_id: string | null;
  trigger_mode: string;
  reason: string;
  policy_triggered: string | null;
  target_results_json: Array<{ target_id: string; target_name: string; status: string }> | null;
  status: string;
  executed_by: string | null;
  created_at: string;
  completed_at: string | null;
}

export interface TerraformWorkspace {
  id: string;
  organization_id: string;
  environment_id: string | null;
  name: string;
  backend_type: string;
  terraform_version: string;
  workspace_path: string;
  locking_supported: boolean;
  state_encrypted: boolean;
  created_by: string;
  created_at: string;
  updated_at: string;
}

export interface ObservabilityMetricsSummary {
  pipeline_executions_total: number;
  pipeline_success_rate: number;
  builds_total: number;
  builds_verified_total: number;
  deployments_total: number;
  deployment_success_rate: number;
  rollbacks_total: number;
  alerts_firing_total: number;
}

export interface ObservabilityLogEntry {
  id: string;
  organization_id: string;
  correlation_id: string;
  trace_id: string | null;
  span_id: string | null;
  service_name: string;
  severity: string;
  message: string;
  execution_id: string | null;
  deployment_id: string | null;
  created_at: string;
}

export interface AlertEventEntry {
  id: string;
  organization_id: string;
  rule_id: string | null;
  event_type: string;
  severity: string;
  title: string;
  summary: string;
  dedup_key: string;
  status: string;
  acknowledged_by: string | null;
  resolved_at: string | null;
  created_at: string;
}

export interface SLODefinitionEntry {
  id: string;
  organization_id: string;
  name: string;
  service_name: string;
  sli_type: string;
  target_percentage: number;
  window_days: number;
  good_events: number;
  total_events: number;
  error_budget_remaining: number;
  breached: boolean;
  created_at: string;
  updated_at: string;
}

export interface TerraformPlan {
  id: string;
  organization_id: string;
  environment_id: string | null;
  workspace_id: string | null;
  workspace_name: string;
  terraform_dir: string;
  action: string;
  status: string;
  plan_output: string | null;
  plan_hash: string | null;
  resources_added: number;
  resources_changed: number;
  resources_destroyed: number;
  policy_passed: boolean;
  policy_summary_json: { passed: boolean; errors: string[]; warnings: string[] } | null;
  destroy_confirmed: boolean;
  logs: string | null;
  approved_by: string | null;
  created_by: string;
  created_at: string;
  updated_at: string;
}

export interface ObservabilityMetricsSummary {
  pipeline_executions_total: number;
  pipeline_success_rate: number;
  builds_total: number;
  builds_verified_total: number;
  deployments_total: number;
  deployment_success_rate: number;
  rollbacks_total: number;
  alerts_firing_total: number;
}

export interface ObservabilityLogEntry {
  id: string;
  organization_id: string;
  correlation_id: string;
  trace_id: string | null;
  span_id: string | null;
  service_name: string;
  severity: string;
  message: string;
  execution_id: string | null;
  deployment_id: string | null;
  created_at: string;
}

export interface AlertEventEntry {
  id: string;
  organization_id: string;
  rule_id: string | null;
  event_type: string;
  severity: string;
  title: string;
  summary: string;
  dedup_key: string;
  status: string;
  acknowledged_by: string | null;
  resolved_at: string | null;
  created_at: string;
}

export interface SLODefinitionEntry {
  id: string;
  organization_id: string;
  name: string;
  service_name: string;
  sli_type: string;
  target_percentage: number;
  window_days: number;
  good_events: number;
  total_events: number;
  error_budget_remaining: number;
  breached: boolean;
  created_at: string;
  updated_at: string;
}

export interface TerraformStateMeta {
  id: string;
  organization_id: string;
  workspace_id: string;
  plan_id: string | null;
  serial: number;
  state_hash: string;
  created_by: string;
  created_at: string;
}

export interface TerraformDriftCheck {
  id: string;
  organization_id: string;
  workspace_id: string;
  drifted: boolean;
  resources_drifted: number;
  drift_summary: string;
  remediation_recommendation: string;
  checked_by: string | null;
  checked_at: string;
}

export interface TerraformModuleTemplate {
  id: string;
  name: string;
  provider: string;
  description: string;
  prerequisites: string[];
  template: string;
}

export interface KubernetesCluster {
  id: string;
  organization_id: string;
  environment_id: string | null;
  name: string;
  provider: string;
  api_server_url: string;
  auth_mode: string;
  is_enabled: boolean;
  connection_status: string;
  allowed_namespaces_json: string[] | null;
  last_health_check_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface ObservabilityMetricsSummary {
  pipeline_executions_total: number;
  pipeline_success_rate: number;
  builds_total: number;
  builds_verified_total: number;
  deployments_total: number;
  deployment_success_rate: number;
  rollbacks_total: number;
  alerts_firing_total: number;
}

export interface ObservabilityLogEntry {
  id: string;
  organization_id: string;
  correlation_id: string;
  trace_id: string | null;
  span_id: string | null;
  service_name: string;
  severity: string;
  message: string;
  execution_id: string | null;
  deployment_id: string | null;
  created_at: string;
}

export interface AlertEventEntry {
  id: string;
  organization_id: string;
  rule_id: string | null;
  event_type: string;
  severity: string;
  title: string;
  summary: string;
  dedup_key: string;
  status: string;
  acknowledged_by: string | null;
  resolved_at: string | null;
  created_at: string;
}

export interface SLODefinitionEntry {
  id: string;
  organization_id: string;
  name: string;
  service_name: string;
  sli_type: string;
  target_percentage: number;
  window_days: number;
  good_events: number;
  total_events: number;
  error_budget_remaining: number;
  breached: boolean;
  created_at: string;
  updated_at: string;
}

export interface HelmRelease {
  id: string;
  organization_id: string;
  cluster_id: string;
  environment_id: string | null;
  release_name: string;
  chart_name: string;
  chart_version: string;
  chart_source: string;
  namespace: string;
  values_json: Record<string, unknown> | null;
  image_digest: string;
  status: string;
  revision: number;
  logs: string | null;
  created_at: string;
  updated_at: string;
}

export interface ObservabilityMetricsSummary {
  pipeline_executions_total: number;
  pipeline_success_rate: number;
  builds_total: number;
  builds_verified_total: number;
  deployments_total: number;
  deployment_success_rate: number;
  rollbacks_total: number;
  alerts_firing_total: number;
}

export interface ObservabilityLogEntry {
  id: string;
  organization_id: string;
  correlation_id: string;
  trace_id: string | null;
  span_id: string | null;
  service_name: string;
  severity: string;
  message: string;
  execution_id: string | null;
  deployment_id: string | null;
  created_at: string;
}

export interface AlertEventEntry {
  id: string;
  organization_id: string;
  rule_id: string | null;
  event_type: string;
  severity: string;
  title: string;
  summary: string;
  dedup_key: string;
  status: string;
  acknowledged_by: string | null;
  resolved_at: string | null;
  created_at: string;
}

export interface SLODefinitionEntry {
  id: string;
  organization_id: string;
  name: string;
  service_name: string;
  sli_type: string;
  target_percentage: number;
  window_days: number;
  good_events: number;
  total_events: number;
  error_budget_remaining: number;
  breached: boolean;
  created_at: string;
  updated_at: string;
}

export interface KubernetesDeployment {
  id: string;
  organization_id: string;
  cluster_id: string;
  environment_id: string | null;
  deployment_id: string | null;
  namespace: string;
  workload_kind: string;
  workload_name: string;
  image_digest: string;
  canonical_image_ref: string;
  replicas_desired: number;
  replicas_ready: number;
  status: string;
  health_status: string;
  logs: string | null;
  error_summary: string | null;
  created_at: string;
  updated_at: string;
}

export interface ObservabilityMetricsSummary {
  pipeline_executions_total: number;
  pipeline_success_rate: number;
  builds_total: number;
  builds_verified_total: number;
  deployments_total: number;
  deployment_success_rate: number;
  rollbacks_total: number;
  alerts_firing_total: number;
}

export interface ObservabilityLogEntry {
  id: string;
  organization_id: string;
  correlation_id: string;
  trace_id: string | null;
  span_id: string | null;
  service_name: string;
  severity: string;
  message: string;
  execution_id: string | null;
  deployment_id: string | null;
  created_at: string;
}

export interface AlertEventEntry {
  id: string;
  organization_id: string;
  rule_id: string | null;
  event_type: string;
  severity: string;
  title: string;
  summary: string;
  dedup_key: string;
  status: string;
  acknowledged_by: string | null;
  resolved_at: string | null;
  created_at: string;
}

export interface SLODefinitionEntry {
  id: string;
  organization_id: string;
  name: string;
  service_name: string;
  sli_type: string;
  target_percentage: number;
  window_days: number;
  good_events: number;
  total_events: number;
  error_budget_remaining: number;
  breached: boolean;
  created_at: string;
  updated_at: string;
}


export interface SecurityDashboardSummary {
  total_scans: number;
  passed_scans: number;
  failed_scans: number;
  open_critical: number;
  open_high: number;
  open_medium: number;
  open_low: number;
  signed_images: number;
  active_policies: number;
  active_exceptions: number;
  recent_notifications: number;
}

export interface SecurityScanEntry {
  id: string;
  organization_id: string;
  execution_id: string | null;
  image_id: string | null;
  scanner: string;
  scan_type: string;
  status: string;
  critical_count: number;
  high_count: number;
  medium_count: number;
  low_count: number;
  created_at: string;
}

export interface VulnerabilityEntry {
  id: string;
  organization_id: string;
  repository_id: string | null;
  image_id: string | null;
  image_digest: string;
  cve_id: string;
  package_name: string;
  installed_version: string;
  fixed_version: string | null;
  severity: string;
  scanner: string;
  resolution_status: string;
  first_detected_at: string;
  last_detected_at: string;
}

export interface SecurityPolicyEntry {
  id: string;
  organization_id: string;
  name: string;
  block_critical_vulns: boolean;
  max_high_vulns: number;
  require_sbom: boolean;
  require_verified_digest: boolean;
  require_signed_image: boolean;
  require_secret_scan: boolean;
  require_iac_scan: boolean;
  is_enabled: boolean;
  created_at: string;
  updated_at: string;
}

export interface SecurityExceptionEntry {
  id: string;
  organization_id: string;
  policy_id: string;
  scope_type: string;
  scope_id: string;
  reason: string;
  status: string;
  expires_at: string;
  created_at: string;
}

export interface ImageSignatureEntry {
  id: string;
  organization_id: string;
  image_id: string;
  image_digest: string;
  signer_identity: string;
  tool: string;
  verified: boolean;
  provenance_summary: string;
  signed_at: string;
}
