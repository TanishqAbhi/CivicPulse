# MySQL 8.0 Database Schema Documentation

CivicPulse India uses a normalized 17-table relational schema in MySQL 8.0 (`InnoDB`, `utf8mb4`, `STRICT_TRANS_TABLES`).

## Entity Groups & Tables

### 1. Accounts & Role Profiles (`apps_accounts`)
- **`accounts_user`**: Custom user model using `email` as `USERNAME_FIELD`, 10-digit Indian `phone` (unique), `full_name`, `role` (`CITIZEN`, `OFFICER`, `DEPT_ADMIN`, `PLATFORM_ADMIN`), `account_status` (`ACTIVE`, `SUSPENDED`, `DEACTIVATED`), `is_staff`, `is_active`, `date_joined`, `updated_at`. Indexed on `(role, account_status)`.
- **`accounts_userprofile`**: 1:1 with `User`. Stores `city`, `locality`, `address_line`, `pincode`, and `managed_department_id` (nullable FK to `departments_department` for `DEPT_ADMIN`). Indexed on `(city, locality)`.
- **`accounts_officerprofile`**: 1:1 with `User`. Stores `department_id` (FK), `employee_code` (unique), `designation`, `city`, `assigned_zone`, `max_active_workload`, `is_available`. Indexed on `(department, is_available)`.

### 2. Departments & SLA Rules (`apps_departments`)
- **`departments_department`**: `name` (unique), `code` (unique), `city`, `description`, `contact_email`, `is_active`. Indexed on `(city, is_active)`.
- **`departments_departmentcategory`**: `name` (unique), `slug` (unique), `code` (unique), `default_department_id` (FK `PROTECT`), `display_order`, `is_active`.
- **`departments_slaconfiguration`**: `department_id` (nullable FK), `category_id` (nullable FK), `priority` (`CRITICAL`, `HIGH`, `MEDIUM`, `LOW`), `resolution_hours`, `escalation_after_hours`, `is_active`. Enforces MySQL `CHECK` constraints `resolution_hours > 0` and `escalation_after_hours > 0`.

### 3. Complaints, Media, Discussion & Support (`apps_complaints`)
- **`complaints_complaintsequence`**: `(city_code, year)` unique counter locked via `SELECT ... FOR UPDATE` inside transactions to generate gap-safe unique references like `CPI-HYD-2026-000001`.
- **`complaints_complaint`**: Core issue record with `reference_number` (unique), `reporter_id`, `category_id`, `department_id`, `current_officer_id` (nullable), `title`, `description`, `city`, `locality`, `address_description`, `latitude` `DECIMAL(9,6)`, `longitude` `DECIMAL(9,6)`, `priority`, `status` (9 lifecycle states), `support_count`, `duplicate_override_reason`, `related_complaint_id`, `sla_due_at`, `is_overdue`, `resolved_at`, `reopened_count`, `is_public`, `created_at`, `updated_at`.
  - Composite indexes: `(status, priority)`, `(department, status)`, `(category, city)`, `(city, locality)`, `(current_officer, status)`, `(latitude, longitude)`.
- **`complaints_complaintattachment`**: Stores validated image uploads (`INITIAL_EVIDENCE`, `BEFORE_WORK`, `AFTER_WORK`, `INSPECTION`), original filename, content type, byte size, caption.
- **`complaints_complaintcomment`**: Stores public comments and `is_internal_note=True` staff work notes.
- **`complaints_complaintsupport`**: Unique `(complaint_id, user_id)` constraint tracking citizen followers/supporters.

### 4. Assignments, Lifecycle History & Escalations (`apps_assignments`)
- **`assignments_complaintassignment`**: Tracks `officer_id`, `assigned_by_id`, `status` (`PENDING_ACCEPTANCE`, `ACCEPTED`, `REJECTED`, `REASSIGNED`, `COMPLETED`), `rejection_reason`, `inspection_notes`, `estimated_completion_date`, `is_active`, timestamps.
- **`assignments_complaintstatushistory`**: Immutable append-only audit timeline (`previous_status`, `new_status`, `changed_by_id`, `reason`, `metadata`, `created_at`).
- **`assignments_escalation`**: Tracks `escalation_level`, `trigger_type` (`SLA_BREACH`, `MANUAL_ADMIN`, `REOPEN_THRESHOLD`), `reason`, `status` (`OPEN`, `ACKNOWLEDGED`, `RESOLVED`), `resolution_notes`.

### 5. Notifications & Governance (`apps_notifications`, `apps_audit`)
- **`notifications_notification`**: `recipient_id`, `complaint_id`, `notification_type`, `title`, `message`, `is_read`, `read_at`, `created_at`. Indexed on `(recipient, is_read, created_at)`.
- **`audit_auditlog`**: Immutable trail of security & administrative actions (`actor_id`, `action`, `target_type`, `target_id`, `summary`, `metadata`, `ip_address`, `created_at`).
- **`audit_misusereport`**: Citizen/staff flags (`complaint_id`, `reported_by_id`, `reason`, `details`, `status`, `reviewed_by_id`, `review_notes`).
