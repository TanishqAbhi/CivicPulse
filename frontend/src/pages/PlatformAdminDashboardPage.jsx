import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import Pagination from "../components/Pagination";
import { useToast } from "../context/ToastContext";
import {
  adminService,
  analyticsService,
  operationsService,
} from "../services/operationsService";
import { INDIAN_CITIES, ROLE_LABELS } from "../utils/constants";
import { formatDateTime, formatHours } from "../utils/formatters";

export default function PlatformAdminDashboardPage({ initialTab = "overview" }) {
  const { showToast } = useToast();

  const [tab, setTab] = useState(initialTab);
  const [metrics, setMetrics] = useState({});
  const [deptAnalytics, setDeptAnalytics] = useState([]);
  const [users, setUsers] = useState([]);
  const [usersCount, setUsersCount] = useState(0);
  const [userPage, setUserPage] = useState(1);
  const [departments, setDepartments] = useState([]);
  const [auditLogs, setAuditLogs] = useState([]);
  const [misuseReports, setMisuseReports] = useState([]);

  const [newDept, setNewDept] = useState({ name: "", code: "", city: "All Cities", contact_email: "" });
  const [newUser, setNewUser] = useState({
    full_name: "",
    email: "",
    phone: "",
    password: "",
    role: "DEPT_ADMIN",
    city: "Hyderabad",
    department_id: "",
    employee_code: "",
  });

  useEffect(() => {
    setTab(initialTab);
  }, [initialTab]);

  const loadOverview = useCallback(async () => {
    try {
      const [m, depts, deptStats, logs, misuse] = await Promise.all([
        analyticsService.roleOverview(),
        operationsService.listDepartments(),
        analyticsService.publicOverview(),
        adminService.listAuditLogs({ page_size: 20 }),
        adminService.listMisuseReports(),
      ]);
      setMetrics(m);
      setDepartments(depts);
      setDeptAnalytics(deptStats.department_performance || []);
      setAuditLogs(logs.results || []);
      setMisuseReports(misuse.results || []);
    } catch (err) {
      showToast(err.message || "Failed to load platform administration data.", "error");
    }
  }, [showToast]);

  const loadUsers = useCallback(async () => {
    try {
      const res = await adminService.listUsers({ page: userPage });
      setUsers(res.results || []);
      setUsersCount(res.count || 0);
    } catch (err) {
      showToast(err.message, "error");
    }
  }, [userPage, showToast]);

  useEffect(() => {
    loadOverview();
  }, [loadOverview]);

  useEffect(() => {
    loadUsers();
  }, [loadUsers]);

  const handleToggleUserStatus = async (u) => {
    const nextStatus = u.account_status === "ACTIVE" ? "SUSPENDED" : "ACTIVE";
    try {
      await adminService.updateUser(u.id, { account_status: nextStatus });
      showToast(`User ${u.email} marked ${nextStatus}.`, "success");
      await loadUsers();
    } catch (err) {
      showToast(err.message, "error");
    }
  };

  const handleCreateUser = async (e) => {
    e.preventDefault();
    try {
      const payload = { ...newUser };
      if (payload.department_id) payload.department_id = Number(payload.department_id);
      else delete payload.department_id;
      await adminService.createUser(payload);
      showToast("Staff account created.", "success");
      setNewUser({
        full_name: "",
        email: "",
        phone: "",
        password: "",
        role: "DEPT_ADMIN",
        city: "Hyderabad",
        department_id: "",
        employee_code: "",
      });
      await loadUsers();
    } catch (err) {
      showToast(err.message, "error");
    }
  };

  const handleCreateDepartment = async (e) => {
    e.preventDefault();
    try {
      await operationsService.createDepartment(newDept);
      showToast("Department created.", "success");
      setNewDept({ name: "", code: "", city: "All Cities", contact_email: "" });
      await loadOverview();
    } catch (err) {
      showToast(err.message, "error");
    }
  };

  const handleMisuseDecision = async (reportId, status, hideComplaint = false) => {
    try {
      await adminService.reviewMisuseReport(reportId, {
        status,
        hide_complaint: hideComplaint,
        review_notes: `Reviewed by platform admin: ${status}`,
      });
      showToast(`Misuse report marked ${status}.`, "success");
      await loadOverview();
    } catch (err) {
      showToast(err.message, "error");
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Platform Governance & Analytics</h1>
          <p className="page-subtitle">
            Monitor national complaint metrics, manage departments & accounts, review misuse, and inspect audit logs.
          </p>
        </div>
      </div>

      <div className="stats-grid">
        <div className="stat-card">
          <div className="stat-label">Total Complaints</div>
          <div className="stat-value">{metrics.total_received ?? 0}</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Resolution Rate</div>
          <div className="stat-value" style={{ color: "var(--color-success-600)" }}>
            {metrics.resolution_rate_pct ?? 0}%
          </div>
          <div className="stat-meta">Avg {formatHours(metrics.avg_resolution_hours)}</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Registered Users</div>
          <div className="stat-value">{metrics.total_users ?? 0}</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Open Escalations</div>
          <div className="stat-value" style={{ color: "var(--color-danger-600)" }}>
            {metrics.open_escalations ?? 0}
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Pending Misuse Reviews</div>
          <div className="stat-value" style={{ color: "var(--color-warning-600)" }}>
            {metrics.pending_misuse_reports ?? 0}
          </div>
        </div>
      </div>

      <div style={{ display: "flex", gap: 10, marginBottom: 18, flexWrap: "wrap" }}>
        <button
          type="button"
          className={`btn ${tab === "overview" ? "btn-primary" : "btn-secondary"}`}
          onClick={() => setTab("overview")}
        >
          Department Performance
        </button>
        <button
          type="button"
          className={`btn ${tab === "users" ? "btn-primary" : "btn-secondary"}`}
          onClick={() => setTab("users")}
        >
          Users & Permissions
        </button>
        <button
          type="button"
          className={`btn ${tab === "departments" ? "btn-primary" : "btn-secondary"}`}
          onClick={() => setTab("departments")}
        >
          Departments ({departments.length})
        </button>
        <button
          type="button"
          className={`btn ${tab === "audit" ? "btn-primary" : "btn-secondary"}`}
          onClick={() => setTab("audit")}
        >
          Audit & Misuse Review
        </button>
      </div>

      {tab === "overview" && (
        <section className="panel">
          <div className="panel-header">
            <h3>Platform-Wide Department SLA & Resolution Matrix</h3>
          </div>
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Department</th>
                  <th>Total</th>
                  <th>Resolved</th>
                  <th>Overdue</th>
                  <th>Resolution Rate</th>
                  <th>Avg Turnaround</th>
                </tr>
              </thead>
              <tbody>
                {deptAnalytics.map((d) => (
                  <tr key={d.department_id}>
                    <td style={{ fontWeight: 600 }}>{d.department_name}</td>
                    <td>{d.total}</td>
                    <td>{d.resolved}</td>
                    <td>
                      <span className={`badge ${d.overdue > 0 ? "badge-danger" : "badge-success"}`}>
                        {d.overdue}
                      </span>
                    </td>
                    <td>{d.resolution_rate_pct}%</td>
                    <td>{formatHours(d.avg_resolution_hours)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {tab === "users" && (
        <div style={{ display: "grid", gridTemplateColumns: "2fr 1fr", gap: 20 }}>
          <section className="panel">
            <div className="panel-header">
              <h3>Platform User Directory</h3>
            </div>
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Name</th>
                    <th>Email</th>
                    <th>Role</th>
                    <th>Status</th>
                    <th>Action</th>
                  </tr>
                </thead>
                <tbody>
                  {users.map((u) => (
                    <tr key={u.id}>
                      <td style={{ fontWeight: 600 }}>{u.full_name}</td>
                      <td>{u.email}</td>
                      <td>
                        <span className="badge badge-info">{ROLE_LABELS[u.role] || u.role}</span>
                      </td>
                      <td>
                        <span className={`badge ${u.account_status === "ACTIVE" ? "badge-success" : "badge-danger"}`}>
                          {u.account_status}
                        </span>
                      </td>
                      <td>
                        <button
                          type="button"
                          className="btn btn-secondary btn-sm"
                          onClick={() => handleToggleUserStatus(u)}
                        >
                          {u.account_status === "ACTIVE" ? "Suspend" : "Activate"}
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="panel-body">
              <Pagination page={userPage} totalCount={usersCount} onPageChange={setUserPage} />
            </div>
          </section>

          <section className="panel">
            <div className="panel-header">
              <h3>Provision Staff Account</h3>
            </div>
            <div className="panel-body">
              <form onSubmit={handleCreateUser} style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                <input
                  className="form-input"
                  required
                  placeholder="Full Name"
                  value={newUser.full_name}
                  onChange={(e) => setNewUser({ ...newUser, full_name: e.target.value })}
                />
                <input
                  type="email"
                  className="form-input"
                  required
                  placeholder="Email"
                  value={newUser.email}
                  onChange={(e) => setNewUser({ ...newUser, email: e.target.value })}
                />
                <input
                  className="form-input"
                  required
                  placeholder="10-digit Mobile"
                  value={newUser.phone}
                  onChange={(e) => setNewUser({ ...newUser, phone: e.target.value })}
                />
                <select
                  className="form-select"
                  value={newUser.role}
                  onChange={(e) => setNewUser({ ...newUser, role: e.target.value })}
                >
                  <option value="DEPT_ADMIN">Department Administrator</option>
                  <option value="OFFICER">Department Officer</option>
                  <option value="PLATFORM_ADMIN">Platform Administrator</option>
                </select>
                {["DEPT_ADMIN", "OFFICER"].includes(newUser.role) && (
                  <select
                    className="form-select"
                    required
                    value={newUser.department_id}
                    onChange={(e) => setNewUser({ ...newUser, department_id: e.target.value })}
                  >
                    <option value="">Select Department</option>
                    {departments.map((d) => (
                      <option key={d.id} value={d.id}>
                        {d.name}
                      </option>
                    ))}
                  </select>
                )}
                {newUser.role === "OFFICER" && (
                  <input
                    className="form-input"
                    required
                    placeholder="Employee Code"
                    value={newUser.employee_code}
                    onChange={(e) => setNewUser({ ...newUser, employee_code: e.target.value })}
                  />
                )}
                <select
                  className="form-select"
                  value={newUser.city}
                  onChange={(e) => setNewUser({ ...newUser, city: e.target.value })}
                >
                  {INDIAN_CITIES.map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </select>
                <input
                  type="password"
                  className="form-input"
                  required
                  minLength={8}
                  placeholder="Password (min 8 chars)"
                  value={newUser.password}
                  onChange={(e) => setNewUser({ ...newUser, password: e.target.value })}
                />
                <button type="submit" className="btn btn-primary">
                  Create Account
                </button>
              </form>
            </div>
          </section>
        </div>
      )}

      {tab === "departments" && (
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(340px, 1fr))", gap: 20 }}>
          <section className="panel">
            <div className="panel-header">
              <h3>Configured Civic Departments</h3>
            </div>
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Code</th>
                    <th>Department Name</th>
                    <th>Scope</th>
                    <th>Contact</th>
                  </tr>
                </thead>
                <tbody>
                  {departments.map((d) => (
                    <tr key={d.id}>
                      <td className="mono" style={{ fontWeight: 700 }}>{d.code}</td>
                      <td>{d.name}</td>
                      <td>{d.city || "All Cities"}</td>
                      <td>{d.contact_email || "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          <section className="panel">
            <div className="panel-header">
              <h3>Add Department</h3>
            </div>
            <div className="panel-body">
              <form onSubmit={handleCreateDepartment} style={{ display: "flex", flexDirection: "column", gap: 12 }}>
                <input
                  className="form-input"
                  required
                  placeholder="Department Name"
                  value={newDept.name}
                  onChange={(e) => setNewDept({ ...newDept, name: e.target.value })}
                />
                <input
                  className="form-input"
                  required
                  placeholder="Short Code (e.g. PARKS)"
                  value={newDept.code}
                  onChange={(e) => setNewDept({ ...newDept, code: e.target.value })}
                />
                <input
                  className="form-input"
                  placeholder="City Scope (or All Cities)"
                  value={newDept.city}
                  onChange={(e) => setNewDept({ ...newDept, city: e.target.value })}
                />
                <input
                  type="email"
                  className="form-input"
                  placeholder="Contact Email"
                  value={newDept.contact_email}
                  onChange={(e) => setNewDept({ ...newDept, contact_email: e.target.value })}
                />
                <button type="submit" className="btn btn-primary">
                  Create Department
                </button>
              </form>
            </div>
          </section>
        </div>
      )}

      {tab === "audit" && (
        <div style={{ display: "flex", flexDirection: "column", gap: 20 }}>
          <section className="panel">
            <div className="panel-header">
              <h3>Reported Misuse Queue</h3>
            </div>
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Complaint</th>
                    <th>Reason</th>
                    <th>Reported By</th>
                    <th>Status</th>
                    <th>Decision</th>
                  </tr>
                </thead>
                <tbody>
                  {misuseReports.map((r) => (
                    <tr key={r.id}>
                      <td>
                        <Link to={`/complaints/${r.complaint}`} className="mono" style={{ fontWeight: 700 }}>
                          {r.complaint_reference}
                        </Link>
                        <div style={{ fontSize: 12 }}>{r.complaint_title}</div>
                      </td>
                      <td>{r.reason}</td>
                      <td>{r.reported_by_email}</td>
                      <td>
                        <span className={`badge ${r.status === "PENDING" ? "badge-warning" : "badge-neutral"}`}>
                          {r.status}
                        </span>
                      </td>
                      <td>
                        {r.status === "PENDING" && (
                          <div style={{ display: "flex", gap: 6 }}>
                            <button
                              type="button"
                              className="btn btn-danger btn-sm"
                              onClick={() => handleMisuseDecision(r.id, "VALIDATED", true)}
                            >
                              Validate & Hide
                            </button>
                            <button
                              type="button"
                              className="btn btn-secondary btn-sm"
                              onClick={() => handleMisuseDecision(r.id, "DISMISSED", false)}
                            >
                              Dismiss
                            </button>
                          </div>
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
              <h3>Immutable Platform Audit Trail</h3>
            </div>
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Timestamp</th>
                    <th>Action</th>
                    <th>Actor</th>
                    <th>Summary</th>
                    <th>IP</th>
                  </tr>
                </thead>
                <tbody>
                  {auditLogs.map((log) => (
                    <tr key={log.id}>
                      <td style={{ whiteSpace: "nowrap" }}>{formatDateTime(log.created_at)}</td>
                      <td className="mono">{log.action}</td>
                      <td>{log.actor_email || "System"}</td>
                      <td>{log.summary}</td>
                      <td className="mono">{log.ip_address || "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </div>
      )}
    </div>
  );
}
