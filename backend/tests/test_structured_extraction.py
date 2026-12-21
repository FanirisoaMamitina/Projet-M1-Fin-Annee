from app.services.documents import SKILLS, extract_structured
from app.services.extraction_evaluation import evaluate_extraction


def test_structured_extracts_english_sections_and_never_emits_heading_or_profile(monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings, "spacy_enabled", False)
    text = """Robin Exemple
PROFILE
A fictional profile sentence with no role history.
PROFESSIONAL EXPERIENCE
2022–2024 | QA Engineer — Studio Démo
Built browser checks and maintained a test suite.
EDUCATION
BSc in Software Quality — Demo Institute, 2021
TECHNICAL SKILLS
Figma, Selenium, SQL
"""
    result = extract_structured(text)
    assert result.education == [{
        "degree": "BSc in Software Quality", "institution": "Demo Institute", "year": "2021",
        "evidence": "BSc in Software Quality — Demo Institute, 2021",
    }]
    assert result.experiences == [{
        "position": "QA Engineer", "organization": "Studio Démo", "period": "2022–2024",
        "description": "Built browser checks and maintained a test suite.",
        "evidence": "2022–2024 | QA Engineer — Studio Démo\nBuilt browser checks and maintained a test suite.",
    }]
    assert "Figma" in [name for name, _ in result.skill_candidates]
    assert "Selenium" in [name for name, _ in result.skill_candidates]
    assert ("SQL", "SQL") in result.skills
    assert all("profile" not in item["evidence"].casefold() for item in result.education + result.experiences)
    assert all(item["degree"].casefold() not in {"education", "formation"} for item in result.education)


def test_french_parcours_reclassifies_education_and_preserves_year_and_period(monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings, "spacy_enabled", False)
    text = """Nora Démo
COMPÉTENCES
Wireshark, TCP/IP, Postgres
PARCOURS
Licence Réseaux et Sécurité — École Tech Démo — 2022
EXPÉRIENCE PROFESSIONNELLE
2022–2024 | Technicienne réseau — Réseau Fictif Lab
Surveillance des captures de paquets.
"""
    result = extract_structured(text)
    assert result.education[0]["degree"] == "Licence Réseaux et Sécurité"
    assert result.education[0]["institution"] == "École Tech Démo"
    assert result.education[0]["year"] == "2022"
    assert result.experiences[0]["position"] == "Technicienne réseau"
    assert result.experiences[0]["organization"] == "Réseau Fictif Lab"
    assert result.experiences[0]["period"] == "2022–2024"
    assert "Figma" not in SKILLS and "Wireshark" not in SKILLS
    candidate_names = {name for name, _ in result.skill_candidates}
    assert {"Wireshark", "TCP/IP", "Postgres"} <= candidate_names


def test_title_only_is_target_title_not_an_experience(monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings, "spacy_enabled", False)
    result = extract_structured("""Ari Démo
PROFIL
À la recherche d'une première expérience.
EXPÉRIENCE
Développeur Web Junior
""")
    assert result.experiences == []
    assert result.target_title == "Développeur Web Junior"


def test_explicit_target_title_is_separate_from_real_experience(monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings, "spacy_enabled", False)
    result = extract_structured("""Ari Démo
TITRE VISÉ
Développeur mobile junior
PROJETS
2023–2024 | Développeur Android — Projet Mobile Fictif
Application de démonstration et tests manuels.
""")
    assert result.target_title == "Développeur mobile junior"
    assert len(result.experiences) == 1
    assert result.experiences[0]["organization"] == "Projet Mobile Fictif"


def test_evaluation_compares_structured_fields_after_case_accent_and_punctuation_normalization():
    records = [{
        "filename": "cv.pdf", "skills": [],
        "education": [{"degree": "B.Sc. en informatique", "institution": "Université Fictive", "evidence": "..."}],
        "experiences": [{"position": "Développeur web", "organization": "Studio Démo", "evidence": "..."}],
    }]
    result = evaluate_extraction(
        records, {"cv.pdf": (1, "Candidat")}, {1: []},
        {1: ['{"degree":"b sc EN Informatique!","institution":"universite-fictive","year":"2021"}']},
        {1: ['{"position":"DÉVELOPPEUR-web!","organization":"Studio, Démo","period":"2022–2024"}']},
    )
    assert result["education"]["tp"] == 1 and result["education"]["fp"] == result["education"]["fn"] == 0
    assert result["experiences"]["tp"] == 1 and result["experiences"]["fp"] == result["experiences"]["fn"] == 0
    assert result["experiences_with_missing_organization_tolerated"] == result["experiences"]


def test_explicit_project_without_dates_is_retained_but_misplaced_profile_is_not(monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings, "spacy_enabled", False)
    result = extract_structured("""Nora Démo
EXPÉRIENCE
Projet académique en informatique
PROJETS
Candidat(e) diplômé(e) en 2024, intéressé(e) par le poste de développeuse junior.
""")
    assert len(result.experiences) == 1
    assert result.experiences[0]["position"] == "Projet académique en informatique"
    assert result.experiences[0]["organization"] == ""
    assert result.target_title is None


def test_entity_evaluation_requires_both_structured_identifiers():
    from app.services.extraction_evaluation import _entity_counts
    gold = [{"position": "Projet académique", "organization": ""}]
    predicted = ['{"position":"projet academique","organization":""}']
    assert _entity_counts(gold, predicted, ("position", "organization")) == (0, 1, 1)


def test_experience_organization_tolerance_only_matches_empty_to_empty():
    from app.services.extraction_evaluation import _entity_counts
    cases = [
        ("", "", (1, 0, 0)),
        ("", "Mada Lab", (0, 1, 1)),
        ("Mada Lab", "Studio Démo", (0, 1, 1)),
    ]
    for gold_organization, predicted_organization, expected in cases:
        gold = [{"position": "Projet académique en informatique", "organization": gold_organization}]
        predicted = [__import__("json").dumps({
            "position": "Projet académique en informatique", "organization": predicted_organization,
        }, ensure_ascii=False)]
        assert _entity_counts(gold, predicted, ("position", "organization"),
                              allow_empty_fields=("organization",)) == expected
