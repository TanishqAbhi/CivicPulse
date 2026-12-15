import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import EmptyState from "../components/EmptyState";
import { PriorityBadge, StatusBadge } from "../components/StatusBadge";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { analyticsService, operationsService } from "../services/operationsService";
import { formatDateTime } from "../utils/formatters";

export default function OfficerDashboardPage() {
  const { user } = useAuth();
  const { showToast } = useToast();

  const [metrics, setMetrics] = useState({});
  const [assignments, setAssignments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState("active");
  const [selectedAssignment, setSelectedAssignment] = useState(null);
  const [notes, setNotes] = useState("");
  const [estDate, setEstDate] = useState("");
  const [rejectReason, setRejectReason] = useState("");

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [m, a] = await Promise.all([
        analyticsService.roleOverview(),
        operationsService.listAssignments({
          is_active: activeTab === "active" ? "true" : undefined,
        }),
      ]);
      setMetrics(m);
      setAssignments(a.results || []);
    } catch (err) {
      showToast(err.message || "Failed to load officer assignments.", "error");
    } finally {
      setLoading(false);
    }
  }, [activeTab, showToast]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleAssignmentAction = async (assignmentId, action) => {
    try {
      const payload = { action };
      if (notes.trim()) payload.inspection_notes = notes.trim();
      if (estDate) payload.estimated_completion_date = estDate;
      if (action === "REJECT") {
        if (!rejectReason.trim()) {
          showToast("Please enter a rejection reason.", "warning");
          return;
        }
        payload.rejection_reason = rejectReason.trim();
      }
      await operationsService.updateAssignment(assignmentId, payload);
      showToast(`Assignment action (${action}) recorded.`, "success");
      setSelectedAssignment(null);
      setNotes("");
      setEstDate("");
      setRejectReason("");
      await loadData();
    } catch (err) {
      showToast(err.message, "error");
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Field Officer Workbench</h1>
          <p className="page-subtitle">
            {user?.officer_profile?.department_name || "Department"} • Employee ID{" "}
            <span className="mono">{user?.officer_profile?.employee_code}</span>
          </p>
        </div>
      </div>

      <div className="stats-grid">
        <div className="stat-card">
          <div className="stat-label">Assigned Total</div>
          <div className="stat-value">{metrics.assigned_total ?? 0}</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Pending Acceptance</div>
          <div className="stat-value" style={{ color: "var(--color-info-600)" }}>
            {metrics.pending_acceptance ?? 0}
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Active Field Work</div>
          <div className="stat-value" style={{ color: "var(--color-warning-600)" }}>
            {metrics.active_work ?? 0}
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Awaiting Verification</div>
          <div className="stat-value">{metrics.pending_verification ?? 0}</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Completed</div>
          <div className="stat-value" style={{ color: "var(--color-success-600)" }}>
            {metrics.completed ?? 0}
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Overdue</div>
          <div className="stat-value" style={{ color: "var(--color-danger-600)" }}>
            {metrics.overdue ?? 0}
          </div>
        </div>
      </div>

      <div style={{ display: "flex", gap: 10, marginBottom: 16 }}>
        <button
          type="button"
          className={`btn ${activeTab === "active" ? "btn-primary" : "btn-secondary"}`}
          onClick={() => setActiveTab("active")}
        >
          Active Assignments
        </button>
        <button
          type="button"
          className={`btn ${activeTab === "all" ? "btn-primary" : "btn-secondary"}`}
          onClick={() => setActiveTab("all")}
        >
          All Assignment History
        </button>
      </div>

      {loading ? (
        <div className="loading-screen">
          <div className="spinner" />
          <p>Loading assignments...</p>
        </div>
      ) : assignments.length === 0 ? (
        <EmptyState
          title="No assignments found"
          description="You currently have no assignments in this view."
        />
      ) : (
        <div className="panel">
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Reference</th>
                  <th>Issue</th>
                  <th>Location</th>
                  <th>Priority</th>
                  <th>Complaint Status</th>
                  <th>Assignment</th>
                  <th>SLA Due</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {assignments.map((a) => (
                  <tr key={a.id}>
                    <td className="mono" style={{ fontWeight: 700 }}>
                      <Link to={`/complaints/${a.complaint}`}>{a.complaint_reference}</Link>
                    </td>
                    <td>{a.complaint_title}</td>
                    <td>
                      {a.complaint_locality}, {a.complaint_city}
                    </td>
                    <td>
                      <PriorityBadge priority={a.complaint_priority} />
                    </td>
                    <td>
                      <StatusBadge status={a.complaint_status} />
                    </td>
                    <td>
                      <span className="badge badge-neutral">{a.status}</span>
                    </td>
                    <td>
                      {formatDateTime(a.complaint_sla_due_at)}
                      {a.complaint_is_overdue && (
                        <span className="badge badge-danger" style={{ marginLeft: 6 }}>
                          Overdue
                        </span>
                      )}
                    </td>
                    <td>
                      <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                        <button
                          type="button"
                          className="btn btn-primary btn-sm"
                          onClick={() => {
                            setSelectedAssignment(a);
                            setNotes(a.inspection_notes || "");
                            setEstDate(a.estimated_completion_date || "");
                          }}
                        >
                          Manage
                        </button>
                        <Link to={`/complaints/${a.complaint}`} className="btn btn-secondary btn-sm">
                          Photos/Notes
                        </Link>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {selectedAssignment && (
        <div className="modal-backdrop" role="dialog" aria-modal="true">
          <div className="modal-card">
            <div className="panel-header">
              <h3>Manage {selectedAssignment.complaint_reference}</h3>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => setSelectedAssignment(null)}
              >
                Close
              </button>
            </div>
            <div className="panel-body" style={{ display: "flex", flexDirection: "column", gap: 14 }}>
              <div style={{ fontWeight: 600 }}>{selectedAssignment.complaint_title}</div>

              <div className="form-field">
                <label className="form-label">Inspection & Work Notes</label>
                <textarea
                  className="form-textarea"
                  rows={3}
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  placeholder="Record site inspection findings, material requirements, or work progress..."
                />
              </div>

              <div className="form-field">
                <label className="form-label">Estimated Completion Date</label>
                <input
                  type="date"
                  className="form-input"
                  value={estDate}
                  onChange={(e) => setEstDate(e.target.value)}
                />
              </div>

              <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                {selectedAssignment.status === "PENDING_ACCEPTANCE" && (
                  <button
                    type="button"
                    className="btn btn-accent btn-sm"
                    onClick={() => handleAssignmentAction(selectedAssignment.id, "ACCEPT")}
                  >
                    Accept Assignment
                  </button>
                )}
                {["ASSIGNED", "REOPENED"].includes(selectedAssignment.complaint_status) && (
                  <button
                    type="button"
                    className="btn btn-primary btn-sm"
                    onClick={() => handleAssignmentAction(selectedAssignment.id, "START_WORK")}
                  >
                    Start Field Work
                  </button>
                )}
                {selectedAssignment.complaint_status === "IN_PROGRESS" && (
                  <button
                    type="button"
                    className="btn btn-accent btn-sm"
                    onClick={() => handleAssignmentAction(selectedAssignment.id, "SUBMIT_RESOLUTION")}
                  >
                    Submit Work Completed
                  </button>
                )}
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={() => handleAssignmentAction(selectedAssignment.id, "UPDATE_NOTES")}
                >
                  Save Inspection Details
                </button>
              </div>

              {["PENDING_ACCEPTANCE", "ACCEPTED"].includes(selectedAssignment.status) && (
                <div style={{ borderTop: "1px solid var(--color-slate-200)", paddingTop: 12 }}>
                  <label className="form-label">Reject Assignment (if misrouted or overloaded)</label>
                  <div style={{ display: "flex", gap: 8, marginTop: 6 }}>
                    <input
                      className="form-input"
                      placeholder="Mandatory rejection reason..."
                      value={rejectReason}
                      onChange={(e) => setRejectReason(e.target.value)}
                    />
                    <button
                      type="button"
                      className="btn btn-danger btn-sm"
                      onClick={() => handleAssignmentAction(selectedAssignment.id, "REJECT")}
                    >
                      Reject
                    </button>
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
