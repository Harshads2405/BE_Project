# Deployment Notes

The project currently runs as a Flask development server and is not production-ready. Production requires a WSGI server, HTTPS, environment-managed secrets, MySQL backups, private document storage, secure cookies, logging controls, migrations, and monitoring.

Local setup:

```powershell
$env:DATABASE_URL="sqlite:///healthcare.db"
.\.venv\Scripts\flask.exe --app main db upgrade
python main.py
```

For production, set `DATABASE_URL`, `SECRET_KEY`, `COOKIE_SECURE=1`, and `PRIVATE_UPLOAD_DIR` through the deployment environment. Never serve `private_uploads/` as static content.

`FLASK_DEBUG` defaults to `0` and must remain disabled in production.

## Docker deployment

Copy `.env.example` to `.env`, replace every placeholder, then run:

```powershell
docker compose build
docker compose up -d db
docker compose run --rm app flask --app main db upgrade
docker compose up -d app
Invoke-WebRequest http://localhost:8000/healthz
```

The application is served by Gunicorn on port 8000. Put a TLS reverse proxy in front of it before exposing it publicly. Configure encrypted backups for both named volumes and test restoration before accepting real data.

## Production gates

Deployment artifacts are included, but production launch still requires secret management, TLS, backup/restore verification, malware scanning, penetration testing, clinical content review, model validation, and DPDP/ABDM/legal review.
