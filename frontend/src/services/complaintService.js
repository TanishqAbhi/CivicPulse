import { apiRequest, buildQueryString } from "./api";

export const complaintService = {
  list: (params = {}) => apiRequest(`/complaints/${buildQueryString(params)}`),
  get: (id) => apiRequest(`/complaints/${id}/`),
  checkDuplicates: (payload) =>
    apiRequest("/complaints/check-duplicates/", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  create: (payload, photos = []) => {
    if (photos.length > 0) {
      const formData = new FormData();
      Object.entries(payload).forEach(([key, value]) => {
        if (value !== undefined && value !== null && value !== "") {
          formData.append(key, String(value));
        }
      });
      photos.forEach((file) => formData.append("photos", file));
      return apiRequest("/complaints/", {
        method: "POST",
        body: formData,
      });
    }
    return apiRequest("/complaints/", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  uploadAttachments: (id, files, attachmentType = "INITIAL_EVIDENCE", caption = "") => {
    const formData = new FormData();
    formData.append("attachment_type", attachmentType);
    if (caption) formData.append("caption", caption);
    files.forEach((f) => formData.append("files", f));
    return apiRequest(`/complaints/${id}/attachments/`, {
      method: "POST",
      body: formData,
    });
  },
  toggleSupport: (id) =>
    apiRequest(`/complaints/${id}/support/`, {
      method: "POST",
    }),
  listComments: (id) => apiRequest(`/complaints/${id}/comments/`),
  addComment: (id, body, isInternalNote = false) =>
    apiRequest(`/complaints/${id}/comments/`, {
      method: "POST",
      body: JSON.stringify({ body, is_internal_note: isInternalNote }),
    }),
  history: (id) => apiRequest(`/complaints/${id}/history/`),
  transition: (id, targetStatus, reason = "") =>
    apiRequest(`/complaints/${id}/transition/`, {
      method: "POST",
      body: JSON.stringify({ target_status: targetStatus, reason }),
    }),
  escalate: (id, reason) =>
    apiRequest(`/complaints/${id}/escalate/`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    }),
  reportMisuse: (id, reason, details = "") =>
    apiRequest(`/complaints/${id}/report-misuse/`, {
      method: "POST",
      body: JSON.stringify({ reason, details }),
    }),
};
