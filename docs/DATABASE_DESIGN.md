# Database design

The application uses SQLAlchemy models with additive Alembic migrations. PostgreSQL is the production target; SQLite is supported only for local development and tests.

## Entity relationship diagram

~~~mermaid
erDiagram
    USERS ||--o| PATIENT_PROFILES : owns
    USERS ||--o| DOCTOR_PROFILES : owns
    PATIENT_PROFILES ||--o{ PATIENT_ACCESS_REQUESTS : receives
    DOCTOR_PROFILES ||--o{ PATIENT_ACCESS_REQUESTS : submits
    HOSPITALS ||--o{ PATIENT_ACCESS_REQUESTS : context
    PATIENT_ACCESS_REQUESTS ||--o| PATIENT_ACCESS_GRANTS : becomes
    DOCTOR_PROFILES ||--o{ DOCTOR_HOSPITAL_AFFILIATIONS : has
    HOSPITALS ||--o{ DOCTOR_HOSPITAL_AFFILIATIONS : hosts
    PATIENT_PROFILES ||--o{ MEDICAL_ENCOUNTERS : owns
    DOCTOR_PROFILES ||--o{ MEDICAL_ENCOUNTERS : authors
    HOSPITALS ||--o{ MEDICAL_ENCOUNTERS : records
    MEDICAL_ENCOUNTERS ||--o{ ENCOUNTER_SYMPTOMS : contains
    MEDICAL_ENCOUNTERS ||--o| VITAL_SIGNS : records
    MEDICAL_ENCOUNTERS ||--o| MEDICAL_EXAMINATIONS : records
    MEDICAL_ENCOUNTERS ||--o{ DIAGNOSES : contains
    MEDICAL_ENCOUNTERS ||--o| TREATMENT_RECORDS : contains
    MEDICAL_ENCOUNTERS ||--o{ PRESCRIPTIONS : produces
    PRESCRIPTIONS ||--o{ PRESCRIPTION_ITEMS : contains
    MEDICAL_ENCOUNTERS ||--o{ LABORATORY_TESTS : orders
    MEDICAL_ENCOUNTERS ||--o{ MEDICAL_DOCUMENTS : attaches
    MEDICAL_ENCOUNTERS ||--o| HOSPITAL_ADMISSIONS : creates
    HOSPITAL_ADMISSIONS ||--o| DISCHARGE_SUMMARIES : closes
    PATIENT_PROFILES ||--o{ PATIENT_ALLERGIES : has
    PATIENT_PROFILES ||--o{ CHRONIC_CONDITIONS : has
    PATIENT_PROFILES ||--o{ FOLLOW_UP_APPOINTMENTS : schedules
    MEDICAL_ENCOUNTERS ||--o{ RECORD_REVISIONS : amends
    USERS ||--o{ AI_ASSESSMENTS : requests
    USERS ||--o{ AUDIT_LOGS : performs
~~~

## Design rules

- Public patient and doctor IDs are random, non-sequential identifiers separate from internal primary keys.
- A patient owns the longitudinal history; hospital affiliation is stored on each encounter.
- A doctor requires an active hospital affiliation and patient grant to create or read clinical records.
- Finalized encounters are immutable. Corrections are stored in record_revisions.
- Medical documents are stored by randomized filename outside static and are served only after authorization.
- Migrations are additive. Do not reset or drop a production clinical database.
- Every sensitive API mutation creates an audit event without storing passwords, tokens, or request bodies.
