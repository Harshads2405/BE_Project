# Database Design

The normalized design is described in `docs/IMPLEMENTATION_PLAN.md`. The primary relationship is:

```text
patient -> encounters -> symptoms/vitals/exam/diagnoses/treatment
encounter -> prescriptions/labs/documents/admission
doctor + hospital -> encounter authoring context
patient <-> doctor -> consent access grants
all sensitive actions -> audit logs
```

The detailed ER diagram will be produced during Phase 2 after the database engine and identifier strategy are approved.
