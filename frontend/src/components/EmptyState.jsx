import React from "react";

export default function EmptyState({ title, description, action = null }) {
  return (
    <div className="panel">
      <div className="empty-state">
        <h3 style={{ marginBottom: 6, color: "var(--color-slate-700)" }}>{title}</h3>
        <p style={{ fontSize: 13, marginBottom: action ? 16 : 0 }}>{description}</p>
        {action}
      </div>
    </div>
  );
}
