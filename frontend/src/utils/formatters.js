export function formatDateTime(value) {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleString("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function formatDate(value) {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleDateString("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  });
}

export function formatHours(hours) {
  if (hours === null || hours === undefined) return "—";
  const num = Number(hours);
  if (Number.isNaN(num)) return "—";
  if (num < 24) return `${num.toFixed(1)} hrs`;
  return `${(num / 24).toFixed(1)} days`;
}

export function getRoleHomeRoute(role) {
  switch (role) {
    case "OFFICER":
      return "/officer";
    case "DEPT_ADMIN":
      return "/department";
    case "PLATFORM_ADMIN":
      return "/admin";
    case "CITIZEN":
    default:
      return "/dashboard";
  }
}
