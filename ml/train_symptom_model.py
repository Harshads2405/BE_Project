"""Train and evaluate the guarded symptom model.

This pipeline deliberately removes exact duplicate cases before splitting. The
bundled dataset is a development baseline only; its metrics are not clinical
validation and must not be used to claim medical accuracy.
"""

import argparse
import hashlib
import json
import pickle
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.metrics import f1_score, log_loss, recall_score
from sklearn.model_selection import StratifiedKFold, train_test_split
from sklearn.svm import LinearSVC


MODEL_VERSION = "calibrated-linear-svc-v1"


def load_dataset(path):
    path = Path(path)
    frame = pd.read_csv(path)
    if "prognosis" not in frame.columns:
        raise ValueError("Training data must contain a prognosis column")
    feature_names = [column for column in frame.columns if column != "prognosis"]
    for column in feature_names:
        frame[column] = pd.to_numeric(frame[column], errors="coerce").fillna(0).clip(0, 1).astype(int)
    frame["prognosis"] = frame["prognosis"].astype(str).str.strip()
    before = len(frame)
    frame = frame.drop_duplicates(subset=feature_names + ["prognosis"]).reset_index(drop=True)
    return frame, feature_names, {
        "source": str(path),
        "source_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "rows_before_deduplication": before,
        "rows_after_deduplication": len(frame),
        "duplicate_rows_removed": before - len(frame),
        "classes": int(frame["prognosis"].nunique()),
        "feature_count": len(feature_names),
        "average_symptoms_per_case": float(frame[feature_names].sum(axis=1).mean()),
        "minimum_symptoms_per_case": int(frame[feature_names].sum(axis=1).min()),
    }


def _multiclass_brier(y_true, probabilities, classes):
    expected = np.zeros_like(probabilities)
    class_index = {label: index for index, label in enumerate(classes)}
    for row, label in enumerate(y_true):
        expected[row, class_index[label]] = 1.0
    return float(np.mean(np.sum((probabilities - expected) ** 2, axis=1)))


def _expected_calibration_error(y_true, probabilities, classes, bins=10):
    predictions = np.asarray(classes)[np.argmax(probabilities, axis=1)]
    confidence = probabilities.max(axis=1)
    correct = predictions == np.asarray(y_true)
    error = 0.0
    for lower in np.linspace(0, 1, bins, endpoint=False):
        upper = lower + (1 / bins)
        mask = (confidence >= lower) & (confidence < upper if upper < 1 else confidence <= upper)
        if mask.any():
            error += mask.mean() * abs(float(correct[mask].mean()) - float(confidence[mask].mean()))
    return float(error)


def _cross_validate(x, y):
    fold_scores = []
    splitter = StratifiedKFold(n_splits=3, shuffle=True, random_state=42)
    for train_indices, test_indices in splitter.split(x, y):
        fold_model = CalibratedClassifierCV(
            estimator=LinearSVC(C=1.0, class_weight="balanced", random_state=42),
            method="sigmoid", cv=3
        )
        fold_model.fit(x.iloc[train_indices], y.iloc[train_indices])
        probabilities = fold_model.predict_proba(x.iloc[test_indices])
        predictions = fold_model.classes_[np.argmax(probabilities, axis=1)]
        top_indices = np.argsort(probabilities, axis=1)[:, ::-1]
        top3 = np.asarray(fold_model.classes_)[top_indices[:, :3]]
        y_test = y.iloc[test_indices].to_numpy()
        fold_scores.append({
            "top1_accuracy": float(np.mean(predictions == y_test)),
            "top3_recall": float(np.mean([label in row for label, row in zip(y_test, top3)])),
            "macro_f1": float(f1_score(y_test, predictions, average="macro", zero_division=0)),
        })
    return {
        metric: {
            "mean": float(np.mean([score[metric] for score in fold_scores])),
            "std": float(np.std([score[metric] for score in fold_scores])),
        }
        for metric in fold_scores[0]
    }


def train_and_evaluate(data_path, model_path, audit_path, evaluation_path):
    frame, feature_names, audit = load_dataset(data_path)
    x = frame[feature_names]
    y = frame["prognosis"]
    classes = sorted(y.unique().tolist())

    x_train, x_test, y_train, y_test = train_test_split(
        x, y, test_size=0.25, random_state=42, stratify=y
    )
    estimator = LinearSVC(C=1.0, class_weight="balanced", random_state=42)
    model = CalibratedClassifierCV(estimator=estimator, method="sigmoid", cv=3)
    model.fit(x_train, y_train)

    probabilities = model.predict_proba(x_test)
    predictions = model.classes_[np.argmax(probabilities, axis=1)]
    top_indices = np.argsort(probabilities, axis=1)[:, ::-1]
    top3 = np.asarray(model.classes_)[top_indices[:, :3]]
    top3_recall = float(np.mean([label in row for label, row in zip(y_test, top3)]))
    metrics = {
        "top1_accuracy": float(np.mean(predictions == y_test.to_numpy())),
        "top3_recall": top3_recall,
        "macro_f1": float(f1_score(y_test, predictions, average="macro", zero_division=0)),
        "macro_recall": float(recall_score(y_test, predictions, average="macro", zero_division=0)),
        "multiclass_brier_score": _multiclass_brier(y_test.to_numpy(), probabilities, model.classes_),
        "expected_calibration_error": _expected_calibration_error(y_test.to_numpy(), probabilities, model.classes_),
        "log_loss": float(log_loss(y_test, probabilities, labels=model.classes_)),
        "test_rows": int(len(y_test)),
        "three_fold_cross_validation": _cross_validate(x, y),
    }
    class_feature_means = frame.groupby("prognosis")[feature_names].mean().reindex(classes).fillna(0)
    bundle = {
        "model": model,
        "feature_names": feature_names,
        "classes": classes,
        "class_feature_means": class_feature_means.to_numpy().tolist(),
        "model_version": MODEL_VERSION,
        "validation_protocol": "deduplicated stratified holdout; development baseline, not clinical validation",
        "audit": audit,
        "metrics": metrics,
    }
    Path(model_path).parent.mkdir(parents=True, exist_ok=True)
    Path(audit_path).parent.mkdir(parents=True, exist_ok=True)
    Path(evaluation_path).parent.mkdir(parents=True, exist_ok=True)
    with Path(model_path).open("wb") as handle:
        pickle.dump(bundle, handle, protocol=pickle.HIGHEST_PROTOCOL)
    Path(audit_path).write_text(json.dumps(audit, indent=2), encoding="utf-8")
    Path(evaluation_path).write_text(json.dumps({"model_version": MODEL_VERSION, **metrics}, indent=2), encoding="utf-8")
    return {"model_version": MODEL_VERSION, "audit": audit, "metrics": metrics}


def main():
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", default=root / "datasets" / "Training.csv", type=Path)
    parser.add_argument("--model", default=root / "models" / "clinical_symptom_model.pkl", type=Path)
    parser.add_argument("--audit", default=root / "models" / "clinical_symptom_audit.json", type=Path)
    parser.add_argument("--evaluation", default=root / "models" / "clinical_symptom_evaluation.json", type=Path)
    args = parser.parse_args()
    print(json.dumps(train_and_evaluate(args.data, args.model, args.audit, args.evaluation), indent=2))


if __name__ == "__main__":
    main()
