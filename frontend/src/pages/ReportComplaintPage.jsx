import React, { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { StatusBadge } from "../components/StatusBadge";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { complaintService } from "../services/complaintService";
import { operationsService } from "../services/operationsService";
import { INDIAN_CITIES, PRIORITIES } from "../utils/constants";

export default function ReportComplaintPage() {
  const { user } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();

  const [categories, setCategories] = useState([]);
  const [form, setForm] = useState({
    title: "",
    description: "",
    category: "",
    city: user?.profile?.city || "Hyderabad",
    locality: user?.profile?.locality || "",
    address_description: "",
    latitude: "",
    longitude: "",
    priority: "MEDIUM",
  });
  const [photos, setPhotos] = useState([]);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  // Smart duplicate modal state
  const [duplicates, setDuplicates] = useState([]);
  const [showDupModal, setShowDupModal] = useState(false);
  const [overrideReason, setOverrideReason] = useState("");
  const [selectedRelatedId, setSelectedRelatedId] = useState("");

  useEffect(() => {
    operationsService
      .listCategories()
      .then((list) => {
        setCategories(list);
        if (list.length > 0 && !form.category) {
          setForm((prev) => ({ ...prev, category: String(list[0].id) }));
        }
      })
      .catch(() => {});
  }, []);

  const handleUseLocation = () => {
    if (!navigator.geolocation) {
      showToast("Geolocation is unavailable; please enter coordinates manually if needed.", "warning");
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setForm((prev) => ({
          ...prev,
          latitude: pos.coords.latitude.toFixed(6),
          longitude: pos.coords.longitude.toFixed(6),
        }));
        showToast("GPS coordinates captured.", "success");
      },
      () => {
        showToast("Location permission denied. Manual location entry remains available.", "warning");
      }
    );
  };

  const handlePhotoChange = (e) => {
    const selected = Array.from(e.target.files || []);
    if (selected.length > 5) {
      showToast("Maximum 5 photographs allowed per submission.", "warning");
      return;
    }
    const invalid = selected.find((f) => f.size > 5 * 1024 * 1024);
    if (invalid) {
      showToast(`${invalid.name} exceeds 5 MB limit.`, "error");
      return;
    }
    setPhotos(selected);
  };

  const submitComplaint = async (override = false) => {
    setError("");
    setSubmitting(true);
    try {
      const payload = {
        ...form,
        category: Number(form.category),
      };
      if (override) {
        payload.duplicate_override_reason = overrideReason;
        if (selectedRelatedId) payload.related_complaint = Number(selectedRelatedId);
      }
      const created = await complaintService.create(payload, photos);
      showToast(`Complaint ${created.reference_number} submitted!`, "success");
      navigate(`/complaints/${created.id}`);
    } catch (err) {
      setError(err.message || "Failed to submit complaint.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleFormSubmit = async (e) => {
    e.preventDefault();
    setError("");
    if (!form.category) {
      setError("Please select an infrastructure category.");
      return;
    }

    setSubmitting(true);
    try {
      const dupRes = await complaintService.checkDuplicates({
        category: Number(form.category),
        city: form.city,
        locality: form.locality,
        title: form.title,
        latitude: form.latitude || null,
        longitude: form.longitude || null,
      });

      if (dupRes.matches && dupRes.matches.length > 0) {
        setDuplicates(dupRes.matches);
        setSelectedRelatedId(String(dupRes.matches[0].id));
        setShowDupModal(true);
        setSubmitting(false);
        return;
      }
    } catch {
      // Proceed to direct submission if duplicate pre-check fails unexpectedly
    }

    await submitComplaint(false);
  };

  const handleFollowExisting = async (existingId) => {
    try {
      await complaintService.toggleSupport(existingId);
      showToast("You are now following the existing complaint.", "success");
      navigate(`/complaints/${existingId}`);
    } catch (err) {
      showToast(err.message || "Already following or unable to follow.", "info");
      navigate(`/complaints/${existingId}`);
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Report an Infrastructure Issue</h1>
          <p className="page-subtitle">
            Submit accurate location details and photographs to route the issue to the right department.
          </p>
        </div>
      </div>

      <div className="panel" style={{ maxWidth: 860 }}>
        <div className="panel-body">
          {error && (
            <div className="alert alert-danger" style={{ marginBottom: 16 }}>
              {error}
            </div>
          )}

          <form onSubmit={handleFormSubmit} style={{ display: "flex", flexDirection: "column", gap: 16 }}>
            <div className="form-field">
              <label className="form-label" htmlFor="cmp-title">
                Complaint Title
              </label>
              <input
                id="cmp-title"
                className="form-input"
                required
                maxLength={200}
                value={form.title}
                onChange={(e) => setForm({ ...form, title: e.target.value })}
                placeholder="e.g. Deep pothole near Madhapur Metro Pillar 14"
              />
            </div>

            <div className="form-grid">
              <div className="form-field">
                <label className="form-label" htmlFor="cmp-category">
                  Infrastructure Category
                </label>
                <select
                  id="cmp-category"
                  className="form-select"
                  required
                  value={form.category}
                  onChange={(e) => setForm({ ...form, category: e.target.value })}
                >
                  {categories.map((cat) => (
                    <option key={cat.id} value={cat.id}>
                      {cat.name}
                    </option>
                  ))}
                </select>
              </div>

              <div className="form-field">
                <label className="form-label" htmlFor="cmp-priority">
                  Priority Classification
                </label>
                <select
                  id="cmp-priority"
                  className="form-select"
                  value={form.priority}
                  onChange={(e) => setForm({ ...form, priority: e.target.value })}
                >
                  {PRIORITIES.map((p) => (
                    <option key={p} value={p}>
                      {p}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="form-field">
              <label className="form-label" htmlFor="cmp-description">
                Detailed Description
              </label>
              <textarea
                id="cmp-description"
                className="form-textarea"
                rows={4}
                required
                minLength={15}
                value={form.description}
                onChange={(e) => setForm({ ...form, description: e.target.value })}
                placeholder="Describe severity, safety hazards, traffic/utility impact, and how long it has persisted..."
              />
            </div>

            <div className="form-grid">
              <div className="form-field">
                <label className="form-label" htmlFor="cmp-city">
                  City
                </label>
                <select
                  id="cmp-city"
                  className="form-select"
                  value={form.city}
                  onChange={(e) => setForm({ ...form, city: e.target.value })}
                >
                  {INDIAN_CITIES.map((city) => (
                    <option key={city} value={city}>
                      {city}
                    </option>
                  ))}
                </select>
              </div>

              <div className="form-field">
                <label className="form-label" htmlFor="cmp-locality">
                  Area / Locality
                </label>
                <input
                  id="cmp-locality"
                  className="form-input"
                  required
                  value={form.locality}
                  onChange={(e) => setForm({ ...form, locality: e.target.value })}
                  placeholder="e.g. Madhapur, Indiranagar"
                />
              </div>
            </div>

            <div className="form-field">
              <label className="form-label" htmlFor="cmp-address">
                Address or Landmark Description
              </label>
              <input
                id="cmp-address"
                className="form-input"
                required
                value={form.address_description}
                onChange={(e) => setForm({ ...form, address_description: e.target.value })}
                placeholder="Nearest landmark, road name, pillar or ward number"
              />
            </div>

            <div className="form-grid">
              <div className="form-field">
                <label className="form-label" htmlFor="cmp-lat">
                  Latitude (Optional)
                </label>
                <input
                  id="cmp-lat"
                  type="number"
                  step="0.000001"
                  className="form-input"
                  value={form.latitude}
                  onChange={(e) => setForm({ ...form, latitude: e.target.value })}
                  placeholder="17.448294"
                />
              </div>

              <div className="form-field">
                <label className="form-label" htmlFor="cmp-lng">
                  Longitude (Optional)
                </label>
                <input
                  id="cmp-lng"
                  type="number"
                  step="0.000001"
                  className="form-input"
                  value={form.longitude}
                  onChange={(e) => setForm({ ...form, longitude: e.target.value })}
                  placeholder="78.391487"
                />
              </div>

              <div className="form-field" style={{ justifyContent: "flex-end" }}>
                <button type="button" className="btn btn-secondary" onClick={handleUseLocation}>
                  Capture Browser GPS
                </button>
              </div>
            </div>

            <div className="form-field">
              <label className="form-label" htmlFor="cmp-photos">
                Supporting Photographs (JPG, PNG, WEBP — max 5 files, 5 MB each)
              </label>
              <input
                id="cmp-photos"
                type="file"
                accept=".jpg,.jpeg,.png,.webp"
                multiple
                className="form-input"
                onChange={handlePhotoChange}
              />
              {photos.length > 0 && (
                <div style={{ fontSize: 12, color: "var(--color-slate-600)" }}>
                  Selected: {photos.map((p) => p.name).join(", ")}
                </div>
              )}
            </div>

            <div style={{ display: "flex", gap: 12, justifyContent: "flex-end", paddingTop: 8 }}>
              <Link to="/dashboard" className="btn btn-secondary">
                Cancel
              </Link>
              <button type="submit" className="btn btn-primary" disabled={submitting}>
                {submitting ? "Checking & Submitting..." : "Submit Complaint"}
              </button>
            </div>
          </form>
        </div>
      </div>

      {showDupModal && (
        <div className="modal-backdrop" role="dialog" aria-modal="true">
          <div className="modal-card">
            <div className="panel-header">
              <h3>Similar Open Issues Detected Nearby</h3>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => setShowDupModal(false)}
              >
                Close
              </button>
            </div>
            <div className="panel-body" style={{ display: "flex", flexDirection: "column", gap: 14 }}>
              <div className="alert alert-warning">
                Rule-based matching found existing unresolved complaints in{" "}
                <strong>{form.city}</strong>. Following an existing issue amplifies its priority
                without fragmenting officer attention.
              </div>

              {duplicates.map((dup) => (
                <div
                  key={dup.id}
                  style={{
                    border: "1px solid var(--color-slate-200)",
                    borderRadius: "var(--radius-md)",
                    padding: 12,
                    display: "flex",
                    flexDirection: "column",
                    gap: 6,
                  }}
                >
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
                    <span className="mono" style={{ fontSize: 12, fontWeight: 700 }}>
                      {dup.reference_number}
                    </span>
                    <div style={{ display: "flex", gap: 6 }}>
                      <span className="badge badge-info">
                        {Math.round(dup.similarity_score * 100)}% match
                      </span>
                      <StatusBadge status={dup.status} />
                    </div>
                  </div>
                  <div style={{ fontWeight: 600 }}>{dup.title}</div>
                  <div style={{ fontSize: 12, color: "var(--color-slate-500)" }}>
                    {dup.locality} • {dup.support_count} supporting citizens •{" "}
                    {dup.match_reasons.join(", ")}
                  </div>
                  <div style={{ marginTop: 4 }}>
                    <button
                      type="button"
                      className="btn btn-accent btn-sm"
                      onClick={() => handleFollowExisting(dup.id)}
                    >
                      Follow Existing Complaint Instead
                    </button>
                  </div>
                </div>
              ))}

              <div
                style={{
                  borderTop: "1px solid var(--color-slate-200)",
                  paddingTop: 14,
                  display: "flex",
                  flexDirection: "column",
                  gap: 10,
                }}
              >
                <label className="form-label">
                  Or continue creating a separate complaint (explain why it is distinct):
                </label>
                <textarea
                  className="form-textarea"
                  rows={2}
                  placeholder="e.g. Different lane 400m north with separate water main burst"
                  value={overrideReason}
                  onChange={(e) => setOverrideReason(e.target.value)}
                />
                <div style={{ display: "flex", justifyContent: "flex-end", gap: 10 }}>
                  <button
                    type="button"
                    className="btn btn-secondary"
                    onClick={() => setShowDupModal(false)}
                  >
                    Edit Form
                  </button>
                  <button
                    type="button"
                    className="btn btn-primary"
                    disabled={submitting || overrideReason.trim().length < 5}
                    onClick={() => submitComplaint(true)}
                  >
                    Create Separate Complaint
                  </button>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
