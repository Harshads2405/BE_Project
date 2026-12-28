from datetime import datetime, timedelta
import os
import secrets
from io import BytesIO
import re

from flask import Blueprint, jsonify, request, session
from flask_login import current_user, login_required, login_user, logout_user
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask import session
import hmac
from pathlib import Path
from werkzeug.utils import secure_filename
from flask import send_file
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

from ehr_models import (db, DoctorProfile, PatientProfile, PasswordResetToken, User,
                        Hospital, DoctorHospitalAffiliation, PatientAccessRequest,
                        PatientAccessGrant, MedicalEncounter, EncounterSymptom,
                        VitalSign, MedicalExamination, Diagnosis, TreatmentRecord,
                        PatientAllergy, ChronicCondition, RecordRevision,
                        Prescription, PrescriptionItem, LaboratoryTest,
                        MedicalDocument, HospitalAdmission, DischargeSummary, AuditLog)

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")
limiter = Limiter(key_func=get_remote_address, storage_uri="memory://")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _json_error(message, status=400):
    return jsonify({"error": message}), status


def audit(action, resource_type, resource_id=None, metadata=None):
    actor_id = current_user.id if current_user.is_authenticated else None
    db.session.add(AuditLog(actor_user_id=actor_id, action=action, resource_type=resource_type,
                            resource_id=str(resource_id) if resource_id is not None else None,
                            ip_address=request.remote_addr, metadata_json=metadata or {}))


def _csrf_valid():
    expected = session.get("csrf_token")
    supplied = request.headers.get("X-CSRF-Token", "")
    return bool(expected and supplied and hmac.compare_digest(expected, supplied))


def _require_csrf():
    if not _csrf_valid():
        return _json_error("Missing or invalid CSRF token", 403)
    return None


@auth_bp.get("/csrf")
def csrf_token():
    token = session.setdefault("csrf_token", secrets.token_urlsafe(32))
    return jsonify({"csrf_token": token})


@auth_bp.post("/register/patient")
@limiter.limit("5 per hour")
def register_patient():
    data = request.get_json(silent=True) or request.form
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    name = (data.get("full_name") or "").strip()
    if not EMAIL_RE.match(email) or len(password) < 12 or not name:
        return _json_error("full_name, valid email, and a password of at least 12 characters are required")
    if User.query.filter_by(email=email).first():
        return _json_error("An account with that email already exists", 409)
    user = User(email=email, role="patient")
    user.set_password(password)
    profile = PatientProfile(user=user, patient_id=PatientProfile.new_public_id(), full_name=name,
                             mobile=data.get("mobile"), gender=data.get("gender"),
                             blood_group=data.get("blood_group"))
    db.session.add(user)
    db.session.add(profile)
    db.session.commit()
    return jsonify({"patient_id": profile.patient_id, "message": "Patient registered"}), 201


@auth_bp.post("/register/doctor")
@limiter.limit("5 per hour")
def register_doctor():
    data = request.get_json(silent=True) or request.form
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    name = (data.get("full_name") or "").strip()
    registration = (data.get("registration_number") or "").strip()
    if not EMAIL_RE.match(email) or len(password) < 12 or not name or not registration:
        return _json_error("full_name, email, password, and registration_number are required")
    if User.query.filter_by(email=email).first():
        return _json_error("An account with that email already exists", 409)
    user = User(email=email, role="doctor")
    user.set_password(password)
    profile = DoctorProfile(user=user, doctor_id=f"DOC-{datetime.utcnow().year}-{User.query.count()+1:06d}",
                            full_name=name, registration_number=registration)
    db.session.add(user)
    db.session.add(profile)
    db.session.commit()
    return jsonify({"doctor_id": profile.doctor_id, "verification_status": "pending"}), 201


@auth_bp.post("/login")
@limiter.limit("10 per minute")
def login():
    data = request.get_json(silent=True) or request.form
    identifier = (data.get("identifier") or data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    user = User.query.filter_by(email=identifier).first()
    if not user and identifier.upper().startswith("PAT-"):
        profile = PatientProfile.query.filter_by(patient_id=identifier.upper()).first()
        user = profile.user if profile else None
    if not user or user.status != "active" or not user.check_password(password):
        return _json_error("Invalid credentials", 401)
    if user.role == "doctor" and user.doctor_profile.verification_status != "verified":
        return _json_error("Doctor account is awaiting administrator verification", 403)
    login_user(user, remember=False, fresh=True)
    session.permanent = True
    return jsonify({"message": "Logged in", "role": user.role})


@auth_bp.post("/logout")
@login_required
def logout():
    csrf_error = _require_csrf()
    if csrf_error:
        return csrf_error
    logout_user()
    return jsonify({"message": "Logged out"})


@auth_bp.post("/forgot-password")
@limiter.limit("3 per hour")
def forgot_password():
    data = request.get_json(silent=True) or request.form
    email = (data.get("email") or "").strip().lower()
    user = User.query.filter_by(email=email).first()
    response = {"message": "If the account exists, reset instructions will be sent."}
    if user:
        raw_token = secrets.token_urlsafe(32)
        db.session.add(PasswordResetToken(
            user_id=user.id,
            token_hash=PasswordResetToken.digest(raw_token),
            expires_at=datetime.utcnow() + timedelta(minutes=30),
        ))
        db.session.commit()
        # Never expose reset tokens outside local development.
        if os.environ.get("APP_ENV") == "development":
            response["development_reset_token"] = raw_token
    return jsonify(response)


@auth_bp.post("/reset-password")
@limiter.limit("5 per hour")
def reset_password():
    csrf_error = _require_csrf()
    if csrf_error:
        return csrf_error
    data = request.get_json(silent=True) or request.form
    token = data.get("token") or ""
    password = data.get("password") or ""
    reset = PasswordResetToken.query.filter_by(
        token_hash=PasswordResetToken.digest(token), used_at=None
    ).first()
    if not reset or reset.expires_at < datetime.utcnow() or len(password) < 12:
        return _json_error("Invalid or expired reset token", 400)
    user = db.session.get(User, reset.user_id)
    user.set_password(password)
    reset.used_at = datetime.utcnow()
    db.session.commit()
    return jsonify({"message": "Password reset successfully"})


@auth_bp.get("/me")
@login_required
def me():
    result = {"id": current_user.id, "email": current_user.email, "role": current_user.role}
    if current_user.patient_profile:
        result["patient_id"] = current_user.patient_profile.patient_id
    if current_user.doctor_profile:
        result.update({"doctor_id": current_user.doctor_profile.doctor_id,
                       "verification_status": current_user.doctor_profile.verification_status})
    return jsonify(result)


@auth_bp.post("/admin/doctors/<int:doctor_id>/verify")
@login_required
def verify_doctor(doctor_id):
    csrf_error = _require_csrf()
    if csrf_error:
        return csrf_error
    if current_user.role != "admin":
        return _json_error("Administrator access required", 403)
    doctor = DoctorProfile.query.get_or_404(doctor_id)
    doctor.verification_status = "verified"
    db.session.commit()
    return jsonify({"doctor_id": doctor.doctor_id, "verification_status": "verified"})


@auth_bp.get("/admin/dashboard")
@login_required
def admin_dashboard():
    if current_user.role != "admin":
        return _json_error("Administrator access required", 403)
    return jsonify({
        "patients": User.query.filter_by(role="patient").count(),
        "doctors": User.query.filter_by(role="doctor").count(),
        "verified_doctors": DoctorProfile.query.filter_by(verification_status="verified").count(),
        "pending_doctors": DoctorProfile.query.filter_by(verification_status="pending").count(),
        "hospitals": Hospital.query.count(),
        "pending_hospitals": Hospital.query.filter_by(verification_status="pending").count(),
    })


@auth_bp.post("/admin/hospitals")
@login_required
def create_hospital():
    if current_user.role != "admin":
        return _json_error("Administrator access required", 403)
    csrf_error = _require_csrf()
    if csrf_error:
        return csrf_error
    data = request.get_json(silent=True) or request.form
    name = (data.get("name") or "").strip()
    registration = (data.get("registration_number") or "").strip()
    if not name or not registration:
        return _json_error("Hospital name and registration_number are required")
    if Hospital.query.filter_by(registration_number=registration).first():
        return _json_error("Hospital registration number already exists", 409)
    hospital = Hospital(hospital_id=f"HOS-{secrets.token_urlsafe(5).upper()[:6]}",
                        name=name, registration_number=registration,
                        address=data.get("address"), city=data.get("city"), state=data.get("state"))
    db.session.add(hospital)
    db.session.commit()
    return jsonify({"hospital_id": hospital.hospital_id, "verification_status": hospital.verification_status}), 201


@auth_bp.post("/admin/hospitals/<hospital_id>/verify")
@login_required
def verify_hospital(hospital_id):
    if current_user.role != "admin":
        return _json_error("Administrator access required", 403)
    csrf_error = _require_csrf()
    if csrf_error:
        return csrf_error
    hospital = Hospital.query.filter_by(hospital_id=hospital_id).first_or_404()
    hospital.verification_status = "verified"
    db.session.commit()
    return jsonify({"hospital_id": hospital.hospital_id, "verification_status": "verified"})


@auth_bp.post("/doctor/hospitals/<hospital_id>")
@login_required
def affiliate_doctor(hospital_id):
    if current_user.role != "doctor" or not current_user.doctor_profile:
        return _json_error("Doctor access required", 403)
    csrf_error = _require_csrf()
    if csrf_error:
        return csrf_error
    hospital = Hospital.query.filter_by(hospital_id=hospital_id, active=True).first_or_404()
    if hospital.verification_status != "verified":
        return _json_error("Hospital is not verified", 403)
    existing = DoctorHospitalAffiliation.query.filter_by(doctor_id=current_user.doctor_profile.id,
                                                         hospital_id=hospital.id).first()
    if existing:
        return _json_error("Affiliation already exists", 409)
    affiliation = DoctorHospitalAffiliation(doctor_id=current_user.doctor_profile.id, hospital_id=hospital.id,
                                           department=(request.get_json(silent=True) or {}).get("department"))
    db.session.add(affiliation)
    db.session.commit()
    return jsonify({"message": "Hospital affiliation created"}), 201


@auth_bp.post("/access-requests")
@login_required
def request_patient_access():
    if current_user.role != "doctor" or not current_user.doctor_profile:
        return _json_error("Doctor access required", 403)
    csrf_error = _require_csrf()
    if csrf_error:
        return csrf_error
    data = request.get_json(silent=True) or request.form
    patient = PatientProfile.query.filter_by(patient_id=(data.get("patient_id") or "").upper()).first()
    hospital = Hospital.query.filter_by(hospital_id=data.get("hospital_id"), active=True).first()
    affiliation = hospital and DoctorHospitalAffiliation.query.filter_by(
        doctor_id=current_user.doctor_profile.id, hospital_id=hospital.id, active=True).first()
    if not patient or not hospital or not affiliation:
        return _json_error("Patient, active hospital, or doctor affiliation not found", 404)
    item = PatientAccessRequest(patient_id=patient.id, doctor_id=current_user.doctor_profile.id,
                                hospital_id=hospital.id, purpose=(data.get("purpose") or "Consultation"))
    db.session.add(item)
    db.session.commit()
    return jsonify({"request_id": item.id, "status": item.status}), 201


@auth_bp.get("/access-requests")
@login_required
def list_access_requests():
    if current_user.role != "patient" or not current_user.patient_profile:
        return _json_error("Patient access required", 403)
    requests = PatientAccessRequest.query.filter_by(patient_id=current_user.patient_profile.id,
                                                     status="pending").all()
    return jsonify({"requests": [{"id": x.id, "purpose": x.purpose, "created_at": x.created_at.isoformat()}
                                  for x in requests]})


@auth_bp.get("/access-grants")
@login_required
def list_access_grants():
    if current_user.role != "patient" or not current_user.patient_profile:
        return _json_error("Patient access required", 403)
    grants = PatientAccessGrant.query.filter_by(patient_id=current_user.patient_profile.id,
                                                revoked_at=None).all()
    return jsonify({"grants": [{"id": x.id, "doctor_id": x.doctor_id,
                                "hospital_id": x.hospital_id, "expires_at": x.expires_at.isoformat(),
                                "active": x.expires_at > datetime.utcnow()} for x in grants]})


@auth_bp.post("/access-grants/<int:grant_id>/revoke")
@login_required
def revoke_access(grant_id):
    if current_user.role != "patient" or not current_user.patient_profile:
        return _json_error("Patient access required", 403)
    csrf_error = _require_csrf()
    if csrf_error:
        return csrf_error
    grant = PatientAccessGrant.query.filter_by(id=grant_id, patient_id=current_user.patient_profile.id,
                                               revoked_at=None).first_or_404()
    grant.revoked_at = datetime.utcnow()
    db.session.commit()
    return jsonify({"grant_id": grant.id, "revoked": True})


@auth_bp.post("/doctor/patients/<patient_id>/access-check")
@login_required
def check_patient_access(patient_id):
    if current_user.role != "doctor" or not current_user.doctor_profile:
        return _json_error("Doctor access required", 403)
    patient = PatientProfile.query.filter_by(patient_id=patient_id.upper()).first()
    grant = patient and PatientAccessGrant.query.filter_by(
        patient_id=patient.id, doctor_id=current_user.doctor_profile.id, revoked_at=None
    ).filter(PatientAccessGrant.expires_at > datetime.utcnow()).first()
    if not grant:
        return _json_error("Patient consent is required or has expired", 403)
    return jsonify({"authorized": True, "grant_id": grant.id, "expires_at": grant.expires_at.isoformat()})


def _active_grant(patient_id, doctor_id):
    patient = PatientProfile.query.filter_by(patient_id=patient_id.upper()).first()
    grant = patient and PatientAccessGrant.query.filter_by(
        patient_id=patient.id, doctor_id=doctor_id, revoked_at=None
    ).filter(PatientAccessGrant.expires_at > datetime.utcnow()).first()
    return patient, grant


@auth_bp.post("/encounters")
@login_required
def create_encounter():
    if current_user.role != "doctor" or not current_user.doctor_profile:
        return _json_error("Doctor access required", 403)
    csrf_error = _require_csrf()
    if csrf_error:
        return csrf_error
    data = request.get_json(silent=True) or {}
    patient, grant = _active_grant(data.get("patient_id", ""), current_user.doctor_profile.id)
    hospital = Hospital.query.filter_by(hospital_id=data.get("hospital_id"), active=True).first()
    affiliation = hospital and DoctorHospitalAffiliation.query.filter_by(
        doctor_id=current_user.doctor_profile.id, hospital_id=hospital.id, active=True).first()
    if not patient or not grant or not hospital or not affiliation:
        return _json_error("Active patient consent and hospital affiliation are required", 403)
    if data.get("encounter_type") not in {"OPD", "IPD", "emergency", "follow-up"}:
        return _json_error("Invalid encounter_type")
    encounter = MedicalEncounter(patient_id=patient.id, doctor_id=current_user.doctor_profile.id,
                                 hospital_id=hospital.id, encounter_type=data["encounter_type"],
                                 department=data.get("department"), chief_complaint=data.get("chief_complaint"),
                                 reason_for_visit=data.get("reason_for_visit"))
    db.session.add(encounter)
    db.session.flush()
    for item in data.get("symptoms", []):
        db.session.add(EncounterSymptom(encounter_id=encounter.id, name=item.get("name", ""),
                                        duration=item.get("duration"), severity=item.get("severity"), notes=item.get("notes")))
    if data.get("vitals"):
        db.session.add(VitalSign(encounter_id=encounter.id, **{k: data["vitals"].get(k) for k in
                         ("temperature_c", "systolic_bp", "diastolic_bp", "heart_rate", "respiratory_rate",
                          "oxygen_saturation", "weight_kg", "height_cm", "blood_glucose")}))
    if data.get("examination"):
        db.session.add(MedicalExamination(encounter_id=encounter.id, **{k: data["examination"].get(k) for k in
                         ("general_examination", "physical_findings", "clinical_observations", "allergies", "existing_conditions")}))
    for item in data.get("diagnoses", []):
        db.session.add(Diagnosis(encounter_id=encounter.id, condition_name=item.get("condition_name", ""),
                                 diagnosis_type=item.get("diagnosis_type", "provisional"), icd10_code=item.get("icd10_code"),
                                 severity=item.get("severity"), notes=item.get("notes")))
    if data.get("treatment"):
        db.session.add(TreatmentRecord(encounter_id=encounter.id, **{k: data["treatment"].get(k) for k in
                         ("treatment_plan", "procedures", "instructions")}))
    db.session.commit()
    return jsonify({"encounter_id": encounter.id, "status": encounter.status}), 201


@auth_bp.get("/patients/<patient_id>/history")
@login_required
def patient_history(patient_id):
    if current_user.role == "patient":
        if not current_user.patient_profile or current_user.patient_profile.patient_id != patient_id.upper():
            return _json_error("Access denied", 403)
    elif current_user.role == "doctor":
        patient, grant = _active_grant(patient_id, current_user.doctor_profile.id)
        if not patient or not grant:
            return _json_error("Active patient consent is required", 403)
    else:
        return _json_error("Clinical access required", 403)
    patient = PatientProfile.query.filter_by(patient_id=patient_id.upper()).first_or_404()
    query = MedicalEncounter.query.filter_by(patient_id=patient.id)
    if request.args.get("visit_type"):
        query = query.filter_by(encounter_type=request.args["visit_type"])
    if request.args.get("from"):
        query = query.filter(MedicalEncounter.encounter_at >= request.args["from"])
    if request.args.get("to"):
        query = query.filter(MedicalEncounter.encounter_at <= request.args["to"])
    page = max(request.args.get("page", 1, type=int), 1)
    per_page = min(max(request.args.get("per_page", 20, type=int), 1), 100)
    pagination = query.order_by(MedicalEncounter.encounter_at.desc()).paginate(page=page, per_page=per_page, error_out=False)
    records = pagination.items
    return jsonify({"patient_id": patient.patient_id, "encounters": [
        {"id": x.id, "encounter_type": x.encounter_type, "encounter_at": x.encounter_at.isoformat(),
         "chief_complaint": x.chief_complaint, "status": x.status} for x in records
    ], "pagination": {"page": pagination.page, "per_page": pagination.per_page,
                       "total": pagination.total, "pages": pagination.pages}})


@auth_bp.get("/patient/dashboard")
@login_required
def patient_dashboard():
    if current_user.role != "patient" or not current_user.patient_profile:
        return _json_error("Patient access required", 403)
    patient = current_user.patient_profile
    encounters = MedicalEncounter.query.filter_by(patient_id=patient.id).order_by(MedicalEncounter.encounter_at.desc()).all()
    return jsonify({"patient_id": patient.patient_id, "full_name": patient.full_name,
                    "total_visits": len(encounters),
                    "recent_consultations": [{"id": x.id, "type": x.encounter_type,
                                               "date": x.encounter_at.isoformat(), "status": x.status}
                                              for x in encounters[:5]],
                    "active_prescriptions": Prescription.query.filter_by(patient_id=patient.id, status="finalized").count(),
                    "known_allergies": PatientAllergy.query.filter_by(patient_id=patient.id).count(),
                    "chronic_conditions": ChronicCondition.query.filter_by(patient_id=patient.id).count(),
                    "reports": MedicalDocument.query.filter_by(patient_id=patient.id).count()})


@auth_bp.get("/doctor/dashboard")
@login_required
def doctor_dashboard():
    if current_user.role != "doctor" or not current_user.doctor_profile:
        return _json_error("Doctor access required", 403)
    doctor_id = current_user.doctor_profile.id
    encounters = MedicalEncounter.query.filter_by(doctor_id=doctor_id).order_by(MedicalEncounter.encounter_at.desc()).all()
    return jsonify({"doctor_id": current_user.doctor_profile.doctor_id,
                    "verification_status": current_user.doctor_profile.verification_status,
                    "recent_consultations": [{"id": x.id, "patient_id": PatientProfile.query.get(x.patient_id).patient_id,
                                               "date": x.encounter_at.isoformat(), "status": x.status}
                                              for x in encounters[:10]],
                    "total_consultations": len(encounters),
                    "draft_encounters": sum(x.status == "draft" for x in encounters),
                    "finalized_encounters": sum(x.status == "finalized" for x in encounters)})


@auth_bp.post("/patients/<patient_id>/allergies")
@login_required
def add_allergy(patient_id):
    if current_user.role != "doctor" or not current_user.doctor_profile:
        return _json_error("Doctor access required", 403)
    csrf_error = _require_csrf()
    if csrf_error:
        return csrf_error
    patient, grant = _active_grant(patient_id, current_user.doctor_profile.id)
    if not patient or not grant:
        return _json_error("Active patient consent is required", 403)
    data = request.get_json(silent=True) or {}
    if not data.get("allergen") or not data.get("allergy_type"):
        return _json_error("allergen and allergy_type are required")
    item = PatientAllergy(patient_id=patient.id, allergen=data["allergen"], allergy_type=data["allergy_type"],
                          severity=data.get("severity"), reaction=data.get("reaction"))
    db.session.add(item)
    db.session.commit()
    return jsonify({"allergy_id": item.id}), 201


@auth_bp.post("/patients/<patient_id>/chronic-conditions")
@login_required
def add_chronic_condition(patient_id):
    if current_user.role != "doctor" or not current_user.doctor_profile:
        return _json_error("Doctor access required", 403)
    csrf_error = _require_csrf()
    if csrf_error:
        return csrf_error
    patient, grant = _active_grant(patient_id, current_user.doctor_profile.id)
    if not patient or not grant:
        return _json_error("Active patient consent is required", 403)
    data = request.get_json(silent=True) or {}
    if not data.get("condition_name"):
        return _json_error("condition_name is required")
    item = ChronicCondition(patient_id=patient.id, condition_name=data["condition_name"], notes=data.get("notes"))
    db.session.add(item)
    db.session.commit()
    return jsonify({"condition_id": item.id}), 201


@auth_bp.post("/encounters/<int:encounter_id>/finalize")
@login_required
def finalize_encounter(encounter_id):
    if current_user.role != "doctor" or not current_user.doctor_profile:
        return _json_error("Doctor access required", 403)
    csrf_error = _require_csrf()
    if csrf_error:
        return csrf_error
    encounter = MedicalEncounter.query.filter_by(id=encounter_id, doctor_id=current_user.doctor_profile.id).first_or_404()
    if encounter.status == "finalized":
        return _json_error("Encounter is already finalized", 409)
    encounter.status = "finalized"
    encounter.finalized_at = datetime.utcnow()
    db.session.commit()
    return jsonify({"encounter_id": encounter.id, "status": encounter.status,
                    "finalized_at": encounter.finalized_at.isoformat()})


@auth_bp.post("/encounters/<int:encounter_id>/amendments")
@login_required
def amend_encounter(encounter_id):
    if current_user.role != "doctor" or not current_user.doctor_profile:
        return _json_error("Doctor access required", 403)
    csrf_error = _require_csrf()
    if csrf_error:
        return csrf_error
    encounter = MedicalEncounter.query.filter_by(id=encounter_id, doctor_id=current_user.doctor_profile.id).first_or_404()
    data = request.get_json(silent=True) or {}
    if not data.get("reason") or not isinstance(data.get("changes"), dict):
        return _json_error("reason and changes object are required")
    revision = RecordRevision(encounter_id=encounter.id, author_doctor_id=current_user.doctor_profile.id,
                              reason=data["reason"], changes=data["changes"])
    db.session.add(revision)
    db.session.commit()
    return jsonify({"revision_id": revision.id, "encounter_id": encounter.id}), 201


@auth_bp.post("/encounters/<int:encounter_id>/prescriptions")
@login_required
def create_prescription(encounter_id):
    if current_user.role != "doctor" or not current_user.doctor_profile:
        return _json_error("Doctor access required", 403)
    csrf_error = _require_csrf()
    if csrf_error:
        return csrf_error
    encounter = MedicalEncounter.query.filter_by(id=encounter_id, doctor_id=current_user.doctor_profile.id).first_or_404()
    patient = PatientProfile.query.get(encounter.patient_id)
    grant = PatientAccessGrant.query.filter_by(patient_id=patient.id, doctor_id=current_user.doctor_profile.id,
                                               revoked_at=None).filter(PatientAccessGrant.expires_at > datetime.utcnow()).first()
    if not grant:
        return _json_error("Active patient consent is required", 403)
    item_data = (request.get_json(silent=True) or {}).get("items", [])
    if not item_data:
        return _json_error("At least one medication item is required")
    prescription = Prescription(prescription_id=f"RX-{datetime.utcnow().year}-{secrets.token_urlsafe(5).upper()[:6]}",
                               encounter_id=encounter.id, patient_id=patient.id,
                               doctor_id=current_user.doctor_profile.id)
    db.session.add(prescription)
    db.session.flush()
    for item in item_data:
        if not item.get("medicine_name"):
            return _json_error("Every medication requires medicine_name")
        db.session.add(PrescriptionItem(prescription_id=prescription.id, **{k: item.get(k) for k in (
            "medicine_name", "generic_name", "medicine_type", "strength", "dosage", "dosage_unit",
            "route", "frequency", "duration", "instructions")}))
    db.session.commit()
    return jsonify({"prescription_id": prescription.prescription_id, "status": prescription.status}), 201


@auth_bp.post("/prescriptions/<prescription_id>/finalize")
@login_required
def finalize_prescription(prescription_id):
    if current_user.role != "doctor" or not current_user.doctor_profile:
        return _json_error("Doctor access required", 403)
    csrf_error = _require_csrf()
    if csrf_error:
        return csrf_error
    prescription = Prescription.query.filter_by(prescription_id=prescription_id,
                                                 doctor_id=current_user.doctor_profile.id).first_or_404()
    if prescription.status != "draft":
        return _json_error("Prescription is already finalized or not editable", 409)
    prescription.status = "finalized"
    prescription.finalized_at = datetime.utcnow()
    db.session.commit()
    return jsonify({"prescription_id": prescription.prescription_id, "status": prescription.status})


@auth_bp.post("/prescriptions/<prescription_id>/items/<int:item_id>/status")
@login_required
def update_medication_status(prescription_id, item_id):
    if current_user.role != "doctor" or not current_user.doctor_profile:
        return _json_error("Doctor access required", 403)
    csrf_error = _require_csrf()
    if csrf_error:
        return csrf_error
    prescription = Prescription.query.filter_by(prescription_id=prescription_id,
                                                 doctor_id=current_user.doctor_profile.id).first_or_404()
    if prescription.status != "finalized":
        return _json_error("Only finalized prescriptions can have medication status updated", 409)
    item = PrescriptionItem.query.filter_by(id=item_id, prescription_id=prescription.id).first_or_404()
    status = (request.get_json(silent=True) or {}).get("status")
    if status not in {"prescribed", "active", "completed", "discontinued", "on_hold"}:
        return _json_error("Invalid medication status")
    item.status = status
    db.session.commit()
    return jsonify({"item_id": item.id, "status": item.status})


def _prescription_allowed(prescription):
    if current_user.role == "patient":
        return bool(current_user.patient_profile and current_user.patient_profile.id == prescription.patient_id)
    if current_user.role == "doctor":
        return current_user.doctor_profile and current_user.doctor_profile.id == prescription.doctor_id
    return False


@auth_bp.get("/patients/<patient_id>/prescriptions")
@login_required
def prescription_history(patient_id):
    patient = PatientProfile.query.filter_by(patient_id=patient_id.upper()).first_or_404()
    if current_user.role == "patient":
        allowed = current_user.patient_profile and current_user.patient_profile.id == patient.id
    elif current_user.role == "doctor":
        _, grant = _active_grant(patient_id, current_user.doctor_profile.id)
        allowed = bool(grant)
    else:
        allowed = False
    if not allowed:
        return _json_error("Access denied", 403)
    prescriptions = Prescription.query.filter_by(patient_id=patient.id).order_by(Prescription.created_at.desc()).all()
    return jsonify({"prescriptions": [{"prescription_id": x.prescription_id, "status": x.status,
                                       "created_at": x.created_at.isoformat()} for x in prescriptions]})


@auth_bp.get("/prescriptions/<prescription_id>/pdf")
@login_required
def prescription_pdf(prescription_id):
    prescription = Prescription.query.filter_by(prescription_id=prescription_id).first_or_404()
    if not _prescription_allowed(prescription):
        return _json_error("Access denied", 403)
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=letter)
    pdf.setTitle(f"Prescription {prescription.prescription_id}")
    pdf.drawString(72, 750, "Healthcare Prescription")
    pdf.drawString(72, 730, f"Prescription ID: {prescription.prescription_id}")
    pdf.drawString(72, 715, f"Status: {prescription.status}")
    y = 680
    items = PrescriptionItem.query.filter_by(prescription_id=prescription.id).all()
    for index, item in enumerate(items, 1):
        text = f"{index}. {item.medicine_name} | {item.strength or ''} | {item.dosage or ''} | {item.frequency or ''} | {item.duration or ''}"
        pdf.drawString(72, y, text[:110])
        y -= 18
        if item.instructions:
            pdf.drawString(90, y, f"Instructions: {item.instructions}"[:100])
            y -= 18
    pdf.drawString(72, y - 20, "This document is issued by an authorized doctor. Follow the clinician's instructions.")
    pdf.save()
    buffer.seek(0)
    return send_file(buffer, mimetype="application/pdf", as_attachment=True,
                     download_name=f"{prescription.prescription_id}.pdf")


@auth_bp.post("/encounters/<int:encounter_id>/laboratory-tests")
@login_required
def add_laboratory_test(encounter_id):
    if current_user.role != "doctor" or not current_user.doctor_profile:
        return _json_error("Doctor access required", 403)
    csrf_error = _require_csrf()
    if csrf_error:
        return csrf_error
    encounter = MedicalEncounter.query.filter_by(id=encounter_id, doctor_id=current_user.doctor_profile.id).first_or_404()
    data = request.get_json(silent=True) or {}
    if not data.get("test_name"):
        return _json_error("test_name is required")
    item = LaboratoryTest(encounter_id=encounter.id, test_name=data["test_name"], category=data.get("category"),
                          result=data.get("result"), unit=data.get("unit"), reference_range=data.get("reference_range"),
                          result_status=data.get("result_status"), laboratory_name=data.get("laboratory_name"),
                          interpretation=data.get("interpretation"))
    db.session.add(item)
    db.session.commit()
    return jsonify({"laboratory_test_id": item.id}), 201


@auth_bp.post("/encounters/<int:encounter_id>/documents")
@login_required
def upload_medical_document(encounter_id):
    if current_user.role != "doctor" or not current_user.doctor_profile:
        return _json_error("Doctor access required", 403)
    csrf_error = _require_csrf()
    if csrf_error:
        return csrf_error
    encounter = MedicalEncounter.query.filter_by(id=encounter_id, doctor_id=current_user.doctor_profile.id).first_or_404()
    upload = request.files.get("document")
    if not upload or not upload.filename:
        return _json_error("document file is required")
    allowed = {"pdf": "application/pdf", "jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png"}
    suffix = Path(upload.filename).suffix.lower().lstrip(".")
    if suffix not in allowed or upload.mimetype != allowed[suffix]:
        return _json_error("Only PDF, JPG, JPEG, and PNG files are allowed")
    max_size = 10 * 1024 * 1024
    raw = upload.read(max_size + 1)
    if len(raw) > max_size:
        return _json_error("File exceeds the 10 MB limit")
    signatures = {
        "pdf": raw.startswith(b"%PDF-"),
        "jpg": raw.startswith(b"\xff\xd8\xff"),
        "jpeg": raw.startswith(b"\xff\xd8\xff"),
        "png": raw.startswith(b"\x89PNG\r\n\x1a\n"),
    }
    if not signatures[suffix]:
        return _json_error("File content does not match its declared type")
    stored = f"{secrets.token_hex(24)}.{suffix}"
    folder = Path(os.environ.get("PRIVATE_UPLOAD_DIR", "private_uploads"))
    folder.mkdir(parents=True, exist_ok=True)
    (folder / stored).write_bytes(raw)
    item = MedicalDocument(encounter_id=encounter.id, patient_id=encounter.patient_id,
                           original_name=secure_filename(upload.filename), stored_name=stored,
                           mime_type=allowed[suffix], size_bytes=len(raw))
    db.session.add(item)
    db.session.commit()
    return jsonify({"document_id": item.id}), 201


@auth_bp.post("/encounters/<int:encounter_id>/admissions")
@login_required
def create_admission(encounter_id):
    if current_user.role != "doctor" or not current_user.doctor_profile:
        return _json_error("Doctor access required", 403)
    csrf_error = _require_csrf()
    if csrf_error:
        return csrf_error
    encounter = MedicalEncounter.query.filter_by(id=encounter_id, doctor_id=current_user.doctor_profile.id).first_or_404()
    if encounter.encounter_type != "IPD":
        return _json_error("Admissions require an IPD encounter")
    data = request.get_json(silent=True) or {}
    item = HospitalAdmission(encounter_id=encounter.id, patient_id=encounter.patient_id,
                             hospital_id=encounter.hospital_id, reason=data.get("reason"), ward=data.get("ward"),
                             room_number=data.get("room_number"), bed_number=data.get("bed_number"),
                             admission_diagnosis=data.get("admission_diagnosis"),
                             condition_at_admission=data.get("condition_at_admission"))
    db.session.add(item)
    db.session.commit()
    return jsonify({"admission_id": item.id}), 201


@auth_bp.post("/admissions/<int:admission_id>/discharge")
@login_required
def discharge_admission(admission_id):
    if current_user.role != "doctor" or not current_user.doctor_profile:
        return _json_error("Doctor access required", 403)
    csrf_error = _require_csrf()
    if csrf_error:
        return csrf_error
    admission = HospitalAdmission.query.get_or_404(admission_id)
    encounter = MedicalEncounter.query.get(admission.encounter_id)
    if encounter.doctor_id != current_user.doctor_profile.id:
        return _json_error("Access denied", 403)
    data = request.get_json(silent=True) or {}
    if not data.get("summary"):
        return _json_error("summary is required")
    item = DischargeSummary(admission_id=admission.id, summary=data["summary"], final_diagnosis=data.get("final_diagnosis"),
                            treatment_provided=data.get("treatment_provided"), condition_at_discharge=data.get("condition_at_discharge"),
                            discharge_medications=data.get("discharge_medications"), dietary_instructions=data.get("dietary_instructions"),
                            activity_restrictions=data.get("activity_restrictions"), follow_up_instructions=data.get("follow_up_instructions"))
    db.session.add(item)
    db.session.commit()
    return jsonify({"discharge_summary_id": item.id}), 201


@auth_bp.get("/documents/<int:document_id>/download")
@login_required
def download_medical_document(document_id):
    document = MedicalDocument.query.get_or_404(document_id)
    patient = PatientProfile.query.get(document.patient_id)
    allowed = False
    if current_user.role == "patient":
        allowed = bool(current_user.patient_profile and current_user.patient_profile.id == patient.id)
    elif current_user.role == "doctor":
        _, grant = _active_grant(patient.patient_id, current_user.doctor_profile.id)
        allowed = bool(grant)
    if not allowed:
        return _json_error("Access denied", 403)
    folder = Path(os.environ.get("PRIVATE_UPLOAD_DIR", "private_uploads")).resolve()
    target = (folder / document.stored_name).resolve()
    if target.parent != folder or not target.is_file():
        return _json_error("Document is unavailable", 404)
    return send_file(target, mimetype=document.mime_type, as_attachment=True,
                     download_name=document.original_name)


@auth_bp.get("/admissions/<int:admission_id>/discharge.pdf")
@login_required
def discharge_pdf(admission_id):
    admission = HospitalAdmission.query.get_or_404(admission_id)
    patient = PatientProfile.query.get(admission.patient_id)
    allowed = bool(current_user.role == "patient" and current_user.patient_profile and
                   current_user.patient_profile.id == patient.id)
    if current_user.role == "doctor":
        _, grant = _active_grant(patient.patient_id, current_user.doctor_profile.id)
        allowed = bool(grant)
    if not allowed:
        return _json_error("Access denied", 403)
    summary = DischargeSummary.query.filter_by(admission_id=admission.id).first_or_404()
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=letter)
    pdf.setTitle(f"Discharge summary {admission.id}")
    pdf.drawString(72, 750, "Hospital Discharge Summary")
    pdf.drawString(72, 730, f"Admission ID: {admission.id}")
    y = 695
    fields = [("Final diagnosis", summary.final_diagnosis), ("Summary", summary.summary),
              ("Treatment provided", summary.treatment_provided), ("Condition at discharge", summary.condition_at_discharge),
              ("Discharge medications", summary.discharge_medications), ("Dietary instructions", summary.dietary_instructions),
              ("Activity restrictions", summary.activity_restrictions), ("Follow-up instructions", summary.follow_up_instructions)]
    for label, value in fields:
        if value:
            pdf.drawString(72, y, f"{label}: {str(value)[:110]}")
            y -= 20
    pdf.save()
    buffer.seek(0)
    return send_file(buffer, mimetype="application/pdf", as_attachment=True,
                     download_name=f"discharge-{admission.id}.pdf")


@auth_bp.get("/patients/<patient_id>/allergies")
@login_required
def patient_allergies(patient_id):
    if current_user.role == "patient":
        if not current_user.patient_profile or current_user.patient_profile.patient_id != patient_id.upper():
            return _json_error("Access denied", 403)
    elif current_user.role == "doctor":
        patient, grant = _active_grant(patient_id, current_user.doctor_profile.id)
        if not patient or not grant:
            return _json_error("Active patient consent is required", 403)
    else:
        return _json_error("Clinical access required", 403)
    patient = PatientProfile.query.filter_by(patient_id=patient_id.upper()).first_or_404()
    return jsonify({"allergies": [{"allergen": x.allergen, "type": x.allergy_type,
                                   "severity": x.severity, "reaction": x.reaction}
                                  for x in PatientAllergy.query.filter_by(patient_id=patient.id).all()]})


@auth_bp.post("/access-requests/<int:request_id>/approve")
@login_required
def approve_access(request_id):
    if current_user.role != "patient" or not current_user.patient_profile:
        return _json_error("Patient access required", 403)
    csrf_error = _require_csrf()
    if csrf_error:
        return csrf_error
    item = PatientAccessRequest.query.filter_by(id=request_id, patient_id=current_user.patient_profile.id,
                                                status="pending").first_or_404()
    data = request.get_json(silent=True) or {}
    days = min(max(int(data.get("days", 7)), 1), 30)
    item.status = "approved"
    grant = PatientAccessGrant(request_id=item.id, patient_id=item.patient_id, doctor_id=item.doctor_id,
                               hospital_id=item.hospital_id, expires_at=datetime.utcnow() + timedelta(days=days))
    db.session.add(grant)
    db.session.commit()
    return jsonify({"grant_id": grant.id, "expires_at": grant.expires_at.isoformat()})


@auth_bp.post("/access-requests/<int:request_id>/reject")
@login_required
def reject_access(request_id):
    if current_user.role != "patient" or not current_user.patient_profile:
        return _json_error("Patient access required", 403)
    csrf_error = _require_csrf()
    if csrf_error:
        return csrf_error
    item = PatientAccessRequest.query.filter_by(id=request_id, patient_id=current_user.patient_profile.id,
                                                status="pending").first_or_404()
    item.status = "rejected"
    db.session.commit()
    return jsonify({"status": "rejected"})
