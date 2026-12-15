import React from "react";
import { Link } from "react-router-dom";
import { formatDate } from "../utils/formatters";
import { PriorityBadge, StatusBadge } from "./StatusBadge";

export default function ComplaintCard({ complaint, onSupportToggle, canSupport = false }) {
  return (
    <article className="panel" style={{ display: "flex", flexDirection: "column" }}>
      <div className="panel-body" style={{ flex: 1, display: "flex", flexDirection: "column", gap: 10 }}>
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 8, flexWrap: "wrap" }}>
          <span className="mono" style={{ fontSize: 12, fontWeight: 700, color: "var(--color-navy-900)" }}>
            {complaint.reference_number}
          </span>
          <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
            <PriorityBadge priority={complaint.priority} />
            <StatusBadge status={complaint.status} />
            {complaint.is_overdue && complaint.status !== "RESOLVED" && (
              <span className="badge badge-danger">SLA Overdue</span>
            )}
          </div>
        </div>

        <Link
          to={`/complaints/${complaint.id}`}
          style={{ fontSize: 15, fontWeight: 600, color: "var(--color-slate-900)", lineHeight: 1.35 }}
        >
          {complaint.title}
        </Link>

        <div style={{ fontSize: 12, color: "var(--color-slate-500)", display: "flex", flexWrap: "wrap", gap: 12 }}>
          <span>{complaint.category_name}</span>
          <span>•</span>
          <span>
            {complaint.locality}, {complaint.city}
          </span>
          <span>•</span>
          <span>Reported {formatDate(complaint.created_at)}</span>
        </div>

        <div
          style={{
            marginTop: "auto",
            paddingTop: 10,
            borderTop: "1px solid var(--color-slate-100)",
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            gap: 10,
          }}
        >
          <span style={{ fontSize: 12, color: "var(--color-slate-600)", fontWeight: 500 }}>
            {complaint.support_count} {complaint.support_count === 1 ? "citizen supporting" : "citizens supporting"}
          </span>
          <div style={{ display: "flex", gap: 8 }}>
            {canSupport && (
              <button
                type="button"
                className={`btn btn-sm ${complaint.has_supported ? "btn-accent" : "btn-secondary"}`}
                onClick={() => onSupportToggle(complaint.id)}
              >
                {complaint.has_supported ? "Following" : "Support / Follow"}
              </button>
            )}
            <Link to={`/complaints/${complaint.id}`} className="btn btn-secondary btn-sm">
              Track Details
            </Link>
          </div>
        </div>
      </div>
    </article>
  );
}
