import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";
import { ProtectedRoute } from "./components/ProtectedRoute";
import { AuthProvider } from "./context/AuthContext";
import { AIIntelligencePage } from "./pages/AIIntelligencePage";
import { AlertsPage } from "./pages/AlertsPage";
import { AnalyticsPage } from "./pages/AnalyticsPage";
import { ApprovalsPage } from "./pages/ApprovalsPage";
import { ArtifactTrustPage } from "./pages/ArtifactTrustPage";
import { AuditLogsPage } from "./pages/AuditLogsPage";
import { ClusterDetailsPage } from "./pages/ClusterDetailsPage";
import { DashboardPage } from "./pages/DashboardPage";
import { DeploymentTargetsPage } from "./pages/DeploymentTargetsPage";
import { DeploymentsPage } from "./pages/DeploymentsPage";
import { EnvironmentDetailsPage } from "./pages/EnvironmentDetailsPage";
import { EnvironmentsPage } from "./pages/EnvironmentsPage";
import { ForgotPasswordPage } from "./pages/ForgotPasswordPage";
import { GitOpsApplicationDetailsPage } from "./pages/GitOpsApplicationDetailsPage";
import { GitOpsPage } from "./pages/GitOpsPage";
import { GovernancePage } from "./pages/GovernancePage";
import { HelmReleasesPage } from "./pages/HelmReleasesPage";
import { ImageVerificationPage } from "./pages/ImageVerificationPage";
import { ImagesPage } from "./pages/ImagesPage";
import { InfrastructureApprovalPage } from "./pages/InfrastructureApprovalPage";
import { InfrastructureDriftPage } from "./pages/InfrastructureDriftPage";
import { InfrastructurePage } from "./pages/InfrastructurePage";
import { KubernetesClustersPage } from "./pages/KubernetesClustersPage";
import { KubernetesConfigurationPage } from "./pages/KubernetesConfigurationPage";
import { KubernetesDeploymentsPage } from "./pages/KubernetesDeploymentsPage";
import { KubernetesWorkloadsPage } from "./pages/KubernetesWorkloadsPage";
import { LoginPage } from "./pages/LoginPage";
import { LogsPage } from "./pages/LogsPage";
import { MembersPage } from "./pages/MembersPage";
import { MetricsPage } from "./pages/MetricsPage";
import { ObservabilityPage } from "./pages/ObservabilityPage";
import { OrganizationsPage } from "./pages/OrganizationsPage";
import { PipelinesPage } from "./pages/PipelinesPage";
import { PreviewEnvironmentsPage } from "./pages/PreviewEnvironmentsPage";
import { ProgressiveDeliveryPage } from "./pages/ProgressiveDeliveryPage";
import { RegisterPage } from "./pages/RegisterPage";
import { ReleaseDetailsPage } from "./pages/ReleaseDetailsPage";
import { ReleasePromotionPage } from "./pages/ReleasePromotionPage";
import { ReleasesPage } from "./pages/ReleasesPage";
import { RepositoriesPage } from "./pages/RepositoriesPage";
import { RollbackPage } from "./pages/RollbackPage";
import { SLOManagementPage } from "./pages/SLOManagementPage";
import { ScanHistoryPage } from "./pages/ScanHistoryPage";
import { SecurityDashboardPage } from "./pages/SecurityDashboardPage";
import { SecurityExceptionsPage } from "./pages/SecurityExceptionsPage";
import { SecurityPoliciesPage } from "./pages/SecurityPoliciesPage";
import { ServiceCatalogPage } from "./pages/ServiceCatalogPage";
import { SettingsPage } from "./pages/SettingsPage";
import { TerraformModuleCatalogPage } from "./pages/TerraformModuleCatalogPage";
import { TerraformPlanDetailsPage } from "./pages/TerraformPlanDetailsPage";
import { TerraformStatePage } from "./pages/TerraformStatePage";
import { TerraformWorkspacePage } from "./pages/TerraformWorkspacePage";
import { TraceExplorerPage } from "./pages/TraceExplorerPage";
import { VulnerabilityManagementPage } from "./pages/VulnerabilityManagementPage";

export function AppRoutes() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />
      <Route path="/forgot-password" element={<ForgotPasswordPage />} />

      <Route element={<ProtectedRoute />}>
        <Route element={<Layout />}>
          <Route path="/" element={<DashboardPage />} />
          <Route path="/organizations" element={<OrganizationsPage />} />
          <Route path="/members" element={<MembersPage />} />
          <Route path="/repositories" element={<RepositoriesPage />} />
          <Route path="/pipelines" element={<PipelinesPage />} />
          <Route path="/images" element={<ImagesPage />} />
          <Route path="/environments" element={<EnvironmentsPage />} />
          <Route path="/environments/:envId" element={<EnvironmentDetailsPage />} />
          <Route path="/targets" element={<DeploymentTargetsPage />} />
          <Route path="/approvals" element={<ApprovalsPage />} />
          <Route path="/deployments" element={<DeploymentsPage />} />
          <Route path="/releases" element={<ReleasesPage />} />
          <Route path="/releases/promote" element={<ReleasePromotionPage />} />
          <Route path="/releases/:releaseId" element={<ReleaseDetailsPage />} />
          <Route path="/rollbacks" element={<RollbackPage />} />
          <Route path="/infrastructure" element={<InfrastructurePage />} />
          <Route path="/infrastructure/workspaces/:workspaceId" element={<TerraformWorkspacePage />} />
          <Route path="/infrastructure/plans/:planId" element={<TerraformPlanDetailsPage />} />
          <Route path="/infrastructure/approvals" element={<InfrastructureApprovalPage />} />
          <Route path="/infrastructure/state" element={<TerraformStatePage />} />
          <Route path="/infrastructure/drift" element={<InfrastructureDriftPage />} />
          <Route path="/infrastructure/modules" element={<TerraformModuleCatalogPage />} />
          <Route path="/kubernetes" element={<KubernetesClustersPage />} />
          <Route path="/kubernetes/clusters/:clusterId" element={<ClusterDetailsPage />} />
          <Route path="/kubernetes/workloads" element={<KubernetesWorkloadsPage />} />
          <Route path="/kubernetes/deployments" element={<KubernetesDeploymentsPage />} />
          <Route path="/kubernetes/helm" element={<HelmReleasesPage />} />
          <Route path="/kubernetes/config" element={<KubernetesConfigurationPage />} />
          <Route path="/observability" element={<ObservabilityPage />} />
          <Route path="/observability/metrics" element={<MetricsPage />} />
          <Route path="/observability/logs" element={<LogsPage />} />
          <Route path="/observability/alerts" element={<AlertsPage />} />
          <Route path="/observability/slos" element={<SLOManagementPage />} />
          <Route path="/observability/traces" element={<TraceExplorerPage />} />
          <Route path="/security" element={<SecurityDashboardPage />} />
          <Route path="/security/vulnerabilities" element={<VulnerabilityManagementPage />} />
          <Route path="/security/policies" element={<SecurityPoliciesPage />} />
          <Route path="/security/scans" element={<ScanHistoryPage />} />
          <Route path="/security/images" element={<ImageVerificationPage />} />
          <Route path="/security/exceptions" element={<SecurityExceptionsPage />} />
          <Route path="/gitops" element={<GitOpsPage />} />
          <Route path="/gitops/:appId" element={<GitOpsApplicationDetailsPage />} />
          <Route path="/progressive" element={<ProgressiveDeliveryPage />} />
          <Route path="/supply-chain" element={<ArtifactTrustPage />} />
          <Route path="/previews" element={<PreviewEnvironmentsPage />} />
          <Route path="/governance" element={<GovernancePage />} />
          <Route path="/analytics" element={<AnalyticsPage />} />
          <Route path="/ai-intelligence" element={<AIIntelligencePage />} />
          <Route path="/catalog" element={<ServiceCatalogPage />} />
          <Route path="/audit-logs" element={<AuditLogsPage />} />
          <Route path="/settings" element={<SettingsPage />} />
        </Route>
      </Route>

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </BrowserRouter>
  );
}
