import json
import re
import unicodedata
from pathlib import Path

from pypdf import PdfReader

from app.services.documents import SKILLS

BACKEND = Path(__file__).resolve().parents[1]
DEMO_DIR = BACKEND / "demo_cvs"
GROUND_TRUTH = BACKEND / "data" / "ground_truth.json"


def normalized(value: str) -> str:
    folded = unicodedata.normalize("NFKD", value.casefold())
    folded = "".join(char for char in folded if not unicodedata.combining(char))
    return " ".join(re.sub(r"[^a-z0-9]+", " ", folded).split())


def read_pdf(path: Path) -> str:
    return "\n".join(page.extract_text() or "" for page in PdfReader(str(path)).pages)


def test_manual_ground_truth_covers_all_pdfs_with_literal_evidence():
    data = json.loads(GROUND_TRUTH.read_text(encoding="utf-8"))
    records = data["records"]
    pdf_names = {path.name for path in DEMO_DIR.glob("*.pdf")}

    assert len(records) == 40
    assert {record["filename"] for record in records} == pdf_names
    assert all("cv_id" not in record for record in records)

    for record in records:
        pdf_text = read_pdf(DEMO_DIR / record["filename"])
        source = normalized(pdf_text)
        assert record["candidate"]
        assert record["skills"]
        assert isinstance(record["education"], list)
        assert isinstance(record["experiences"], list)
        assert "candidate" in record and record["filename"]

        for skill in record["skills"]:
            name, evidence = skill["name"], skill["evidence"]
            assert name and evidence
            assert normalized(name) in normalized(evidence)
            assert normalized(evidence) in source

        for item in record["education"]:
            assert item["degree"] or item["institution"]
            assert item["evidence"]
            assert normalized(item["evidence"]) in source
            assert normalized(item["evidence"]) not in {"formation", "formations", "education"}

        for item in record["experiences"]:
            assert item["position"] or item["organization"]
            assert item["evidence"]
            assert normalized(item["evidence"]) in source
            assert normalized(item["evidence"]) not in {"experience", "experiences", "emploi"}


def test_skill_labels_cover_each_pdf_competences_line_without_inventing_examples():
    data = json.loads(GROUND_TRUTH.read_text(encoding="utf-8"))
    records = {record["filename"]: record for record in data["records"]}

    # Le contrôle ligne-à-ligne s’applique au corpus initial, aux rubriques courtes en liste.
    for filename, record in records.items():
        if not filename.startswith(tuple(f"CV_{number:02d}_" for number in range(1, 31))):
            continue
        lines = [line.strip() for line in read_pdf(DEMO_DIR / filename).splitlines() if line.strip()]
        section_index = next(index for index, line in enumerate(lines) if normalized(line) == "competences")
        source_skills = [skill.strip() for skill in lines[section_index + 1].split(",") if skill.strip()]
        assert [normalized(item["name"]) for item in record["skills"]] == [normalized(skill) for skill in source_skills]

    # Les nouveaux PDF contiennent certains exemples hors dictionnaire demandés.
    corpus = normalized("\n".join(read_pdf(path) for path in DEMO_DIR.glob("*.pdf")))
    labels = normalized(" ".join(item["name"] for record in records.values() for item in record["skills"]))
    for present_example in ("Wireshark", "TCP/IP", "Figma", "Selenium", "Kotlin"):
        assert normalized(present_example) in corpus
        assert normalized(present_example) in labels
    assert normalized("Wi-Fi") not in corpus


def test_ambiguous_target_roles_are_not_fabricated_as_experiences():
    data = json.loads(GROUND_TRUTH.read_text(encoding="utf-8"))
    records = {record["filename"]: record for record in data["records"]}
    target_only = [
        *(f"CV_{number:02d}_" for number in range(1, 7)),
        *(f"CV_{number:02d}_" for number in range(19, 22)),
        *(f"CV_{number:02d}_" for number in range(25, 28)),
    ]
    for prefix in target_only:
        record = next(value for filename, value in records.items() if filename.startswith(prefix))
        assert record["experiences"] == []


def test_labels_are_not_used_to_expand_the_extractor_vocabulary():
    # Les exemples absents des PDF ne sont pas ajoutés au dictionnaire de l’extracteur.
    current_vocab = {normalized(skill) for skill in SKILLS}
    for absent_example in ("Wireshark", "Wi-Fi", "TCP/IP", "Figma", "Selenium", "Kotlin"):
        assert normalized(absent_example) not in current_vocab
