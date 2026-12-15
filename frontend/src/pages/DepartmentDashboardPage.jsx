import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import ComplaintFiltersBar from "../components/ComplaintFiltersBar";
import Pagination from "../components/Pagination";
import { PriorityBadge, StatusBadge } from "../components/StatusBadge";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { complaintService } from "../services/complaintService";
import { analyticsService, operationsService } from "../services/operationsService";
import { INDIAN_CITIES, PRIORITIES } from "../utils/constants";
import { formatDateTime, formatHours } from "../utils/formatters";

const INITIAL_FILTERS = {
  search: "",
  city: "",
  locality: "",
  category: "",
  status: "",
  priority: "",
  page: 1,
};

export default function DepartmentDashboardPage({ initialTab = "complaints" }) {
  const { user } = useAuth();
  const { showToast } = useToast();

  const [tab, setTab] = useState(initialTab);
  const [metrics, setMetrics] = useState({});
  const [complaints, setComplaints] = useState([]);
  const [totalCount, setTotalCount] = useState(0);
  const [filters, setFilters] = useState(INITIAL_FILTERS);
  const [categories, setCategories] = useState([]);
  const [officers, setOfficers] = useState([]);
  const [workload, setWorkload] = useState([]);
  const [escalations, setEscalations] = useState([]);
  const [slaConfigs, setSlaConfigs] = useState([]);
  const [loading, setLoading] = useState(true);

  // Assign / Triage Modal state
  const [activeComplaint, setActiveComplaint] = useState(null);
  const [assignOfficerId, setAssignOfficerId] = useState("");
  const [assignNotes, setAssignNotes] = useState("");
  const [triageReason, setTriageReason] = useState("");

  // Create Officer form
  const [newOfficer, setNewOfficer] = useState({
    full_name: "",
    email: "",
    phone: "",
    password: "",
    city: user?.profile?.city || "Hyderabad",
    employee_code: "",
    designation: "Field Infrastructure Engineer",
    assigned_zone: "",
    max_active_workload: 15,
  });

  // Create SLA form
  const [newSla, setNewSla] = useState({
    priority: "HIGH",
    resolution_hours: 48,
    escalation_after_hours: 36,
  });

  useEffect(() => {
    setTab(initialTab);
  }, [initialTab]);

  const loadMeta = useCallback(async () => {
    try {
      const [m, cats, offs, work, escs, slas] = await Promise.all([
        analyticsService.roleOverview(),
        operationsService.listCategories(),
        operationsService.listOfficers(),
        analyticsService.officerWorkload(),
        operationsService.listEscalations(),
        operationsService.listSlaConfigs(),
      ]);
      setMetrics(m);
      setCategories(cats);
      setOfficers(offs.results || []);
      setWorkload(work.results || []);
      setEscalations(escs.results || []);
      setSlaConfigs(slas || []);
    } catch (err) {
      showToast(err.message || "Failed to load department data.", "error");
    }
  }, [showToast]);

  const loadComplaints = useCallback(async () => {
    setLoading(true);
    try {
      const res = await complaintService.list({ ...filters, my_department: "true" });
      setComplaints(res.results || []);
      setTotalCount(res.count || 0);
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      setLoading(false);
    }
  }, [filters, showToast]);

  useEffect(() => {
    loadMeta();
  }, [loadMeta]);

  useEffect(() => {
    loadComplaints();
  }, [loadComplaints]);

  const handleTransition = async (complaintId, targetStatus) => {
    try {
      await complaintService.transition(complaintId, targetStatus, triageReason);
      showToast(`Complaint updated to ${targetStatus}.`, "success");
      setTriageReason("");
      setActiveComplaint(null);
      await Promise.all([loadComplaints(), loadMeta()]);
    } catch (err) {
      showToast(err.message, "error");
    }
  };

  const handleAssignOfficer = async (e) => {
    e.preventDefault();
    if (!assignOfficerId) {
      showToast("Please select an officer.", "warning");
      return;
    }
    try {
      await operationsService.createAssignment({
        complaint: activeComplaint.id,
        officer: Number(assignOfficerId),
        notes: assignNotes,
      });
      showToast("Officer assigned successfully.", "success");
      setActiveComplaint(null);
      setAssignOfficerId("");
      setAssignNotes("");
      await Promise.all([loadComplaints(), loadMeta()]);
    } catch (err) {
      showToast(err.message, "error");
    }
  };

  const handleCreateOfficer = async (e) => {
    e.preventDefault();
    try {
      await operationsService.createOfficer(newOfficer);
      showToast("Department officer created.", "success");
      setNewOfficer({
        full_name: "",
        email: "",
        phone: "",
        password: "",
        city: user?.profile?.city || "Hyderabad",
        employee_code: "",
        designation: "Field Infrastructure Engineer",
        assigned_zone: "",
        max_active_workload: 15,
      });
      await loadMeta();
    } catch (err) {
      showToast(err.message, "error");
    }
  };

  const handleCreateSla = async (e) => {
    e.preventDefault();
    try {
      await operationsService.createSlaConfig(newSla);
      showToast("SLA configuration saved.", "success");
      await loadMeta();
    } catch (err) {
      showToast(err.message, "error");
    }
  };

  const handleResolveEscalation = async (escId, status) => {
    try {
      await operationsService.updateEscalation(escId, {
        status,
        resolution_notes: `Marked ${status} by department admin.`,
      });
      showToast("Escalation updated.", "success");
      await loadMeta();
    } catch (err) {
      showToast(err.message, "error");
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">
            Department Operations — {user?.profile?.managed_department_name || "Assigned Dept"}
          </h1>
          <p className="page-subtitle">
            Triage incoming complaints, manage officer workloads, enforce SLA deadlines, and verify work.
          </p>
        </div>
      </div>

      <div className="stats-grid">
        <div className="stat-card">
          <div className="stat-label">Total Received</div>
          <div className="stat-value">{metrics.total_received ?? 0}</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Pending Triage</div>
          <div className="stat-value" style={{ color: "var(--color-info-600)" }}>
            {metrics.pending_triage ?? 0}
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Assigned / Active</div>
          <div className="stat-value" style={{ color: "var(--color-warning-600)" }}>
            {(metrics.assigned ?? 0) + (metrics.in_progress ?? 0)}
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Resolved ({metrics.resolution_rate_pct ?? 0}%)</div>
          <div className="stat-value" style={{ color: "var(--color-success-600)" }}>
            {metrics.resolved ?? 0}
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Overdue</div>
          <div className="stat-value" style={{ color: "var(--color-danger-600)" }}>
            {metrics.overdue ?? 0}
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Avg Resolution Time</div>
          <div className="stat-value">{formatHours(metrics.avg_resolution_hours)}</div>
        </div>
      </div>

      <div style={{ display: "flex", gap: 10, marginBottom: 18, flexWrap: "wrap" }}>
        <button
          type="button"
          className={`btn ${tab === "complaints" ? "btn-primary" : "btn-secondary"}`}
          onClick={() => setTab("complaints")}
        >
          Complaint Queue
        </button>
        <button
          type="button"
          className={`btn ${tab === "officers" ? "btn-primary" : "btn-secondary"}`}
          onClick={() => setTab("officers")}
        >
          Officers & Workload ({officers.length})
        </button>
        <button
          type="button"
          className={`btn ${tab === "sla" ? "btn-primary" : "btn-secondary"}`}
          onClick={() => setTab("sla")}
        >
          SLA & Escalations ({escalations.filter((e) => e.status !== "RESOLVED").length})
        </button>
      </div>

      {tab === "complaints" && (
        <>
          <ComplaintFiltersBar
            filters={filters}
            categories={categories}
            onChange={setFilters}
            onReset={() => setFilters(INITIAL_FILTERS)}
            showBucket={false}
          />
          <div className="panel">
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Reference</th>
                    <th>Title</th>
                    <th>Locality</th>
                    <th>Priority</th>
                    <th>Status</th>
                    <th>Officer</th>
                    <th>SLA Deadline</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {loading ? (
                    <tr>
                      <td colSpan={8} style={{ textAlign: "center", padding: 24 }}>
                        Loading complaints...
                      </td>
                    </tr>
                  ) : complaints.length === 0 ? (
                    <tr>
                      <td colSpan={8} style={{ textAlign: "center", padding: 24 }}>
                        No department complaints match these filters.
                      </td>
                    </tr>
                  ) : (
                    complaints.map((c) => (
                      <tr key={c.id}>
                        <td className="mono" style={{ fontWeight: 700 }}>
                          <Link to={`/complaints/${c.id}`}>{c.reference_number}</Link>
                        </td>
                        <td>{c.title}</td>
                        <td>
                          {c.locality}, {c.city}
                        </td>
                        <td>
                          <PriorityBadge priority={c.priority} />
                        </td>
                        <td>
                          <StatusBadge status={c.status} />
                        </td>
                        <td>{c.current_officer_name || "Unassigned"}</td>
                        <td>
                          {formatDateTime(c.sla_due_at)}
                          {c.is_overdue && c.status !== "RESOLVED" && (
                            <span className="badge badge-danger" style={{ marginLeft: 6 }}>
                              Overdue
                            </span>
                          )}
                        </td>
                        <td>
                          <button
                            type="button"
                            className="btn btn-primary btn-sm"
                            onClick={() => {
                              setActiveComplaint(c);
                              setAssignOfficerId(c.current_officer ? String(c.current_officer) : "");
                            }}
                          >
                            Triage / Assign
                          </button>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
            <div className="panel-body">
              <Pagination
                page={filters.page}
                totalCount={totalCount}
                onPageChange={(page) => setFilters((p) => ({ ...p, page }))}
              />
            </div>
          </div>
        </>
      )}

      {tab === "officers" && (
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(340px, 1fr))", gap: 20 }}>
          <section className="panel">
            <div className="panel-header">
              <h3>Officer Workload & Performance</h3>
            </div>
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Officer</th>
                    <th>Emp Code</th>
                    <th>Active</th>
                    <th>Resolved</th>
                    <th>Overdue</th>
                  </tr>
                </thead>
                <tbody>
                  {workload.map((o) => (
                    <tr key={o.officer_id}>
                      <td style={{ fontWeight: 600 }}>{o.full_name}</td>
                      <td className="mono">{o.employee_code}</td>
                      <td>
                        {o.active_count} / {o.max_active_workload}
                      </td>
                      <td>{o.resolved_count}</td>
                      <td>
                        <span className={`badge ${o.overdue_count > 0 ? "badge-danger" : "badge-success"}`}>
                          {o.overdue_count}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          <section className="panel">
            <div className="panel-header">
              <h3>Add Department Field Officer</h3>
            </div>
            <div className="panel-body">
              <form onSubmit={handleCreateOfficer} style={{ display: "flex", flexDirection: "column", gap: 12 }}>
                <div className="form-grid">
                  <input
                    className="form-input"
                    required
                    placeholder="Full Name"
                    value={newOfficer.full_name}
                    onChange={(e) => setNewOfficer({ ...newOfficer, full_name: e.target.value })}
                  />
                  <input
                    className="form-input"
                    required
                    placeholder="Employee Code (e.g. EMP-RD-05)"
                    value={newOfficer.employee_code}
                    onChange={(e) => setNewOfficer({ ...newOfficer, employee_code: e.target.value })}
                  />
                </div>
                <div className="form-grid">
                  <input
                    type="email"
                    className="form-input"
                    required
                    placeholder="Email"
                    value={newOfficer.email}
                    onChange={(e) => setNewOfficer({ ...newOfficer, email: e.target.value })}
                  />
                  <input
                    className="form-input"
                    required
                    placeholder="10-digit Mobile"
                    value={newOfficer.phone}
                    onChange={(e) => setNewOfficer({ ...newOfficer, phone: e.target.value })}
                  />
                </div>
                <div className="form-grid">
                  <select
                    className="form-select"
                    value={newOfficer.city}
                    onChange={(e) => setNewOfficer({ ...newOfficer, city: e.target.value })}
                  >
                    {INDIAN_CITIES.map((city) => (
                      <option key={city} value={city}>
                        {city}
                      </option>
                    ))}
                  </select>
                  <input
                    type="password"
                    className="form-input"
                    required
                    minLength={8}
                    placeholder="Initial Password (min 8 chars)"
                    value={newOfficer.password}
                    onChange={(e) => setNewOfficer({ ...newOfficer, password: e.target.value })}
                  />
                </div>
                <button type="submit" className="btn btn-primary">
                  Create Officer Account
                </button>
              </form>
            </div>
          </section>
        </div>
      )}

      {tab === "sla" && (
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(340px, 1fr))", gap: 20 }}>
          <section className="panel">
            <div className="panel-header">
              <h3>Active & Historical Escalations</h3>
            </div>
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Complaint</th>
                    <th>Trigger</th>
                    <th>Level</th>
                    <th>Status</th>
                    <th>Action</th>
                  </tr>
                </thead>
                <tbody>
                  {escalations.map((esc) => (
                    <tr key={esc.id}>
                      <td>
                        <Link to={`/complaints/${esc.complaint}`} className="mono" style={{ fontWeight: 700 }}>
                          {esc.complaint_reference}
                        </Link>
                        <div style={{ fontSize: 12, color: "var(--color-slate-500)" }}>{esc.reason}</div>
                      </td>
                      <td>{esc.trigger_type}</td>
                      <td>L{esc.escalation_level}</td>
                      <td>
                        <span className={`badge ${esc.status === "RESOLVED" ? "badge-success" : "badge-danger"}`}>
                          {esc.status}
                        </span>
                      </td>
                      <td>
                        {esc.status !== "RESOLVED" && (
                          <button
                            type="button"
                            className="btn btn-secondary btn-sm"
                            onClick={() => handleResolveEscalation(esc.id, "RESOLVED")}
                          >
                            Resolve
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          <section className="panel">
            <div className="panel-header">
              <h3>Configure Department SLA Deadlines</h3>
            </div>
            <div className="panel-body" style={{ display: "flex", flexDirection: "column", gap: 16 }}>
              <form onSubmit={handleCreateSla} style={{ display: "flex", flexDirection: "column", gap: 12 }}>
                <div className="form-grid">
                  <div className="form-field">
                    <label className="form-label">Priority</label>
                    <select
                      className="form-select"
                      value={newSla.priority}
                      onChange={(e) => setNewSla({ ...newSla, priority: e.target.value })}
                    >
                      {PRIORITIES.map((p) => (
                        <option key={p} value={p}>
                          {p}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className="form-field">
                    <label className="form-label">Resolution (Hours)</label>
                    <input
                      type="number"
                      min={1}
                      className="form-input"
                      value={newSla.resolution_hours}
                      onChange={(e) =>
                        setNewSla({ ...newSla, resolution_hours: Number(e.target.value) })
                      }
                    />
                  </div>
                  <div className="form-field">
                    <label className="form-label">Escalate After (Hours)</label>
                    <input
                      type="number"
                      min={1}
                      className="form-input"
                      value={newSla.escalation_after_hours}
                      onChange={(e) =>
                        setNewSla({ ...newSla, escalation_after_hours: Number(e.target.value) })
                      }
                    />
                  </div>
                </div>
                <button type="submit" className="btn btn-primary btn-sm">
                  Add Department SLA Rule
                </button>
              </form>

              <div className="table-wrap">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Scope</th>
                      <th>Priority</th>
                      <th>SLA</th>
                      <th>Escalation</th>
                    </tr>
                  </thead>
                  <tbody>
                    {slaConfigs.map((s) => (
                      <tr key={s.id}>
                        <td>{s.department_name || "Platform Default"}</td>
                        <td>{s.priority}</td>
                        <td>{s.resolution_hours}h</td>
                        <td>{s.escalation_after_hours}h</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </section>
        </div>
      )}

      {activeComplaint && (
        <div className="modal-backdrop" role="dialog" aria-modal="true">
          <div className="modal-card">
            <div className="panel-header">
              <h3>Manage {activeComplaint.reference_number}</h3>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => setActiveComplaint(null)}
              >
                Close
              </button>
            </div>
            <div className="panel-body" style={{ display: "flex", flexDirection: "column", gap: 14 }}>
              <div style={{ fontWeight: 600 }}>{activeComplaint.title}</div>

              <div className="form-field">
                <label className="form-label">Review / Rejection / Verification Note</label>
                <input
                  className="form-input"
                  placeholder="Optional review note (mandatory if rejecting)"
                  value={triageReason}
                  onChange={(e) => setTriageReason(e.target.value)}
                />
              </div>

              <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                {activeComplaint.status === "SUBMITTED" && (
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={() => handleTransition(activeComplaint.id, "UNDER_REVIEW")}
                  >
                    Mark Under Review
                  </button>
                )}
                {["SUBMITTED", "UNDER_REVIEW"].includes(activeComplaint.status) && (
                  <button
                    type="button"
                    className="btn btn-accent btn-sm"
                    onClick={() => handleTransition(activeComplaint.id, "ACCEPTED")}
                  >
                    Accept Complaint
                  </button>
                )}
                {activeComplaint.status === "RESOLUTION_SUBMITTED" && (
                  <button
                    type="button"
                    className="btn btn-accent btn-sm"
                    onClick={() => handleTransition(activeComplaint.id, "RESOLVED")}
                  >
                    Verify & Mark Resolved
                  </button>
                )}
                {["SUBMITTED", "UNDER_REVIEW", "ACCEPTED", "REOPENED"].includes(activeComplaint.status) && (
                  <button
                    type="button"
                    className="btn btn-danger btn-sm"
                    onClick={() => handleTransition(activeComplaint.id, "REJECTED")}
                  >
                    Reject Complaint
                  </button>
                )}
              </div>

              {!["RESOLVED", "REJECTED"].includes(activeComplaint.status) && (
                <form
                  onSubmit={handleAssignOfficer}
                  style={{
                    borderTop: "1px solid var(--color-slate-200)",
                    paddingTop: 14,
                    display: "flex",
                    flexDirection: "column",
                    gap: 10,
                  }}
                >
                  <label className="form-label">Assign / Reassign Department Officer</label>
                  <select
                    className="form-select"
                    value={assignOfficerId}
                    onChange={(e) => setAssignOfficerId(e.target.value)}
                  >
                    <option value="">Select Field Officer</option>
                    {officers.map((o) => (
                      <option key={o.id} value={o.id}>
                        {o.full_name} ({o.officer_profile?.employee_code}) — Active:{" "}
                        {o.active_workload}/{o.officer_profile?.max_active_workload}
                      </option>
                    ))}
                  </select>
                  <input
                    className="form-input"
                    placeholder="Dispatch instructions for officer..."
                    value={assignNotes}
                    onChange={(e) => setAssignNotes(e.target.value)}
                  />
                  <button type="submit" className="btn btn-primary">
                    Assign Officer
                  </button>
                </form>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
