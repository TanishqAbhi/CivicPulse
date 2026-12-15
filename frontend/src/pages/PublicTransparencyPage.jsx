import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { analyticsService } from "../services/operationsService";
import { INDIAN_CITIES } from "../utils/constants";
import { formatHours } from "../utils/formatters";

export default function PublicTransparencyPage() {
  const { user } = useAuth();
  const [city, setCity] = useState("");
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    setLoading(true);
    analyticsService
      .publicOverview(city ? { city } : {})
      .then((res) => {
        if (active) {
          setData(res);
          setError("");
        }
      })
      .catch((err) => {
        if (active) setError(err.message || "Failed to load transparency metrics.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [city]);

  const summary = data?.summary || {};
  const maxCategoryTotal = Math.max(
    1,
    ...(data?.top_categories || []).map((c) => c.total)
  );

  return (
    <div className="container" style={{ paddingTop: 28, paddingBottom: 40 }}>
      <div
        className="panel"
        style={{
          background: "linear-gradient(135deg, var(--color-navy-950), var(--color-navy-800))",
          color: "#fff",
          marginBottom: 24,
          border: "none",
        }}
      >
        <div className="panel-body" style={{ padding: "28px 28px" }}>
          <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", gap: 18, alignItems: "center" }}>
            <div style={{ maxWidth: 680 }}>
              <span className="badge badge-teal" style={{ marginBottom: 10 }}>
                Independent Civic Demonstration Platform
              </span>
              <h1 style={{ color: "#fff", fontSize: 28, fontWeight: 700, marginBottom: 8 }}>
                Report Problems. Track Progress. Build Better Cities.
              </h1>
              <p style={{ color: "var(--color-slate-300)", fontSize: 14 }}>
                Live aggregated infrastructure accountability metrics computed directly from
                platform records—without exposing private citizen details.
              </p>
            </div>
            <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
              <Link to={user ? "/report" : "/register"} className="btn btn-accent">
                Report an Issue
              </Link>
              <Link to="/explore" className="btn btn-secondary">
                Explore City Issues
              </Link>
            </div>
          </div>
        </div>
      </div>

      <div className="page-header">
        <div>
          <h2 className="page-title">Public City Infrastructure Transparency</h2>
          <p className="page-subtitle">
            Verified resolution counts, pending backlogs, and department turnaround benchmarks.
          </p>
        </div>

        <div style={{ minWidth: 200 }}>
          <select
            aria-label="Filter transparency by city"
            className="form-select"
            value={city}
            onChange={(e) => setCity(e.target.value)}
          >
            <option value="">All Demonstration Cities</option>
            {INDIAN_CITIES.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
        </div>
      </div>

      {error && (
        <div className="alert alert-danger" style={{ marginBottom: 20 }}>
          {error}
        </div>
      )}

      {loading ? (
        <div className="loading-screen">
          <div className="spinner" />
          <p>Calculating database metrics...</p>
        </div>
      ) : (
        <>
          <div className="stats-grid">
            <div className="stat-card">
              <div className="stat-label">Total Reported Issues</div>
              <div className="stat-value">{summary.total_reported ?? 0}</div>
              <div className="stat-meta">All public submissions</div>
            </div>
            <div className="stat-card">
              <div className="stat-label">Verified Resolved</div>
              <div className="stat-value" style={{ color: "var(--color-success-600)" }}>
                {summary.verified_resolved ?? 0}
              </div>
              <div className="stat-meta">{summary.resolution_rate_pct ?? 0}% verified resolution rate</div>
            </div>
            <div className="stat-card">
              <div className="stat-label">Pending / Open Issues</div>
              <div className="stat-value" style={{ color: "var(--color-warning-600)" }}>
                {summary.pending ?? 0}
              </div>
              <div className="stat-meta">{summary.overdue ?? 0} currently past SLA</div>
            </div>
            <div className="stat-card">
              <div className="stat-label">Avg. Verified Resolution Time</div>
              <div className="stat-value">{formatHours(summary.avg_resolution_hours)}</div>
              <div className="stat-meta">{summary.reopened ?? 0} reopened for quality review</div>
            </div>
          </div>

          <div
            style={{
              display: "grid",
              gridTemplateColumns: "repeat(auto-fit, minmax(340px, 1fr))",
              gap: 20,
              marginBottom: 24,
            }}
          >
            <section className="panel">
              <div className="panel-header">
                <h3>Most Reported Infrastructure Categories</h3>
              </div>
              <div className="panel-body" style={{ display: "flex", flexDirection: "column", gap: 12 }}>
                {(data?.top_categories || []).length === 0 ? (
                  <p style={{ color: "var(--color-slate-500)" }}>No category data for selected filter.</p>
                ) : (
                  data.top_categories.map((cat) => (
                    <div key={cat.category_id}>
                      <div style={{ display: "flex", justifyContent: "space-between", fontSize: 13, marginBottom: 4 }}>
                        <span style={{ fontWeight: 500 }}>{cat.category__name}</span>
                        <span style={{ color: "var(--color-slate-600)" }}>
                          {cat.total} ({cat.resolved} resolved)
                        </span>
                      </div>
                      <div style={{ height: 8, background: "var(--color-slate-100)", borderRadius: 999 }}>
                        <div
                          style={{
                            height: "100%",
                            width: `${Math.round((cat.total / maxCategoryTotal) * 100)}%`,
                            background: "var(--color-navy-800)",
                            borderRadius: 999,
                          }}
                        />
                      </div>
                    </div>
                  ))
                )}
              </div>
            </section>

            <section className="panel">
              <div className="panel-header">
                <h3>Areas with Recurring Issues</h3>
              </div>
              <div className="table-wrap">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Locality</th>
                      <th>City</th>
                      <th>Reported</th>
                      <th>Still Open</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(data?.recurring_localities || []).map((loc, idx) => (
                      <tr key={`${loc.city}-${loc.locality}-${idx}`}>
                        <td style={{ fontWeight: 600 }}>{loc.locality}</td>
                        <td>{loc.city}</td>
                        <td>{loc.total}</td>
                        <td>
                          <span className={`badge ${loc.open_count > 0 ? "badge-warning" : "badge-success"}`}>
                            {loc.open_count}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          </div>

          <div
            style={{
              display: "grid",
              gridTemplateColumns: "repeat(auto-fit, minmax(340px, 1fr))",
              gap: 20,
            }}
          >
            <section className="panel">
              <div className="panel-header">
                <h3>Department Accountability Metrics</h3>
              </div>
              <div className="table-wrap">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Department</th>
                      <th>Total</th>
                      <th>Resolved</th>
                      <th>Rate</th>
                      <th>Avg Time</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(data?.department_performance || []).map((dept) => (
                      <tr key={dept.department_id}>
                        <td style={{ fontWeight: 600 }}>{dept.department_name}</td>
                        <td>{dept.total}</td>
                        <td>{dept.resolved}</td>
                        <td>{dept.resolution_rate_pct}%</td>
                        <td>{formatHours(dept.avg_resolution_hours)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>

            <section className="panel">
              <div className="panel-header">
                <h3>Monthly Complaint Volume Trends</h3>
              </div>
              <div className="table-wrap">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Month</th>
                      <th>Submitted</th>
                      <th>Verified Resolved</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(data?.monthly_trends || []).map((row) => (
                      <tr key={row.month}>
                        <td className="mono">{row.month}</td>
                        <td>{row.total}</td>
                        <td>{row.resolved}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          </div>
        </>
      )}
    </div>
  );
}
