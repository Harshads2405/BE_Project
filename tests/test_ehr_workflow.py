import os

os.environ["DATABASE_URL"] = "sqlite://"
os.environ["SECRET_KEY"] = "test-secret"

import pytest

from auth_routes import limiter
from ehr_models import db, User
from main import app


@pytest.fixture()
def client():
    app.config.update(TESTING=True, WTF_CSRF_ENABLED=False, RATELIMIT_ENABLED=False)
    limiter.enabled = False
    with app.app_context():
        db.drop_all()
        db.create_all()
        admin = User(email="admin@example.test", role="admin")
        admin.set_password("long-admin-password")
        db.session.add(admin)
        db.session.commit()
    with app.test_client() as test_client:
        yield test_client
    with app.app_context():
        db.drop_all()


def csrf(client):
    response = client.get("/api/auth/csrf")
    return {"X-CSRF-Token": response.json["csrf_token"]}


def login(client, identifier, password):
    response = client.post("/api/auth/login", json={"identifier": identifier, "password": password})
    assert response.status_code == 200, response.text


def logout(client):
    response = client.post("/api/auth/logout", headers=csrf(client))
    assert response.status_code == 200, response.text


def create_verified_hospital(client, suffix):
    login(client, "admin@example.test", "long-admin-password")
    response = client.post("/api/auth/admin/hospitals", json={
        "name": f"Synthetic Hospital {suffix}", "registration_number": f"REG-{suffix}",
        "city": "Pune", "state": "Maharashtra", "hospital_type": "general",
    }, headers=csrf(client))
    assert response.status_code == 201, response.text
    hospital_id = response.json["hospital_id"]
    response = client.post(f"/api/auth/admin/hospitals/{hospital_id}/verify", headers=csrf(client))
    assert response.status_code == 200, response.text
    logout(client)
    return hospital_id


def register_doctor(client, email, hospital_id):
    response = client.post("/api/auth/register/doctor", json={
        "full_name": f"Dr. {email.split('@')[0]}", "email": email,
        "password": "long-doctor-password", "registration_number": f"MED-{email.split('@')[0]}",
        "specialization": "General Medicine", "qualification": "MBBS",
    })
    assert response.status_code == 201, response.text
    doctor_id = response.json["doctor_id"]
    login(client, "admin@example.test", "long-admin-password")
    # The endpoint takes the internal profile ID; fetch it from the admin list.
    doctors = client.get("/api/auth/admin/doctors").json["doctors"]
    internal_id = next(x["id"] for x in doctors if x["doctor_id"] == doctor_id)
    response = client.post(f"/api/auth/admin/doctors/{internal_id}/verify", headers=csrf(client))
    assert response.status_code == 200, response.text
    logout(client)
    login(client, email, "long-doctor-password")
    response = client.post(f"/api/auth/doctor/hospitals/{hospital_id}",
                           json={"department": "Outpatient"}, headers=csrf(client))
    assert response.status_code == 201, response.text
    logout(client)
    return doctor_id


def test_complete_cross_hospital_patient_workflow(client):
    hospital_a = create_verified_hospital(client, "A")
    hospital_b = create_verified_hospital(client, "B")
    doctor_a = register_doctor(client, "doctor.a@example.test", hospital_a)
    doctor_b = register_doctor(client, "doctor.b@example.test", hospital_b)

    response = client.post("/api/auth/register/patient", json={
        "full_name": "Synthetic Patient", "email": "patient.workflow@example.test",
        "password": "long-patient-password", "date_of_birth": "1995-05-10",
        "height_cm": 170, "weight_kg": 70, "emergency_contact_name": "Synthetic Contact",
    })
    assert response.status_code == 201, response.text
    patient_id = response.json["patient_id"]

    # Doctor A can find only a minimal patient record before consent.
    login(client, "doctor.a@example.test", "long-doctor-password")
    response = client.get(f"/api/auth/doctor/patients/search?patient_id={patient_id}")
    assert response.status_code == 200
    assert response.json["access_granted"] is False
    response = client.post("/api/auth/access-requests", json={
        "patient_id": patient_id, "hospital_id": hospital_a, "purpose": "Initial consultation",
    }, headers=csrf(client))
    assert response.status_code == 201, response.text
    request_id = response.json["request_id"]
    logout(client)

    # Patient approves the request for a bounded period.
    login(client, patient_id, "long-patient-password")
    response = client.post(f"/api/auth/access-requests/{request_id}/approve",
                           json={"days": 7}, headers=csrf(client))
    assert response.status_code == 200, response.text
    logout(client)

    # Doctor A creates, finalizes, and augments a clinical encounter.
    login(client, "doctor.a@example.test", "long-doctor-password")
    response = client.post("/api/auth/encounters", json={
        "patient_id": patient_id, "hospital_id": hospital_a, "encounter_type": "OPD",
        "department": "Outpatient", "chief_complaint": "Fever and fatigue",
        "symptoms": [{"name": "high_fever", "duration": "2 days", "severity": "moderate"}],
        "vitals": {"temperature_c": 38.5, "heart_rate": 92, "oxygen_saturation": 98},
        "diagnoses": [{"condition_name": "Viral fever", "diagnosis_type": "provisional"}],
        "treatment": {"treatment_plan": "Hydration and clinical follow-up"},
    }, headers=csrf(client))
    assert response.status_code == 201, response.text
    encounter_id = response.json["encounter_id"]
    response = client.get(f"/api/auth/encounters/{encounter_id}")
    assert response.status_code == 200
    assert response.json["hospital_id"] == hospital_a
    response = client.post(f"/api/auth/encounters/{encounter_id}/laboratory-tests", json={
        "test_name": "CBC", "category": "blood", "result": "Normal", "result_status": "final",
    }, headers=csrf(client))
    assert response.status_code == 201, response.text
    response = client.post(f"/api/auth/encounters/{encounter_id}/prescriptions", json={
        "items": [{"medicine_name": "Example medicine", "generic_name": "Example generic",
                    "medicine_type": "tablet", "dosage": "1", "dosage_unit": "tablet",
                    "frequency": "once daily", "duration": "5 days", "before_after_food": "after"}],
    }, headers=csrf(client))
    assert response.status_code == 201, response.text
    prescription_id = response.json["prescription_id"]
    response = client.post(f"/api/auth/prescriptions/{prescription_id}/finalize", headers=csrf(client))
    assert response.status_code == 200
    assert client.get(f"/api/auth/prescriptions/{prescription_id}/pdf").status_code == 200
    response = client.post(f"/api/auth/encounters/{encounter_id}/finalize", headers=csrf(client))
    assert response.status_code == 200, response.text
    logout(client)

    # Doctor B from another hospital must receive separate consent before viewing history.
    login(client, "doctor.b@example.test", "long-doctor-password")
    assert client.get(f"/api/auth/patients/{patient_id}/history").status_code == 403
    response = client.post("/api/auth/access-requests", json={
        "patient_id": patient_id, "hospital_id": hospital_b, "purpose": "Second consultation",
    }, headers=csrf(client))
    assert response.status_code == 201
    request_b = response.json["request_id"]
    logout(client)
    login(client, patient_id, "long-patient-password")
    assert client.post(f"/api/auth/access-requests/{request_b}/approve", json={"days": 7},
                       headers=csrf(client)).status_code == 200
    profile = client.get("/api/auth/patients/me").json
    assert profile["age"] is not None and profile["bmi"] is not None
    logout(client)
    login(client, "doctor.b@example.test", "long-doctor-password")
    response = client.get(f"/api/auth/patients/{patient_id}/history")
    assert response.status_code == 200
    assert response.json["pagination"]["total"] == 1
    logout(client)

    # The patient can see the same longitudinal record and prescription.
    login(client, patient_id, "long-patient-password")
    response = client.get(f"/api/auth/patients/{patient_id}/history")
    assert response.status_code == 200
    assert response.json["encounters"][0]["hospital_id"] == hospital_a
    assert client.get(f"/api/auth/patients/{patient_id}/prescriptions").status_code == 200


def test_finalized_encounter_cannot_be_silently_modified(client):
    hospital = create_verified_hospital(client, "IMMUTABLE")
    register_doctor(client, "doctor.immutable@example.test", hospital)
    patient = client.post("/api/auth/register/patient", json={
        "full_name": "Immutable Patient", "email": "immutable@example.test",
        "password": "long-patient-password",
    }).json["patient_id"]
    login(client, "doctor.immutable@example.test", "long-doctor-password")
    request_id = client.post("/api/auth/access-requests", json={"patient_id": patient, "hospital_id": hospital},
                             headers=csrf(client)).json["request_id"]
    logout(client)
    login(client, patient, "long-patient-password")
    client.post(f"/api/auth/access-requests/{request_id}/approve", json={"days": 7}, headers=csrf(client))
    logout(client)
    login(client, "doctor.immutable@example.test", "long-doctor-password")
    encounter = client.post("/api/auth/encounters", json={"patient_id": patient, "hospital_id": hospital,
                                                          "encounter_type": "OPD"}, headers=csrf(client)).json["encounter_id"]
    client.post(f"/api/auth/encounters/{encounter}/finalize", headers=csrf(client))
    response = client.patch(f"/api/auth/encounters/{encounter}", json={"chief_complaint": "changed"}, headers=csrf(client))
    assert response.status_code == 409
