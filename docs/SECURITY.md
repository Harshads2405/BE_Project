# Security Baseline

The current prototype has no authentication or authorization and must not be used with real patient data. Phase 2 will establish password hashing, secure sessions, RBAC, object-level authorization, consent checks, CSRF protection, rate limiting, private document storage, audit logging, environment secrets, and secure cookie settings.

Development and testing must use synthetic data. DPDP Act and ABDM applicability require qualified legal and security review; this project will not claim compliance by implementation alone.

Current safeguards include password hashing, session cookies, role checks, object-level patient ownership, consent grants, CSRF headers for authenticated mutations, rate limits, private randomized upload names, MIME/size/signature validation, and audit-friendly timestamps. A production review is still required for encryption at rest, key management, mail delivery, malware scanning, backups, monitoring, and legal compliance.

Audit-log persistence is included for the next migration. Application actions should record actor, resource, IP address, metadata, and timestamp; production deployments must protect audit records from ordinary user modification.

The application now adds baseline security headers and captures authenticated API mutations without storing request bodies or passwords. This is not a substitute for a dedicated SIEM, immutable audit storage, or penetration test.
