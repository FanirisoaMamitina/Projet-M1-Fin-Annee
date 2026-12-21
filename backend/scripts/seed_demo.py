#!/usr/bin/env python3
"""Charge le jeu de démonstration CV Match AI de façon idempotente.

Exécution depuis le dossier backend : python scripts/seed_demo.py
"""
from __future__ import annotations

import json
import os
import sys
import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))

from alembic import command
from alembic.config import Config
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.db.session import SessionLocal
from app.models import AnalysisBatch, AnalysisItem, Candidate, CV, Offer, Requirement
from app.api.v1 import router as api
from app.services import matching

DEMO_CVS = ROOT / "demo_cvs"
GROUND_TRUTH = ROOT / "data" / "ground_truth.json"
OFFERS = [
    {
        "title": "Développeur Full Stack Web — Démo",
        "description": "Développement d’applications web modernes côté client et serveur.",
        "requirements": [("JavaScript", "intermédiaire"), ("TypeScript", "débutant"), ("React", "intermédiaire"), ("SQL", "débutant"), ("API REST", "débutant")],
    },
    {
        "title": "Développeur Java Backend — Démo",
        "description": "Conception de services backend Java et accès aux bases relationnelles.",
        "requirements": [("Java", "intermédiaire"), ("PostgreSQL", "débutant"), ("SQL", "intermédiaire"), ("Git", "débutant")],
    },
    {
        "title": "Analyste Data & IA — Démo",
        "description": "Préparation de données et premiers cas d’usage d’analyse et d’intelligence artificielle.",
        "requirements": [("Python", "intermédiaire"), ("SQL", "débutant"), ("Pandas", "débutant"), ("Machine Learning", "notions")],
    },
    {
        "title": "Ingénieur DevOps & Systèmes — Démo",
        "description": "Automatisation, conteneurisation et administration Linux.",
        "requirements": [("Docker", "intermédiaire"), ("Linux", "intermédiaire"), ("Git", "débutant")],
    },
    {
        "title": "Technicien Réseaux & Cybersécurité — Démo",
        "description": "Support systèmes et réseaux, avec sensibilisation aux bonnes pratiques de sécurité.",
        "requirements": [("Linux", "débutant"), ("communication", "intermédiaire"), ("TCP/IP", "débutant"), ("Wireshark", "notions"), ("Pare-feu", "débutant"), ("Sécurité réseau", "notions"), ("Windows", "débutant"), ("Help Desk", "débutant")],
    },
    {
        "title": "Développeur Mobile / QA — Démo",
        "description": "Développement mobile multiplateforme et assurance qualité logicielle.",
        "requirements": [("React Native", "débutant"), ("Flutter", "débutant"), ("Selenium", "notions"), ("Postman", "débutant")],
    },
]


def migrate() -> None:
    config = Config(str(ROOT / "alembic.ini"))
    command.upgrade(config, "head")


def configure_modes(with_ai: bool = False) -> dict[str, bool]:
    """Configure les capacités du seed sans remplacer/neutraliser les moteurs."""
    enabled = bool(with_ai)
    settings.ollama_enabled = enabled
    settings.spacy_enabled = enabled
    settings.embeddings_enabled = enabled
    return {"ollama_enabled": settings.ollama_enabled,
            "spacy_enabled": settings.spacy_enabled,
            "embeddings_enabled": settings.embeddings_enabled}


def seed_cvs(db) -> list[int]:
    data = json.loads(GROUND_TRUTH.read_text(encoding="utf-8"))
    records = data.get("records", [])
    if len(records) != 40:
        raise RuntimeError(f"Le jeu de démonstration attendu contient 40 CV; {len(records)} enregistrements trouvés.")
    settings.upload_path.mkdir(parents=True, exist_ok=True)
    cv_ids: list[int] = []
    for record in records:
        filename = record["filename"]
        source = DEMO_CVS / filename
        if not source.is_file():
            raise FileNotFoundError(f"CV de démonstration manquant : {source}")
        cv = db.scalar(select(CV).where(CV.filename == filename))
        if cv is None:
            candidate = db.scalar(select(Candidate).where(Candidate.name == record["candidate"]).order_by(Candidate.id))
            if candidate is None:
                candidate = Candidate(name=record["candidate"])
                db.add(candidate)
                db.flush()
            cv = api._ingest_cv(db, source.read_bytes(), filename, "application/pdf", candidate)
        else:
            # Les CV du seed ont des noms explicites; ils doivent pouvoir être analysés.
            if cv.name_status != "extracted":
                cv.name_status = "extracted"
                cv.candidate.name = record["candidate"]
                db.commit()
            stored = settings.upload_path / cv.stored_name
            if not stored.exists():
                stored.write_bytes(source.read_bytes())
        cv_ids.append(cv.id)
    return cv_ids


def upsert_offers(db) -> list[int]:
    offer_ids = []
    for seed in OFFERS:
        offer = db.scalar(select(Offer).options(selectinload(Offer.requirements)).where(Offer.title == seed["title"]))
        if offer is None:
            offer = Offer(title=seed["title"], description=seed["description"], location="Démo", requirements=[
                Requirement(skill=skill, required=True, expected_level=level)
                for skill, level in seed["requirements"]
            ])
            db.add(offer)
            db.flush()
        else:
            # Mise à niveau idempotente des six offres de démonstration.
            offer.description = seed["description"]
            existing = list(offer.requirements)
            for index, (skill, level) in enumerate(seed["requirements"]):
                if index < len(existing):
                    existing[index].skill = skill
                    existing[index].expected_level = level
                    existing[index].required = True
                else:
                    offer.requirements.append(Requirement(skill=skill, required=True, expected_level=level))
            # Supprime les exigences excédentaires laissées par l’ancienne offre Full Stack.
            for obsolete in existing[len(seed["requirements"]):]:
                db.delete(obsolete)
        offer_ids.append(offer.id)
    db.commit()
    return offer_ids


def analyze_each_offer(db, offer_ids: list[int], cv_ids: list[int]) -> None:
    expected = set(cv_ids)
    for offer_id in offer_ids:
        batches = db.scalars(select(AnalysisBatch).options(selectinload(AnalysisBatch.items)).where(AnalysisBatch.offer_id == offer_id).order_by(AnalysisBatch.id)).all()
        batch = next((b for b in batches if {item.cv_id for item in b.items} == expected), None)
        if batch is None:
            batch = AnalysisBatch(offer_id=offer_id, items=[AnalysisItem(cv_id=cv_id, status="pending") for cv_id in cv_ids])
            db.add(batch)
            db.commit()
            db.refresh(batch)
        item_ids = [item.id for item in batch.items]
        for item in batch.items:
            if item.status in ("pending", "error"):
                api._run_item(item.id)
        print(f"Offre {offer_id}: lot {batch.id}, {len(item_ids)} CV")


def main(with_ai: bool = False) -> None:
    configure_modes(with_ai)
    migrate()
    with SessionLocal() as db:
        cv_ids = seed_cvs(db)
        offer_ids = upsert_offers(db)
        analyze_each_offer(db, offer_ids, cv_ids)
    print(f"Seed terminé : {len(cv_ids)} CV, {len(offer_ids)} offres.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed idempotent du jeu démo CV Match AI.")
    parser.add_argument("--with-ai", action="store_true", help="Active Ollama, spaCy et embeddings (peut nécessiter les modèles locaux).")
    main(with_ai=parser.parse_args().with_ai)
