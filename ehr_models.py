import secrets
import hashlib
from datetime import datetime

from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash

db = SQLAlchemy()


class User(UserMixin, db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, index=True)
    status = db.Column(db.String(20), nullable=False, default="active")
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    patient_profile = db.relationship("PatientProfile", back_populates="user", uselist=False)
    doctor_profile = db.relationship("DoctorProfile", back_populates="user", uselist=False)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class PasswordResetToken(db.Model):
    __tablename__ = "password_reset_tokens"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    token_hash = db.Column(db.String(64), unique=True, nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)
    used_at = db.Column(db.DateTime, nullable=True)

    @staticmethod
    def digest(token):
        return hashlib.sha256(token.encode("utf-8")).hexdigest()


class PatientProfile(db.Model):
    __tablename__ = "patient_profiles"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), unique=True, nullable=False)
    patient_id = db.Column(db.String(24), unique=True, nullable=False, index=True)
    full_name = db.Column(db.String(200), nullable=False)
    date_of_birth = db.Column(db.Date, nullable=True)
    gender = db.Column(db.String(40))
    blood_group = db.Column(db.String(10))
    mobile = db.Column(db.String(30))
    address = db.Column(db.Text)
    emergency_contact_name = db.Column(db.String(200))
    emergency_contact_number = db.Column(db.String(30))
    height_cm = db.Column(db.Numeric(6, 2))
    weight_kg = db.Column(db.Numeric(6, 2))
    user = db.relationship("User", back_populates="patient_profile")

    @staticmethod
    def new_public_id():
        return f"PAT-{datetime.utcnow().year}-{secrets.token_urlsafe(5).upper()[:6]}"


class DoctorProfile(db.Model):
    __tablename__ = "doctor_profiles"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), unique=True, nullable=False)
    doctor_id = db.Column(db.String(24), unique=True, nullable=False, index=True)
    full_name = db.Column(db.String(200), nullable=False)
    registration_number = db.Column(db.String(100), nullable=False)
    medical_council = db.Column(db.String(200))
    qualification = db.Column(db.String(200))
    specialization = db.Column(db.String(200))
    verification_status = db.Column(db.String(20), nullable=False, default="pending")
    user = db.relationship("User", back_populates="doctor_profile")

