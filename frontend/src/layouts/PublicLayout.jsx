import React from "react";
import { Link, NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { getRoleHomeRoute } from "../utils/formatters";

export default function PublicLayout() {
  const { user } = useAuth();

  return (
    <div style={{ minHeight: "100vh", display: "flex", flexDirection: "column" }}>
      <header className="public-header">
        <div className="container public-header-inner">
          <Link to="/" className="brand-mark">
            <span className="brand-badge">CP</span>
            <span>CivicPulse India</span>
          </Link>

          <nav className="public-nav">
            <NavLink to="/" end>
              Transparency
            </NavLink>
            <NavLink to="/explore">Explore Issues</NavLink>
            {user ? (
              <Link to={getRoleHomeRoute(user.role)} className="btn btn-accent btn-sm">
                Open Workspace
              </Link>
            ) : (
              <>
                <NavLink to="/login">Sign In</NavLink>
                <Link to="/register" className="btn btn-accent btn-sm">
                  Citizen Sign Up
                </Link>
              </>
            )}
          </nav>
        </div>
      </header>

      <main style={{ flex: 1 }}>
        <Outlet />
      </main>

      <footer className="disclaimer-banner">
        CivicPulse India is an independent civic infrastructure reporting and accountability
        demonstration platform. It is not affiliated with any government body, and SLA targets
        are demonstration defaults.
      </footer>
    </div>
  );
}
