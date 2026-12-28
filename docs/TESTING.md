# Testing Strategy

The repository uses pytest with an isolated SQLite fixture and synthetic users. Current tests cover patient registration, patient-ID login, invalid credentials, CSRF logout protection, patient/admin authorization, and cross-patient history isolation.

Run tests in PowerShell:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Remaining coverage should expand to consent approval/revocation, encounters, uploads, prescriptions, PDFs, AI review, and rollback behavior.
