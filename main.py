#Importing Required Libraries

import os
from datetime import datetime, timedelta
from flask import Flask, request, render_template, jsonify, g, redirect, url_for
from flask_login import LoginManager
from flask_login import current_user, login_required
from flask_migrate import Migrate
from sqlalchemy import text
import numpy as np
import pandas as pd
import pickle
from auth_routes import auth_bp, limiter, _active_grant
from ehr_models import db, User, PatientProfile, AIAssessment, AuditLog


# Initializing the Flask Application
app = Flask(__name__)
if os.environ.get("VERCEL"):
    # Vercel's deployment filesystem is read-only; only /tmp is writable.
    app.instance_path = "/tmp/instance"
app_env = os.environ.get("APP_ENV", "development")
secret_key = os.environ.get("SECRET_KEY")
if app_env == "production" and not secret_key:
    raise RuntimeError("SECRET_KEY must be set when APP_ENV=production")
app.config.update(
    SECRET_KEY=secret_key or "dev-only-change-this-secret",
    SQLALCHEMY_DATABASE_URI=os.environ.get("DATABASE_URL", "sqlite:///healthcare.db"),
    SQLALCHEMY_TRACK_MODIFICATIONS=False,
    PERMANENT_SESSION_LIFETIME=timedelta(minutes=30),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE", "0") == "1",
)
db.init_app(app)
migrate = Migrate(app, db)
limiter.init_app(app)
login_manager = LoginManager(app)


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


app.register_blueprint(auth_bp)


@app.after_request
def security_and_audit_headers(response):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault("Content-Security-Policy", "default-src 'self' https://cdn.jsdelivr.net; img-src 'self' data:; script-src 'self' https://cdn.jsdelivr.net 'unsafe-inline'; style-src 'self' https://cdn.jsdelivr.net 'unsafe-inline'")
    if request.path.startswith("/api/") and request.method in {"POST", "PATCH", "PUT", "DELETE"} and request.endpoint not in {"login", "register_patient", "register_doctor"}:
        actor_id = getattr(g, "audit_actor_id", None)
        if actor_id:
            db.session.add(AuditLog(actor_user_id=actor_id, action="api_mutation", resource_type="endpoint",
                                    resource_id=request.endpoint, ip_address=request.remote_addr,
                                    metadata_json={"method": request.method, "status": response.status_code}))
            db.session.commit()
    return response


@app.before_request
def capture_audit_actor():
    g.audit_actor_id = current_user.id if current_user.is_authenticated else None


# Loading Datasets

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sym_des = pd.read_csv(os.path.join(BASE_DIR, "datasets", "symtoms_df.csv"))
precautions = pd.read_csv(os.path.join(BASE_DIR, "datasets", "precautions_df.csv"))
workout = pd.read_csv(os.path.join(BASE_DIR, "datasets", "workout_df.csv"))
description = pd.read_csv(os.path.join(BASE_DIR, "datasets", "description.csv"))
medications = pd.read_csv(os.path.join(BASE_DIR, "datasets", "medications.csv"))
diets = pd.read_csv(os.path.join(BASE_DIR, "datasets", "diets.csv"))


MIN_SYMPTOMS = 2
MIN_PREDICTION_PROBABILITY = 0.55
MIN_PROBABILITY_MARGIN = 0.10
EMERGENCY_SYMPTOMS = {
    'weakness_of_one_body_side', 'slurred_speech', 'coma', 'chest_pain',
    'breathlessness', 'stomach_bleeding', 'blood_in_sputum',
    'acute_liver_failure'
}


#==============Helper Function – Retrieving Disease Information # Helper Function – Retrieving Disease Information
#==========================helper funtions================
def helper(dis):          
    desc = description[description['Disease'] == dis]['Description']
    desc = " ".join([w for w in desc])

    pre = precautions[precautions['Disease'] == dis][['Precaution_1', 'Precaution_2', 'Precaution_3', 'Precaution_4']]
    pre = [col for col in pre.values]

    med = medications[medications['Disease'] == dis]['Medication']
    med = [med for med in med.values]

    die = diets[diets['Disease'] == dis]['Diet']
    die = [die for die in die.values]

    wrkout = workout[workout['disease'] == dis] ['workout']


    return desc,pre,med,die,wrkout

#Symptoms & Disease Mapping

symptoms_dict = {'itching': 0, 'skin_rash': 1, 'nodal_skin_eruptions': 2, 'continuous_sneezing': 3, 'shivering': 4, 'chills': 5, 'joint_pain': 6, 'stomach_pain': 7, 'acidity': 8, 'ulcers_on_tongue': 9, 'muscle_wasting': 10, 'vomiting': 11, 'burning_micturition': 12, 'spotting_ urination': 13, 'fatigue': 14, 'weight_gain': 15, 'anxiety': 16, 'cold_hands_and_feets': 17, 'mood_swings': 18, 'weight_loss': 19, 'restlessness': 20, 'lethargy': 21, 'patches_in_throat': 22, 'irregular_sugar_level': 23, 'cough': 24, 'high_fever': 25, 'sunken_eyes': 26, 'breathlessness': 27, 'sweating': 28, 'dehydration': 29, 'indigestion': 30, 'headache': 31, 'yellowish_skin': 32, 'dark_urine': 33, 'nausea': 34, 'loss_of_appetite': 35, 'pain_behind_the_eyes': 36, 'back_pain': 37, 'constipation': 38, 'abdominal_pain': 39, 'diarrhoea': 40, 'mild_fever': 41, 'yellow_urine': 42, 'yellowing_of_eyes': 43, 'acute_liver_failure': 44, 'fluid_overload': 45, 'swelling_of_stomach': 46, 'swelled_lymph_nodes': 47, 'malaise': 48, 'blurred_and_distorted_vision': 49, 'phlegm': 50, 'throat_irritation': 51, 'redness_of_eyes': 52, 'sinus_pressure': 53, 'runny_nose': 54, 'congestion': 55, 'chest_pain': 56, 'weakness_in_limbs': 57, 'fast_heart_rate': 58, 'pain_during_bowel_movements': 59, 'pain_in_anal_region': 60, 'bloody_stool': 61, 'irritation_in_anus': 62, 'neck_pain': 63, 'dizziness': 64, 'cramps': 65, 'bruising': 66, 'obesity': 67, 'swollen_legs': 68, 'swollen_blood_vessels': 69, 'puffy_face_and_eyes': 70, 'enlarged_thyroid': 71, 'brittle_nails': 72, 'swollen_extremeties': 73, 'excessive_hunger': 74, 'extra_marital_contacts': 75, 'drying_and_tingling_lips': 76, 'slurred_speech': 77, 'knee_pain': 78, 'hip_joint_pain': 79, 'muscle_weakness': 80, 'stiff_neck': 81, 'swelling_joints': 82, 'movement_stiffness': 83, 'spinning_movements': 84, 'loss_of_balance': 85, 'unsteadiness': 86, 'weakness_of_one_body_side': 87, 'loss_of_smell': 88, 'bladder_discomfort': 89, 'foul_smell_of urine': 90, 'continuous_feel_of_urine': 91, 'passage_of_gases': 92, 'internal_itching': 93, 'toxic_look_(typhos)': 94, 'depression': 95, 'irritability': 96, 'muscle_pain': 97, 'altered_sensorium': 98, 'red_spots_over_body': 99, 'belly_pain': 100, 'abnormal_menstruation': 101, 'dischromic _patches': 102, 'watering_from_eyes': 103, 'increased_appetite': 104, 'polyuria': 105, 'family_history': 106, 'mucoid_sputum': 107, 'rusty_sputum': 108, 'lack_of_concentration': 109, 'visual_disturbances': 110, 'receiving_blood_transfusion': 111, 'receiving_unsterile_injections': 112, 'coma': 113, 'stomach_bleeding': 114, 'distention_of_abdomen': 115, 'history_of_alcohol_consumption': 116, 'fluid_overload.1': 117, 'blood_in_sputum': 118, 'prominent_veins_on_calf': 119, 'palpitations': 120, 'painful_walking': 121, 'pus_filled_pimples': 122, 'blackheads': 123, 'scurring': 124, 'skin_peeling': 125, 'silver_like_dusting': 126, 'small_dents_in_nails': 127, 'inflammatory_nails': 128, 'blister': 129, 'red_sore_around_nose': 130, 'yellow_crust_ooze': 131}
diseases_list = {15: 'Fungal infection', 4: 'Allergy', 16: 'GERD', 9: 'Chronic cholestasis', 14: 'Drug Reaction', 33: 'Peptic ulcer diseae', 1: 'AIDS', 12: 'Diabetes ', 17: 'Gastroenteritis', 6: 'Bronchial Asthma', 23: 'Hypertension ', 30: 'Migraine', 7: 'Cervical spondylosis', 32: 'Paralysis (brain hemorrhage)', 28: 'Jaundice', 29: 'Malaria', 8: 'Chicken pox', 11: 'Dengue', 37: 'Typhoid', 40: 'hepatitis A', 19: 'Hepatitis B', 20: 'Hepatitis C', 21: 'Hepatitis D', 22: 'Hepatitis E', 3: 'Alcoholic hepatitis', 36: 'Tuberculosis', 10: 'Common Cold', 34: 'Pneumonia', 13: 'Dimorphic hemmorhoids(piles)', 18: 'Heart attack', 39: 'Varicose veins', 26: 'Hypothyroidism', 24: 'Hyperthyroidism', 25: 'Hypoglycemia', 31: 'Osteoarthristis', 5: 'Arthritis', 0: '(vertigo) Paroymsal  Positional Vertigo', 2: 'Acne', 38: 'Urinary tract infection', 35: 'Psoriasis', 27: 'Impetigo'}

# Load the calibrated development artifact when available. The legacy model is
# retained as a fallback so the application remains runnable before retraining.
MODEL_ARTIFACT_PATH = os.path.join(BASE_DIR, "models", "clinical_symptom_model.pkl")
if os.path.exists(MODEL_ARTIFACT_PATH):
    with open(MODEL_ARTIFACT_PATH, "rb") as model_file:
        MODEL_BUNDLE = pickle.load(model_file)
    svc = MODEL_BUNDLE["model"]
    MODEL_VERSION = MODEL_BUNDLE.get("model_version", "calibrated-model")
    MODEL_CLASSES = np.asarray(MODEL_BUNDLE["classes"], dtype=object)
    CLASS_FEATURE_MEANS = np.asarray(MODEL_BUNDLE.get("class_feature_means", []), dtype=float)
else:
    with open(os.path.join(BASE_DIR, "models", "svc.pkl"), "rb") as model_file:
        svc = pickle.load(model_file)
    MODEL_BUNDLE = None
    MODEL_VERSION = "svc-1.9.1-legacy"
    MODEL_CLASSES = np.asarray([diseases_list[int(index)] for index in svc.classes_], dtype=object)
    CLASS_FEATURE_MEANS = np.empty((0, 0))

# Disease Prediction Function

def get_predicted_value(patient_symptoms):
    input_vector = np.zeros(len(symptoms_dict))
    for item in patient_symptoms:
        if item not in symptoms_dict:
            raise ValueError(f"Unknown symptom: {item}")
        input_vector[symptoms_dict[item]] = 1
    # Preserve the feature names used when the SVC was trained.
    input_frame = pd.DataFrame([input_vector], columns=list(symptoms_dict.keys()))
    prediction = svc.predict(input_frame)[0]
    if MODEL_BUNDLE is not None:
        return str(prediction)
    return diseases_list[int(prediction)]


def get_emergency_symptoms(patient_symptoms):
    return sorted(set(patient_symptoms) & EMERGENCY_SYMPTOMS)


def _next_questions(patient_symptoms, ranked_indices, limit=3):
    if CLASS_FEATURE_MEANS.size == 0:
        return []
    selected = set(patient_symptoms)
    candidate_indices = ranked_indices[:min(3, len(ranked_indices))]
    candidate_means = CLASS_FEATURE_MEANS[candidate_indices]
    variability = candidate_means.var(axis=0)
    prevalence = CLASS_FEATURE_MEANS.mean(axis=0)
    ranking = np.argsort(variability * (0.5 + prevalence))[::-1]
    questions = []
    for index in ranking:
        symptom = list(symptoms_dict.keys())[int(index)]
        if symptom not in selected and prevalence[index] >= 0.15:
            questions.append(symptom.replace("_", " "))
        if len(questions) >= limit:
            break
    return questions


def get_possible_diseases(patient_symptoms, limit=3):
    """Return ranked candidates with calibrated probability when available."""
    input_vector = np.zeros(len(symptoms_dict))
    for symptom in patient_symptoms:
        input_vector[symptoms_dict[symptom]] = 1
    input_frame = pd.DataFrame([input_vector], columns=list(symptoms_dict.keys()))
    if hasattr(svc, "predict_proba"):
        probabilities = np.asarray(svc.predict_proba(input_frame)[0], dtype=float)
    else:
        scores = np.asarray(svc.decision_function(input_frame)[0], dtype=float)
        if scores.ndim == 0:
            scores = np.array([float(scores)])
        shifted = scores - np.max(scores)
        probabilities = np.exp(np.clip(shifted, -50, 50))
        probabilities = probabilities / probabilities.sum()
    ranked = np.argsort(probabilities)[::-1][:limit]
    top_probability = float(probabilities[ranked[0]])
    second_probability = float(probabilities[ranked[1]]) if len(ranked) > 1 else 0.0
    margin = top_probability - second_probability
    needs_more_information = top_probability < MIN_PREDICTION_PROBABILITY or margin < MIN_PROBABILITY_MARGIN
    uncertainty = "high" if needs_more_information else ("medium" if top_probability < 0.75 else "lower")
    next_questions = _next_questions(patient_symptoms, ranked)
    return [
        {'disease': str(MODEL_CLASSES[int(index)]), 'score': round(float(probabilities[index]), 4),
         'probability': round(float(probabilities[index]), 4),
         'relative_confidence': round(float(probabilities[index]), 4),
         'uncertainty': uncertainty,
         'needs_more_information': needs_more_information,
         'next_questions': next_questions}
        for index in ranked
    ]


def render_home(**context):
    """Render the assessment page with consistent guided-input context."""
    context.setdefault('symptom_options', sorted(symptoms_dict))
    context.setdefault('emergency_options', sorted(EMERGENCY_SYMPTOMS))
    context.setdefault('selected_symptoms', [])
    return render_template('index.html', **context)


def save_web_assessment(symptoms, possible_conditions, urgent_guidance=None):
    """Persist assessments submitted by a logged-in patient from the web form."""
    if not current_user.is_authenticated or current_user.role != 'patient' or not current_user.patient_profile:
        return None
    assessment = AIAssessment(
        patient_id=current_user.patient_profile.id,
        requested_by_user_id=current_user.id,
        symptoms=symptoms,
        possible_conditions=possible_conditions,
        model_version=MODEL_VERSION,
        urgent_guidance=urgent_guidance,
    )
    db.session.add(assessment)
    db.session.commit()
    return assessment.id




# creating routes========================================


@app.route("/")
def index():
    return render_home()


@app.get('/login')
def login_page():
    if current_user.is_authenticated:
        return redirect(url_for('patient_dashboard_page' if current_user.role == 'patient' else 'index'))
    return render_template('account.html', mode='login')


@app.get('/register')
def register_page():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    return render_template('account.html', mode='register')


@app.get('/healthz')
def healthz():
    try:
        db.session.execute(text("SELECT 1"))
        return jsonify({"status": "ok", "database": "ok"})
    except Exception:
        db.session.rollback()
        return jsonify({"status": "degraded", "database": "unavailable"}), 503

# Define a route for the home page
@app.route('/predict', methods=['GET', 'POST'])
def home():
    if request.method == 'POST':
        symptoms = request.form.get('symptoms')
        # mysysms = request.form.get('mysysms')
        # print(mysysms)
        print(symptoms)
        if not symptoms or symptoms.strip().lower() == "symptoms":
            message = "Please either write symptoms or you have written misspelled symptoms"
            return render_home(message=message)
        else:

            # Split the user's input into a list of symptoms (assuming they are comma-separated)
            user_symptoms = [s.strip().lower() for s in symptoms.split(',')]
            # Remove any extra characters, if any
            user_symptoms = [symptom.strip("[]' \"") for symptom in user_symptoms]
            # Ignore blank entries, such as the trailing comma in "headache,".
            user_symptoms = [symptom for symptom in user_symptoms if symptom]

            unknown_symptoms = [symptom for symptom in user_symptoms
                                if symptom not in symptoms_dict]
            if not user_symptoms:
                message = "Please enter at least one symptom."
                return render_home(message=message, selected_symptoms=user_symptoms)
            if unknown_symptoms:
                message = "Unknown symptom(s): " + ", ".join(unknown_symptoms)
                return render_home(message=message, selected_symptoms=user_symptoms)

            emergency = get_emergency_symptoms(user_symptoms)
            if emergency:
                message = ("Emergency warning: symptoms such as " +
                           ", ".join(emergency) +
                           " can require urgent medical attention. Call local emergency services or seek urgent care now.")
                assessment_id = save_web_assessment(user_symptoms, [], message)
                return render_home(emergency_message=message, selected_symptoms=user_symptoms,
                                   assessment_id=assessment_id)
            if len(set(user_symptoms)) < MIN_SYMPTOMS:
                message = ("More information is needed. Please select at least "
                           f"{MIN_SYMPTOMS} symptoms; one symptom is not enough for a reliable result.")
                return render_home(message=message, selected_symptoms=user_symptoms)

            possible_diseases = get_possible_diseases(user_symptoms)
            if possible_diseases[0]['needs_more_information']:
                message = ("The model is uncertain and will not force a diagnosis. "
                           "Please answer more questions or consult a qualified clinician.")
                assessment_id = save_web_assessment(user_symptoms, possible_diseases, message)
                return render_home(message=message, possible_diseases=possible_diseases,
                                   next_questions=possible_diseases[0]['next_questions'],
                                   selected_symptoms=user_symptoms,
                                   uncertainty=possible_diseases[0]['uncertainty'],
                                   assessment_id=assessment_id)
            predicted_disease = possible_diseases[0]['disease']
            dis_des, precautions, medications, rec_diet, workout = helper(predicted_disease)

            my_precautions = []
            for i in precautions[0]:
                my_precautions.append(i)

            assessment_id = save_web_assessment(user_symptoms, possible_diseases)
            return render_home(predicted_disease=predicted_disease,
                                   possible_diseases=possible_diseases, dis_des=dis_des,
                                   my_precautions=my_precautions, medications=medications, my_diet=rec_diet,
                                   workout=workout,
                                   uncertainty=possible_diseases[0]['uncertainty'],
                                   selected_symptoms=user_symptoms,
                                   assessment_id=assessment_id)
    
    return render_home()


@app.route('/dashboard/patient')
@login_required
def patient_dashboard_page():
    if current_user.role != 'patient':
        return render_template('index.html', message='Patient access required')
    return render_template('patient_dashboard.html')


@app.route('/dashboard/patient/history')
@login_required
def patient_history_page():
    if current_user.role != 'patient':
        return render_template('index.html', message='Patient access required')
    return render_template('patient_history.html')


@app.post('/api/ai/assessments')
@login_required
def create_ai_assessment():
    data = request.get_json(silent=True) or {}
    raw_symptoms = data.get('symptoms', [])
    if isinstance(raw_symptoms, str):
        raw_symptoms = raw_symptoms.split(',')
    symptoms = list(dict.fromkeys(str(x).strip().lower() for x in raw_symptoms if str(x).strip()))
    if len(symptoms) < MIN_SYMPTOMS:
        return jsonify({'error': f'At least {MIN_SYMPTOMS} distinct symptoms are required',
                        'minimum_symptoms': MIN_SYMPTOMS}), 400
    unknown = [x for x in symptoms if x not in symptoms_dict]
    if unknown:
        return jsonify({'error': 'Unknown symptom(s)', 'unknown': unknown}), 400
    patient = current_user.patient_profile if current_user.role == 'patient' else None
    if current_user.role == 'doctor':
        patient_id = str(data.get('patient_id', '')).upper()
        patient = PatientProfile.query.filter_by(patient_id=patient_id).first()
        if not patient:
            return jsonify({'error': 'Patient not found'}), 404
        _, grant = _active_grant(patient_id, current_user.doctor_profile.id) if current_user.doctor_profile else (None, None)
        if not grant:
            return jsonify({'error': 'Active patient consent is required'}), 403
    if current_user.role not in {'patient', 'doctor'}:
        return jsonify({'error': 'Clinical access required'}), 403
    urgent = get_emergency_symptoms(symptoms)
    if urgent:
        possible = []
        guidance = ('Urgent symptoms detected: ' + ', '.join(urgent) +
                    '. Seek emergency medical care now. Do not rely on this AI assessment.')
    else:
        possible = get_possible_diseases(symptoms)
        guidance = None
        if possible[0]['needs_more_information']:
            guidance = ('The model is uncertain. Provide more information or ask a qualified clinician; '
                        'this output must not be treated as a diagnosis.')
    assessment = AIAssessment(patient_id=patient.id if patient else None,
                              requested_by_user_id=current_user.id, symptoms=symptoms,
                              possible_conditions=possible, model_version=MODEL_VERSION,
                              urgent_guidance=guidance)
    db.session.add(assessment)
    db.session.commit()
    return jsonify({'assessment_id': assessment.id, 'model_version': assessment.model_version,
                    'possible_conditions': possible, 'urgent_guidance': assessment.urgent_guidance,
                    'uncertainty': possible[0]['uncertainty'] if possible else 'urgent',
                    'needs_more_information': bool(possible and possible[0]['needs_more_information']),
                    'next_questions': possible[0]['next_questions'] if possible else [],
                    'disclaimer': 'AI-generated decision support, not a confirmed diagnosis.'}), 201


@app.get('/api/ai/assessments')
@login_required
def list_ai_assessments():
    if current_user.role == 'patient' and current_user.patient_profile:
        items = AIAssessment.query.filter_by(patient_id=current_user.patient_profile.id).order_by(AIAssessment.created_at.desc()).all()
    elif current_user.role == 'doctor':
        items = AIAssessment.query.filter_by(requested_by_user_id=current_user.id).order_by(AIAssessment.created_at.desc()).all()
    else:
        return jsonify({'error': 'Clinical access required'}), 403
    return jsonify({'assessments': [{'id': x.id, 'symptoms': x.symptoms,
                                     'possible_conditions': x.possible_conditions,
                                     'model_version': x.model_version, 'review_status': x.review_status,
                                     'created_at': x.created_at.isoformat()} for x in items]})


@app.get('/api/admin/audit-logs')
@login_required
def admin_audit_logs():
    if current_user.role != 'admin':
        return jsonify({'error': 'Administrator access required'}), 403
    page = max(request.args.get('page', 1, type=int), 1)
    pagination = AuditLog.query.order_by(AuditLog.created_at.desc()).paginate(page=page, per_page=50, error_out=False)
    return jsonify({'logs': [{'id': x.id, 'actor_user_id': x.actor_user_id, 'action': x.action,
                              'resource_type': x.resource_type, 'resource_id': x.resource_id,
                              'ip_address': x.ip_address, 'created_at': x.created_at.isoformat()}
                             for x in pagination.items],
                    'pagination': {'page': pagination.page, 'pages': pagination.pages, 'total': pagination.total}})


@app.post('/api/ai/assessments/<int:assessment_id>/review')
@login_required
def review_ai_assessment(assessment_id):
    if current_user.role != 'doctor':
        return jsonify({'error': 'Doctor access required'}), 403
    assessment = db.session.get(AIAssessment, assessment_id)
    if not assessment:
        return jsonify({'error': 'Assessment not found'}), 404
    data = request.get_json(silent=True) or {}
    decision = data.get('decision')
    if decision not in {'accepted_as_consideration', 'rejected'}:
        return jsonify({'error': 'decision must be accepted_as_consideration or rejected'}), 400
    if assessment.patient_id:
        patient = db.session.get(PatientProfile, assessment.patient_id)
        _, grant = _active_grant(patient.patient_id, current_user.doctor_profile.id) if current_user.doctor_profile else (None, None)
        if not grant:
            return jsonify({'error': 'Active patient consent is required'}), 403
    assessment.review_status = decision
    assessment.reviewed_by_user_id = current_user.id
    assessment.reviewed_at = datetime.utcnow()
    db.session.commit()
    return jsonify({'assessment_id': assessment.id, 'review_status': assessment.review_status,
                    'note': 'This review does not create or modify a clinical diagnosis.'})


@app.route('/dashboard/doctor')
@login_required
def doctor_dashboard_page():
    if current_user.role != 'doctor':
        return render_template('index.html', message='Doctor access required')
    return render_template('doctor_dashboard.html')


@app.route('/dashboard/admin')
@login_required
def admin_dashboard_page():
    if current_user.role != 'admin':
        return render_template('index.html', message='Administrator access required')
    return render_template('admin_dashboard.html')

#Flask Routes (Web Pages)

# about view funtion and path
@app.route('/about')
def about():
    return render_template("about.html")
# contact view funtion and path
@app.route('/contact')
def contact():
    return render_template("contact.html")

# developer view funtion and path
@app.route('/developer')
def developer():
    return render_template("developer.html")

# about view funtion and path
@app.route('/blog')
def blog():
    return render_template("blog.html")


if __name__ == '__main__':
    app.run(debug=os.environ.get("FLASK_DEBUG", "0") == "1")
