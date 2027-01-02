import os

os.environ["DATABASE_URL"] = "sqlite://"
os.environ["SECRET_KEY"] = "test-secret"

import pytest

from main import app, db
from auth_routes import limiter


@pytest.fixture()
def client():
    app.config.update(TESTING=True, WTF_CSRF_ENABLED=False, RATELIMIT_ENABLED=False)
    limiter.enabled = False
    with app.app_context():
        db.drop_all()
        db.create_all()
    with app.test_client() as test_client:
        yield test_client
    with app.app_context():
        db.drop_all()


def test_patient_registration_and_patient_id_login(client):
    response = client.post("/api/auth/register/patient", json={
        "full_name": "Synthetic Patient",
        "email": "patient@example.test",
        "password": "long-test-password",
    })
    assert response.status_code == 201
    patient_id = response.json["patient_id"]
    response = client.post("/api/auth/login", json={
        "identifier": patient_id,
        "password": "long-test-password",
    })
    assert response.status_code == 200
    assert response.json["role"] == "patient"


def test_invalid_login_is_rejected(client):
    response = client.post("/api/auth/login", json={
        "identifier": "missing@example.test",
        "password": "wrong-password",
    })
    assert response.status_code == 401


def test_logout_requires_csrf(client):
    client.post("/api/auth/register/patient", json={
        "full_name": "Synthetic Patient",
        "email": "logout@example.test",
        "password": "long-test-password",
    })
    client.post("/api/auth/login", json={
        "identifier": "logout@example.test",
        "password": "long-test-password",
    })
    response = client.post("/api/auth/logout")
    assert response.status_code == 403


def test_patient_cannot_open_admin_dashboard(client):
    client.post("/api/auth/register/patient", json={"full_name": "Synthetic Patient", "email": "patient-admin-test@example.test", "password": "long-test-password"})
    client.post("/api/auth/login", json={"identifier": "patient-admin-test@example.test", "password": "long-test-password"})
    assert client.get("/api/auth/admin/dashboard").status_code == 403


def test_patient_cannot_read_another_patient_history(client):
    first = client.post("/api/auth/register/patient", json={"full_name": "First", "email": "first@example.test", "password": "long-test-password"}).json["patient_id"]
    client.post("/api/auth/logout")
    second = client.post("/api/auth/register/patient", json={"full_name": "Second", "email": "second@example.test", "password": "long-test-password"}).json["patient_id"]
    client.post("/api/auth/login", json={"identifier": second, "password": "long-test-password"})
    assert client.get(f"/api/auth/patients/{first}/history").status_code == 403


def test_ai_assessment_is_stored_as_non_diagnostic_support(client):
    registration = client.post("/api/auth/register/patient", json={"full_name": "AI Patient", "email": "ai@example.test", "password": "long-test-password"})
    client.post("/api/auth/login", json={"identifier": registration.json["patient_id"], "password": "long-test-password"})
    response = client.post("/api/ai/assessments", json={"symptoms": ["headache", "nausea"]})
    assert response.status_code == 201
    assert "not a confirmed diagnosis" in response.json["disclaimer"]
    assert len(response.json["possible_conditions"]) == 3


def test_ai_assessment_rejects_unknown_symptoms(client):
    client.post("/api/auth/register/patient", json={"full_name": "AI Patient", "email": "ai-unknown@example.test", "password": "long-test-password"})
    client.post("/api/auth/login", json={"identifier": "ai-unknown@example.test", "password": "long-test-password"})
    response = client.post("/api/ai/assessments", json={"symptoms": ["made_up_symptom"]})
    assert response.status_code == 400


def test_web_login_pages_and_patient_assessment_history(client):
    assert client.get("/login").status_code == 200
    assert client.get("/register").status_code == 200
    registration = client.post("/api/auth/register/patient", json={
        "full_name": "Web Patient", "email": "web-patient@example.test", "password": "long-test-password"
    })
    client.post("/api/auth/login", json={"identifier": registration.json["patient_id"], "password": "long-test-password"})
    response = client.post("/predict", data={"symptoms": "headache,nausea"})
    assert response.status_code == 200
    assert b"Saved to your patient record" in response.data
    saved = client.get("/api/ai/assessments")
    assert saved.status_code == 200
    assert len(saved.json["assessments"]) == 1
    assert b"Saved AI symptom assessments" in client.get("/dashboard/patient").data
