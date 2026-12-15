import React, { useState } from "react";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { authService } from "../services/authService";
import { INDIAN_CITIES, ROLE_LABELS } from "../utils/constants";

export default function ProfilePage() {
  const { user, updateUserState } = useAuth();
  const { showToast } = useToast();

  const [profileForm, setProfileForm] = useState({
    full_name: user?.full_name || "",
    phone: user?.phone || "",
    city: user?.profile?.city || "Hyderabad",
    locality: user?.profile?.locality || "",
    address_line: user?.profile?.address_line || "",
    pincode: user?.profile?.pincode || "",
  });

  const [pwForm, setPwForm] = useState({
    current_password: "",
    new_password: "",
    confirm_password: "",
  });
  const [savingProfile, setSavingProfile] = useState(false);
  const [savingPw, setSavingPw] = useState(false);
  const [pwError, setPwError] = useState("");

  const handleProfileSave = async (e) => {
    e.preventDefault();
    setSavingProfile(true);
    try {
      const updated = await authService.updateProfile(profileForm);
      updateUserState(updated);
      showToast("Profile updated successfully.", "success");
    } catch (err) {
      showToast(err.message || "Could not update profile.", "error");
    } finally {
      setSavingProfile(false);
    }
  };

  const handlePasswordChange = async (e) => {
    e.preventDefault();
    setPwError("");
    if (pwForm.new_password !== pwForm.confirm_password) {
      setPwError("New passwords do not match.");
      return;
    }
    setSavingPw(true);
    try {
      await authService.changePassword(pwForm);
      setPwForm({ current_password: "", new_password: "", confirm_password: "" });
      showToast("Password changed successfully.", "success");
    } catch (err) {
      setPwError(err.message || "Unable to change password.");
    } finally {
      setSavingPw(false);
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Account Profile & Security</h1>
          <p className="page-subtitle">
            Manage your contact information, locality defaults, and password.
          </p>
        </div>
        <span className="badge badge-teal">{ROLE_LABELS[user?.role]}</span>
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(340px, 1fr))", gap: 20 }}>
        <div className="panel">
          <div className="panel-header">
            <h3>Profile Information</h3>
          </div>
          <div className="panel-body">
            <form onSubmit={handleProfileSave} style={{ display: "flex", flexDirection: "column", gap: 14 }}>
              <div className="form-field">
                <label className="form-label">Email Address</label>
                <input className="form-input" value={user?.email || ""} disabled />
              </div>

              <div className="form-grid">
                <div className="form-field">
                  <label className="form-label">Full Name</label>
                  <input
                    className="form-input"
                    required
                    value={profileForm.full_name}
                    onChange={(e) => setProfileForm({ ...profileForm, full_name: e.target.value })}
                  />
                </div>
                <div className="form-field">
                  <label className="form-label">Mobile Number</label>
                  <input
                    className="form-input"
                    required
                    value={profileForm.phone}
                    onChange={(e) => setProfileForm({ ...profileForm, phone: e.target.value })}
                  />
                </div>
              </div>

              <div className="form-grid">
                <div className="form-field">
                  <label className="form-label">City</label>
                  <select
                    className="form-select"
                    value={profileForm.city}
                    onChange={(e) => setProfileForm({ ...profileForm, city: e.target.value })}
                  >
                    {INDIAN_CITIES.map((city) => (
                      <option key={city} value={city}>
                        {city}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="form-field">
                  <label className="form-label">Locality</label>
                  <input
                    className="form-input"
                    required
                    value={profileForm.locality}
                    onChange={(e) => setProfileForm({ ...profileForm, locality: e.target.value })}
                  />
                </div>
              </div>

              <div className="form-grid">
                <div className="form-field">
                  <label className="form-label">Street / Address Line</label>
                  <input
                    className="form-input"
                    value={profileForm.address_line}
                    onChange={(e) => setProfileForm({ ...profileForm, address_line: e.target.value })}
                  />
                </div>
                <div className="form-field">
                  <label className="form-label">PIN Code</label>
                  <input
                    className="form-input"
                    value={profileForm.pincode}
                    onChange={(e) => setProfileForm({ ...profileForm, pincode: e.target.value })}
                  />
                </div>
              </div>

              <button type="submit" className="btn btn-primary" disabled={savingProfile}>
                {savingProfile ? "Saving..." : "Save Profile Changes"}
              </button>
            </form>
          </div>
        </div>

        <div className="panel">
          <div className="panel-header">
            <h3>Change Password</h3>
          </div>
          <div className="panel-body">
            {pwError && (
              <div className="alert alert-danger" style={{ marginBottom: 14 }}>
                {pwError}
              </div>
            )}
            <form onSubmit={handlePasswordChange} style={{ display: "flex", flexDirection: "column", gap: 14 }}>
              <div className="form-field">
                <label className="form-label">Current Password</label>
                <input
                  type="password"
                  className="form-input"
                  required
                  value={pwForm.current_password}
                  onChange={(e) => setPwForm({ ...pwForm, current_password: e.target.value })}
                />
              </div>
              <div className="form-field">
                <label className="form-label">New Password</label>
                <input
                  type="password"
                  className="form-input"
                  required
                  minLength={8}
                  value={pwForm.new_password}
                  onChange={(e) => setPwForm({ ...pwForm, new_password: e.target.value })}
                />
              </div>
              <div className="form-field">
                <label className="form-label">Confirm New Password</label>
                <input
                  type="password"
                  className="form-input"
                  required
                  minLength={8}
                  value={pwForm.confirm_password}
                  onChange={(e) => setPwForm({ ...pwForm, confirm_password: e.target.value })}
                />
              </div>
              <button type="submit" className="btn btn-secondary" disabled={savingPw}>
                {savingPw ? "Updating..." : "Update Password"}
              </button>
            </form>
          </div>
        </div>
      </div>
    </div>
  );
}
