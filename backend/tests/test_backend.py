import json
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.main import app
from app.db.session import Base, get_db
from app.core.config import settings
from app.services import matching

@pytest.fixture
def client(tmp_path, monkeypatch):
    # Base fichier (et non mémoire partagée) : le worker d'analyse et les requêtes de test utilisent des connexions distinctes.
    engine=create_engine(f"sqlite:///{tmp_path/'test.db'}",connect_args={"check_same_thread":False,"timeout":30})
    Base.metadata.create_all(engine)
    TestingSession=sessionmaker(bind=engine,autoflush=False,expire_on_commit=False)
    def override_db():
        db=TestingSession()
        try: yield db
        finally: db.close()
    app.dependency_overrides[get_db]=override_db
    monkeypatch.setattr(settings,"upload_dir",str(tmp_path/"uploads"))
    # Le worker d'analyse ouvre sa propre session : on la dirige vers la base de test.
    monkeypatch.setattr("app.api.v1.router.SessionLocal",TestingSession)
    with TestClient(app) as c: yield c
    app.dependency_overrides.clear(); Base.metadata.drop_all(engine); engine.dispose()

def test_health_and_ai_status(client,monkeypatch):
    assert client.get("/health").json()=={"status":"ok"}
    monkeypatch.setattr(matching,"_ollama_probe",lambda timeout=3:{"available":True,"model_available":True,"models":["qwen2.5:3b"]})
    data=client.get("/api/v1/ai/status").json()
    assert data["ollama"]["available"] is True
    assert set(x["name"] for x in data["spacy"])=={"fr_core_news_sm","en_core_web_sm"}
    assert "loaded" in data["embeddings"]

def test_ollama_rejects_invented_evidence(monkeypatch):
    class FakeResponse:
        def __enter__(self): return self
        def __exit__(self,*a): pass
        def read(self): return b'{"message":{"content":"{\\"status\\":\\"found\\",\\"evidence\\":\\"preuve inventee\\",\\"explanation\\":\\"ok\\"}"}}'
    monkeypatch.setattr(matching.urllib.request,"urlopen",lambda *a,**k:FakeResponse())
    assert matching._ask_ollama("Python","Expérience réelle de Java",None) is None
    assert matching.verify_ai_evidence("Expérience réelle","Mon CV: Expérience réelle de Java")
    assert not matching.verify_ai_evidence("Expérience inventée","Mon CV: Expérience réelle de Java")

def test_ollama_accepts_only_literal_evidence(monkeypatch):
    payload={"message":{"content":json.dumps({"status":"found","evidence":"Python en projet universitaire","explanation":"Mention littérale."})}}
    class FakeResponse:
        def __enter__(self): return self
        def __exit__(self,*a): pass
        def read(self): return json.dumps(payload).encode()
    monkeypatch.setattr(matching.urllib.request,"urlopen",lambda *a,**k:FakeResponse())
    result=matching._ask_ollama("Python","Python en projet universitaire",None)
    assert result["evidence"]=="Python en projet universitaire"

def test_degraded_keyword_pipeline(monkeypatch):
    monkeypatch.setattr(settings,"ollama_enabled",False)
    monkeypatch.setattr(matching,"_embedding_similarity",lambda *a:(None,None))
    monkeypatch.setattr(matching,"_lemma",lambda *a:None)
    result=matching.analyze_requirement("Python","Projet étudiant : Python et SQL.")
    assert result["status"]=="found" and result["method"]=="keyword"
    assert result["evidence"]=="Python"
    assert matching.analyze_requirement("React","Projet étudiant : Python.")["status"]=="not_found"

def test_upload_signature_and_size(client,monkeypatch):
    candidate=client.post("/api/v1/candidates",json={"name":"Personne Fictive"}).json()
    invalid=client.post(f"/api/v1/candidates/{candidate['id']}/cvs",files={"file":("faux.pdf",b"pas un pdf","application/pdf")})
    assert invalid.status_code==400
    monkeypatch.setattr(settings,"max_upload_size_mb",1)
    too_large=client.post(f"/api/v1/candidates/{candidate['id']}/cvs",files={"file":("gros.pdf",b"%PDF-"+b"a"*(1024*1024),"application/pdf")})
    assert too_large.status_code==400


# ----------------------------------------------------------------------------
# Nom du propriétaire extrait du CV, endpoints /cvs, relecture humaine
# ----------------------------------------------------------------------------
import io
from docx import Document
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from app.services.documents import extract_candidate_name

def make_pdf(text: str) -> bytes:
    buf = io.BytesIO(); pdf = canvas.Canvas(buf, pagesize=A4); y = 800
    for line in text.splitlines():
        pdf.setFont("Helvetica", 10); pdf.drawString(48, y, line.encode("latin-1", "replace").decode("latin-1")); y -= 16
    pdf.save(); return buf.getvalue()

def make_docx(text: str) -> bytes:
    buf = io.BytesIO(); doc = Document()
    for line in text.splitlines(): doc.add_paragraph(line)
    doc.save(buf); return buf.getvalue()

@pytest.mark.parametrize("text,filename,expected", [
    ("Alexandre Rivière\nProfil étudiant\nPython, SQL", "cv.pdf", ("Alexandre Rivière", "extracted")),
    ("CURRICULUM VITAE\nRAKOTO Jean Marie\nDéveloppeur Web\nAntananarivo, Madagascar", "cv.pdf", ("Rakoto Jean Marie", "extracted")),
    ("Développeur Full Stack\nMialy Rasoanaivo\n+261 34 00 000 00", "cv.pdf", ("Mialy Rasoanaivo", "extracted")),
    ("Jean Rakoto | Développeur Python | Antananarivo\nPython", "cv.pdf", ("Jean Rakoto", "extracted")),
    ("Nom : RANDRIA\nPrénoms : Fanja Hery\nNé le 12/05/2001", "cv.docx", ("Fanja Hery Randria", "extracted")),
    ("PROFIL\nÉtudiant en informatique\nmaria.dupont@example.com", "cv.pdf", ("Maria Dupont", "needs_confirmation")),
    ("Compétences\nPython, Java\nExpérience\nStage", "CV_Rabe_Tahina.pdf", ("Rabe Tahina", "needs_confirmation")),
    ("Compétences\nPython, Java", "scan001.pdf", ("Nom à confirmer", "needs_confirmation")),
])
def test_candidate_name_extraction(text, filename, expected):
    assert extract_candidate_name(text, filename) == expected

def test_upload_cv_extracts_owner_name_and_lists(client):
    pdf = make_pdf("Alexandre Rivière\nCompétences : Python, SQL, Git\nFormation : Licence informatique")
    created = client.post("/api/v1/cvs", files={"file": ("cv-alex.pdf", pdf, "application/pdf")})
    assert created.status_code == 201
    body = created.json()
    assert body["candidate_name"] == "Alexandre Rivière" and body["name_status"] == "extracted" and body["skills_count"] == 3
    assert set(body) == {"id", "candidate_name", "filename", "uploaded_at", "name_status", "skills_count"}
    listing = client.get("/api/v1/cvs").json()
    assert [c["id"] for c in listing] == [body["id"]] and listing[0]["candidate_name"] == "Alexandre Rivière"
    detail = client.get(f"/api/v1/cvs/{body['id']}").json()
    assert detail["name_status"] == "extracted" and detail["candidate_name"] == "Alexandre Rivière" and "Python" in detail["extracted_text"]

def test_unknown_name_needs_confirmation_then_patch_and_analysis_gate(client, monkeypatch):
    monkeypatch.setattr(settings, "ollama_enabled", False)
    monkeypatch.setattr(matching, "_embedding_similarity", lambda *a: (None, None))
    monkeypatch.setattr(matching, "_lemma", lambda *a: None)
    docx = make_docx("Compétences\nPython, Git\nStage de découverte")
    cv = client.post("/api/v1/cvs", files={"file": ("scan001.docx", docx, "application/octet-stream")}).json()
    assert cv["name_status"] == "needs_confirmation"
    offer = client.post("/api/v1/offers", json={"title": "Stage API", "requirements": [{"skill": "Python", "required": True}]}).json()
    blocked = client.post("/api/v1/analyses/batch", json={"offer_id": offer["id"], "cv_ids": [cv["id"]]})
    assert blocked.status_code == 422 and "Nom du propriétaire" in blocked.json()["detail"]
    assert client.patch(f"/api/v1/cvs/{cv['id']}", json={"candidate_name": "  "}).status_code == 422
    renamed = client.patch(f"/api/v1/cvs/{cv['id']}", json={"candidate_name": "  Mialy Rasoanaivo "})
    assert renamed.status_code == 200 and renamed.json()["candidate_name"] == "Mialy Rasoanaivo" and renamed.json()["name_status"] == "extracted"
    assert client.get("/api/v1/cvs").json()[0]["name_status"] == "extracted"
    ok = client.post("/api/v1/analyses/batch", json={"offer_id": offer["id"], "cv_ids": [cv["id"]]})
    assert ok.status_code == 202
    _wait_batch(client, ok.json()["batch_id"])

def test_upload_rejects_unreadable_and_empty_documents(client):
    assert client.post("/api/v1/cvs", files={"file": ("a.pdf", b"%PDF-1.4 corrompu", "application/pdf")}).status_code == 400
    empty = make_pdf("")
    response = client.post("/api/v1/cvs", files={"file": ("vide.pdf", empty, "application/pdf")})
    assert response.status_code == 400 and "texte" in response.json()["detail"].lower()
    assert client.post("/api/v1/cvs", files={"file": ("x.txt", b"hello", "text/plain")}).status_code == 400

def test_delete_cv_removes_orphan_candidate(client):
    pdf = make_pdf("Noa Lefèvre\nPython")
    cv = client.post("/api/v1/cvs", files={"file": ("noa.pdf", pdf, "application/pdf")}).json()
    assert len(client.get("/api/v1/candidates").json()) == 1
    assert client.delete(f"/api/v1/cvs/{cv['id']}").status_code == 204
    assert client.get("/api/v1/cvs").json() == [] and client.get("/api/v1/candidates").json() == []

def test_validation_error_exposes_readable_detail(client):
    response = client.post("/api/v1/offers", json={"title": ""})
    assert response.status_code == 422 and "title" in response.json()["detail"] and response.json()["error"]["code"] == "validation_error"

def _wait_batch(client, batch_id):
    import time
    for _ in range(200):
        if client.get(f"/api/v1/analyses/{batch_id}").json()["status"] in ("completed", "error"): return
        time.sleep(0.05)
    raise AssertionError("analyse non terminée")

def _run_analysis(client, monkeypatch, cv_text="Alexandre Rivière\nCompétences : Python et SQL"):
    monkeypatch.setattr(settings, "ollama_enabled", False)
    monkeypatch.setattr(matching, "_embedding_similarity", lambda *a: (None, None))
    monkeypatch.setattr(matching, "_lemma", lambda *a: None)
    cv = client.post("/api/v1/cvs", files={"file": ("cv.pdf", make_pdf(cv_text), "application/pdf")}).json()
    offer = client.post("/api/v1/offers", json={"title": "Stage", "requirements": [{"skill": "Python", "required": True}, {"skill": "React", "required": False}]}).json()
    batch = client.post("/api/v1/analyses/batch", json={"offer_id": offer["id"], "cv_ids": [cv["id"]]}).json()
    import time
    for _ in range(100):
        results = client.get(f"/api/v1/analyses/{batch['batch_id']}/results").json()
        if results["cvs"][0]["item_status"] in ("completed", "error"): break
        time.sleep(0.05)
    return cv, results

def test_review_semantics_confirm_remove_add(client, monkeypatch):
    cv, results = _run_analysis(client, monkeypatch)
    assert results["cvs"][0]["candidate_name"] == "Alexandre Rivière"
    cells = {c["skill"]: c for c in results["cvs"][0]["results"]}
    assert cells["Python"]["status"] == "found" and cells["React"]["status"] == "not_found"
    assert cells["Python"]["review_status"] == "unreviewed"
    # CONFIRM ne fabrique jamais de preuve : un « non trouvé » confirmé reste « non trouvé ».
    confirm = client.post(f"/api/v1/results/{cells['React']['result_id']}/review", json={"action": "CONFIRM"}).json()
    assert confirm["status"] == "not_found" and confirm["evidence"] is None and confirm["review_status"] == "reviewed" and confirm["truth_match"] is False
    # REMOVE sur un « non trouvé » : conflit explicite, pas de no-op silencieux.
    conflict = client.post(f"/api/v1/results/{cells['React']['result_id']}/review", json={"action": "REMOVE", "note": "Retrait demandé"})
    assert conflict.status_code == 409 and "non trouvé" in conflict.json()["detail"]
    # ADD : extrait exact obligatoire.
    bad = client.post(f"/api/v1/results/{cells['React']['result_id']}/review", json={"action": "ADD", "evidence_text": "React avancé"})
    assert bad.status_code == 422
    # REMOVE sur un « trouvé » : le résultat devient « non trouvé » et la preuve retirée est tracée.
    removed = client.post(f"/api/v1/results/{cells['Python']['result_id']}/review", json={"action": "REMOVE", "note": "Preuve incorrecte"}).json()
    assert removed["status"] == "not_found" and removed["evidence"] is None and removed["truth_match"] is False
    detail = client.get(f"/api/v1/results/{cells['Python']['result_id']}").json()
    assert detail["corrections"][0]["action"] == "REMOVE" and detail["corrections"][0]["evidence_text"] == "Python"
    added = client.post(f"/api/v1/results/{cells['Python']['result_id']}/review", json={"action": "ADD", "evidence_text": "Python et SQL", "note": "Preuve retrouvée"}).json()
    assert added["status"] == "found" and added["method"] == "human" and added["evidence"] == "Python et SQL"
    ev = client.get("/api/v1/evaluation").json()
    assert ev["annotations"] == 2 and ev["metrics"] is not None
    assert ev["by_method"]["keyword"]["annotations"] == 2


def test_delete_cv_cascades_analysis_history(client, monkeypatch):
    """Supprimer un CV supprime aussi les résultats d'analyse qui le référencent ; les lots vides disparaissent, les autres CV restent."""
    monkeypatch.setattr(settings, "ollama_enabled", False)
    monkeypatch.setattr(matching, "_embedding_similarity", lambda *a: (None, None))
    monkeypatch.setattr(matching, "_lemma", lambda *a: None)
    cv_a = client.post("/api/v1/cvs", files={"file": ("a.pdf", make_pdf("Alexandre Rivière\nCompétences : Python et SQL"), "application/pdf")}).json()
    cv_b = client.post("/api/v1/cvs", files={"file": ("b.pdf", make_pdf("Mialy Rasoanaivo\nCompétences : Python et React"), "application/pdf")}).json()
    offer = client.post("/api/v1/offers", json={"title": "Stage", "requirements": [{"skill": "Python", "required": True}]}).json()
    both = client.post("/api/v1/analyses/batch", json={"offer_id": offer["id"], "cv_ids": [cv_a["id"], cv_b["id"]]}).json()["batch_id"]
    only_a = client.post("/api/v1/analyses/batch", json={"offer_id": offer["id"], "cv_ids": [cv_a["id"]]}).json()["batch_id"]
    _wait_batch(client, both); _wait_batch(client, only_a)
    cell = client.get(f"/api/v1/analyses/{both}/results").json()["cvs"][0]["results"][0]
    client.post(f"/api/v1/results/{cell['result_id']}/review", json={"action": "CONFIRM"})  # une relecture à supprimer aussi
    assert client.delete(f"/api/v1/cvs/{cv_a['id']}").status_code == 204
    assert client.get(f"/api/v1/cvs/{cv_a['id']}").status_code == 404
    # lot ne contenant que ce CV : supprimé ; lot mixte : conservé avec le seul CV restant
    assert client.get(f"/api/v1/analyses/{only_a}").status_code == 404
    remaining = client.get(f"/api/v1/analyses/{both}/results").json()["cvs"]
    assert [c["candidate_name"] for c in remaining] == ["Mialy Rasoanaivo"]
    assert [b["id"] for b in client.get("/api/v1/analyses").json()] == [both]
    assert client.get(f"/api/v1/results/{cell['result_id']}").status_code == 404
    assert client.get("/api/v1/evaluation").json()["annotations"] == 0
    # le dernier CV du dernier lot : tout disparaît proprement
    assert client.delete(f"/api/v1/cvs/{cv_b['id']}").status_code == 204
    assert client.get("/api/v1/analyses").json() == [] and client.get("/api/v1/cvs").json() == []

def test_delete_cv_refused_while_analysis_is_running(client):
    from app.api.v1 import router as router_module
    from app.models import AnalysisBatch, AnalysisItem
    cv = client.post("/api/v1/cvs", files={"file": ("a.pdf", make_pdf("Noa Lefèvre\nPython"), "application/pdf")}).json()
    offer = client.post("/api/v1/offers", json={"title": "Stage", "requirements": [{"skill": "Python", "required": True}]}).json()
    with router_module.SessionLocal() as db:  # lot « en cours » créé sans lancer le worker (session de test)
        batch = AnalysisBatch(offer_id=offer["id"]); db.add(batch); db.flush()
        db.add(AnalysisItem(batch_id=batch.id, cv_id=cv["id"], status="running")); db.commit()
    response = client.delete(f"/api/v1/cvs/{cv['id']}")
    assert response.status_code == 409 and "en cours" in response.json()["detail"]

     
CV_SUMMARY_TEXT = "Noa Lefèvre\nCompétences\nPython, MySQL, React\nFormation\nActuellement en troisième année de Licence en\nInformatique\nStage\nStagiaire développeur web, Mada Lab 2024"

def _fake_ollama(monkeypatch, answer):
    from app.services import cv_summary
    cv_summary._cache.clear()
    monkeypatch.setattr(cv_summary, "_call_ollama", lambda system, cv_text, name: answer)

def test_cv_ai_summary_ai_answer_is_third_person_and_verified(client, monkeypatch):
    cv = client.post("/api/v1/cvs", files={"file": ("a.pdf", make_pdf(CV_SUMMARY_TEXT), "application/pdf")}).json()
    _fake_ollama(monkeypatch, {"summary": "J'ai trouvé des compétences web.", "groups": [{"category": "Langages", "sentence": "J'ai vu Python.", "skills": ["Python", "Cobol"]}, {"category": "Fantôme", "sentence": "x", "skills": ["Zzz"]}]})
    data = client.get(f"/api/v1/cvs/{cv['id']}/ai-summary?section=skills").json()
    assert data["source"] == "ai"
    assert [g["skills"] for g in data["groups"]] == [["Python"]]  # « Cobol » et le groupe fantôme sont écartés
    text = json.dumps(data, ensure_ascii=False)
    assert "J'ai" not in text and "Le CV du candidat" in data["groups"][0]["sentence"]

def test_cv_ai_summary_drops_items_with_invented_quotes(client, monkeypatch):
    cv = client.post("/api/v1/cvs", files={"file": ("a.pdf", make_pdf(CV_SUMMARY_TEXT), "application/pdf")}).json()
    _fake_ollama(monkeypatch, {"summary": "Le CV montre un parcours en informatique.", "education": [{"title": "Licence en Informatique", "sentence": "Le candidat est en troisième année de Licence en Informatique.", "quote": None}, {"title": "Master", "sentence": "Le candidat a un master.", "quote": "Master inexistant"}], "experience": []})
    data = client.get(f"/api/v1/cvs/{cv['id']}/ai-summary?section=career").json()
    assert data["source"] == "ai" and [e["title"] for e in data["education"]] == ["Licence en Informatique"]

def test_cv_ai_summary_fallback_without_ollama(client, monkeypatch):
    cv = client.post("/api/v1/cvs", files={"file": ("a.pdf", make_pdf(CV_SUMMARY_TEXT), "application/pdf")}).json()
    _fake_ollama(monkeypatch, None)
    skills = client.get(f"/api/v1/cvs/{cv['id']}/ai-summary?section=skills").json()
    assert skills["source"] == "fallback" and "Python" in json.dumps(skills) and "J'ai" not in json.dumps(skills)
    career = client.get(f"/api/v1/cvs/{cv['id']}/ai-summary?section=career").json()
    assert career["source"] == "fallback" and any("Licence en Informatique" in e["title"] for e in career["education"])
    assert client.get("/api/v1/cvs/9999/ai-summary").status_code == 404
    assert client.get(f"/api/v1/cvs/{cv['id']}/ai-summary?section=autre").status_code == 422


@pytest.mark.parametrize("source,expected", [
    ("Bonne maitrise du SGBD Mysql", ("MySQL", "bonne maîtrise")),
    ("Bonne maîtrise de la cybersécurité", ("cybersécurité", "bonne maîtrise")),
    ("Connaissance de la React JS", ("React", None)),
    ("React JS", ("React", None)),
    ("Expérience d'Oracle", ("Oracle", None)),
    ("Java - avancé", ("Java", "avancé")),
])
def test_normalize_requirement_french_articles_and_aliases(source, expected):
    assert matching.normalize_requirement(source) == expected


def test_review_note_required_and_set_status_preserves_automatic_fields(client, monkeypatch):
    _, results = _run_analysis(client, monkeypatch, "Alexandre Rivière\nCompétences : Python, SQL")
    python = next(cell for cell in results["cvs"][0]["results"] if cell["skill"] == "Python")
    url = f"/api/v1/results/{python['result_id']}/review"
    assert client.post(url, json={"action": "REMOVE"}).status_code == 422
    assert client.post(url, json={"action": "REMOVE", "note": "ab"}).status_code == 422
    detail_before = client.get(f"/api/v1/results/{python['result_id']}").json()
    changed = client.post(url, json={"action": "SET_STATUS", "final_status": "partial"})
    assert changed.status_code == 422
    assert client.post(url, json={"action": "SET_STATUS", "final_status": "partial", "note": "xy"}).status_code == 422
    updated = client.post(url, json={"action": "SET_STATUS", "final_status": "partial", "note": "Contexte à vérifier"})
    assert updated.status_code == 200
    assert updated.json()["status"] == "partial"
    assert updated.json()["method"] == detail_before["method"]
    detail_after = client.get(f"/api/v1/results/{python['result_id']}").json()
    assert detail_after["explanation"] == detail_before["explanation"]
    # Si SET_STATUS ne modifie pas le statut, la note reste facultative.
    unchanged = client.post(url, json={"action": "SET_STATUS", "final_status": "partial"})
    assert unchanged.status_code == 200
    assert unchanged.json()["method"] == detail_before["method"]
    assert client.post(url, json={"action": "REMOVE", "note": "Retrait justifié"}).status_code == 200


def test_add_review_requires_note(client, monkeypatch):
    _, results = _run_analysis(client, monkeypatch, "Alexandre Rivière\nCompétences : Python, React")
    react = next(cell for cell in results["cvs"][0]["results"] if cell["skill"] == "React")
    url = f"/api/v1/results/{react['result_id']}/review"
    assert client.post(url, json={"action": "ADD", "evidence_text": "React"}).status_code == 422
    assert client.post(url, json={"action": "ADD", "evidence_text": "React", "note": "no"}).status_code == 422
    added = client.post(url, json={"action": "ADD", "evidence_text": "React", "note": "Mention vérifiée"})
    assert added.status_code == 200 and added.json()["status"] == "found"


def test_extraction_metrics_use_filename_and_immutable_auto_snapshot(client, monkeypatch):
    # Créer d'abord un autre CV pour que le CV attendu ait un cv_id différent de la vérité terrain.
    first = client.post("/api/v1/cvs", files={"file": ("autre.pdf", make_pdf("Noa Lefèvre\nCompétences : Docker"), "application/pdf")})
    assert first.status_code == 201
    filename = "CV_01_Andry_Rakotoarisoa_D_veloppeur_Web_Full_Stack_Junior.pdf"
    text = "Andry Rakotoarisoa\nCompétences : JavaScript, TypeScript, SQL, PostgreSQL, React, Git, API REST"
    cv = client.post("/api/v1/cvs", files={"file": (filename, make_pdf(text), "application/pdf")}).json()
    assert cv["id"] != 1
    before = client.get("/api/v1/evaluation").json()["extraction"]
    assert before["records"] in (0, 1)
    detail = client.get(f"/api/v1/cvs/{cv['id']}").json()
    javascript = next(skill for skill in detail["skills"] if skill["name"] == "JavaScript")
    correction = client.post(f"/api/v1/cvs/{cv['id']}/extraction-corrections", json={
        "field": "skills", "action": "REMOVE", "item_id": javascript["id"],
        "value": "JavaScript", "note": "Correction de test",
    })
    assert correction.status_code == 200
    after = client.get("/api/v1/evaluation").json()["extraction"]
    assert after == before

def test_extraction_correction_rejects_whitespace_only_note(client):
    cv = client.post("/api/v1/cvs", files={"file": ("notes.pdf", make_pdf("Noa Lefèvre\nCompétences : Python"), "application/pdf")}).json()
    response = client.post(f"/api/v1/cvs/{cv['id']}/extraction-corrections", json={
        "field": "skills", "action": "ADD", "value": "Python", "evidence": "Python", "note": "   ",
    })
    assert response.status_code == 422

def test_education_and_experience_auto_snapshots_survive_human_edits(client):
    from app.api.v1 import router as router_module
    from app.models import CVEducationAuto, CVExperienceAuto
    text = "Noa Lefèvre\nFormation : Licence en Informatique, Université de Tana\nExpérience : Développeuse web chez Mada Lab"
    cv = client.post("/api/v1/cvs", files={"file": ("snapshot-test.pdf", make_pdf(text), "application/pdf")}).json()
    detail = client.get(f"/api/v1/cvs/{cv['id']}").json()
    assert detail["education"] and detail["experience"]
    with router_module.SessionLocal() as db:
        before_education = [row.text for row in db.query(CVEducationAuto).filter_by(cv_id=cv["id"]).all()]
        before_experience = [row.text for row in db.query(CVExperienceAuto).filter_by(cv_id=cv["id"]).all()]
    assert before_education and before_experience
    for field, item, fields in (
        ("education", detail["education"][0], {"degree": "Master fictif", "institution": "Université Démo", "year": "2025"}),
        ("experience", detail["experience"][0], {"position": "Ingénieure QA", "organization": "Studio Démo", "period": "2023–2024", "description": "Tests"}),
    ):
        response = client.post(f"/api/v1/cvs/{cv['id']}/extraction-corrections", json={
            "field": field, "action": "UPDATE", "item_id": item["id"], "value": "Correction humaine", "fields": fields, "note": "Validation manuelle",
        })
        assert response.status_code == 200
        updated = response.json()[field][0]
        assert {key: updated[key] for key in fields} == fields
    with router_module.SessionLocal() as db:
        assert [row.text for row in db.query(CVEducationAuto).filter_by(cv_id=cv["id"]).all()] == before_education
        assert [row.text for row in db.query(CVExperienceAuto).filter_by(cv_id=cv["id"]).all()] == before_experience

def test_structured_upload_keeps_target_title_separate_from_empty_history(client):
    text = "Ari Démo\nPROFIL\nÀ la recherche d'une première expérience.\nEXPÉRIENCE\nDéveloppeur Web Junior"
    candidate = client.post("/api/v1/candidates", json={"name": "Ari Démo"}).json()
    response = client.post(f"/api/v1/candidates/{candidate['id']}/cvs", files={
        "file": ("cible.pdf", make_pdf(text), "application/pdf"),
    })
    assert response.status_code == 201
    body = response.json()
    assert body["target_title"] == "Développeur Web Junior"
    assert body["education"] == [] and body["experience"] == []

def test_open_vocabulary_candidates_can_be_confirmed_or_rejected(client):
    from app.api.v1 import router as router_module
    from app.models import CVSkillAuto
    candidate = client.post("/api/v1/candidates", json={"name": "Noa Fictive"}).json()
    response = client.post(f"/api/v1/candidates/{candidate['id']}/cvs", files={
        "file": ("oov.pdf", make_pdf("Noa Fictive\nCOMPÉTENCES\nFigma, Selenium, Postman"), "application/pdf"),
    })
    assert response.status_code == 201
    cv = response.json()
    suggestions = {item["name"]: item for item in cv["skills"] if item["status"] == "to_verify"}
    assert {"Figma", "Selenium", "Postman"} <= set(suggestions)
    for name, action, expected in (("Figma", "confirm", "confirmed"), ("Selenium", "reject", "rejected")):
        item = suggestions[name]
        review = client.post(f"/api/v1/cvs/{cv['id']}/skills/{item['id']}/review", json={"action": action})
        assert review.status_code == 200 and review.json()["status"] == expected
    refreshed = client.get(f"/api/v1/cvs/{cv['id']}").json()
    assert {item["name"]: item["status"] for item in refreshed["skills"]}["Figma"] == "confirmed"
    assert {item["name"]: item["status"] for item in refreshed["skills"]}["Selenium"] == "rejected"
    with router_module.SessionLocal() as db:
        automatic = {row.name: row.status for row in db.query(CVSkillAuto).filter_by(cv_id=cv["id"]).all()}
    assert automatic["Figma"] == automatic["Selenium"] == "to_verify"

def test_experience_without_dates_requires_explicit_organization(client):
    candidate = client.post("/api/v1/candidates", json={"name": "Mia Fictive"}).json()
    text = "Mia Fictive\nEXPÉRIENCE PROFESSIONNELLE\nDéveloppeuse web chez Studio Démo\nPROFIL\nIngénieure QA en recherche"
    response = client.post(f"/api/v1/candidates/{candidate['id']}/cvs", files={
        "file": ("sans-dates.pdf", make_pdf(text), "application/pdf"),
    })
    assert response.status_code == 201
    body = response.json()
    assert len(body["experience"]) == 1
    assert body["experience"][0]["position"] == "Développeuse web"
    assert body["experience"][0]["organization"] == "Studio Démo"
    assert body["experience"][0]["period"] == ""

def test_extraction_metrics_three_dimensions_normalization_and_false_negatives():
    from app.services.extraction_evaluation import evaluate_extraction
    records = [{
        "filename": "same-name.pdf", "candidate": "Céline Exemple",
        "skills": [
            {"name": "Sécurité réseau", "evidence": "Connaissances : sécurité réseau"},
            {"name": "Docker", "evidence": "Projet Docker"},
        ],
        "education": [{"degree": "Licence", "institution": "Université de Tana", "evidence": "Licence — Université de Tana"}],
        "experiences": [{"position": "Développeuse", "organization": "Mada Lab", "evidence": "Développeuse chez Mada Lab"}],
    }]
    # Le cv_id est volontairement opaque : l’association des annotations passe uniquement par filename.
    result = evaluate_extraction(records, {"same-name.pdf": (917, "Autre nom")},
        {917: [("SÉCURITÉ RESEAU", "sécurité réseau"), ("Java", "Java")]},
        {917: [json.dumps({"degree": "LICENCE", "institution": "UNIVERSITE de TANA"})]},
        {917: [json.dumps({"position": "DEVELOPPEUSE", "organization": "MADA LAB"})]})
    assert result["records"] == 1
    assert result["skills"] == {"precision": 0.5, "recall": 0.5, "f1": 0.5, "tp": 1, "fp": 1, "fn": 1}
    assert result["education"]["tp"] == 1 and result["education"]["fp"] == result["education"]["fn"] == 0
    assert result["experiences"]["tp"] == 1 and result["experiences"]["fp"] == result["experiences"]["fn"] == 0
    assert result["false_negatives"] == [{"filename": "same-name.pdf", "candidate": "Céline Exemple", "skill": "Docker", "evidence": "Projet Docker"}]

def test_extraction_metrics_empty_annotations_and_cvs_are_safe():
    from app.services.extraction_evaluation import evaluate_extraction
    result = evaluate_extraction([], {}, {}, {}, {})
    assert result["records"] == 0 and result["false_negatives"] == []
    for field in ("skills", "education", "experiences", "experiences_with_missing_organization_tolerated"):
        assert result[field] == {"precision": None, "recall": None, "f1": None, "tp": 0, "fp": 0, "fn": 0}

def test_seed_modes_and_offer_families(monkeypatch):
    from scripts.seed_demo import OFFERS, configure_modes
    from app.services import matching
    monkeypatch.setattr(settings, "ollama_enabled", True)
    monkeypatch.setattr(settings, "spacy_enabled", True)
    monkeypatch.setattr(settings, "embeddings_enabled", True)
    assert configure_modes() == {"ollama_enabled": False, "spacy_enabled": False, "embeddings_enabled": False}
    assert configure_modes(with_ai=True) == {"ollama_enabled": True, "spacy_enabled": True, "embeddings_enabled": True}
    assert matching._embedding_similarity.__name__ == "_embedding_similarity" and matching._lemma.__name__ == "_lemma"
    assert len(OFFERS) == 6 and len({offer["title"] for offer in OFFERS}) == 6
    network = next(offer for offer in OFFERS if "Réseaux" in offer["title"])
    requirements = dict(network["requirements"])
    for skill in ("TCP/IP", "Wireshark", "Linux", "Pare-feu", "Sécurité réseau"):
        assert requirements[skill]
    mobile_qa = next(offer for offer in OFFERS if "Mobile / QA" in offer["title"])
    mobile_requirements = dict(mobile_qa["requirements"])
    assert set(mobile_requirements) == {"React Native", "Flutter", "Selenium", "Postman"}
    web = next(offer for offer in OFFERS if "Full Stack" in offer["title"])
    web_requirements = dict(web["requirements"])
    assert set(web_requirements) == {"JavaScript", "TypeScript", "React", "SQL", "API REST"}

def test_seed_upsert_removes_old_mobile_requirements_from_full_stack(client):
    from app.api.v1 import router as router_module
    from app.models import Offer, Requirement
    from scripts.seed_demo import upsert_offers
    with router_module.SessionLocal() as db:
        old = Offer(title="Développeur Full Stack Web — Démo", description="ancienne version",
                    requirements=[Requirement(skill=skill, required=True) for skill in
                                  ("JavaScript", "React", "React Native", "Flutter", "Selenium", "Postman")])
        db.add(old); db.commit()
        offer_ids = upsert_offers(db)
        actual = db.query(Requirement.skill).filter_by(offer_id=old.id).all()
        assert set(offer_ids) == {row[0] for row in db.query(Offer.id).all()}
        assert {row[0] for row in actual} == {"JavaScript", "TypeScript", "React", "SQL", "API REST"}

def test_seed_compares_all_demo_cvs_against_every_offer(client, monkeypatch):
    from sqlalchemy import select
    from sqlalchemy.orm import selectinload
    from app.api.v1 import router as router_module
    from app.models import AnalysisBatch, Candidate, CV
    from scripts.seed_demo import analyze_each_offer, upsert_offers

    with router_module.SessionLocal() as db:
        cv_ids = []
        for index in range(40):
            candidate = Candidate(name=f"Candidat démo {index + 1}")
            cv = CV(candidate=candidate, filename=f"CV_{index + 1:02d}_demo.pdf",
                     stored_name=f"demo-{index + 1:02d}.pdf", content_type="application/pdf",
                     extracted_text="CV de test")
            db.add(cv)
            db.flush()
            cv_ids.append(cv.id)
        db.commit()
        offer_ids = upsert_offers(db)
        monkeypatch.setattr(router_module, "_run_item", lambda item_id: None)
        analyze_each_offer(db, offer_ids, cv_ids)
        batches = db.scalars(select(AnalysisBatch).options(selectinload(AnalysisBatch.items))
                             .where(AnalysisBatch.offer_id.in_(offer_ids))).all()
        assert len(batches) == 6
        expected_cvs = set(cv_ids)
        assert all({item.cv_id for item in batch.items} == expected_cvs for batch in batches)


def test_evaluation_endpoint_exposes_reference_block(client):
    data = client.get("/api/v1/evaluation").json()
    assert "reference" in data and data["reference"]["evaluated"] == 0


def test_export_endpoints_are_removed(client):
    assert client.get("/api/v1/evaluation/export.csv").status_code == 404
    assert client.get("/api/v1/analyses/1/export.csv").status_code == 404
    assert client.get("/api/v1/analyses/1/export.pdf").status_code == 404


def test_analysis_makes_one_llm_call_per_cv_with_an_online_provider(client, monkeypatch):
    import json as _json
    from app.services import llm

    class _Reply:
        def __init__(self, payload): self.payload = payload
        def read(self): return _json.dumps(self.payload).encode()
        def __enter__(self): return self
        def __exit__(self, *args): return False

    monkeypatch.setattr(settings, "ollama_enabled", True)
    monkeypatch.setattr(settings, "llm_provider", "openai")
    monkeypatch.setattr(settings, "llm_base_url", "https://api.mistral.ai/v1")
    monkeypatch.setattr(settings, "llm_api_key", "mk-test")
    monkeypatch.setattr(settings, "llm_model", "mistral-small-latest")
    monkeypatch.setattr(settings, "llm_min_interval", 0)
    monkeypatch.setattr(llm, "_cooldown_until", 0.0)
    monkeypatch.setattr(llm.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(matching, "_embedding_similarity", lambda *a: (None, None))
    monkeypatch.setattr(matching, "_lemma", lambda *a: None)
    batch_calls = []

    def fake_urlopen(request, timeout=None):
        body = _json.loads(request.data.decode())
        user = _json.loads(body["messages"][1]["content"]) if body["messages"][1]["content"].startswith("{") else {}
        if "exigences" not in user:  # extraction du nom du candidat
            return _Reply({"choices": [{"message": {"content": _json.dumps({"name": None})}}]})
        batch_calls.append(user)
        entries = [{"id": r["id"], "status": "found" if r["requirement"] == "Python" else "not_found",
                    "evidence": "Python" if r["requirement"] == "Python" else None, "explanation": "Réponse du LLM."} for r in user["exigences"]]
        return _Reply({"choices": [{"message": {"content": _json.dumps({"results": entries})}}]})

    monkeypatch.setattr(llm.urllib.request, "urlopen", fake_urlopen)
    cv = client.post("/api/v1/cvs", files={"file": ("cv.pdf", make_pdf("Alexandre Rivière\nCompétences : Python et SQL"), "application/pdf")}).json()
    offer = client.post("/api/v1/offers", json={"title": "Stage", "requirements": [{"skill": "Python", "required": True}, {"skill": "SQL", "required": True}, {"skill": "React", "required": False}]}).json()
    batch = client.post("/api/v1/analyses/batch", json={"offer_id": offer["id"], "cv_ids": [cv["id"]]}).json()
    _wait_batch(client, batch["batch_id"])
    results = client.get(f"/api/v1/analyses/{batch['batch_id']}/results").json()["cvs"][0]["results"]
    assert len(batch_calls) == 1 and len(batch_calls[0]["exigences"]) == 3  # un appel pour les 3 exigences
    by_skill = {r["skill"]: r for r in results}
    assert by_skill["Python"]["method"] == "llm" and by_skill["Python"]["status"] == "found"
    assert by_skill["React"]["status"] == "not_found" and by_skill["React"]["review_status"] == "unreviewed"