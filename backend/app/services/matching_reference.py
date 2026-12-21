"""Évaluation du matching contre la vérité terrain annotée manuellement.

Pour chaque résultat de matching (CV x exigence), la référence est : la compétence
demandée figure-t-elle (alias compris) dans les compétences annotées du CV ?
Aucune relecture humaine n'est nécessaire : ces métriques sont donc toujours calculables
dès qu'une analyse existe. Elles complètent les métriques issues des relectures humaines.
"""
import re
import unicodedata
from typing import Any

from app.services.matching import ALIASES

METHODS = ("keyword", "spacy", "embeddings", "llm", "qwen")  # "qwen" : anciens resultats enregistres avant l'ajout d'OpenRouter


def _norm(value: Any) -> str:
    text = unicodedata.normalize("NFKD", str(value or "").casefold())
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"[^\w+#.]", " ", text).strip()


def _canonical_map() -> dict[str, str]:
    canon: dict[str, str] = {}
    for key, aliases in ALIASES.items():
        canon[_norm(key)] = _norm(key)
        for alias in aliases:
            canon[_norm(alias)] = _norm(key)
    return canon


def _ratios(tp: int, fp: int, fn: int) -> dict[str, float | None]:
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn) if tp + fn else None
    if precision is not None and recall is not None and precision + recall:
        f1 = 2 * precision * recall / (precision + recall)
    elif precision == 0 and recall == 0:
        f1 = 0.0
    else:
        f1 = None
    return {"precision": precision, "recall": recall, "f1": f1}


def evaluate_matching_reference(records: list[dict], rows: list[dict], max_errors: int = 30) -> dict:
    """rows : {id, filename, candidate, skill, initial_status, initial_method}."""
    canon = _canonical_map()
    canonical = lambda value: canon.get(_norm(value), _norm(value))
    gold = {r.get("filename"): {canonical(s.get("name", "")) for s in r.get("skills", [])} for r in records}
    ordered = sorted((r for r in rows if r["filename"] in gold), key=lambda r: r.get("id", 0))
    # Global : un seul résultat (le plus récent) par couple CV x compétence.
    latest_pair = {(r["filename"], canonical(r["skill"])): r for r in ordered}
    # Par méthode : le plus récent par couple CV x compétence x méthode.
    latest_method = {(r["filename"], canonical(r["skill"]), r.get("initial_method")): r for r in ordered}
    counts = {"all": [0, 0, 0, 0]}  # tp, fp, fn, tn
    counts.update({m: [0, 0, 0, 0] for m in METHODS})
    false_positives: list[dict] = []
    false_negatives: list[dict] = []
    evaluated_cvs: set[str] = set()

    def classify(row: dict) -> int:
        actual = canonical(row["skill"]) in gold[row["filename"]]
        predicted = row["initial_status"] in ("found", "partial")
        return 0 if predicted and actual else 1 if predicted else 2 if actual else 3

    for row in latest_pair.values():
        index = classify(row)
        evaluated_cvs.add(row["filename"])
        counts["all"][index] += 1
        entry = {"candidate": row.get("candidate", ""), "filename": row["filename"], "skill": row["skill"],
                 "status": row["initial_status"], "method": row.get("initial_method") or ""}
        if index == 1 and len(false_positives) < max_errors:
            false_positives.append(entry)
        if index == 2 and len(false_negatives) < max_errors:
            false_negatives.append(entry)
    for row in latest_method.values():
        if row.get("initial_method") in counts:
            counts[row["initial_method"]][classify(row)] += 1

    def block(c: list[int]) -> dict:
        tp, fp, fn, tn = c
        return {"evaluated": sum(c), "tp": tp, "fp": fp, "fn": fn, "tn": tn, **_ratios(tp, fp, fn)}

    return {
        "cvs": len(evaluated_cvs),
        **block(counts["all"]),
        "by_method": {m: block(counts[m]) for m in METHODS if sum(counts[m])},
        "false_positives": false_positives,
        "false_negatives": false_negatives,
    }