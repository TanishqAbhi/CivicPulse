import React from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import ProtectedRoute from "./components/ProtectedRoute";
import DashboardLayout from "./layouts/DashboardLayout";
import PublicLayout from "./layouts/PublicLayout";
import CitizenDashboardPage from "./pages/CitizenDashboardPage";
import ComplaintDetailPage from "./pages/ComplaintDetailPage";
import DepartmentDashboardPage from "./pages/DepartmentDashboardPage";
import ExploreComplaintsPage from "./pages/ExploreComplaintsPage";
import LoginPage from "./pages/LoginPage";
import NotificationsPage from "./pages/NotificationsPage";
import OfficerDashboardPage from "./pages/OfficerDashboardPage";
import PlatformAdminDashboardPage from "./pages/PlatformAdminDashboardPage";
import ProfilePage from "./pages/ProfilePage";
import PublicTransparencyPage from "./pages/PublicTransparencyPage";
import RegisterPage from "./pages/RegisterPage";
import ReportComplaintPage from "./pages/ReportComplaintPage";
import { ROLES } from "./utils/constants";

export default function App() {
  return (
    <Routes>
      <Route element={<PublicLayout />}>
        <Route path="/" element={<PublicTransparencyPage />} />
        <Route path="/explore" element={<ExploreComplaintsPage />} />
        <Route path="/complaints/:id" element={<ComplaintDetailPage />} />
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
      </Route>

      <Route
        element={
          <ProtectedRoute>
            <DashboardLayout />
          </ProtectedRoute>
        }
      >
        <Route path="/profile" element={<ProfilePage />} />
        <Route path="/transparency" element={<PublicTransparencyPage />} />
        <Route path="/notifications" element={<NotificationsPage />} />

        <Route
          path="/dashboard"
          element={
            <ProtectedRoute allowedRoles={[ROLES.CITIZEN]}>
              <CitizenDashboardPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/report"
          element={
            <ProtectedRoute allowedRoles={[ROLES.CITIZEN, ROLES.PLATFORM_ADMIN]}>
              <ReportComplaintPage />
            </ProtectedRoute>
          }
        />

        <Route
          path="/officer"
          element={
            <ProtectedRoute allowedRoles={[ROLES.OFFICER]}>
              <OfficerDashboardPage />
            </ProtectedRoute>
          }
        />

        <Route
          path="/department"
          element={
            <ProtectedRoute allowedRoles={[ROLES.DEPT_ADMIN]}>
              <DepartmentDashboardPage initialTab="complaints" />
            </ProtectedRoute>
          }
        />
        <Route
          path="/department/officers"
          element={
            <ProtectedRoute allowedRoles={[ROLES.DEPT_ADMIN]}>
              <DepartmentDashboardPage initialTab="officers" />
            </ProtectedRoute>
          }
        />
        <Route
          path="/department/sla"
          element={
            <ProtectedRoute allowedRoles={[ROLES.DEPT_ADMIN]}>
              <DepartmentDashboardPage initialTab="sla" />
            </ProtectedRoute>
          }
        />

        <Route
          path="/admin"
          element={
            <ProtectedRoute allowedRoles={[ROLES.PLATFORM_ADMIN]}>
              <PlatformAdminDashboardPage initialTab="overview" />
            </ProtectedRoute>
          }
        />
        <Route
          path="/admin/users"
          element={
            <ProtectedRoute allowedRoles={[ROLES.PLATFORM_ADMIN]}>
              <PlatformAdminDashboardPage initialTab="users" />
            </ProtectedRoute>
          }
        />
        <Route
          path="/admin/departments"
          element={
            <ProtectedRoute allowedRoles={[ROLES.PLATFORM_ADMIN]}>
              <PlatformAdminDashboardPage initialTab="departments" />
            </ProtectedRoute>
          }
        />
        <Route
          path="/admin/audit"
          element={
            <ProtectedRoute allowedRoles={[ROLES.PLATFORM_ADMIN]}>
              <PlatformAdminDashboardPage initialTab="audit" />
            </ProtectedRoute>
          }
        />
      </Route>

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
