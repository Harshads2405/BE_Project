# Security and privacy

Implemented controls include password hashing, secure session cookies, CSRF tokens for state-changing authenticated requests, login rate limiting, role checks, object-level patient authorization, time-limited consent grants, append-only finalized encounters, private randomized document names, file size/MIME/signature validation, audit events, security headers, and production secret enforcement.

The application does not claim DPDP Act, ABDM, medical-device, or hospital accreditation compliance. Those claims require qualified legal, clinical, and security review.

Production checklist:

- use PostgreSQL with TLS and encrypted backups;
- set APP_ENV=production, a unique SECRET_KEY, and COOKIE_SECURE=1;
- use encrypted external object storage with malware scanning for documents;
- configure password-reset mail delivery and key rotation;
- restrict operators from clinical data unless explicitly authorized;
- monitor audit logs in immutable storage;
- test backup restoration, incident response, access revocation, and penetration resistance.
