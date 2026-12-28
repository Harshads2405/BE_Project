# API Documentation

No REST API currently exists. The current application exposes HTML routes: `/`, `/predict`, `/about`, `/contact`, `/developer`, and `/blog`.

Implemented API groups:

- Authentication: `/api/auth/register/patient`, `/api/auth/register/doctor`, `/api/auth/login`, `/api/auth/logout`, `/api/auth/me`, `/api/auth/csrf`, `/api/auth/forgot-password`, `/api/auth/reset-password`.
- Consent: `/api/auth/access-requests`, `/api/auth/access-grants`, `/api/auth/access-grants/{id}/revoke`, and doctor access checks.
- Clinical records: `/api/auth/encounters`, patient history, allergies, chronic conditions, finalization, and amendments.
- Prescriptions: prescription creation/finalization, medication status, history, and PDF download.
- Reports: laboratory tests, private document upload/download, admissions, and discharge PDF.
- Dashboards: `/api/auth/patient/dashboard`, `/api/auth/doctor/dashboard`, `/api/auth/admin/dashboard`.
- AI: `/api/ai/assessments` and clinician review of an assessment.
- Administration: `/api/admin/audit-logs` for authorized audit monitoring.

State-changing authenticated requests require the session CSRF token in `X-CSRF-Token`. Clinical endpoints enforce role, patient consent, hospital affiliation, and object-level ownership. Responses use JSON errors such as `{ "error": "message" }` with appropriate HTTP status codes.
