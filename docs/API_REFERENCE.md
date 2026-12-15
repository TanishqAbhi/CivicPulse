# CivicPulse India REST API Reference (`/api/v1/`)

All authenticated endpoints use Django Session + CSRF cookies (`credentials: "include"` and `X-CSRFToken` header on mutating requests).

## Authentication & Profile
| Method | Endpoint | Access | Description |
|---|---|---|---|
| `GET` | `/api/v1/health/` | Public | Service health check |
| `GET` | `/api/v1/auth/csrf/` | Public | Sets `csrftoken` cookie |
| `POST` | `/api/v1/auth/register/` | Public | Citizen registration (throttled) |
| `POST` | `/api/v1/auth/login/` | Public | Email/password session login (throttled) |
| `POST` | `/api/v1/auth/logout/` | Authenticated | Destroys session |
| `GET` | `/api/v1/auth/me/` | Authenticated | Current user + role + profile |
| `POST` | `/api/v1/auth/change-password/` | Authenticated | Password rotation |
| `GET` / `PATCH` | `/api/v1/citizens/profile/` | Authenticated | View or update profile fields |

## Departments, Categories, SLA & Officers
| Method | Endpoint | Access | Description |
|---|---|---|---|
| `GET` / `POST` | `/api/v1/departments/` | Public GET / Platform Admin POST | List or create departments |
| `GET` / `PATCH` | `/api/v1/departments/{id}/` | Public GET / Platform Admin PATCH | Department detail/update |
| `GET` / `POST` | `/api/v1/categories/` | Public GET / Dept or Platform Admin POST | Issue categories |
| `GET` / `PATCH` | `/api/v1/sla-configs/` | Public GET / Dept or Platform Admin | SLA resolution/escalation windows |
| `GET` / `POST` | `/api/v1/officers/` | Dept or Platform Admin | List officers with workload or create officer |
| `PATCH` | `/api/v1/officers/{id}/` | Dept or Platform Admin | Update officer availability/workload/status |

## Complaints & Workflow
| Method | Endpoint | Access | Description |
|---|---|---|---|
| `GET` | `/api/v1/complaints/` | Public | Paginated, filterable (`city`, `locality`, `category`, `status`, `priority`, `bucket`, `mine`, `followed`, `lat`, `lng`, `radius_km`, `search`) |
| `POST` | `/api/v1/complaints/` | Authenticated | Create complaint (JSON or multipart with up to 5 photos) |
| `POST` | `/api/v1/complaints/check-duplicates/` | Authenticated | Rule-based duplicate detection matches |
| `GET` / `PATCH` | `/api/v1/complaints/{id}/` | Public GET / Owner or Admin PATCH | Detail view (non-PII for public; internal notes hidden from non-staff) |
| `POST` | `/api/v1/complaints/{id}/attachments/` | Owner / Assigned Officer / Admin | Upload `INITIAL_EVIDENCE`, `BEFORE_WORK`, `AFTER_WORK`, or `INSPECTION` photos |
| `POST` | `/api/v1/complaints/{id}/support/` | Authenticated | Toggle follow/support on an issue |
| `GET` / `POST` | `/api/v1/complaints/{id}/comments/` | Public GET / Authenticated POST | Public comments & staff-only internal work notes |
| `GET` | `/api/v1/complaints/{id}/history/` | Public | Immutable status transition history |
| `POST` | `/api/v1/complaints/{id}/transition/` | Role-validated | Execute state-machine transition |
| `POST` | `/api/v1/complaints/{id}/escalate/` | Admin or Owner (if overdue) | Trigger escalation |
| `POST` | `/api/v1/complaints/{id}/report-misuse/` | Authenticated | Flag spam or misuse |

## Assignments, Escalations & Notifications
| Method | Endpoint | Access | Description |
|---|---|---|---|
| `GET` / `POST` | `/api/v1/assignments/` | Scoped / Dept or Platform Admin POST | List or assign/reassign officer |
| `PATCH` | `/api/v1/assignments/{id}/` | Assigned Officer / Admin | `ACCEPT`, `REJECT`, `START_WORK`, `SUBMIT_RESOLUTION`, or update notes/ETA |
| `GET` / `PATCH` | `/api/v1/escalations/` | Dept or Platform Admin | List and resolve escalations |
| `GET` | `/api/v1/notifications/` | Authenticated | Paginated notifications + `unread_count` |
| `PATCH` | `/api/v1/notifications/{id}/read/` | Recipient | Mark notification read |
| `POST` | `/api/v1/notifications/mark-all-read/` | Authenticated | Mark all user notifications read |

## Analytics & Platform Admin
| Method | Endpoint | Access | Description |
|---|---|---|---|
| `GET` | `/api/v1/analytics/public-overview/` | Public | Aggregated city/category/department/trend metrics |
| `GET` | `/api/v1/analytics/overview/` | Authenticated | Role-scoped dashboard summary metrics |
| `GET` | `/api/v1/analytics/categories/` | Public | Category breakdown |
| `GET` | `/api/v1/analytics/departments/` | Public | Department performance |
| `GET` | `/api/v1/analytics/trends/` | Public | Monthly volume & resolution trends |
| `GET` | `/api/v1/analytics/officers/` | Dept or Platform Admin | Officer workload & completed metrics |
| `GET` / `POST` / `PATCH` | `/api/v1/admin/users/` | Platform Admin | Manage users, roles, account status |
| `GET` | `/api/v1/admin/audit-logs/` | Platform Admin | Immutable audit trail |
| `GET` / `PATCH` | `/api/v1/admin/misuse-reports/` | Platform Admin | Moderate reported misuse |
