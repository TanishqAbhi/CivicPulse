import { apiRequest, buildQueryString } from "./api";

export const operationsService = {
  listDepartments: () => apiRequest("/departments/"),
  createDepartment: (payload) =>
    apiRequest("/departments/", { method: "POST", body: JSON.stringify(payload) }),
  listCategories: () => apiRequest("/categories/"),
  createCategory: (payload) =>
    apiRequest("/categories/", { method: "POST", body: JSON.stringify(payload) }),
  listSlaConfigs: () => apiRequest("/sla-configs/"),
  createSlaConfig: (payload) =>
    apiRequest("/sla-configs/", { method: "POST", body: JSON.stringify(payload) }),
  updateSlaConfig: (id, payload) =>
    apiRequest(`/sla-configs/${id}/`, { method: "PATCH", body: JSON.stringify(payload) }),
  listOfficers: (params = {}) => apiRequest(`/officers/${buildQueryString(params)}`),
  createOfficer: (payload) =>
    apiRequest("/officers/", { method: "POST", body: JSON.stringify(payload) }),
  updateOfficer: (id, payload) =>
    apiRequest(`/officers/${id}/`, { method: "PATCH", body: JSON.stringify(payload) }),
  listAssignments: (params = {}) => apiRequest(`/assignments/${buildQueryString(params)}`),
  createAssignment: (payload) =>
    apiRequest("/assignments/", { method: "POST", body: JSON.stringify(payload) }),
  updateAssignment: (id, payload) =>
    apiRequest(`/assignments/${id}/`, { method: "PATCH", body: JSON.stringify(payload) }),
  listEscalations: (params = {}) => apiRequest(`/escalations/${buildQueryString(params)}`),
  updateEscalation: (id, payload) =>
    apiRequest(`/escalations/${id}/`, { method: "PATCH", body: JSON.stringify(payload) }),
  listNotifications: (params = {}) => apiRequest(`/notifications/${buildQueryString(params)}`),
  markNotificationRead: (id) =>
    apiRequest(`/notifications/${id}/read/`, { method: "PATCH" }),
  markAllNotificationsRead: () =>
    apiRequest("/notifications/mark-all-read/", { method: "POST" }),
};

export const analyticsService = {
  publicOverview: (params = {}) =>
    apiRequest(`/analytics/public-overview/${buildQueryString(params)}`),
  roleOverview: (params = {}) =>
    apiRequest(`/analytics/overview/${buildQueryString(params)}`),
  officerWorkload: () => apiRequest("/analytics/officers/"),
};

export const adminService = {
  listUsers: (params = {}) => apiRequest(`/admin/users/${buildQueryString(params)}`),
  createUser: (payload) =>
    apiRequest("/admin/users/", { method: "POST", body: JSON.stringify(payload) }),
  updateUser: (id, payload) =>
    apiRequest(`/admin/users/${id}/`, { method: "PATCH", body: JSON.stringify(payload) }),
  listAuditLogs: (params = {}) => apiRequest(`/admin/audit-logs/${buildQueryString(params)}`),
  listMisuseReports: (params = {}) =>
    apiRequest(`/admin/misuse-reports/${buildQueryString(params)}`),
  reviewMisuseReport: (id, payload) =>
    apiRequest(`/admin/misuse-reports/${id}/`, { method: "PATCH", body: JSON.stringify(payload) }),
};
