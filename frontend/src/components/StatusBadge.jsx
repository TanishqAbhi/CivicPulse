import React from "react";
import {
  PRIORITY_BADGE_CLASS,
  STATUS_BADGE_CLASS,
  STATUS_LABELS,
} from "../utils/constants";

export function StatusBadge({ status }) {
  const cls = STATUS_BADGE_CLASS[status] || "badge-neutral";
  return <span className={`badge ${cls}`}>{STATUS_LABELS[status] || status}</span>;
}

export function PriorityBadge({ priority }) {
  const cls = PRIORITY_BADGE_CLASS[priority] || "badge-neutral";
  return <span className={`badge ${cls}`}>{priority}</span>;
}
