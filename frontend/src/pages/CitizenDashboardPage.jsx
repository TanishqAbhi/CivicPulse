import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import ComplaintCard from "../components/ComplaintCard";
import ComplaintFiltersBar from "../components/ComplaintFiltersBar";
import EmptyState from "../components/EmptyState";
import Pagination from "../components/Pagination";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { complaintService } from "../services/complaintService";
import { analyticsService, operationsService } from "../services/operationsService";
import { formatDateTime } from "../utils/formatters";

const INITIAL_FILTERS = {
  search: "",
  city: "",
  locality: "",
  category: "",
  status: "",
  priority: "",
  page: 1,
};

export default function CitizenDashboardPage() {
  const { user } = useAuth();
  const { showToast } = useToast();

  const [tab, setTab] = useState("mine");
  const [filters, setFilters] = useState(INITIAL_FILTERS);
  const [categories, setCategories] = useState([]);
  const [metrics, setMetrics] = useState({});
  const [complaints, setComplaints] = useState([]);
  const [totalCount, setTotalCount] = useState(0);
  const [notifications, setNotifications] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    operationsService.listCategories().then(setCategories).catch(() => {});
    analyticsService.roleOverview().then(setMetrics).catch(() => {});
    operationsService
      .listNotifications({ page_size: 5 })
      .then((res) => setNotifications(res.results || []))
      .catch(() => {});
  }, []);

  const loadComplaints = useCallback(async () => {
    setLoading(true);
    try {
      const params = {
        ...filters,
        mine: tab === "mine" ? "true" : undefined,
        followed: tab === "followed" ? "true" : undefined,
      };
      const res = await complaintService.list(params);
      setComplaints(res.results || []);
      setTotalCount(res.count || 0);
    } catch (err) {
      showToast(err.message || "Failed to load complaints.", "error");
    } finally {
      setLoading(false);
    }
  }, [filters, tab, showToast]);

  useEffect(() => {
    loadComplaints();
  }, [loadComplaints]);

  const handleSupportToggle = async (id) => {
    try {
      await complaintService.toggleSupport(id);
      await loadComplaints();
      analyticsService.roleOverview().then(setMetrics).catch(() => {});
    } catch (err) {
      showToast(err.message, "error");
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Welcome, {user?.full_name}</h1>
          <p className="page-subtitle">
            Track your reported civic issues, followed complaints, and real-time status updates.
          </p>
        </div>
        <Link to="/report" className="btn btn-primary">
          + Report New Issue
        </Link>
      </div>

      <div className="stats-grid">
        <div className="stat-card">
          <div className="stat-label">Total Submitted</div>
          <div className="stat-value">{metrics.total_submitted ?? 0}</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Open & Assigned</div>
          <div className="stat-value" style={{ color: "var(--color-info-600)" }}>
            {metrics.open_count ?? 0}
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-label">In Progress</div>
          <div className="stat-value" style={{ color: "var(--color-warning-600)" }}>
            {metrics.in_progress_count ?? 0}
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Resolved</div>
          <div className="stat-value" style={{ color: "var(--color-success-600)" }}>
            {metrics.resolved_count ?? 0}
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Reopened</div>
          <div className="stat-value" style={{ color: "var(--color-danger-600)" }}>
            {metrics.reopened_count ?? 0}
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Followed Issues</div>
          <div className="stat-value">{metrics.followed_count ?? 0}</div>
        </div>
      </div>

      <div style={{ display: "flex", gap: 10, marginBottom: 16 }}>
        <button
          type="button"
          className={`btn ${tab === "mine" ? "btn-primary" : "btn-secondary"}`}
          onClick={() => {
            setTab("mine");
            setFilters((p) => ({ ...p, page: 1 }));
          }}
        >
          My Submitted Complaints
        </button>
        <button
          type="button"
          className={`btn ${tab === "followed" ? "btn-primary" : "btn-secondary"}`}
          onClick={() => {
            setTab("followed");
            setFilters((p) => ({ ...p, page: 1 }));
          }}
        >
          Followed Locality Issues
        </button>
      </div>

      <ComplaintFiltersBar
        filters={filters}
        categories={categories}
        onChange={setFilters}
        onReset={() => setFilters(INITIAL_FILTERS)}
        showBucket={false}
      />

      {loading ? (
        <div className="loading-screen">
          <div className="spinner" />
          <p>Loading your complaints...</p>
        </div>
      ) : complaints.length === 0 ? (
        <EmptyState
          title="No complaints in this view"
          description={
            tab === "mine"
              ? "You have not submitted any complaints matching these filters."
              : "You are not following any complaints matching these filters."
          }
          action={
            <Link to="/report" className="btn btn-primary">
              Report an Issue
            </Link>
          }
        />
      ) : (
        <>
          <div
            style={{
              display: "grid",
              gridTemplateColumns: "repeat(auto-fill, minmax(330px, 1fr))",
              gap: 16,
              marginBottom: 24,
            }}
          >
            {complaints.map((c) => (
              <ComplaintCard
                key={c.id}
                complaint={c}
                canSupport={tab === "followed"}
                onSupportToggle={handleSupportToggle}
              />
            ))}
          </div>
          <Pagination
            page={filters.page}
            totalCount={totalCount}
            onPageChange={(page) => setFilters((p) => ({ ...p, page }))}
          />
        </>
      )}

      <section className="panel" style={{ marginTop: 24 }}>
        <div className="panel-header">
          <h3>Recent Activity & Notifications</h3>
          <Link to="/notifications" className="btn btn-secondary btn-sm">
            View All
          </Link>
        </div>
        <div className="panel-body" style={{ display: "flex", flexDirection: "column", gap: 10 }}>
          {notifications.length === 0 ? (
            <p style={{ color: "var(--color-slate-500)" }}>No recent notifications.</p>
          ) : (
            notifications.map((n) => (
              <div
                key={n.id}
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  gap: 12,
                  paddingBottom: 8,
                  borderBottom: "1px solid var(--color-slate-100)",
                }}
              >
                <div>
                  <div style={{ fontWeight: 600 }}>{n.title}</div>
                  <div style={{ fontSize: 12, color: "var(--color-slate-600)" }}>{n.message}</div>
                </div>
                <span style={{ fontSize: 12, color: "var(--color-slate-400)", whiteSpace: "nowrap" }}>
                  {formatDateTime(n.created_at)}
                </span>
              </div>
            ))
          )}
        </div>
      </section>
    </div>
  );
}
