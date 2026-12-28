"""Create the first administrator from environment variables.

PowerShell example:
  $env:ADMIN_EMAIL='admin@example.com'
  $env:ADMIN_PASSWORD='use-a-long-random-password'
  python create_admin.py
"""
import os
from main import app
from ehr_models import db, User

email = (os.environ.get("ADMIN_EMAIL") or "").strip().lower()
password = os.environ.get("ADMIN_PASSWORD") or ""
if not email or len(password) < 12:
    raise SystemExit("Set ADMIN_EMAIL and ADMIN_PASSWORD (minimum 12 characters).")
with app.app_context():
    if User.query.filter_by(email=email).first():
        raise SystemExit("An account with that email already exists.")
    user = User(email=email, role="admin", status="active")
    user.set_password(password)
    db.session.add(user)
    db.session.commit()
    print("Administrator created.")
