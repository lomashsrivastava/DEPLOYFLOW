import { GitBranch, Layers, Rocket, Workflow } from "lucide-react";
import type { LucideIcon } from "lucide-react";

interface PlaceholderProps {
  title: string;
  phase: string;
  description: string;
  icon: LucideIcon;
}

function ModulePlaceholder({ title, phase, description, icon: Icon }: PlaceholderProps) {
  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-slate-900">{title}</h2>
        <p className="text-sm text-slate-500">{phase} capability</p>
      </div>
      <div className="bg-white rounded-xl border border-dashed border-slate-300 p-12 text-center max-w-2xl">
        <div className="mx-auto w-12 h-12 rounded-full bg-slate-100 flex items-center justify-center mb-4">
          <Icon className="w-6 h-6 text-slate-500" />
        </div>
        <h3 className="text-base font-semibold text-slate-900 mb-2">
          {title} — Scheduled for {phase}
        </h3>
        <p className="text-sm text-slate-500">{description}</p>
      </div>
    </div>
  );
}

export function RepositoriesPlaceholder() {
  return (
    <ModulePlaceholder
      title="Repositories"
      phase="Phase 2"
      icon={GitBranch}
      description="GitHub OAuth connection, repository sync, branch selection, and HMAC webhook management will be enabled in Phase 2."
    />
  );
}

export function PipelinesPlaceholder() {
  return (
    <ModulePlaceholder
      title="Pipelines"
      phase="Phase 3"
      icon={Workflow}
      description="11-stage CI/CD pipeline builder and live GitHub Actions execution tracking will be enabled in Phase 3."
    />
  );
}

export function EnvironmentsPlaceholder() {
  return (
    <ModulePlaceholder
      title="Environments"
      phase="Phase 5"
      icon={Layers}
      description="Development, Testing, Staging, and Production environment configurations with encrypted secrets will be enabled in Phase 5."
    />
  );
}

export function DeploymentsPlaceholder() {
  return (
    <ModulePlaceholder
      title="Deployments"
      phase="Phase 5"
      icon={Rocket}
      description="Multi-target deployments (Docker Compose, Linux, Kubernetes, Helm) and production approval gates will be enabled in Phase 5."
    />
  );
}
