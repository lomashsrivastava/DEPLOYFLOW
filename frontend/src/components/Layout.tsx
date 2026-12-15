import { useState } from "react";
import { Link, Outlet, useLocation, useNavigate } from "react-router-dom";
import {
  Activity,
  Box,
  Building2,
  Container,
  Cpu,
  GitBranch,
  Layers,
  LayoutDashboard,
  LogOut,
  Menu,
  PackageCheck,
  Rocket,
  RotateCcw,
  ScrollText,
  Server,
  Settings,
  ShieldCheck,
  Users,
  Workflow,
  X,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";

const navItems = [
  { label: "Dashboard", path: "/", icon: LayoutDashboard },
  { label: "Organizations", path: "/organizations", icon: Building2 },
  { label: "Members", path: "/members", icon: Users },
  { label: "Repositories", path: "/repositories", icon: GitBranch },
  { label: "Pipelines", path: "/pipelines", icon: Workflow },
  { label: "Images", path: "/images", icon: Box },
  { label: "Environments", path: "/environments", icon: Layers },
  { label: "Targets", path: "/targets", icon: Server },
  { label: "Approvals", path: "/approvals", icon: ShieldCheck },
  { label: "Deployments", path: "/deployments", icon: Rocket },
  { label: "Releases", path: "/releases", icon: PackageCheck },
  { label: "Rollbacks", path: "/rollbacks", icon: RotateCcw },
  { label: "Infrastructure", path: "/infrastructure", icon: Cpu },
  { label: "Kubernetes", path: "/kubernetes", icon: Container },
  { label: "Observability", path: "/observability", icon: Activity },
  { label: "Security", path: "/security", icon: ShieldCheck },
  { label: "GitOps", path: "/gitops", icon: GitBranch },
  { label: "Progressive", path: "/progressive", icon: Rocket },
  { label: "Supply Chain", path: "/supply-chain", icon: PackageCheck },
  { label: "Previews", path: "/previews", icon: Layers },
  { label: "Governance", path: "/governance", icon: ShieldCheck },
  { label: "DORA & FinOps", path: "/analytics", icon: Activity },
  { label: "AI Intelligence", path: "/ai-intelligence", icon: Cpu },
  { label: "Service Catalog", path: "/catalog", icon: Server },
  { label: "Audit Logs", path: "/audit-logs", icon: ScrollText },
  { label: "Settings", path: "/settings", icon: Settings },
];

export function Layout() {
  const { user, organizations, activeOrg, setActiveOrgId, logout } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const [sidebarOpen, setSidebarOpen] = useState(false);

  const handleLogout = async () => {
    await logout();
    navigate("/login");
  };

  return (
    <div className="min-h-screen flex bg-slate-50 text-slate-900">
      {/* Mobile overlay */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 bg-slate-900/50 z-30 lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Dark Sidebar */}
      <aside
        className={`fixed lg:static inset-y-0 left-0 z-40 w-64 bg-sidebar text-slate-200 flex flex-col transition-transform duration-200 ${
          sidebarOpen ? "translate-x-0" : "-translate-x-full lg:translate-x-0"
        }`}
      >
        <div className="h-16 px-5 flex items-center justify-between border-b border-slate-800">
          <Link to="/" className="flex items-center gap-2.5 font-bold tracking-tight text-white">
            <ShieldCheck className="w-6 h-6 text-blue-400" />
            <span className="text-lg">DEPLOYFLOW</span>
          </Link>
          <button
            type="button"
            className="lg:hidden text-slate-400 hover:text-white"
            onClick={() => setSidebarOpen(false)}
            aria-label="Close navigation"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Organization Selector */}
        <div className="px-4 py-3 border-b border-slate-800">
          <label htmlFor="org-selector" className="block text-[11px] uppercase tracking-wider text-slate-400 mb-1">
            Organization
          </label>
          <select
            id="org-selector"
            value={activeOrg?.id ?? ""}
            onChange={(e) => setActiveOrgId(e.target.value)}
            className="w-full bg-slate-800 border border-slate-700 text-slate-100 text-sm rounded-md px-2.5 py-1.5 focus:outline-none focus:ring-2 focus:ring-blue-500"
          >
            {organizations.map((org) => (
              <option key={org.id} value={org.id}>
                {org.name} ({org.role})
              </option>
            ))}
          </select>
        </div>

        {/* Nav Links */}
        <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto" aria-label="Main navigation">
          {navItems.map((item) => {
            const Icon = item.icon;
            const active = location.pathname === item.path;
            return (
              <Link
                key={item.path}
                to={item.path}
                onClick={() => setSidebarOpen(false)}
                className={`flex items-center gap-3 px-3 py-2 rounded-md text-sm font-medium transition-colors ${
                  active
                    ? "bg-blue-600 text-white"
                    : "text-slate-300 hover:bg-sidebarHover hover:text-white"
                }`}
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span>{item.label}</span>
              </Link>
            );
          })}
        </nav>

        <div className="p-4 border-t border-slate-800 text-xs text-slate-400 flex items-center gap-2">
          <Activity className="w-4 h-4 text-emerald-400" />
          <span>Phase 1 Control Plane</span>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-16 bg-white border-b border-slate-200 px-4 lg:px-8 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <button
              type="button"
              className="lg:hidden p-2 rounded-md text-slate-600 hover:bg-slate-100"
              onClick={() => setSidebarOpen(true)}
              aria-label="Open navigation"
            >
              <Menu className="w-5 h-5" />
            </button>
            <h1 className="text-sm font-semibold text-slate-600 hidden sm:block">
              {activeOrg ? activeOrg.name : "Workspace"}
            </h1>
          </div>

          <div className="flex items-center gap-4">
            <div className="text-right">
              <div className="text-sm font-medium text-slate-800">{user?.full_name}</div>
              <div className="text-xs text-slate-500">{user?.email}</div>
            </div>
            <button
              type="button"
              onClick={handleLogout}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-sm font-medium text-slate-700 bg-slate-100 hover:bg-slate-200 transition-colors"
            >
              <LogOut className="w-4 h-4" />
              <span>Sign out</span>
            </button>
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-8 overflow-y-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
