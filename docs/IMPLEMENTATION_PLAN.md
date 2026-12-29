# EHR Upgrade Implementation Plan

## Phase 1 status

Phase 1 analysis is complete. No authentication, database, or clinical-record implementation has been started. The existing AI prediction workflow remains unchanged except for the previously added input-safety improvements.

## Existing architecture

- **Backend:** Flask application in `main.py`.
- **Frontend:** Server-rendered Jinja HTML with Bootstrap and browser speech recognition.
- **ML:** Serialized scikit-learn SVC in `models/svc.pkl`; training notebook in `Medicine Recommendation System.ipynb`.
- **Data:** CSV files in `datasets/` for training, symptoms, descriptions, precautions, medications, diets, and workouts.
- **Database:** None detected.
- **Authentication/RBAC:** None detected.
- **API:** Only HTML routes and the form POST `/predict`; no REST API.
- **File storage:** Static image only; no private medical-document storage.
- **Tests/migrations:** None detected.
- **Runtime:** Python 3.11.9, Flask development server, local `.venv` present.

## Current workflow

1. Flask loads CSV files and the SVC at import time.
2. `/` renders `templates/index.html`.
3. `/predict` accepts comma-separated symptoms.
4. The model produces ranked possible conditions.
5. CSV-based descriptions and lifestyle/medication text are rendered in the response.

## Current limitations and risks

- No user identity, login, authorization, consent, or audit trail.
- No persistent patient, doctor, hospital, encounter, prescription, or report records.
- The model is a prototype classifier and must not create confirmed diagnoses or prescriptions.
- Medical recommendations are unvalidated content and require clinician review.
- The serialized model was created under a different scikit-learn version than the current environment.
- `debug=True` must not be used in production.
- No CSRF protection, rate limiting, secure cookie configuration, request limits, or centralized error handling.
- Free-text symptoms are error-prone; guided selection is still only a usability aid, not clinical validation.
- No private file storage or document authorization exists.
- Existing working-tree state represents a root-level reorganization from `Code/`; this must be reviewed before committing.
- `.venv/` and `.idea/` were untracked and are now excluded by `.gitignore`.

## Proposed architecture

Use a modular Flask application while preserving the existing ML module:

```text
app/
  __init__.py
  config.py
  extensions.py
  models/
  auth/
  patients/
  doctors/
  admin/
  encounters/
  prescriptions/
  documents/
  ai/
  audit/
  templates/
  static/
migrations/
tests/
docs/
private_uploads/
```

Use Flask-SQLAlchemy, Flask-Migrate/Alembic, server-side sessions, Werkzeug password hashing, role and object-level authorization, and service-layer transactions. Keep medical documents outside public static paths.

## Proposed database schema

Core entities:

- `users`, `roles`, `user_roles`
- `patient_profiles`, `patient_identity_documents`
- `doctor_profiles`, `hospitals`, `departments`, `doctor_hospital_affiliations`
- `patient_access_requests`, `patient_access_grants`
- `medical_encounters`, `encounter_symptoms`, `vital_signs`, `medical_examinations`
- `diagnoses`, `treatment_records`, `medical_procedures`
- `prescriptions`, `prescription_items`, `medication_administrations`
- `patient_allergies`, `chronic_conditions`
- `laboratory_tests`, `laboratory_results`, `medical_documents`
- `hospital_admissions`, `discharge_summaries`, `follow_up_appointments`
- `ai_assessments`, `audit_logs`, `notifications`, `record_revisions`

Every clinical record will reference the patient, encounter, authoring doctor, and hospital where applicable. Public patient IDs will be separate from internal numeric/UUID primary keys. Finalized records will be append-only with amendments and audit history.

## Migration strategy

1. Add application factory, configuration, extensions, and SQLAlchemy models without removing the current routes.
2. Add Alembic/Flask-Migrate and create an initial schema migration.
3. Use environment-configured PostgreSQL in production and a local SQLite database only for development if explicitly supported.
4. Apply additive migrations only; never reset or drop a live clinical database.
5. Seed only roles and synthetic development data.
6. Add constraints, indexes, audit events, and transaction tests before clinical workflows.

## Phase plan and acceptance criteria

### Phase 1 — Analysis and documentation

Acceptance: repository inventory, architecture, risks, proposed schema, migration plan, dependency/runtime notes, and this plan are committed; no Phase 2 code begins.

### Phase 2 — Database and authentication

Implement users, roles, password hashing, sessions, patient/doctor registration, admin verification, migrations, CSRF, rate limits, and RBAC. Acceptance: registration/login/logout/reset flows and authorization tests pass.

### Phase 3 — Patient, hospital, and consent management

Implement hospitals, doctor affiliations, patient IDs, access requests, approvals, expiration, revocation, and audit events. Acceptance: an unauthorized doctor cannot access a patient record, including by guessing IDs.

### Phase 4 — Clinical records

Implement encounters, symptoms, vitals, examinations, diagnoses, treatments, allergies, chronic conditions, and immutable finalization/amendments.

### Phase 5 — Prescriptions

Implement draft/final prescriptions, multiple medication rows, allergy visibility, authorization, and printable PDFs. AI must never finalize or prescribe.

### Phase 6 — Reports and hospitalization

Implement secure uploads, laboratory results, admissions, discharge summaries, file validation, private access-controlled downloads, and PDFs.

### Phase 7 — Dashboards and timeline

Implement patient, doctor, and admin dashboards backed by real database queries, filters, pagination, empty/error states, and cross-hospital history.

### Phase 8 — AI integration

Preserve the existing model, add model metadata and AI assessment history, top-k results, uncertainty, emergency guidance, and separate AI suggestions from clinical diagnoses.

### Phase 9 — Testing and release documentation

Add unit, integration, security, upload, authorization, rollback, and end-to-end tests using synthetic data; complete deployment, API, database, and security documentation.

## Risks and assumptions

- This is a prototype dataset, not a clinical knowledge base.
- DPDP Act, ABDM, medical-device, and hospital compliance claims require qualified legal/security review.
- PostgreSQL credentials and deployment topology are not currently available.
- A clinician must review medication, diet, emergency, and disease content.
- Existing model accuracy cannot be assumed from the notebook alone; independent validation is required.

## Backup status

The requested local backup branch could not be created because Git could not write a branch lock file under `.git/` (`Permission denied`). No destructive Git operation was performed. The current worktree is already preserved by the existing uncommitted state, but branch creation should be retried after fixing repository permissions before Phase 2.

## Approval gate

Phase 2 must not begin until the architecture, schema, security boundaries, database choice, and backup strategy are approved.
