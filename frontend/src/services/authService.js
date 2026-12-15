
import { apiRequest, ensureCsrfToken } from "./api";

export const authService = {
  initCsrf: () => ensureCsrfToken(),

  register: async (payload) => {
    const data = await apiRequest("/auth/register/", {
      method: "POST",
      body: JSON.stringify(payload),
    });

    // Django rotates the CSRF token after registration/login.
    await ensureCsrfToken();

    return data;
  },

  login: async (payload) => {
    const data = await apiRequest("/auth/login/", {
      method: "POST",
      body: JSON.stringify(payload),
    });

    // Fetch the new CSRF token after successful login.
    await ensureCsrfToken();

    return data;
  },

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
