# MediCare AI — Integrated Patient Health Record and AI Healthcare Management System

This repository contains a Flask-based multi-hospital electronic health record system integrated with a guarded symptom-assessment model. AI output is decision support only and is never a confirmed diagnosis or prescription.
Welcome to our cutting-edge Personalized Medical Recommendation System, a powerful platform designed to assist users in understanding and managing their health. Leveraging the capabilities of machine learning, our system analyzes user-input symptoms to predict potential diseases accurately. Here's what sets our system apart:

User-Friendly Interface: Our intuitive interface allows users to input their symptoms effortlessly, creating a seamless user experience.

Advanced Machine Learning Models: We've integrated state-of-the-art machine learning models that accurately predict diseases based on input symptoms, ensuring reliable and precise results.

Tailored Recommendations: Receive personalized recommendations for the top 5 medicines, prescription details, and even workout routines based on the predicted disease.

Flask App Integration: The entire system is powered by a Flask web application, making it easily accessible to users. Experience the convenience of accessing healthcare recommendations from anywhere.

Privacy and Security: We prioritize user privacy and data security. Your health information is handled with the utmost confidentiality, adhering to the highest industry standards.

Continuous Improvement: Our system is designed for continuous improvement. As we gather more data, the machine learning models evolve, providing increasingly accurate and relevant recommendations.

Take charge of your health with our Personalized Medical Recommendation System. Your well-being is our priority, and we're dedicated to providing you with the tools and insights you need for a healthier, happier life.

## Local setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
$env:DATABASE_URL="sqlite:///healthcare.db"
.\.venv\Scripts\flask.exe --app main db upgrade
python main.py
```

Open `http://127.0.0.1:5000`. The EHR APIs use synthetic development data and are not a substitute for clinical care. Do not upload real patient data to a local development instance.

## Model audit and evaluation

The reproducible development pipeline removes exact duplicate cases, trains a calibrated linear SVM, evaluates top-1/top-3 performance and calibration, and writes the artifact plus reports to `models/`:

```powershell
.\.venv\Scripts\python.exe -m ml.train_symptom_model
```

The generated reports are engineering baselines only. The bundled dataset is synthetic and must be replaced or supplemented with clinician-labelled, de-identified cases before clinical use. The model can abstain and ask follow-up questions when evidence is weak; it must not be treated as a diagnosis.
