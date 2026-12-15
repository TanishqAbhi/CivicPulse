import { apiRequest, ensureCsrfToken } from "./api";

export const authService = {
  initCsrf: () => ensureCsrfToken(),
  register: (payload) =>
    apiRequest("/auth/register/", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  login: (payload) =>
    apiRequest("/auth/login/", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  logout: () =>
    apiRequest("/auth/logout/", {
      method: "POST",
    }),
  me: () => apiRequest("/auth/me/"),
  changePassword: (payload) =>
    apiRequest("/auth/change-password/", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getProfile: () => apiRequest("/citizens/profile/"),
  updateProfile: (payload) =>
    apiRequest("/citizens/profile/", {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
};
