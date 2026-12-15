# CivicPulse India

**"Report Problems. Track Progress. Build Better Cities."**

CivicPulse India is an independent civic infrastructure reporting, accountability, and workflow management platform built with **React.js + Fetch API**, **Python + Django + Django REST Framework**, and **MySQL 8.0**.

> **Disclaimer:** CivicPulse India is an independent demonstration platform. It does not claim official government affiliation or integration, and SLA timelines are demonstration defaults.

---

## Tech Stack

- **Frontend:** React 18, JavaScript, React Router, Context API, HTML5, CSS3, native Fetch API (Vite build/dev environment)
- **Backend:** Python 3.12, Django 5.2, Django REST Framework, django-filter, django-cors-headers, Pillow
- **Database:** MySQL 8.0 (`utf8mb4`, InnoDB, `STRICT_TRANS_TABLES`)

---

## Repository Structure

```text
Fullstackproject/
├── backend/
│   ├── config/          # Django settings, root URLs, WSGI/ASGI
│   ├── apps/
│   │   ├── accounts/    # Custom User, Profiles, OfficerProfile, Auth, RBAC, seed command
│   │   ├── departments/ # Department, DepartmentCategory, SLAConfiguration
│   │   ├── complaints/  # Complaint, atomic ref generator, duplicate detector, uploads, comments
│   │   ├── assignments/ # Officer assignments, state-machine transitions, SLA escalations
│   │   ├── notifications/
│   │   ├── analytics/   # Public transparency & role-scoped SQL/ORM analytics
│   │   ├── audit/       # Immutable AuditLog & MisuseReport moderation
│   │   └── common/      # Pagination, exception handling, role permissions
│   ├── .env.example
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/  # Reusable UI components & route guards
│   │   ├── context/     # AuthContext, ToastContext
│   │   ├── layouts/     # PublicLayout, DashboardLayout
│   │   ├── pages/       # Public, Citizen, Officer, Dept Admin, Platform Admin views
│   │   ├── services/    # Native Fetch API client & domain service modules
│   │   ├── styles/      # Design tokens, global & layout CSS
│   │   └── test/        # Vitest + React Testing Library suites
│   ├── .env.example
│   └── package.json
└── docs/
    ├── DATABASE_SCHEMA.md
    ├── API_REFERENCE.md
    └── DEPLOYMENT.md
```

---

## Local Development Setup

### 1. Create MySQL 8.0 Database & User

```sql
CREATE DATABASE IF NOT EXISTS civicpulse_db
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

CREATE USER IF NOT EXISTS 'civicpulse_user'@'localhost'
  IDENTIFIED BY 'YourLocalDevPassword';

GRANT ALL PRIVILEGES ON civicpulse_db.* TO 'civicpulse_user'@'localhost';
GRANT ALL PRIVILEGES ON test_civicpulse_db.* TO 'civicpulse_user'@'localhost';
FLUSH PRIVILEGES;
```

### 2. Backend Setup (Django + DRF)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
# Edit .env with your DJANGO_SECRET_KEY and DB_PASSWORD
python manage.py migrate
python manage.py seed_demo_data
python manage.py runserver
```

API runs at `http://127.0.0.1:8000/api/v1/`.

### 3. Frontend Setup (React + Vite)

```powershell
cd frontend
npm install
copy .env.example .env
npm run dev
```

Frontend runs at `http://localhost:5173` (Vite proxies `/api` and `/media` to `http://127.0.0.1:8000`).

---

## Demonstration Accounts (`seed_demo_data`)

All seeded demonstration accounts share the development password: **`CivicDemo@2026`**

| Role | Email | Scope |
|---|---|---|
| Platform Administrator | `admin@civicpulse.demo` | Full governance, users, departments, audit logs |
| Department Administrator | `roads.admin@civicpulse.demo` | Roads & Pavements |
| Department Administrator | `water.admin@civicpulse.demo` | Water Supply & Pipelines |
| Department Administrator | `waste.admin@civicpulse.demo` | Solid Waste Management |
| Department Officer | `officer.roads@civicpulse.demo` | Roads (`EMP-RD-101`, Hyderabad) |
| Department Officer | `officer.water@civicpulse.demo` | Water (`EMP-WT-204`, Bengaluru) |
| Citizen | `aarav@civicpulse.demo` | Hyderabad (Madhapur) |
| Citizen | `priya@civicpulse.demo` | Bengaluru (Indiranagar) |

---

## Running Automated Tests

**Backend (MySQL test database):**
```powershell
cd backend
.\.venv\Scripts\python.exe manage.py test apps --verbosity=2
```

**Frontend (Vitest + React Testing Library):**
```powershell
cd frontend
npm test
npm run build
```

---

## Additional Documentation

- [Database Schema Documentation](docs/DATABASE_SCHEMA.md)
- [REST API Reference](docs/API_REFERENCE.md)
- [Production Deployment Guide](docs/DEPLOYMENT.md)
