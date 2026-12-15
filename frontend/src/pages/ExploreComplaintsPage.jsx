import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import ComplaintCard from "../components/ComplaintCard";
import ComplaintFiltersBar from "../components/ComplaintFiltersBar";
import EmptyState from "../components/EmptyState";
import Pagination from "../components/Pagination";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { complaintService } from "../services/complaintService";
import { operationsService } from "../services/operationsService";

const INITIAL_FILTERS = {
  search: "",
  city: "",
  locality: "",
  category: "",
  status: "",
  priority: "",
  bucket: "",
  lat: "",
  lng: "",
  radius_km: "",
  page: 1,
};

export default function ExploreComplaintsPage() {
  const { user } = useAuth();
  const { showToast } = useToast();

  const [filters, setFilters] = useState(INITIAL_FILTERS);
  const [categories, setCategories] = useState([]);
  const [items, setItems] = useState([]);
  const [count, setCount] = useState(0);
  const [loading, setLoading] = useState(true);
  const [geoActive, setGeoActive] = useState(false);

  useEffect(() => {
    operationsService.listCategories().then(setCategories).catch(() => {});
  }, []);

  const loadComplaints = useCallback(async () => {
    setLoading(true);
    try {
      const data = await complaintService.list(filters);
      setItems(data.results || []);
      setCount(data.count || 0);
    } catch (err) {
      showToast(err.message || "Failed to load issues.", "error");
    } finally {
      setLoading(false);
    }
  }, [filters, showToast]);

  useEffect(() => {
    loadComplaints();
  }, [loadComplaints]);

  const handleNearbyLookup = () => {
    if (!navigator.geolocation) {
      showToast("Geolocation is not supported by your browser. Use City & Locality filters.", "warning");
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setGeoActive(true);
        setFilters((prev) => ({
          ...prev,
          lat: pos.coords.latitude.toFixed(6),
          lng: pos.coords.longitude.toFixed(6),
          radius_km: "5",
          page: 1,
        }));
        showToast("Showing reported issues within 5 km of your location.", "info");
      },
      () => {
        showToast("Location permission declined. Please filter manually by City and Locality.", "warning");
      }
    );
  };

  const clearNearby = () => {
    setGeoActive(false);
    setFilters((prev) => ({ ...prev, lat: "", lng: "", radius_km: "", page: 1 }));
  };

  const handleSupportToggle = async (id) => {
    try {
      const res = await complaintService.toggleSupport(id);
      setItems((prev) =>
        prev.map((item) =>
          item.id === id
            ? { ...item, has_supported: res.supported, support_count: res.support_count }
            : item
        )
      );
      showToast(res.supported ? "You are now following this issue." : "Unfollowed issue.", "success");
    } catch (err) {
      showToast(err.message || "Could not update support status.", "error");
    }
  };

  return (
    <div className="container" style={{ paddingTop: 24, paddingBottom: 40 }}>
      <div className="page-header">
        <div>
          <h1 className="page-title">Public Civic Issue Discovery</h1>
          <p className="page-subtitle">
            Browse reported infrastructure issues by city, locality, category, or nearby radius.
          </p>
        </div>

        <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
          {geoActive ? (
            <button type="button" className="btn btn-secondary" onClick={clearNearby}>
              Clear Nearby Filter (5 km)
            </button>
          ) : (
            <button type="button" className="btn btn-secondary" onClick={handleNearbyLookup}>
              Find Nearby Issues (5 km)
            </button>
          )}
          <Link to={user ? "/report" : "/register"} className="btn btn-primary">
            + Report Issue
          </Link>
        </div>
      </div>

      <ComplaintFiltersBar
        filters={filters}
        categories={categories}
        onChange={setFilters}
        onReset={() => {
          setGeoActive(false);
          setFilters(INITIAL_FILTERS);
        }}
      />

      {loading ? (
        <div className="loading-screen">
          <div className="spinner" />
          <p>Loading civic reports...</p>
        </div>
      ) : items.length === 0 ? (
        <EmptyState
          title="No matching issues found"
          description="Try broadening your city, locality, or status filters."
        />
      ) : (
        <>
          <div
            style={{
              display: "grid",
              gridTemplateColumns: "repeat(auto-fill, minmax(330px, 1fr))",
              gap: 16,
            }}
          >
            {items.map((item) => (
              <ComplaintCard
                key={item.id}
                complaint={item}
                canSupport={Boolean(user)}
                onSupportToggle={handleSupportToggle}
              />
            ))}
          </div>
          <Pagination
            page={filters.page}
            totalCount={count}
            onPageChange={(nextPage) => setFilters((prev) => ({ ...prev, page: nextPage }))}
          />
        </>
      )}
    </div>
  );
}
