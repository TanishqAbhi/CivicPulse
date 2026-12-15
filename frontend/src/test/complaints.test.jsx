import React from "react";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { describe, it, expect, vi, beforeEach } from "vitest";
import ProtectedRoute from "../components/ProtectedRoute";
import { AuthProvider } from "../context/AuthContext";
import { ToastProvider } from "../context/ToastContext";
import PublicTransparencyPage from "../pages/PublicTransparencyPage";
import ReportComplaintPage from "../pages/ReportComplaintPage";

describe("CivicPulse core workflows & route guards", () => {
  beforeEach(() => {
    document.cookie = "csrftoken=testcsrftoken";
  });

  it("renders public transparency metrics from REST API", async () => {
    global.fetch = vi.fn((url) => {
      if (url.includes("/auth/me/")) {
        return Promise.resolve({ ok: false, status: 403, json: () => Promise.resolve({}) });
      }
      if (url.includes("/analytics/public-overview/")) {
        return Promise.resolve({
          ok: true,
          status: 200,
          json: () =>
            Promise.resolve({
              summary: {
                total_reported: 10,
                verified_resolved: 3,
                pending: 7,
                overdue: 2,
                reopened: 1,
                resolution_rate_pct: 30,
                avg_resolution_hours: 42.5,
              },
              top_categories: [{ category_id: 1, category__name: "Road and pothole problems", total: 5, resolved: 2 }],
              recurring_localities: [{ city: "Hyderabad", locality: "Madhapur", total: 4, open_count: 3 }],
              department_performance: [{ department_id: 1, department_name: "Roads & Pavements", total: 5, resolved: 2, resolution_rate_pct: 40, avg_resolution_hours: 42.5 }],
              monthly_trends: [{ month: "2026-12", total: 10, resolved: 3 }],
            }),
        });
      }
      return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve({}) });
    });

    render(
      <MemoryRouter>
        <ToastProvider>
          <AuthProvider>
            <PublicTransparencyPage />
          </AuthProvider>
        </ToastProvider>
      </MemoryRouter>
    );

    const totalMatches = await screen.findAllByText("10");
    expect(totalMatches.length).toBeGreaterThan(0);
    expect(screen.getAllByText(/Road and pothole problems/i).length).toBeGreaterThan(0);
    expect(screen.getByText(/Madhapur/)).toBeInTheDocument();
  });

  it("displays error alert when transparency API fails", async () => {
    global.fetch = vi.fn((url) => {
      if (url.includes("/auth/me/")) {
        return Promise.resolve({ ok: false, status: 403, json: () => Promise.resolve({}) });
      }
      return Promise.resolve({
        ok: false,
        status: 500,
        json: () => Promise.resolve({ detail: "Database service unavailable" }),
      });
    });

    render(
      <MemoryRouter>
        <ToastProvider>
          <AuthProvider>
            <PublicTransparencyPage />
          </AuthProvider>
        </ToastProvider>
      </MemoryRouter>
    );

    expect(await screen.findByText(/Database service unavailable/i)).toBeInTheDocument();
  });

  it("shows duplicate suggestion modal when similar issue exists", async () => {
    global.fetch = vi.fn((url) => {
      if (url.includes("/auth/me/")) {
        return Promise.resolve({
          ok: true,
          status: 200,
          json: () =>
            Promise.resolve({
              id: 1,
              email: "aarav@civicpulse.demo",
              full_name: "Aarav Sharma",
              role: "CITIZEN",
              profile: { city: "Hyderabad", locality: "Madhapur" },
            }),
        });
      }
      if (url.includes("/categories/")) {
        return Promise.resolve({
          ok: true,
          status: 200,
          json: () => Promise.resolve([{ id: 1, name: "Road and pothole problems" }]),
        });
      }
      if (url.includes("/complaints/check-duplicates/")) {
        return Promise.resolve({
          ok: true,
          status: 200,
          json: () =>
            Promise.resolve({
              count: 1,
              matches: [
                {
                  id: 99,
                  reference_number: "CPI-HYD-2026-000001",
                  title: "Deep pothole near Madhapur Metro",
                  locality: "Madhapur",
                  status: "IN_PROGRESS",
                  support_count: 14,
                  similarity_score: 0.85,
                  match_reasons: ["Exact locality match", "Similar title keywords"],
                },
              ],
            }),
        });
      }
      return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve({}) });
    });

    render(
      <MemoryRouter>
        <ToastProvider>
          <AuthProvider>
            <ReportComplaintPage />
          </AuthProvider>
        </ToastProvider>
      </MemoryRouter>
    );

    await waitFor(() => expect(screen.getByLabelText(/Infrastructure Category/i)).toHaveValue("1"));

    fireEvent.change(screen.getByLabelText(/Complaint Title/i), {
      target: { value: "Deep pothole near Madhapur Metro" },
    });
    fireEvent.change(screen.getByLabelText(/Detailed Description/i), {
      target: { value: "Large pothole near metro pillar causing heavy traffic slowdown." },
    });
    fireEvent.change(screen.getByLabelText(/Area \/ Locality/i), {
      target: { value: "Madhapur" },
    });
    fireEvent.change(screen.getByLabelText(/Address or Landmark Description/i), {
      target: { value: "Metro Pillar 14" },
    });

    fireEvent.click(screen.getByRole("button", { name: /Submit Complaint/i }));

    expect(await screen.findByText(/Similar Open Issues Detected Nearby/i)).toBeInTheDocument();
    expect(screen.getByText(/CPI-HYD-2026-000001/)).toBeInTheDocument();
  });

  it("redirects unauthenticated user from protected route to login", async () => {
    global.fetch = vi.fn(() =>
      Promise.resolve({ ok: false, status: 403, json: () => Promise.resolve({}) })
    );

    render(
      <MemoryRouter initialEntries={["/dashboard"]}>
        <ToastProvider>
          <AuthProvider>
            <Routes>
              <Route
                path="/dashboard"
                element={
                  <ProtectedRoute>
                    <div>Secret Dashboard</div>
                  </ProtectedRoute>
                }
              />
              <Route path="/login" element={<div>Login Screen</div>} />
            </Routes>
          </AuthProvider>
        </ToastProvider>
      </MemoryRouter>
    );

    expect(await screen.findByText(/Login Screen/)).toBeInTheDocument();
  });
});
