# Deployment Notes

The project currently runs as a Flask development server and is not production-ready. Production requires a WSGI server, HTTPS, environment-managed secrets, PostgreSQL backups, private document storage, secure cookies, logging controls, migrations, and monitoring.

Local setup:

```powershell
$env:DATABASE_URL="sqlite:///healthcare.db"
.\.venv\Scripts\flask.exe --app main db upgrade
python main.py
```

For production, set `DATABASE_URL`, `SECRET_KEY`, `COOKIE_SECURE=1`, and `PRIVATE_UPLOAD_DIR` through the deployment environment. Never serve `private_uploads/` as static content.

`FLASK_DEBUG` defaults to `0` and must remain disabled in production.

## Vercel deployment

This project deploys as a Vercel Python serverless function through `api/index.py` and `vercel.json`.

1. Import the GitHub repository into Vercel.
2. Keep the project root as the Vercel root directory.
3. Configure these Vercel environment variables for Production and Preview:

```text
APP_ENV=production
SECRET_KEY=<long-random-secret>
DATABASE_URL=postgresql+psycopg://<user>:<password>@<host>:5432/<database>
COOKIE_SECURE=1
PRIVATE_UPLOAD_DIR=/tmp/private_uploads
STORAGE_MODE=external
```

4. Deploy. Vercel automatically installs `requirements.txt` and uses `api/index.py`.
5. Run database migrations from a trusted local environment pointing at the production database:

```powershell
$env:DATABASE_URL="postgresql+psycopg://..."
.\.venv\Scripts\flask.exe --app main db upgrade
```

6. Check `/healthz` after deployment.

Vercel serverless filesystems are ephemeral. `STORAGE_MODE=local-development` is suitable only for local testing. Before accepting real reports, implement/configure an external encrypted object store and set `STORAGE_MODE=external`; the current local upload path must not be treated as durable storage. The database must be an external PostgreSQL service; SQLite is only for local development.

## Production gates

Deployment artifacts are included, but production launch still requires secret management, backup/restore verification, malware scanning, penetration testing, clinical content review, model validation, and DPDP/ABDM/legal review.
