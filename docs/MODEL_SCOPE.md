# Symptom model scope and safety contract

The symptom model is clinical decision support for development and clinician review. It is not a diagnosis, prescription, or emergency-care replacement.

The system must:

- require structured symptoms and reject unknown inputs;
- rank multiple possibilities instead of forcing one disease;
- provide calibrated probabilities only after calibration data is available;
- abstain and ask follow-up questions when evidence is weak;
- run emergency triage before ordinary disease ranking;
- record the model version, dataset hash, and review status;
- keep medication, diet, and workout content behind independent clinical review.

The bundled dataset is a synthetic baseline. Its audit and evaluation reports are engineering checks, not evidence of clinical performance. Real deployment requires clinician-labelled, de-identified cases and independent external validation.
