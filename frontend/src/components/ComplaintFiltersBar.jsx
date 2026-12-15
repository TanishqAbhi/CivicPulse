import React from "react";
import { COMPLAINT_STATUSES, INDIAN_CITIES, PRIORITIES, STATUS_LABELS } from "../utils/constants";

export default function ComplaintFiltersBar({
  filters,
  categories = [],
  onChange,
  onReset,
  showBucket = true,
}) {
  const update = (key, value) => onChange({ ...filters, [key]: value, page: 1 });

  return (
    <div className="panel" style={{ marginBottom: 20 }}>
      <div className="panel-body">
        <div className="form-grid">
          <div className="form-field">
            <label className="form-label">Search</label>
            <input
              className="form-input"
              placeholder="Reference ID, title, locality..."
              value={filters.search || ""}
              onChange={(e) => update("search", e.target.value)}
            />
          </div>

          <div className="form-field">
            <label className="form-label">City</label>
            <select
              className="form-select"
              value={filters.city || ""}
              onChange={(e) => update("city", e.target.value)}
            >
              <option value="">All Cities</option>
              {INDIAN_CITIES.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          </div>

          <div className="form-field">
            <label className="form-label">Locality</label>
            <input
              className="form-input"
              placeholder="e.g. Madhapur"
              value={filters.locality || ""}
              onChange={(e) => update("locality", e.target.value)}
            />
          </div>

          <div className="form-field">
            <label className="form-label">Category</label>
            <select
              className="form-select"
              value={filters.category || ""}
              onChange={(e) => update("category", e.target.value)}
            >
              <option value="">All Categories</option>
              {categories.map((cat) => (
                <option key={cat.id} value={cat.id}>
                  {cat.name}
                </option>
              ))}
            </select>
          </div>

          <div className="form-field">
            <label className="form-label">Status</label>
            <select
              className="form-select"
              value={filters.status || ""}
              onChange={(e) => update("status", e.target.value)}
            >
              <option value="">All Statuses</option>
              {COMPLAINT_STATUSES.map((st) => (
                <option key={st} value={st}>
                  {STATUS_LABELS[st]}
                </option>
              ))}
            </select>
          </div>

          <div className="form-field">
            <label className="form-label">Priority</label>
            <select
              className="form-select"
              value={filters.priority || ""}
              onChange={(e) => update("priority", e.target.value)}
            >
              <option value="">All Priorities</option>
              {PRIORITIES.map((p) => (
                <option key={p} value={p}>
                  {p}
                </option>
              ))}
            </select>
          </div>

          {showBucket && (
            <div className="form-field">
              <label className="form-label">Resolution State</label>
              <select
                className="form-select"
                value={filters.bucket || ""}
                onChange={(e) => update("bucket", e.target.value)}
              >
                <option value="">Open & Resolved</option>
                <option value="open">Open Issues Only</option>
                <option value="resolved">Resolved Issues Only</option>
              </select>
            </div>
          )}

          <div className="form-field" style={{ justifyContent: "flex-end" }}>
            <button type="button" className="btn btn-secondary" onClick={onReset}>
              Reset Filters
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
