# Proposed Architecture

The system will use a modular Flask backend, relational persistence through SQLAlchemy, Alembic migrations, server-rendered Bootstrap pages, JSON REST endpoints, private document storage, and an isolated AI service/module.

```text
Browser
  -> Flask routes / REST API
  -> authentication + RBAC + consent authorization
  -> domain services + transaction boundary
  -> SQLAlchemy models -> PostgreSQL
  -> private document storage
  -> AI assessment module (never a clinical finalizer)
```

Clinical records are patient-owned longitudinal data. Hospital affiliation is recorded on each encounter; it is not the owner of the patient history. Every access and amendment creates an audit event.
