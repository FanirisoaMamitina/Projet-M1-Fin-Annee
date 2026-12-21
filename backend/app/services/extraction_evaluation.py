"""Mesures d'extraction automatique comparées aux annotations manuelles par fichier."""
from __future__ import annotations

import re
import unicodedata
from collections import Counter
from typing import Any


def normalize_label(value: Any) -> str:
    """Normalise casse, accents, ponctuation et espaces, sans synonymes ni vocabulaire appris."""
    text = unicodedata.normalize("NFKD", str(value or "").casefold())
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return " ".join(re.sub(r"[^a-z0-9]+", " ", text).split())


def _metric(tp: int, fp: int, fn: int) -> dict[str, float | int | None]:
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn) if tp + fn else None
    if precision is None or recall is None:
        f1 = None
    elif precision + recall:
        f1 = 2 * precision * recall / (precision + recall)
    else:
        f1 = 0.0
    return {"precision": precision, "recall": recall, "f1": f1, "tp": tp, "fp": fp, "fn": fn}


def _get_items(record: dict, key: str) -> list[dict]:
    values = record.get(key, []) or []
    return [value for value in values if isinstance(value, dict)]


def _entity_values(item: dict, fields: tuple[str, ...]) -> list[str]:
    return [normalize_label(item.get(field)) for field in fields if normalize_label(item.get(field))]


def _entity_counts(gold_items: list[dict], predicted_items: list[Any], fields: tuple[str, ...],
                   allow_empty_fields: tuple[str, ...] = ()) -> tuple[int, int, int]:
    """Apparie les champs identifiants complets, chacun comparé après normalisation stricte."""
    normalized_predictions = []
    for item in predicted_items:
        if isinstance(item, str):
            try:
                decoded = __import__("json").loads(item)
                item = decoded if isinstance(decoded, dict) else {"text": item}
            except Exception:
                item = {"text": item}
        if isinstance(item, dict):
            pair = tuple(normalize_label(item.get(field)) for field in fields)
            # Les champs tolérés peuvent être vides des deux côtés, mais les
            # autres identifiants (notamment le poste) restent obligatoires.
            required_indexes = [index for index, field in enumerate(fields) if field not in allow_empty_fields]
            normalized_predictions.append(pair if all(pair[index] for index in required_indexes) else None)
    used: set[int] = set()
    tp = 0
    for gold in gold_items:
        expected = tuple(normalize_label(gold.get(field)) for field in fields)
        required_indexes = [index for index, field in enumerate(fields) if field not in allow_empty_fields]
        match = next((i for i, pred in enumerate(normalized_predictions)
                      if i not in used and all(expected[index] for index in required_indexes) and pred == expected), None)
        if match is not None:
            tp += 1
            used.add(match)
    fp = len(normalized_predictions) - len(used)
    fn = len(gold_items) - tp
    return tp, fp, fn


def evaluate_extraction(records: list[dict], cvs_by_filename: dict[str, tuple[int, str]],
                        auto_skills: dict[int, list[tuple[str, str]]],
                        auto_education: dict[int, list[str]],
                        auto_experiences: dict[int, list[str]]) -> dict:
    """Évalue les CV annotés présents en base; les identifiants de CV ne servent jamais au lien GT."""
    counts = {"skills": [0, 0, 0], "education": [0, 0, 0],
              "experiences": [0, 0, 0], "experiences_with_missing_organization_tolerated": [0, 0, 0]}
    false_negatives: list[dict[str, str]] = []
    evaluated = 0

    for record in records or []:
        if not isinstance(record, dict) or not record.get("filename"):
            continue
        cv = cvs_by_filename.get(record["filename"])
        if not cv:
            continue
        cv_id, candidate_name = cv
        evaluated += 1

        expected_skills = _get_items(record, "skills")
        predictions = auto_skills.get(cv_id, [])
        expected_counter = Counter(normalize_label(item.get("name")) for item in expected_skills
                                   if normalize_label(item.get("name")))
        predicted_counter = Counter(normalize_label(item[0]) for item in predictions if normalize_label(item[0]))
        skill_tp = sum((expected_counter & predicted_counter).values())
        skill_fn = sum((expected_counter - predicted_counter).values())
        skill_fp = sum((predicted_counter - expected_counter).values())
        counts["skills"] = [a + b for a, b in zip(counts["skills"], (skill_tp, skill_fp, skill_fn))]

        for expected in expected_skills:
            label = str(expected.get("name") or "").strip()
            if not label:
                continue
            key = normalize_label(label)
            if predicted_counter[key] > 0:
                predicted_counter[key] -= 1
            else:
                false_negatives.append({"filename": record["filename"], "candidate": str(record.get("candidate") or candidate_name),
                                       "skill": label, "evidence": str(expected.get("evidence") or "")})

        edu = _entity_counts(_get_items(record, "education"), auto_education.get(cv_id, []), ("degree", "institution"))
        counts["education"] = [a + b for a, b in zip(counts["education"], edu)]
        exp = _entity_counts(_get_items(record, "experiences"), auto_experiences.get(cv_id, []), ("position", "organization"))
        counts["experiences"] = [a + b for a, b in zip(counts["experiences"], exp)]
        exp_tolerant = _entity_counts(_get_items(record, "experiences"), auto_experiences.get(cv_id, []),
                                      ("position", "organization"), allow_empty_fields=("organization",))
        counts["experiences_with_missing_organization_tolerated"] = [
            a + b for a, b in zip(counts["experiences_with_missing_organization_tolerated"], exp_tolerant)
        ]

    return {
        "skills": _metric(*counts["skills"]),
        "education": _metric(*counts["education"]),
        "experiences": _metric(*counts["experiences"]),
        "experiences_with_missing_organization_tolerated": _metric(*counts["experiences_with_missing_organization_tolerated"]),
        "false_negatives": false_negatives,
        "records": evaluated,
    }
