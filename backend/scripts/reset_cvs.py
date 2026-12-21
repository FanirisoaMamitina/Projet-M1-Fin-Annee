#!/usr/bin/env python3
"""Supprime TOUS les CV (les offres sont conservées), puis importe éventuellement de nouveaux CV.

Exécution depuis le dossier backend (le serveur peut rester arrêté) :

    python scripts/reset_cvs.py                              # supprime tous les CV
    python scripts/reset_cvs.py --import-dir C:\\mes_cv      # supprime, puis importe les PDF/DOCX du dossier
    python scripts/reset_cvs.py --import-dir C:\\mes_cv --yes   # sans demande de confirmation

Ce qui est supprimé avec les CV : leurs analyses, résultats et relectures (les lots d'analyse
devenus vides), les compétences/formations/expériences extraites, les fichiers téléversés
et les candidats devenus sans CV. Les offres et leurs exigences ne sont pas touchées.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))

from fastapi import HTTPException
from sqlalchemy import func, select

from app.api.v1 import router as api
from app.db.session import SessionLocal
from app.models import AnalysisBatch, Candidate, CV, Offer

SUPPORTED = {".pdf": "application/pdf", ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"}


def count(db, model) -> int:
    return db.scalar(select(func.count()).select_from(model)) or 0


def delete_all_cvs(db) -> int:
    deleted = 0
    for cv_id in db.scalars(select(CV.id).order_by(CV.id)).all():
        try:
            api.delete_cv(cv_id, db)
        except HTTPException as error:
            raise SystemExit(f"Arrêt : impossible de supprimer le CV #{cv_id} ({error.detail}). Rien d'autre n'a été modifié ensuite.")
        deleted += 1
    # Candidats restés sans aucun CV (ex. données anciennes) : on les retire aussi.
    for candidate in db.scalars(select(Candidate)).all():
        if not db.scalar(select(CV.id).where(CV.candidate_id == candidate.id).limit(1)):
            db.delete(candidate)
    db.commit()
    return deleted


def import_folder(db, folder: Path) -> tuple[int, list[str]]:
    files = sorted(p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in SUPPORTED and not p.name.startswith("~$"))
    if not files:
        raise SystemExit(f"Aucun fichier PDF ou DOCX trouvé dans {folder}.")
    imported, failures = 0, []
    for path in files:
        try:
            cv = api._ingest_cv(db, path.read_bytes(), path.name, SUPPORTED[path.suffix.lower()])
        except HTTPException as error:
            failures.append(f"{path.name} : {error.detail}")
            print(f"  ✗ {path.name} — {error.detail}")
            continue
        imported += 1
        flag = "" if cv.name_status == "extracted" else "  (nom à confirmer dans l'application)"
        print(f"  ✓ {path.name} → {cv.candidate.name}{flag}")
    return imported, failures


def main() -> None:
    parser = argparse.ArgumentParser(description="Supprime tous les CV (offres conservées) puis importe de nouveaux CV.")
    parser.add_argument("--import-dir", type=Path, help="Dossier contenant les nouveaux CV (.pdf / .docx).")
    parser.add_argument("--yes", action="store_true", help="Ne pas demander de confirmation.")
    args = parser.parse_args()
    if args.import_dir and not args.import_dir.is_dir():
        raise SystemExit(f"Dossier introuvable : {args.import_dir}")

    with SessionLocal() as db:
        print(f"Base actuelle : {count(db, CV)} CV, {count(db, Candidate)} candidats, {count(db, AnalysisBatch)} lots d'analyse, {count(db, Offer)} offres.")
        print("Seront supprimés : tous les CV, leurs analyses et relectures. Les offres sont conservées.")
        if not args.yes and input("Tapez OUI pour confirmer : ").strip() != "OUI":
            raise SystemExit("Annulé : rien n'a été modifié.")
        deleted = delete_all_cvs(db)
        print(f"{deleted} CV supprimé(s). Offres conservées : {count(db, Offer)}.")
        if args.import_dir:
            print(f"Import depuis {args.import_dir} :")
            imported, failures = import_folder(db, args.import_dir)
            print(f"{imported} CV importé(s), {len(failures)} échec(s).")
        print(f"État final : {count(db, CV)} CV, {count(db, Candidate)} candidats, {count(db, AnalysisBatch)} lots, {count(db, Offer)} offres.")
    print("Rappel : la page Évaluations compare les CV à data/ground_truth.json (par nom de fichier). "
          "Pour de nouveaux CV, ses métriques restent vides tant que ce fichier n'est pas annoté.")


if __name__ == "__main__":
    main()