import React, { useState } from "react";
import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { ROLES, ROLE_LABELS } from "../utils/constants";

function getNavItems(role) {
  const common = [
    { to: "/explore", label: "Public Issue Discovery" },
    { to: "/transparency", label: "Transparency Portal" },
    { to: "/notifications", label: "Notifications" },
    { to: "/profile", label: "My Profile & Security" },
  ];

  if (role === ROLES.CITIZEN) {
    return [
      { to: "/dashboard", label: "Citizen Dashboard" },
      { to: "/report", label: "Report New Issue" },
      ...common,
    ];
  }
  if (role === ROLES.OFFICER) {
    return [
      { to: "/officer", label: "Officer Workbench" },
      ...common,
    ];
  }
  if (role === ROLES.DEPT_ADMIN) {
    return [
      { to: "/department", label: "Department Operations" },
      { to: "/department/officers", label: "Manage Officers" },
      { to: "/department/sla", label: "SLA & Escalations" },
      ...common,
    ];
  }
  if (role === ROLES.PLATFORM_ADMIN) {
    return [
      { to: "/admin", label: "Platform Overview" },
      { to: "/admin/users", label: "Users & Permissions" },
      { to: "/admin/departments", label: "Departments & SLA" },
      { to: "/admin/audit", label: "Audit & Misuse Review" },
      ...common,
    ];
  }
  return common;
}

export default function DashboardLayout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [sidebarOpen, setSidebarOpen] = useState(false);

  const navItems = getNavItems(user?.role);

  const handleLogout = async () => {
    await logout();
    navigate("/login");
  };

  return (
    <div className="app-shell">
      <aside className={`sidebar ${sidebarOpen ? "open" : ""}`}>
        <div className="sidebar-brand">
          <Link to="/" className="brand-mark">
            <span className="brand-badge">CP</span>
            <span>CivicPulse</span>
          </Link>
          <button
            type="button"
            className="mobile-menu-btn"
            style={{ color: "#fff", borderColor: "rgba(255,255,255,0.2)" }}
            onClick={() => setSidebarOpen(false)}
          >
            ✕
          </button>
        </div>

        <nav className="sidebar-nav">
          <div className="sidebar-section-label">
            {ROLE_LABELS[user?.role] || "Workspace"}
          </div>
          {navItems.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end
              className={({ isActive }) => `sidebar-link ${isActive ? "active" : ""}`}
              onClick={() => setSidebarOpen(false)}
            >
              {item.label}
            </NavLink>
          ))}
        </nav>

        <div className="sidebar-footer">
          <div style={{ color: "#fff", fontWeight: 600 }}>{user?.full_name}</div>
          <div>{user?.email}</div>
          <div style={{ marginTop: 4 }}>{user?.profile?.city || "India"}</div>
        </div>
      </aside>

      <div className="main-area">
        <header className="topbar">
          <div className="topbar-left">
            <button
              type="button"
              className="mobile-menu-btn"
              onClick={() => setSidebarOpen((v) => !v)}
              aria-label="Toggle navigation"
            >
              ☰ Menu
            </button>
            <span style={{ fontSize: 13, color: "var(--color-slate-500)" }}>
              CivicPulse India — Independent Civic Accountability Platform
            </span>
          </div>

          <div className="topbar-right">
            <span className="badge badge-teal">{ROLE_LABELS[user?.role]}</span>
            <button type="button" className="btn btn-secondary btn-sm" onClick={handleLogout}>
              Sign Out
            </button>
          </div>
        </header>

        <main className="main-content">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
