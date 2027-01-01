# Testing

Run the complete suite in PowerShell:

~~~powershell
.\\.venv\\Scripts\\python.exe -m pytest -q
~~~

The tests use an isolated SQLite database and synthetic users only. Current coverage includes:

- patient registration, patient-ID login, invalid credentials, logout CSRF, and password reset boundaries;
- RBAC and cross-patient authorization;
- doctor registration and administrator verification;
- hospital registration, verification, and doctor affiliation;
- consent request, approval, expiration/revocation boundaries;
- cross-hospital encounter history;
- encounter finalization and append-only update protection;
- prescriptions, finalized status, PDF generation, and laboratory records;
- AI minimum input, unknown symptoms, and non-diagnostic assessment storage;
- private document authorization and security checks.

Before production use, add a PostgreSQL integration job, restore testing, malware scanning tests, browser end-to-end tests, and an independent security assessment.
