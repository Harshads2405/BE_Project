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
    mobile = db.Column(db.String(30))
    profile_photo = db.Column(db.String(255))
    registration_number = db.Column(db.String(100), nullable=False)
    medical_council = db.Column(db.String(200))
    qualification = db.Column(db.String(200))
    specialization = db.Column(db.String(200))
    years_experience = db.Column(db.Integer)
    department = db.Column(db.String(150))
    verification_status = db.Column(db.String(20), nullable=False, default="pending")
    user = db.relationship("User", back_populates="doctor_profile")


class Hospital(db.Model):
    __tablename__ = "hospitals"
    id = db.Column(db.Integer, primary_key=True)
    hospital_id = db.Column(db.String(24), unique=True, nullable=False, index=True)
    name = db.Column(db.String(255), nullable=False)
    registration_number = db.Column(db.String(100), unique=True, nullable=False)
    hospital_type = db.Column(db.String(100))
    address = db.Column(db.Text)
    city = db.Column(db.String(100))
    state = db.Column(db.String(100))
    postal_code = db.Column(db.String(20))
    contact_number = db.Column(db.String(30))
    email = db.Column(db.String(255))
    website = db.Column(db.String(255))
    departments = db.Column(db.JSON)
    verification_status = db.Column(db.String(20), nullable=False, default="pending")
    active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)


class DoctorHospitalAffiliation(db.Model):
    __tablename__ = "doctor_hospital_affiliations"
    id = db.Column(db.Integer, primary_key=True)
    doctor_id = db.Column(db.Integer, db.ForeignKey("doctor_profiles.id"), nullable=False)
    hospital_id = db.Column(db.Integer, db.ForeignKey("hospitals.id"), nullable=False)
    department = db.Column(db.String(150))
    active = db.Column(db.Boolean, nullable=False, default=True)
    __table_args__ = (db.UniqueConstraint("doctor_id", "hospital_id"),)


class PatientAccessRequest(db.Model):
    __tablename__ = "patient_access_requests"
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("patient_profiles.id"), nullable=False, index=True)
    doctor_id = db.Column(db.Integer, db.ForeignKey("doctor_profiles.id"), nullable=False, index=True)
    hospital_id = db.Column(db.Integer, db.ForeignKey("hospitals.id"), nullable=False)
    purpose = db.Column(db.String(255), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="pending")
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)


class PatientAccessGrant(db.Model):
    __tablename__ = "patient_access_grants"
    id = db.Column(db.Integer, primary_key=True)
    request_id = db.Column(db.Integer, db.ForeignKey("patient_access_requests.id"), nullable=False, unique=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("patient_profiles.id"), nullable=False, index=True)
    doctor_id = db.Column(db.Integer, db.ForeignKey("doctor_profiles.id"), nullable=False, index=True)
    hospital_id = db.Column(db.Integer, db.ForeignKey("hospitals.id"), nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)
    revoked_at = db.Column(db.DateTime, nullable=True)


class MedicalEncounter(db.Model):
    __tablename__ = "medical_encounters"
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("patient_profiles.id"), nullable=False, index=True)
    doctor_id = db.Column(db.Integer, db.ForeignKey("doctor_profiles.id"), nullable=False)
    hospital_id = db.Column(db.Integer, db.ForeignKey("hospitals.id"), nullable=False)
    encounter_type = db.Column(db.String(30), nullable=False)
    encounter_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False, index=True)
    department = db.Column(db.String(150))
    chief_complaint = db.Column(db.Text)
    reason_for_visit = db.Column(db.Text)
    status = db.Column(db.String(20), nullable=False, default="draft")
    finalized_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)


class EncounterSymptom(db.Model):
    __tablename__ = "encounter_symptoms"
    id = db.Column(db.Integer, primary_key=True)
    encounter_id = db.Column(db.Integer, db.ForeignKey("medical_encounters.id"), nullable=False)
    name = db.Column(db.String(200), nullable=False)
    duration = db.Column(db.String(100))
    severity = db.Column(db.String(30))
    onset_date = db.Column(db.Date)
    notes = db.Column(db.Text)


class VitalSign(db.Model):
    __tablename__ = "vital_signs"
    id = db.Column(db.Integer, primary_key=True)
    encounter_id = db.Column(db.Integer, db.ForeignKey("medical_encounters.id"), nullable=False)
    temperature_c = db.Column(db.Numeric(5, 2))
    systolic_bp = db.Column(db.Integer)
    diastolic_bp = db.Column(db.Integer)
    heart_rate = db.Column(db.Integer)
    respiratory_rate = db.Column(db.Integer)
    oxygen_saturation = db.Column(db.Numeric(5, 2))
    weight_kg = db.Column(db.Numeric(6, 2))
    height_cm = db.Column(db.Numeric(6, 2))
    blood_glucose = db.Column(db.Numeric(8, 2))
    measured_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)


class MedicalExamination(db.Model):
    __tablename__ = "medical_examinations"
    id = db.Column(db.Integer, primary_key=True)
    encounter_id = db.Column(db.Integer, db.ForeignKey("medical_encounters.id"), nullable=False)
    general_examination = db.Column(db.Text)
    physical_findings = db.Column(db.Text)
    clinical_observations = db.Column(db.Text)
    allergies = db.Column(db.Text)
    existing_conditions = db.Column(db.Text)


class Diagnosis(db.Model):
    __tablename__ = "diagnoses"
    id = db.Column(db.Integer, primary_key=True)
    encounter_id = db.Column(db.Integer, db.ForeignKey("medical_encounters.id"), nullable=False)
    condition_name = db.Column(db.String(255), nullable=False)
    diagnosis_type = db.Column(db.String(20), nullable=False, default="provisional")
    icd10_code = db.Column(db.String(20))
    severity = db.Column(db.String(30))
    notes = db.Column(db.Text)


class TreatmentRecord(db.Model):
    __tablename__ = "treatment_records"
    id = db.Column(db.Integer, primary_key=True)
    encounter_id = db.Column(db.Integer, db.ForeignKey("medical_encounters.id"), nullable=False)
    treatment_plan = db.Column(db.Text, nullable=False)
    procedures = db.Column(db.Text)
    instructions = db.Column(db.Text)
    start_date = db.Column(db.Date)
    end_date = db.Column(db.Date)


class PatientAllergy(db.Model):
    __tablename__ = "patient_allergies"
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("patient_profiles.id"), nullable=False, index=True)
    allergen = db.Column(db.String(255), nullable=False)
    allergy_type = db.Column(db.String(30), nullable=False)
    severity = db.Column(db.String(30))
    reaction = db.Column(db.Text)


class ChronicCondition(db.Model):
    __tablename__ = "chronic_conditions"
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("patient_profiles.id"), nullable=False, index=True)
    condition_name = db.Column(db.String(255), nullable=False)
    diagnosed_date = db.Column(db.Date)
    notes = db.Column(db.Text)


class RecordRevision(db.Model):
    __tablename__ = "record_revisions"
    id = db.Column(db.Integer, primary_key=True)
    encounter_id = db.Column(db.Integer, db.ForeignKey("medical_encounters.id"), nullable=False, index=True)
    author_doctor_id = db.Column(db.Integer, db.ForeignKey("doctor_profiles.id"), nullable=False)
    reason = db.Column(db.Text, nullable=False)
    changes = db.Column(db.JSON, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)


class Prescription(db.Model):
    __tablename__ = "prescriptions"
    id = db.Column(db.Integer, primary_key=True)
    prescription_id = db.Column(db.String(30), unique=True, nullable=False, index=True)
    encounter_id = db.Column(db.Integer, db.ForeignKey("medical_encounters.id"), nullable=False)
    patient_id = db.Column(db.Integer, db.ForeignKey("patient_profiles.id"), nullable=False, index=True)
    doctor_id = db.Column(db.Integer, db.ForeignKey("doctor_profiles.id"), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="draft")
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    finalized_at = db.Column(db.DateTime)


class PrescriptionItem(db.Model):
    __tablename__ = "prescription_items"
    id = db.Column(db.Integer, primary_key=True)
    prescription_id = db.Column(db.Integer, db.ForeignKey("prescriptions.id"), nullable=False)
    medicine_name = db.Column(db.String(255), nullable=False)
    generic_name = db.Column(db.String(255))
    brand_name = db.Column(db.String(255))
    medicine_type = db.Column(db.String(50))
    strength = db.Column(db.String(100))
    dosage = db.Column(db.String(100))
    dosage_unit = db.Column(db.String(50))
    route = db.Column(db.String(50))
    frequency = db.Column(db.String(100))
    duration = db.Column(db.String(100))
    instructions = db.Column(db.Text)
    timing = db.Column(db.String(100))
    start_date = db.Column(db.Date)
    end_date = db.Column(db.Date)
    total_quantity = db.Column(db.String(100))
    before_after_food = db.Column(db.String(30))
    reason_for_prescribing = db.Column(db.Text)
    status = db.Column(db.String(20), nullable=False, default="prescribed")


class LaboratoryTest(db.Model):
    __tablename__ = "laboratory_tests"
    id = db.Column(db.Integer, primary_key=True)
    encounter_id = db.Column(db.Integer, db.ForeignKey("medical_encounters.id"), nullable=False)
    test_name = db.Column(db.String(255), nullable=False)
    category = db.Column(db.String(100))
    ordered_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    performed_at = db.Column(db.DateTime)
    result = db.Column(db.Text)
    unit = db.Column(db.String(50))
    reference_range = db.Column(db.String(100))
    result_status = db.Column(db.String(30))
    laboratory_name = db.Column(db.String(255))
    interpretation = db.Column(db.Text)


class MedicalDocument(db.Model):
    __tablename__ = "medical_documents"
    id = db.Column(db.Integer, primary_key=True)
    encounter_id = db.Column(db.Integer, db.ForeignKey("medical_encounters.id"), nullable=False)
    patient_id = db.Column(db.Integer, db.ForeignKey("patient_profiles.id"), nullable=False, index=True)
    original_name = db.Column(db.String(255), nullable=False)
    stored_name = db.Column(db.String(255), unique=True, nullable=False)
    mime_type = db.Column(db.String(100), nullable=False)
    size_bytes = db.Column(db.Integer, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)


class HospitalAdmission(db.Model):
    __tablename__ = "hospital_admissions"
    id = db.Column(db.Integer, primary_key=True)
    encounter_id = db.Column(db.Integer, db.ForeignKey("medical_encounters.id"), nullable=False, unique=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("patient_profiles.id"), nullable=False, index=True)
    hospital_id = db.Column(db.Integer, db.ForeignKey("hospitals.id"), nullable=False)
    admitted_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    reason = db.Column(db.Text)
    ward = db.Column(db.String(100))
    room_number = db.Column(db.String(50))
    bed_number = db.Column(db.String(50))
    admission_diagnosis = db.Column(db.Text)
    condition_at_admission = db.Column(db.Text)


class DischargeSummary(db.Model):
    __tablename__ = "discharge_summaries"
    id = db.Column(db.Integer, primary_key=True)
    admission_id = db.Column(db.Integer, db.ForeignKey("hospital_admissions.id"), nullable=False, unique=True)
    discharged_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    follow_up_date = db.Column(db.Date)
    final_diagnosis = db.Column(db.Text)
    summary = db.Column(db.Text, nullable=False)
    treatment_provided = db.Column(db.Text)
    condition_at_discharge = db.Column(db.Text)
    discharge_medications = db.Column(db.Text)
    dietary_instructions = db.Column(db.Text)
    activity_restrictions = db.Column(db.Text)
    follow_up_instructions = db.Column(db.Text)


class FollowUpAppointment(db.Model):
    __tablename__ = "follow_up_appointments"
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("patient_profiles.id"), nullable=False, index=True)
    doctor_id = db.Column(db.Integer, db.ForeignKey("doctor_profiles.id"), nullable=False)
    hospital_id = db.Column(db.Integer, db.ForeignKey("hospitals.id"), nullable=False)
    encounter_id = db.Column(db.Integer, db.ForeignKey("medical_encounters.id"), nullable=True)
    scheduled_at = db.Column(db.DateTime, nullable=False)
    reason = db.Column(db.Text)
    status = db.Column(db.String(20), nullable=False, default="scheduled")
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)


class AIAssessment(db.Model):
    __tablename__ = "ai_assessments"
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("patient_profiles.id"), nullable=True, index=True)
    requested_by_user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    symptoms = db.Column(db.JSON, nullable=False)
    possible_conditions = db.Column(db.JSON, nullable=False)
    model_version = db.Column(db.String(100), nullable=False)
    urgent_guidance = db.Column(db.Text)
    review_status = db.Column(db.String(20), nullable=False, default="unreviewed")
    reviewed_by_user_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    reviewed_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)


class AuditLog(db.Model):
    __tablename__ = "audit_logs"
    id = db.Column(db.Integer, primary_key=True)
    actor_user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True, index=True)
    action = db.Column(db.String(100), nullable=False, index=True)
    resource_type = db.Column(db.String(100), nullable=False)
    resource_id = db.Column(db.String(100))
    ip_address = db.Column(db.String(64))
    metadata_json = db.Column(db.JSON)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False, index=True)

