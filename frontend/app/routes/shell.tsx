import { useQuery } from "@tanstack/react-query";
import {
  Activity,
  Database,
  Inbox,
  LayoutDashboard,
  Menu,
  PlayCircle,
  Radar,
  ShieldCheck,
  Stamp,
  X,
} from "lucide-react";
import { useState } from "react";
import { NavLink, Outlet, useOutletContext } from "react-router";

import { api, type IdentityMode } from "~/lib/api";

type ConsoleContextValue = {
  mode: IdentityMode;
  setMode: (mode: IdentityMode) => void;
};

export function useConsole() {
  return useOutletContext<ConsoleContextValue>();
}

const nav = [
  { to: "/", label: "Overview", icon: LayoutDashboard, end: true },
  { to: "/tickets", label: "Ticket Workspace", icon: Inbox },
  { to: "/approvals", label: "Approvals", icon: Stamp },
  { to: "/demo", label: "Demo", icon: PlayCircle },
];

export default function Shell() {
  const [mode, setMode] = useState<IdentityMode>("customer");
  const [menuOpen, setMenuOpen] = useState(false);
  const identity = useQuery({
    queryKey: ["identity", mode],
    queryFn: () => api.identity(mode),
  });

  return (
    <div className="app-shell">
        <aside className={menuOpen ? "sidebar sidebar-open" : "sidebar"}>
          <div className="brand-lockup">
            <div className="brand-mark"><Radar size={24} /></div>
            <div><strong>Support360 AI</strong><span>AI OPS CONTROL</span></div>
          </div>
          <button className="mobile-close" onClick={() => setMenuOpen(false)} aria-label="Close menu"><X /></button>
          <nav className="primary-nav" aria-label="Primary navigation">
            {nav.map(({ to, label, icon: Icon, end }) => (
              <NavLink key={to} to={to} end={end} onClick={() => setMenuOpen(false)}>
                <Icon size={18} /><span>{label}</span>
              </NavLink>
            ))}
          </nav>
          <div className="system-card">
            <div className="system-card-title"><Activity size={15} /> SYSTEM POSTURE</div>
            <div className="system-line"><span>Business facts</span><b><i /> PostgreSQL</b></div>
            <div className="system-line"><span>Workflow</span><b><i /> LangGraph</b></div>
            <div className="system-line"><span>Isolation boundary</span><b><ShieldCheck size={13} /> Tenant SQL</b></div>
          </div>
          <div className="sidebar-foot">
            <Database size={15} />
            <span>Demo data and live operations are tracked separately</span>
          </div>
        </aside>

        <main className="main-frame">
          <header className="topbar">
            <button className="mobile-menu" onClick={() => setMenuOpen(true)} aria-label="Open menu"><Menu /></button>
            <div className="flight-strip">
              <span className="live-dot" />
              <b>CONTROL ONLINE</b>
              <span>{identity.data?.tenant_id ?? "Verifying tenant"}</span>
            </div>
            <div className="identity-switch" aria-label="Demo identity">
              <button className={mode === "customer" ? "active" : ""} onClick={() => setMode("customer")}>Customer</button>
              <button className={mode === "approver" ? "active" : ""} onClick={() => setMode("approver")}>Approver</button>
            </div>
            <div className="actor-chip">
              <span>{identity.data?.role ?? "VERIFYING"}</span>
              <strong>{identity.data?.actor_id ?? "identity probe"}</strong>
            </div>
          </header>
          <div className="page-stage">
            <Outlet context={{ mode, setMode }} />
          </div>
        </main>
      </div>
  );
}
