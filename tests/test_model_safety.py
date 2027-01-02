from main import EMERGENCY_SYMPTOMS, get_emergency_symptoms, get_possible_diseases, symptoms_dict


def test_ranked_predictions_are_probabilistic_and_have_abstention_fields():
    results = get_possible_diseases(["headache", "nausea"])
    assert len(results) == 3
    assert all(0 <= item["probability"] <= 1 for item in results)
    assert all("needs_more_information" in item for item in results)
    assert all("next_questions" in item for item in results)


def test_emergency_symptoms_are_detected_before_disease_ranking():
    urgent = get_emergency_symptoms(["headache", "weakness_of_one_body_side"])
    assert urgent == ["weakness_of_one_body_side"]
    assert urgent[0] in EMERGENCY_SYMPTOMS


def test_model_features_match_guided_symptom_dictionary():
    assert "headache" in symptoms_dict
    assert len(symptoms_dict) == 132
