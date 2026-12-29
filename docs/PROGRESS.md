# Project Progress

## Phase 1 — Complete

- Inspected repository structure, runtime, frontend, backend, model, datasets, and Git state.
- Documented current architecture and end-to-end workflow.
- Identified missing database, authentication, authorization, API, tests, migrations, and private storage.
- Added Phase 1 implementation plan and architecture/security documentation.
- Added `.gitignore` entries for local environments and private runtime data.
- Attempted to create a backup branch; Git denied branch-lock creation due to repository permissions.

## Phase 2 — In progress

- Added SQLAlchemy models for users, patient profiles, and doctor profiles.
- Added SQLite local database configuration with environment-configurable `DATABASE_URL`.
- Added password hashing, session login/logout, patient-ID login, doctor verification gate, and role checks.
- Added patient and doctor registration API endpoints.
- Added administrator doctor-verification endpoint and `create_admin.py` bootstrap command.
- Added Flask-Migrate integration and pinned Phase 2 dependencies.

Remaining Phase 2 work: CSRF protection for browser forms, broader validation, and a full automated test suite. Password-reset token handling, admin dashboard counts, rate limits, and migrations are implemented. Reset-token delivery remains intentionally development-only until an approved mail relay is configured.

Phase 3 is not started.

## Phase 3 — In progress

- Added hospital entities and migration.
- Added doctor-hospital affiliation model and endpoint.
- Added patient access request, approval, rejection, expiration, and grant models.
- Added server-side checks requiring an active doctor affiliation before an access request.
- Added CSRF-protected patient consent endpoints.
- Added hospital verification, grant listing, access revocation, and server-side active-grant checks.

Clinical encounters and medical-record endpoints have not started.

Clinical encounter foundation is now in progress: encounters, symptoms, vitals, examinations, diagnoses, treatments, allergies, chronic conditions, authorized encounter creation, and patient history retrieval were added.

Added draft/finalized encounter lifecycle, append-only amendment records, allergy and chronic-condition endpoints, and migration support for record revisions.

## Phase 5 — In progress

Added prescription drafts, multiple medication items, finalized prescription status, doctor-only finalization, and allergy visibility before prescribing. PDF generation and prescription download remain pending.

Added prescription history, post-finalization medication status updates, and access-controlled printable prescription PDFs.

## Phase 6 — In progress

Added laboratory-test records, private randomized document uploads with MIME/size checks, inpatient admission records, and discharge summaries. Secure document download and discharge PDF generation remain pending.

Added access-controlled medical-document downloads, path-bound private storage checks, and discharge-summary PDF generation. Phase 6 is complete at the current API foundation level.

## Phase 7 — In progress

Added database-backed patient and doctor dashboard APIs, plus paginated medical-history timeline retrieval with visit-type and date filters.

Added responsive patient, doctor, and administrator dashboard pages with API-backed loading, empty states, and error states.

Added patient history timeline UI with expandable encounters, visit-type/date filters, pagination, and dashboard navigation.

## Phase 8 — In progress

Integrated the existing model through authenticated AI-assessment endpoints. Assessments are stored separately from clinical diagnoses with model version, timestamp, possible conditions, and urgent guidance. AI cannot create diagnoses, treatments, or prescriptions.

Added explicit doctor review states for AI assessments. Reviews are audited on the assessment and cannot create or modify a clinical diagnosis.

## Phase 9 — In progress

Expanded authorization tests and updated testing/deployment documentation with migration and local-run instructions.

Added `.env.example`, current API documentation, local setup instructions, and a security handoff summary.

Added the audit-log model and reusable audit-event helper; event wiring and audit-monitoring UI remain follow-up work.

Added global authenticated API-mutation audit capture, admin audit-log pagination, and baseline security headers. Final technical verification completed with the existing automated suite.

Added Vercel deployment artifacts: Python serverless entrypoint, Vercel routing, health endpoint, production secret enforcement, and Vercel deployment instructions. Docker deployment files were removed because Vercel is the target platform.

Switched the production database target from MySQL to PostgreSQL using the `psycopg` SQLAlchemy driver.

Aligned the deployed scikit-learn requirement to 1.9.1 and retrained `models/svc.pkl` under that version; holdout accuracy was 1.0 on the existing dataset and the pickle version warning is removed.
