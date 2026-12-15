import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import EmptyState from "../components/EmptyState";
import Pagination from "../components/Pagination";
import { useToast } from "../context/ToastContext";
import { operationsService } from "../services/operationsService";
import { formatDateTime } from "../utils/formatters";

export default function NotificationsPage() {
  const { showToast } = useToast();
  const [items, setItems] = useState([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [totalCount, setTotalCount] = useState(0);
  const [filterRead, setFilterRead] = useState("");
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);

  const loadNotifications = useCallback(async () => {
    setLoading(true);
    try {
      const res = await operationsService.listNotifications({
        is_read: filterRead || undefined,
        page,
      });
      setItems(res.results || []);
      setUnreadCount(res.unread_count || 0);
      setTotalCount(res.count || 0);
    } catch (err) {
      showToast(err.message || "Failed to load notifications.", "error");
    } finally {
      setLoading(false);
    }
  }, [filterRead, page, showToast]);

  useEffect(() => {
    loadNotifications();
  }, [loadNotifications]);

  const handleMarkRead = async (id) => {
    try {
      await operationsService.markNotificationRead(id);
      await loadNotifications();
    } catch (err) {
      showToast(err.message, "error");
    }
  };

  const handleMarkAllRead = async () => {
    try {
      await operationsService.markAllNotificationsRead();
      showToast("All notifications marked as read.", "success");
      await loadNotifications();
    } catch (err) {
      showToast(err.message, "error");
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Notifications ({unreadCount} unread)</h1>
          <p className="page-subtitle">
            Real-time database notifications for complaint updates, assignments, and SLA alerts.
          </p>
        </div>
        <div style={{ display: "flex", gap: 10 }}>
          <select
            className="form-select"
            value={filterRead}
            onChange={(e) => {
              setFilterRead(e.target.value);
              setPage(1);
            }}
          >
            <option value="">All Notifications</option>
            <option value="false">Unread Only</option>
            <option value="true">Read Only</option>
          </select>
          <button
            type="button"
            className="btn btn-secondary"
            onClick={handleMarkAllRead}
            disabled={unreadCount === 0}
          >
            Mark All Read
          </button>
        </div>
      </div>

      {loading ? (
        <div className="loading-screen">
          <div className="spinner" />
          <p>Loading notifications...</p>
        </div>
      ) : items.length === 0 ? (
        <EmptyState title="No notifications" description="You have no notifications matching this filter." />
      ) : (
        <div className="panel">
          <div className="panel-body" style={{ display: "flex", flexDirection: "column", gap: 12 }}>
            {items.map((n) => (
              <div
                key={n.id}
                style={{
                  padding: 14,
                  borderRadius: "var(--radius-md)",
                  border: "1px solid var(--color-slate-200)",
                  background: n.is_read ? "var(--color-white)" : "var(--color-accent-50)",
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "flex-start",
                  gap: 14,
                }}
              >
                <div>
                  <div style={{ display: "flex", gap: 8, alignItems: "center", marginBottom: 4 }}>
                    <span style={{ fontWeight: 700 }}>{n.title}</span>
                    {!n.is_read && <span className="badge badge-info">Unread</span>}
                  </div>
                  <p style={{ fontSize: 13, color: "var(--color-slate-700)", marginBottom: 4 }}>
                    {n.message}
                  </p>
                  <div style={{ fontSize: 12, color: "var(--color-slate-500)", display: "flex", gap: 12 }}>
                    <span>{formatDateTime(n.created_at)}</span>
                    {n.complaint && (
                      <Link to={`/complaints/${n.complaint}`}>
                        View {n.complaint_reference || "Complaint"}
                      </Link>
                    )}
                  </div>
                </div>
                {!n.is_read && (
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={() => handleMarkRead(n.id)}
                  >
                    Mark Read
                  </button>
                )}
              </div>
            ))}
            <Pagination page={page} totalCount={totalCount} onPageChange={setPage} />
          </div>
        </div>
      )}
    </div>
  );
}
