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
