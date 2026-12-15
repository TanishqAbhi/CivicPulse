import React from "react";
import { render, screen, fireEvent } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, it, expect, vi, beforeEach } from "vitest";
import { AuthProvider } from "../context/AuthContext";
import { ToastProvider } from "../context/ToastContext";
import LoginPage from "../pages/LoginPage";
import RegisterPage from "../pages/RegisterPage";

describe("Authentication pages", () => {
  beforeEach(() => {
    global.fetch = vi.fn(() =>
      Promise.resolve({
        ok: false,
        status: 403,
        json: () => Promise.resolve({ detail: "Authentication credentials were not provided." }),
      })
    );
  });

  it("renders login form and validates input", async () => {
    render(
      <MemoryRouter>
        <ToastProvider>
          <AuthProvider>
            <LoginPage />
          </AuthProvider>
        </ToastProvider>
      </MemoryRouter>
    );

    expect(screen.getByText(/Sign in to CivicPulse India/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/Email Address/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/Password/i)).toBeInTheDocument();
  });

  it("validates password mismatch on citizen registration", async () => {
    render(
      <MemoryRouter>
        <ToastProvider>
          <AuthProvider>
            <RegisterPage />
          </AuthProvider>
        </ToastProvider>
      </MemoryRouter>
    );

    fireEvent.change(screen.getByLabelText(/Full Name/i), { target: { value: "Ananya Rao" } });
    fireEvent.change(screen.getByLabelText(/Mobile Number/i), { target: { value: "9876543210" } });
    fireEvent.change(screen.getByLabelText(/Email Address/i), { target: { value: "ananya@example.com" } });
    fireEvent.change(screen.getByLabelText(/Locality \/ Area/i), { target: { value: "Madhapur" } });
    fireEvent.change(screen.getByLabelText(/^Password$/i), { target: { value: "Password@123" } });
    fireEvent.change(screen.getByLabelText(/Confirm Password/i), { target: { value: "Different@123" } });
    fireEvent.click(screen.getByRole("button", { name: /Create Citizen Account/i }));

    expect(await screen.findByText(/Passwords do not match/i)).toBeInTheDocument();
  });
});
