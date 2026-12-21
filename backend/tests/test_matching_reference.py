from app.services.matching_reference import evaluate_matching_reference

RECORDS = [
    {"filename": "a.pdf", "skills": [{"name": "Python"}, {"name": "JavaScript"}]},
    {"filename": "b.pdf", "skills": [{"name": "SQL"}]},
]


def row(i, filename, skill, status, method="keyword"):
    return {"id": i, "filename": filename, "candidate": "X", "skill": skill, "initial_status": status, "initial_method": method}


def test_reference_counts_tp_fp_fn_tn_and_is_computable_without_human_review():
    rows = [
        row(1, "a.pdf", "Python", "found"),        # TP
        row(2, "a.pdf", "Java", "found"),          # FP : absent des annotations
        row(3, "a.pdf", "JS", "not_found"),        # FN : alias de JavaScript, présent mais non trouvé
        row(4, "b.pdf", "Python", "not_found"),    # TN
        row(5, "inconnu.pdf", "Python", "found"),  # ignoré : CV sans annotation
    ]
    result = evaluate_matching_reference(RECORDS, rows)
    assert (result["tp"], result["fp"], result["fn"], result["tn"]) == (1, 1, 1, 1)
    assert result["precision"] == 0.5 and result["recall"] == 0.5 and result["f1"] == 0.5
    assert result["cvs"] == 2 and result["evaluated"] == 4
    assert result["false_positives"][0]["skill"] == "Java"
    assert result["false_negatives"][0]["skill"] == "JS"


def test_reference_partial_counts_as_found_and_ratios_are_none_when_undefined():
    result = evaluate_matching_reference(RECORDS, [row(1, "a.pdf", "Python", "partial")])
    assert result["tp"] == 1 and result["precision"] == 1.0
    empty = evaluate_matching_reference(RECORDS, [row(1, "b.pdf", "Python", "not_found")])
    assert empty["precision"] is None and empty["recall"] is None and empty["f1"] is None


def test_reference_keeps_each_method_separate_but_latest_result_wins_globally():
    rows = [
        row(1, "a.pdf", "Python", "not_found", "keyword"),
        row(2, "a.pdf", "Python", "found", "qwen"),
    ]
    result = evaluate_matching_reference(RECORDS, rows)
    assert result["evaluated"] == 1 and result["tp"] == 1  # le plus récent (qwen) l'emporte
    assert result["by_method"]["keyword"]["fn"] == 1
    assert result["by_method"]["qwen"]["tp"] == 1