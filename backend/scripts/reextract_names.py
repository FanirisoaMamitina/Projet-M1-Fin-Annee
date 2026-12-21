"""Recalcule le nom des candidats à partir du texte déjà extrait des CV.

Usage (depuis le dossier backend/) :
    python -m scripts.reextract_names            # simulation : affiche les changements
    python -m scripts.reextract_names --apply    # applique les changements

Par défaut, seuls les CV au statut « needs_confirmation » ou dont le nom actuel
ressemble à un titre de section sont recalculés ; un nom corrigé à la main n'est
donc pas écrasé. Utilisez --all pour tout recalculer (à vos risques).
"""
import argparse
from sqlalchemy import select
from sqlalchemy.orm import joinedload

from app.db.session import SessionLocal
from app.models import CV
from app.services.documents import NAME_PLACEHOLDER, _NOT_NAME_FOLDED, _fold, extract_candidate_name


def _looks_wrong(name: str) -> bool:
    tokens = name.split()
    return name == NAME_PLACEHOLDER or any(_fold(t) in _NOT_NAME_FOLDED for t in tokens)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="enregistre les changements")
    parser.add_argument("--all", action="store_true", help="recalcule aussi les noms qui semblent corrects")
    args = parser.parse_args()
    with SessionLocal() as db:
        cvs = db.scalars(select(CV).options(joinedload(CV.candidate)).order_by(CV.id)).unique().all()
        changed = 0
        for cv in cvs:
            current = cv.candidate.name
            if not args.all and cv.name_status == "extracted" and not _looks_wrong(current):
                continue
            name, status = extract_candidate_name(cv.extracted_text or "", cv.filename)
            if (name, status) == (current, cv.name_status):
                continue
            changed += 1
            print(f"CV #{cv.id} {cv.filename}: « {current} » ({cv.name_status}) -> « {name} » ({status})")
            if args.apply:
                cv.candidate.name = name[:200]
                cv.name_status = status
        if args.apply:
            db.commit()
        print(f"\n{changed} CV {'mis à jour' if args.apply else 'à mettre à jour (simulation, ajoutez --apply)'}.")


if __name__ == "__main__":
    main()