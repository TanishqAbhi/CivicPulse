import React, { useCallback, useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { PriorityBadge, StatusBadge } from "../components/StatusBadge";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { complaintService } from "../services/complaintService";
import { ROLES, STATUS_LABELS } from "../utils/constants";
import { formatDateTime } from "../utils/formatters";

export default function ComplaintDetailPage() {
  const { id } = useParams();
  const { user } = useAuth();
  const { showToast } = useToast();

  const [complaint, setComplaint] = useState(null);
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(true);
  const [commentBody, setCommentBody] = useState("");
  const [isInternalNote, setIsInternalNote] = useState(false);
  const [actionReason, setActionReason] = useState("");
  const [escalateReason, setEscalateReason] = useState("");
  const [misuseReason, setMisuseReason] = useState("");
  const [photoFiles, setPhotoFiles] = useState([]);
  const [attachmentType, setAttachmentType] = useState("INITIAL_EVIDENCE");

  const isStaff =
    user &&
    [ROLES.OFFICER, ROLES.DEPT_ADMIN, ROLES.PLATFORM_ADMIN].includes(user.role);

  const loadDetail = useCallback(async () => {
    setLoading(true);
    try {
      const [cmpData, histData] = await Promise.all([
        complaintService.get(id),
        complaintService.history(id),
      ]);
      setComplaint(cmpData);
      setHistory(histData.results || []);
      if (user?.role === ROLES.OFFICER) {
        setAttachmentType("AFTER_WORK");
      }
    } catch (err) {
      showToast(err.message || "Failed to load complaint.", "error");
    } finally {
      setLoading(false);
    }
  }, [id, showToast, user?.role]);

  useEffect(() => {
    loadDetail();
  }, [loadDetail]);

  const handleSupport = async () => {
    try {
      const res = await complaintService.toggleSupport(id);
      setComplaint((prev) => ({
        ...prev,
        has_supported: res.supported,
        support_count: res.support_count,
      }));
      showToast(res.supported ? "Following complaint." : "Unfollowed complaint.", "success");
    } catch (err) {
      showToast(err.message, "error");
    }
  };

  const handleCommentSubmit = async (e) => {
    e.preventDefault();
    if (!commentBody.trim()) return;
    try {
      await complaintService.addComment(id, commentBody, isInternalNote);
      setCommentBody("");
      setIsInternalNote(false);
      await loadDetail();
      showToast("Comment added.", "success");
    } catch (err) {
      showToast(err.message, "error");
    }
  };

  const handleTransition = async (targetStatus) => {
    try {
      await complaintService.transition(id, targetStatus, actionReason);
      setActionReason("");
      await loadDetail();
      showToast(`Status updated to ${STATUS_LABELS[targetStatus]}.`, "success");
    } catch (err) {
      showToast(err.message, "error");
    }
  };

  const handlePhotoUpload = async (e) => {
    e.preventDefault();
    if (photoFiles.length === 0) return;
    try {
      await complaintService.uploadAttachments(id, photoFiles, attachmentType);
      setPhotoFiles([]);
      await loadDetail();
      showToast("Photographs uploaded.", "success");
    } catch (err) {
      showToast(err.message, "error");
    }
  };

  const handleEscalate = async (e) => {
    e.preventDefault();
    if (!escalateReason.trim()) return;
    try {
      await complaintService.escalate(id, escalateReason);
      setEscalateReason("");
      showToast("Escalation recorded and department notified.", "success");
    } catch (err) {
      showToast(err.message, "error");
    }
  };

  const handleMisuse = async (e) => {
    e.preventDefault();
    if (!misuseReason.trim()) return;
    try {
      await complaintService.reportMisuse(id, misuseReason);
      setMisuseReason("");
      showToast("Misuse report submitted for platform admin review.", "success");
    } catch (err) {
      showToast(err.message, "error");
    }
  };

  if (loading) {
    return (
      <div className="loading-screen">
        <div className="spinner" />
        <p>Loading complaint details...</p>
      </div>
    );
  }

  if (!complaint) {
    return (
      <div className="alert alert-danger">Complaint could not be found.</div>
    );
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 20 }}>
      <div className="panel">
        <div className="panel-body">
          <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 12, marginBottom: 12 }}>
            <div style={{ display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap" }}>
              <span className="mono" style={{ fontSize: 14, fontWeight: 700, color: "var(--color-navy-900)" }}>
                {complaint.reference_number}
              </span>
              <StatusBadge status={complaint.status} />
              <PriorityBadge priority={complaint.priority} />
              {complaint.is_overdue && complaint.status !== "RESOLVED" && (
                <span className="badge badge-danger">SLA Overdue</span>
              )}
            </div>

            {user && !complaint.is_reporter && (
              <button
                type="button"
                className={`btn btn-sm ${complaint.has_supported ? "btn-accent" : "btn-secondary"}`}
                onClick={handleSupport}
              >
                {complaint.has_supported ? "Following" : "Support / Follow"} ({complaint.support_count})
              </button>
            )}
          </div>

          <h1 className="page-title" style={{ marginBottom: 8 }}>
            {complaint.title}
          </h1>

          <p style={{ color: "var(--color-slate-700)", marginBottom: 16 }}>
            {complaint.description}
          </p>

          <div className="form-grid" style={{ background: "var(--color-slate-50)", padding: 14, borderRadius: "var(--radius-md)" }}>
            <div>
              <div className="form-label">Category & Department</div>
              <div>{complaint.category_name}</div>
              <div style={{ fontSize: 12, color: "var(--color-slate-500)" }}>{complaint.department_name}</div>
            </div>
            <div>
              <div className="form-label">Location</div>
              <div>{complaint.locality}, {complaint.city}</div>
              <div style={{ fontSize: 12, color: "var(--color-slate-500)" }}>{complaint.address_description}</div>
            </div>
            <div>
              <div className="form-label">Assigned Officer & SLA</div>
              <div>{complaint.current_officer_name || "Pending assignment"}</div>
              <div style={{ fontSize: 12, color: "var(--color-slate-500)" }}>
                SLA Deadline: {formatDateTime(complaint.sla_due_at)}
              </div>
            </div>
            <div>
              <div className="form-label">Reporting & Support</div>
              <div>{complaint.reporter_name}</div>
              <div style={{ fontSize: 12, color: "var(--color-slate-500)" }}>
                {complaint.support_count} supporting citizens • Reopened {complaint.reopened_count}x
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Citizen Resolution Confirmation / Reopen OR Admin Verification */}
      {user &&
        (complaint.is_reporter || [ROLES.DEPT_ADMIN, ROLES.PLATFORM_ADMIN].includes(user.role)) &&
        ["RESOLUTION_SUBMITTED", "RESOLVED"].includes(complaint.status) && (
          <div className="panel">
            <div className="panel-header">
              <h3>Resolution Verification</h3>
            </div>
            <div className="panel-body" style={{ display: "flex", flexDirection: "column", gap: 12 }}>
              <input
                className="form-input"
                placeholder="Confirmation note or reason for reopening..."
                value={actionReason}
                onChange={(e) => setActionReason(e.target.value)}
              />
              <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
                {complaint.status === "RESOLUTION_SUBMITTED" && (
                  <button
                    type="button"
                    className="btn btn-accent"
                    onClick={() => handleTransition("RESOLVED")}
                  >
                    Confirm Work Resolved
                  </button>
                )}
                <button
                  type="button"
                  className="btn btn-danger"
                  onClick={() => handleTransition("REOPENED")}
                >
                  Reopen Issue
                </button>
              </div>
            </div>
          </div>
        )}

      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(340px, 1fr))", gap: 20 }}>
        {/* Immutable Status History */}
        <section className="panel">
          <div className="panel-header">
            <h3>Status History Timeline</h3>
          </div>
          <div className="panel-body" style={{ display: "flex", flexDirection: "column", gap: 12 }}>
            {history.map((item) => (
              <div
                key={item.id}
                style={{
                  borderLeft: "3px solid var(--color-navy-800)",
                  paddingLeft: 12,
                  paddingBottom: 6,
                }}
              >
                <div style={{ display: "flex", justifyContent: "space-between", gap: 8 }}>
                  <strong>{STATUS_LABELS[item.new_status] || item.new_status}</strong>
                  <span style={{ fontSize: 12, color: "var(--color-slate-500)" }}>
                    {formatDateTime(item.created_at)}
                  </span>
                </div>
                <div style={{ fontSize: 12, color: "var(--color-slate-600)" }}>
                  By {item.changed_by_name} ({item.changed_by_role})
                </div>
                {item.reason && (
                  <div style={{ fontSize: 13, marginTop: 4 }}>{item.reason}</div>
                )}
              </div>
            ))}
          </div>
        </section>

        {/* Evidence Gallery & Upload */}
        <section className="panel">
          <div className="panel-header">
            <h3>Photographs & Work Evidence</h3>
          </div>
          <div className="panel-body" style={{ display: "flex", flexDirection: "column", gap: 14 }}>
            {(complaint.attachments || []).length === 0 ? (
              <p style={{ color: "var(--color-slate-500)" }}>No photographs uploaded yet.</p>
            ) : (
              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(140px, 1fr))", gap: 10 }}>
                {complaint.attachments.map((att) => (
                  <a
                    key={att.id}
                    href={att.file_url}
                    target="_blank"
                    rel="noreferrer"
                    style={{
                      border: "1px solid var(--color-slate-200)",
                      borderRadius: "var(--radius-md)",
                      overflow: "hidden",
                      display: "block",
                    }}
                  >
                    <img
                      src={att.file_url}
                      alt={att.attachment_type}
                      style={{ width: "100%", height: 110, objectFit: "cover", display: "block" }}
                    />
                    <div style={{ padding: 6, fontSize: 11, color: "var(--color-slate-600)" }}>
                      {att.attachment_type.replace("_", " ")}
                    </div>
                  </a>
                ))}
              </div>
            )}

            {user && (complaint.is_reporter || isStaff) && (
              <form
                onSubmit={handlePhotoUpload}
                style={{ borderTop: "1px solid var(--color-slate-200)", paddingTop: 12, display: "flex", flexDirection: "column", gap: 10 }}
              >
                {isStaff && (
                  <select
                    className="form-select"
                    value={attachmentType}
                    onChange={(e) => setAttachmentType(e.target.value)}
                  >
                    <option value="BEFORE_WORK">Before Work Evidence</option>
                    <option value="AFTER_WORK">After Work Completion Evidence</option>
                    <option value="INSPECTION">Inspection Photograph</option>
                  </select>
                )}
                <input
                  type="file"
                  accept=".jpg,.jpeg,.png,.webp"
                  multiple
                  className="form-input"
                  onChange={(e) => setPhotoFiles(Array.from(e.target.files || []))}
                />
                <button type="submit" className="btn btn-secondary btn-sm" disabled={photoFiles.length === 0}>
                  Upload Evidence Photo
                </button>
              </form>
            )}
          </div>
        </section>
      </div>

      {/* Comments & Staff Notes */}
      <section className="panel">
        <div className="panel-header">
          <h3>Updates & Discussion</h3>
        </div>
        <div className="panel-body" style={{ display: "flex", flexDirection: "column", gap: 14 }}>
          {(complaint.comments || []).length === 0 ? (
            <p style={{ color: "var(--color-slate-500)" }}>No comments yet.</p>
          ) : (
            complaint.comments.map((c) => (
              <div
                key={c.id}
                style={{
                  padding: 12,
                  borderRadius: "var(--radius-md)",
                  background: c.is_internal_note ? "var(--color-warning-50)" : "var(--color-slate-50)",
                  border: "1px solid var(--color-slate-200)",
                }}
              >
                <div style={{ display: "flex", justifyContent: "space-between", fontSize: 12, marginBottom: 4 }}>
                  <span>
                    <strong>{c.author_name}</strong> ({c.author_role})
                    {c.is_internal_note && (
                      <span className="badge badge-warning" style={{ marginLeft: 8 }}>
                        Internal Work Note
                      </span>
                    )}
                  </span>
                  <span style={{ color: "var(--color-slate-500)" }}>
                    {formatDateTime(c.created_at)}
                  </span>
                </div>
                <div>{c.body}</div>
              </div>
            ))
          )}

          {user && (
            <form onSubmit={handleCommentSubmit} style={{ display: "flex", flexDirection: "column", gap: 10 }}>
              <textarea
                className="form-textarea"
                rows={2}
                placeholder="Add a status update or comment..."
                value={commentBody}
                onChange={(e) => setCommentBody(e.target.value)}
              />
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 10 }}>
                {isStaff ? (
                  <label style={{ fontSize: 13, display: "flex", alignItems: "center", gap: 6 }}>
                    <input
                      type="checkbox"
                      checked={isInternalNote}
                      onChange={(e) => setIsInternalNote(e.target.checked)}
                    />
                    Mark as internal staff note (hidden from public/citizens)
                  </label>
                ) : (
                  <span />
                )}
                <button type="submit" className="btn btn-primary btn-sm">
                  Post Comment
                </button>
              </div>
            </form>
          )}
        </div>
      </section>

      {/* Escalation & Misuse Reporting */}
      {user && (
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(300px, 1fr))", gap: 20 }}>
          {(complaint.is_overdue && complaint.is_reporter) || [ROLES.DEPT_ADMIN, ROLES.PLATFORM_ADMIN].includes(user.role) ? (
            <section className="panel">
              <div className="panel-header">
                <h3>Escalate Complaint</h3>
              </div>
              <div className="panel-body">
                <form onSubmit={handleEscalate} style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                  <input
                    className="form-input"
                    placeholder="Reason for escalation..."
                    value={escalateReason}
                    onChange={(e) => setEscalateReason(e.target.value)}
                  />
                  <button type="submit" className="btn btn-danger btn-sm">
                    Trigger Escalation
                  </button>
                </form>
              </div>
            </section>
          ) : null}

          <section className="panel">
            <div className="panel-header">
              <h3>Report Misuse or Spam</h3>
            </div>
            <div className="panel-body">
              <form onSubmit={handleMisuse} style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                <input
                  className="form-input"
                  placeholder="Reason (e.g. Spam, abusive content, fabricated location)..."
                  value={misuseReason}
                  onChange={(e) => setMisuseReason(e.target.value)}
                />
                <button type="submit" className="btn btn-secondary btn-sm">
                  Flag for Platform Admin Review
                </button>
              </form>
            </div>
          </section>
        </div>
      )}
    </div>
  );
}
