# REST API

All JSON API endpoints use the Flask session. Call GET /api/auth/csrf first and send the returned value as X-CSRF-Token for authenticated state-changing requests.

## Authentication

POST /api/auth/register/patient, POST /api/auth/register/doctor, POST /api/auth/login, POST /api/auth/logout, GET /api/auth/me, GET /api/auth/csrf, POST /api/auth/forgot-password, POST /api/auth/reset-password.

## Patient

GET/PATCH /api/auth/patients/me, GET /api/auth/patient/dashboard, GET /api/auth/patients/me/follow-ups, GET /api/auth/patients/{patient_id}/history, GET /api/auth/patients/{patient_id}/prescriptions, GET /api/auth/patients/{patient_id}/allergies, GET /api/auth/access-requests, POST /api/auth/access-requests/{id}/approve, POST /api/auth/access-requests/{id}/reject, GET /api/auth/access-grants, POST /api/auth/access-grants/{id}/revoke.

## Doctor and clinical records

GET /api/auth/doctors/me, GET /api/auth/doctor/patients/search, GET /api/auth/doctor/access-requests, POST /api/auth/access-requests, POST /api/auth/doctor/hospitals/{hospital_id}, POST /api/auth/encounters, GET/PATCH /api/auth/encounters/{id}, POST /api/auth/encounters/{id}/finalize, POST /api/auth/encounters/{id}/amendments, POST /api/auth/encounters/{id}/prescriptions, POST /api/auth/prescriptions/{id}/finalize, POST /api/auth/prescriptions/{id}/items/{item_id}/status, GET /api/auth/prescriptions/{id}/pdf, POST /api/auth/encounters/{id}/laboratory-tests, POST /api/auth/encounters/{id}/documents, GET /api/auth/documents/{id}/download, POST /api/auth/encounters/{id}/admissions, POST /api/auth/admissions/{id}/discharge, GET /api/auth/admissions/{id}/discharge.pdf, POST/PATCH /api/auth/follow-ups.

## AI

POST/GET /api/ai/assessments, POST /api/ai/assessments/{id}/review. AI responses are ranked possibilities with relative uncertainty and emergency guidance; they are never diagnoses, prescriptions, or treatment plans.

## Administrator

GET /api/auth/admin/dashboard, GET /api/auth/admin/doctors, POST /api/auth/admin/doctors/{id}/verify, POST /api/auth/admin/doctors/{id}/status, GET/POST /api/auth/admin/hospitals, PATCH /api/auth/admin/hospitals/{id}, POST /api/auth/admin/hospitals/{id}/verify, and GET /api/admin/audit-logs.

Errors use { error: message } with a 4xx/5xx status. Medical record endpoints enforce consent and object-level authorization.
