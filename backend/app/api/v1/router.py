from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
import json
from typing import Literal
from uuid import uuid4
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import select, func
from sqlalchemy.orm import Session, joinedload
from app.core.config import settings
from app.db.session import get_db, SessionLocal
from app.models import (Candidate, CV, CVSkill, CVSkillAuto, CVEducation, CVExperience, CVEducationAuto, CVExperienceAuto, Offer, Requirement, SkillAlias, AnalysisBatch, AnalysisItem, MatchResult, ReviewCorrection, ExtractionCorrection)
from app.schemas import (CandidateIn, CandidatePatch, CandidateOut, CandidateDetail, CVOut, OfferIn, OfferPatch, OfferOut, RequirementsPut, BatchIn, BatchAccepted, BatchOut, ComparativeResponse, ReviewIn, CVListOut, CVRename, ExtractionCorrectionIn, SkillCandidateReviewIn)
from app.services.documents import validate_upload, extract_text, extract_structured, extract_candidate_name
from app.services.cv_summary import summarize_cv
from app.services.extraction_evaluation import evaluate_extraction, normalize_label
from app.services.matching_reference import evaluate_matching_reference
from app.services.matching import ai_status, analyze_requirement, analyze_requirements, verify_ai_evidence, explain_result, normalize_requirement

router = APIRouter()
_worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="cv-analysis")

def _not_found(what): raise HTTPException(status_code=404, detail=f"{what} introuvable.")
def _candidate_out(c): return {"id":c.id,"name":c.name,"email":c.email,"location":c.location,"cv_count":len(c.cvs),"cvs":[{"id":cv.id,"candidate_id":c.id,"candidate_name":c.name,"filename":cv.filename,"uploaded_at":cv.uploaded_at} for cv in c.cvs]}
def _offer_out(o): return {"id":o.id,"title":o.title,"description":o.description,"location":o.location,"requirements":[{"id":r.id,"skill":r.skill,"required":r.required,"expected_level":r.expected_level} for r in o.requirements]}
def _item_out(item):
    cv=item.cv
    return {"id":item.id,"cv_id":item.cv_id,"candidate_name":cv.candidate.name if cv else None,"filename":cv.filename if cv else None,"status":item.status,"error":item.error,"result_count":len(item.results),"results":[{"result_id":r.id,"requirement_id":r.requirement_id,"status":r.status,"method":r.method,"evidence":r.evidence,"explanation":r.explanation,"similarity":r.similarity,"review_status":r.review_status} for r in item.results]}
def _batch_out(b):
    states=[item.status for item in b.items]
    if states and all(state in ("completed","error") for state in states):
        status="error" if "error" in states else "completed"
    elif "running" in states:
        status="running"
    else:
        status="pending"
    return {"id":b.id,"offer_id":b.offer_id,"created_at":b.created_at,"status":status,"items":[_item_out(i) for i in b.items]}
def _result_out(r):
    req=r.requirement
    return {"result_id":r.id,"requirement_id":req.id,"skill":req.skill,"required":req.required,"expected_level":req.expected_level,"status":r.status,"initial_status":r.initial_status,"method":r.method,"evidence":r.evidence,"explanation":r.explanation,"similarity":r.similarity,"review_status":r.review_status}

def _run_item(item_id: int):
    db=SessionLocal()
    try:
        item=db.get(AnalysisItem,item_id)
        if not item or item.status not in ("pending","error"): return
        item.status="running"; item.error=None; item.started_at=datetime.now(timezone.utc); db.commit()
        cv=db.get(CV,item.cv_id); batch=db.get(AnalysisBatch,item.batch_id); offer=db.get(Offer,batch.offer_id) if batch else None
        if not cv or not offer: raise RuntimeError("CV ou offre manquant pour le traitement.")
        reqs=db.scalars(select(Requirement).where(Requirement.offer_id==offer.id)).all()
        specs=[(req.skill,db.scalars(select(SkillAlias.alias).where(func.lower(SkillAlias.skill)==req.skill.casefold())).all()) for req in reqs]
        # Un seul appel au LLM par CV pour toutes les exigences (mode groupé des LLM en ligne), sinon une exigence à la fois.
        for req,match in zip(reqs,analyze_requirements(specs,cv.extracted_text)):
            # Défense en profondeur : aucune preuve non littérale ne quitte le serveur.
            evidence=match["evidence"] if verify_ai_evidence(match["evidence"],cv.extracted_text) else None
            status=match["status"] if (evidence or match["status"]=="not_found") else "not_found"
            db.add(MatchResult(item_id=item.id,requirement_id=req.id,status=status,initial_status=status,method=match["method"],initial_method=match["method"],evidence=evidence,explanation=match["explanation"],similarity=match["similarity"],review_status="unreviewed",reviewed_by_human=False))
            db.commit()
        item.status="completed"; item.completed_at=datetime.now(timezone.utc); db.commit()
    except Exception as exc:
        db.rollback()
        failed=db.get(AnalysisItem,item_id)
        if failed:
            failed.status="error"; failed.error=f"{type(exc).__name__}: {str(exc)[:400]}"; failed.completed_at=datetime.now(timezone.utc); db.commit()
    finally: db.close()

@router.get("/ai/status")
def get_ai_status(): return ai_status()

@router.get("/candidates",response_model=list[CandidateOut])
def list_candidates(db: Session=Depends(get_db)):
    return [_candidate_out(c) for c in db.scalars(select(Candidate).options(joinedload(Candidate.cvs)).order_by(Candidate.id)).unique().all()]
@router.post("/candidates", status_code=201,response_model=CandidateOut)
def create_candidate(body: CandidateIn, db: Session=Depends(get_db)):
    c=Candidate(**body.model_dump()); db.add(c); db.commit(); db.refresh(c); return _candidate_out(c)
@router.get("/candidates/{candidate_id}",response_model=CandidateDetail)
def get_candidate(candidate_id: int, db: Session=Depends(get_db)):
    c=db.scalar(select(Candidate).options(joinedload(Candidate.cvs)).where(Candidate.id==candidate_id))
    if not c: _not_found("Candidat")
    return {**_candidate_out(c),"cvs":[{"id":cv.id,"candidate_id":cv.candidate_id,"candidate_name":c.name,"filename":cv.filename,"uploaded_at":cv.uploaded_at} for cv in c.cvs]}
@router.patch("/candidates/{candidate_id}",response_model=CandidateOut)
def patch_candidate(candidate_id: int, body: CandidatePatch, db: Session=Depends(get_db)):
    c=db.get(Candidate,candidate_id)
    if not c: _not_found("Candidat")
    for k,v in body.model_dump(exclude_unset=True).items(): setattr(c,k,v)
    db.commit(); db.refresh(c); return _candidate_out(c)
@router.delete("/candidates/{candidate_id}", status_code=204)
def delete_candidate(candidate_id: int, db: Session=Depends(get_db)):
    c=db.get(Candidate,candidate_id)
    if not c: _not_found("Candidat")
    used=db.scalar(select(AnalysisItem.id).join(CV,AnalysisItem.cv_id==CV.id).where(CV.candidate_id==candidate_id).limit(1))
    if used: raise HTTPException(status_code=409,detail="Suppression impossible : ce candidat est référencé par un historique d’analyse.")
    # Les fichiers privés seront nettoyés explicitement pour ne pas supprimer un chemin fourni par le client.
    for cv in c.cvs:
        (settings.upload_path/cv.stored_name).unlink(missing_ok=True)
    db.delete(c); db.commit(); return None

def _cv_detail(cv):
    def structured(row, keys):
        try:
            value=json.loads(row.text)
            if isinstance(value,dict): return {"id":row.id,**value}
        except (TypeError,ValueError): pass
        return {"id":row.id,"text":row.text,**{key:"" for key in keys}}
    return {"id":cv.id,"candidate_id":cv.candidate_id,"candidate_name":cv.candidate.name,"name_status":cv.name_status,"filename":cv.filename,"content_type":cv.content_type,"uploaded_at":cv.uploaded_at,"extracted_text":cv.extracted_text,"target_title":cv.target_title,"skills":[{"id":s.id,"name":s.name,"evidence":s.evidence,"status":s.status} for s in cv.skills],"education":[structured(x,("degree","institution","year")) for x in cv.education],"experience":[structured(x,("position","organization","period","description")) for x in cv.experience]}
def _cv_list_item(cv,skills_count):
    return {"id":cv.id,"candidate_name":cv.candidate.name,"filename":cv.filename,"uploaded_at":cv.uploaded_at,"name_status":cv.name_status,"skills_count":skills_count}
def _load_cv(db,cv_id):
    return db.scalar(select(CV).options(joinedload(CV.candidate),joinedload(CV.skills),joinedload(CV.education),joinedload(CV.experience)).where(CV.id==cv_id))

def _ingest_cv(db: Session, data: bytes, filename: str, content_type: str | None, candidate: Candidate | None = None) -> CV:
    """Valide, extrait et enregistre un CV. Sans candidat fourni, le propriétaire est déduit du contenu du CV."""
    limit = settings.max_upload_size_mb*1024*1024
    try: ext=validate_upload(filename or "",data,limit)
    except ValueError as exc: raise HTTPException(status_code=400,detail=str(exc))
    try: text=extract_text(data,ext)
    except Exception: raise HTTPException(status_code=400,detail="Impossible de lire ce document (fichier corrompu, protégé par mot de passe ou format invalide).")
    if not text.strip():
        raise HTTPException(status_code=400,detail="Aucun texte exploitable n’a été extrait (PDF scanné ou image ?). L’OCR n’est pas pris en charge : fournissez un PDF ou un DOCX contenant du texte.")
    safe_name=Path(filename or f"document{ext}").name
    name_status="extracted"
    if candidate is None:
        name,name_status=extract_candidate_name(text,safe_name)
        candidate=Candidate(name=name[:200]); db.add(candidate); db.flush()
    extraction=extract_structured(text)
    skill_rows=[(name,proof,"confirmed") for name,proof in extraction.skills]
    skill_rows.extend((name,proof,"to_verify") for name,proof in extraction.skill_candidates)
    education=[json.dumps(item,ensure_ascii=False) for item in extraction.education]
    experience=[json.dumps(item,ensure_ascii=False) for item in extraction.experiences]
    settings.upload_path.mkdir(parents=True,exist_ok=True)
    stored=f"{uuid4().hex}{ext}"
    (settings.upload_path/stored).write_bytes(data)
    try:
        cv=CV(candidate_id=candidate.id,filename=safe_name,stored_name=stored,content_type=content_type or ("application/pdf" if ext==".pdf" else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),extracted_text=text,name_status=name_status,target_title=extraction.target_title)
        cv.skills=[CVSkill(name=name,evidence=proof,status=status) for name,proof,status in skill_rows]
        cv.auto_skills=[CVSkillAuto(name=name,evidence=proof,status=status) for name,proof,status in skill_rows]
        cv.education=[CVEducation(text=line) for line in education]
        cv.experience=[CVExperience(text=line) for line in experience]
        cv.auto_education=[CVEducationAuto(text=line) for line in education]
        cv.auto_experience=[CVExperienceAuto(text=line) for line in experience]
        db.add(cv); db.commit()
    except Exception:
        db.rollback(); (settings.upload_path/stored).unlink(missing_ok=True); raise
    return _load_cv(db,cv.id)

@router.post("/cvs", status_code=201, response_model=CVListOut)
async def upload_cv_auto(file: UploadFile=File(...), db: Session=Depends(get_db)):
    """Importe un CV : le nom du propriétaire est extrait du document (statut « needs_confirmation » si incertain)."""
    data=await file.read(settings.max_upload_size_mb*1024*1024+1)
    cv=await run_in_threadpool(_ingest_cv,db,data,file.filename or "",file.content_type)
    return _cv_list_item(cv,len(cv.skills))
@router.get("/cvs", response_model=list[CVListOut])
def list_cvs(db: Session=Depends(get_db)):
    counts=dict(db.execute(select(CVSkill.cv_id,func.count(CVSkill.id)).group_by(CVSkill.cv_id)).all())
    cvs=db.scalars(select(CV).options(joinedload(CV.candidate)).order_by(CV.uploaded_at.desc(),CV.id.desc())).unique().all()
    return [_cv_list_item(cv,counts.get(cv.id,0)) for cv in cvs]
@router.post("/candidates/{candidate_id}/cvs", status_code=201, response_model=CVOut)
async def upload_cv(candidate_id: int, file: UploadFile=File(...), db: Session=Depends(get_db)):
    """Route historique : import pour un candidat existant (le nom est alors considéré comme confirmé)."""
    candidate=db.get(Candidate,candidate_id)
    if not candidate: _not_found("Candidat")
    data=await file.read(settings.max_upload_size_mb*1024*1024+1)
    cv=await run_in_threadpool(_ingest_cv,db,data,file.filename or "",file.content_type,candidate)
    return _cv_detail(cv)
@router.get("/cvs/{cv_id}",response_model=CVOut)
def get_cv(cv_id: int, db: Session=Depends(get_db)):
    cv=_load_cv(db,cv_id)
    if not cv: _not_found("CV")
    return _cv_detail(cv)
@router.get("/cvs/{cv_id}/ai-summary")
def cv_ai_summary(cv_id:int,section:Literal["skills","career"]="skills",refresh:bool=False,db:Session=Depends(get_db)):
    """Réponse rédigée par l'IA (à la troisième personne) pour l'onglet « Compétences » (skills) ou « Formations / Expériences » (career)."""
    cv=_load_cv(db,cv_id)
    if not cv: _not_found("CV")
    return summarize_cv(section,cv.id,cv.extracted_text or "",cv.candidate.name,[s.name for s in cv.skills],[x.text for x in cv.education],[x.text for x in cv.experience],refresh)
@router.patch("/cvs/{cv_id}",response_model=CVOut)
def rename_cv_owner(cv_id: int, body: CVRename, db: Session=Depends(get_db)):
    """Corrige / confirme le nom du propriétaire : le CV devient utilisable dans une analyse."""
    cv=_load_cv(db,cv_id)
    if not cv: _not_found("CV")
    if not any(ch.isalpha() for ch in body.candidate_name):
        raise HTTPException(status_code=422,detail="Le nom doit contenir au moins une lettre.")
    cv.candidate.name=body.candidate_name; cv.name_status="extracted"
    db.commit(); db.refresh(cv)
    return _cv_detail(_load_cv(db,cv_id))
_STALE_ANALYSIS_AFTER = timedelta(hours=3)
def _as_utc(value):
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)

@router.post("/cvs/{cv_id}/extraction-corrections")
def correct_extraction(cv_id:int, body:ExtractionCorrectionIn, db:Session=Depends(get_db)):
    cv=_load_cv(db,cv_id)
    if not cv: _not_found("CV")
    collection=getattr(cv, body.field)
    target=next((x for x in collection if x.id==body.item_id), None) if body.item_id else None
    if body.action in ("UPDATE", "REMOVE") and not target: raise HTTPException(status_code=404, detail="Élément extrait introuvable.")
    evidence=body.evidence
    if body.field=="skills" and body.action in ("ADD", "UPDATE"):
        if not evidence or not verify_ai_evidence(evidence, cv.extracted_text): raise HTTPException(status_code=422, detail="Une preuve littérale du CV est obligatoire pour une compétence.")
    structured_fields={"education":{"degree","institution","year"},"experience":{"position","organization","period","description"}}
    stored_value=body.value
    if body.field in structured_fields and body.fields:
        if set(body.fields)-structured_fields[body.field]: raise HTTPException(status_code=422,detail="Champs structurés non autorisés.")
        stored_value=json.dumps({key:body.fields.get(key,"") for key in structured_fields[body.field]},ensure_ascii=False)
    if body.action=="ADD":
        model=CVSkill if body.field=="skills" else CVEducation if body.field=="education" else CVExperience
        target=model(cv_id=cv_id, **({"name":body.value,"evidence":evidence,"status":"confirmed"} if body.field=="skills" else {"text":stored_value}))
        db.add(target); db.flush()
    elif body.action=="UPDATE":
        if body.field=="skills": target.name, target.evidence = body.value, evidence
        else: target.text=stored_value
    else: db.delete(target)
    db.add(ExtractionCorrection(cv_id=cv_id,field=body.field,action=body.action,item_id=getattr(target,"id",body.item_id),value=body.value,evidence=evidence,note=body.note))
    db.commit(); return _cv_detail(_load_cv(db,cv_id))

@router.post("/cvs/{cv_id}/skills/{skill_id}/review")
def review_skill_candidate(cv_id:int,skill_id:int,body:SkillCandidateReviewIn,db:Session=Depends(get_db)):
    cv=db.get(CV,cv_id)
    if not cv: _not_found("CV")
    skill=db.scalar(select(CVSkill).where(CVSkill.id==skill_id,CVSkill.cv_id==cv_id))
    if not skill: _not_found("Compétence")
    if skill.status not in ("to_verify","confirmed","rejected"):
        raise HTTPException(status_code=409,detail="État de vérification inconnu.")
    skill.status="confirmed" if body.action=="confirm" else "rejected"
    db.commit(); db.refresh(skill)
    return {"id":skill.id,"name":skill.name,"evidence":skill.evidence,"status":skill.status}

@router.get("/cvs/{cv_id}/extraction-corrections")
def extraction_history(cv_id:int, db:Session=Depends(get_db)):
    if not db.get(CV,cv_id): _not_found("CV")
    rows=db.scalars(select(ExtractionCorrection).where(ExtractionCorrection.cv_id==cv_id).order_by(ExtractionCorrection.corrected_at.desc())).all()
    return [{"id":x.id,"field":x.field,"action":x.action,"item_id":x.item_id,"value":x.value,"evidence":x.evidence,"note":x.note,"corrected_at":x.corrected_at} for x in rows]

@router.delete("/cvs/{cv_id}",status_code=204)
def delete_cv(cv_id:int,db:Session=Depends(get_db)):
    """Supprime un CV EN CASCADE : ses résultats d'analyse (et relectures) sont supprimés, et les lots devenus vides aussi."""
    cv=db.scalar(select(CV).options(joinedload(CV.candidate).joinedload(Candidate.cvs)).where(CV.id==cv_id))
    if not cv: _not_found("CV")
    items=db.scalars(select(AnalysisItem).options(joinedload(AnalysisItem.batch)).where(AnalysisItem.cv_id==cv_id)).unique().all()
    now=datetime.now(timezone.utc)
    # Un traitement réellement en cours ne peut pas être supprimé sous les pieds du worker ; un lot figé depuis des heures (arrêt brutal du serveur) ne bloque pas.
    if any(i.status in ("pending","running") and i.batch and now-_as_utc(i.batch.created_at)<_STALE_ANALYSIS_AFTER for i in items):
        raise HTTPException(status_code=409,detail="Ce CV est en cours d’analyse : attendez la fin du traitement (ou de l’analyse) avant de le supprimer.")
    batch_ids={i.batch_id for i in items}
    for item in items: db.delete(item)  # supprime aussi les résultats et les relectures liés (cascade ORM)
    db.flush()
    for batch_id in batch_ids:
        if not db.scalar(select(AnalysisItem.id).where(AnalysisItem.batch_id==batch_id).limit(1)):
            batch=db.get(AnalysisBatch,batch_id)
            if batch: db.delete(batch)
    (settings.upload_path/cv.stored_name).unlink(missing_ok=True)
    candidate=cv.candidate
    # Un candidat n'existe que par son CV : on supprime aussi le propriétaire devenu orphelin.
    if candidate and len(candidate.cvs)<=1: db.delete(candidate)
    else: db.delete(cv)
    db.commit(); return None

@router.get("/offers",response_model=list[OfferOut])
def list_offers(db:Session=Depends(get_db)):
    return [_offer_out(o) for o in db.scalars(select(Offer).options(joinedload(Offer.requirements)).order_by(Offer.id)).unique().all()]
@router.post("/offers",status_code=201,response_model=OfferOut)
def create_offer(body:OfferIn,db:Session=Depends(get_db)):
    data=body.model_dump(); reqs=data.pop("requirements")
    normalized=[]
    for r in reqs:
        skill, level = normalize_requirement(r["skill"], r.get("expected_level"))
        r["skill"], r["expected_level"] = skill, level
        normalized.append(Requirement(**r))
    o=Offer(**data,requirements=normalized); db.add(o); db.commit(); db.refresh(o); return _offer_out(o)
@router.get("/offers/{offer_id}",response_model=OfferOut)
def get_offer(offer_id:int,db:Session=Depends(get_db)):
    o=db.scalar(select(Offer).options(joinedload(Offer.requirements)).where(Offer.id==offer_id))
    if not o: _not_found("Offre")
    return _offer_out(o)
@router.patch("/offers/{offer_id}",response_model=OfferOut)
def patch_offer(offer_id:int,body:OfferPatch,db:Session=Depends(get_db)):
    o=db.get(Offer,offer_id)
    if not o: _not_found("Offre")
    for k,v in body.model_dump(exclude_unset=True).items(): setattr(o,k,v)
    db.commit(); db.refresh(o); return _offer_out(o)
@router.put("/offers/{offer_id}/requirements",response_model=OfferOut)
def replace_requirements(offer_id:int,body:RequirementsPut,db:Session=Depends(get_db)):
    o=db.get(Offer,offer_id)
    if not o: _not_found("Offre")
    normalized=[]
    for r in body.requirements:
        data=r.model_dump(); data["skill"], data["expected_level"] = normalize_requirement(data["skill"], data.get("expected_level")); normalized.append(Requirement(**data))
    o.requirements=normalized; db.commit(); db.refresh(o); return _offer_out(o)
def _batch_is_active(batch):
    """Vrai si un traitement du lot est réellement en cours (un lot figé depuis des heures après un arrêt brutal ne bloque pas)."""
    now=datetime.now(timezone.utc)
    return any(i.status in ("pending","running") for i in batch.items) and now-_as_utc(batch.created_at)<_STALE_ANALYSIS_AFTER
def _load_batches(db,**where):
    stmt=select(AnalysisBatch).options(joinedload(AnalysisBatch.items))
    for k,v in where.items(): stmt=stmt.where(getattr(AnalysisBatch,k)==v)
    return db.scalars(stmt).unique().all()

@router.delete("/offers/{offer_id}",status_code=204)
def delete_offer(offer_id:int,db:Session=Depends(get_db)):
    """Supprime une offre EN CASCADE : ses exigences, ses lots d'analyse (historique) et leurs résultats/relectures. Les CV et candidats sont conservés."""
    o=db.get(Offer,offer_id)
    if not o: _not_found("Offre")
    batches=_load_batches(db,offer_id=offer_id)
    if any(_batch_is_active(b) for b in batches):
        raise HTTPException(status_code=409,detail="Cette offre a une analyse en cours : attendez la fin du traitement avant de la supprimer.")
    for b in batches: db.delete(b)  # items, résultats et relectures suivent (cascade ORM)
    db.flush()
    db.delete(o); db.commit(); return None

@router.get("/analyses")
def list_batches(db:Session=Depends(get_db)):
    batches=db.scalars(select(AnalysisBatch).options(joinedload(AnalysisBatch.items).joinedload(AnalysisItem.results)).order_by(AnalysisBatch.id.desc())).unique().all()
    return [_batch_out(b) for b in batches]
@router.post("/analyses/batch",status_code=202,response_model=BatchAccepted)
def create_batch(body:BatchIn,db:Session=Depends(get_db)):
    offer=db.get(Offer,body.offer_id)
    if not offer: _not_found("Offre")
    cvs=db.scalars(select(CV).where(CV.id.in_(set(body.cv_ids)))).all()
    byid={c.id:c for c in cvs}
    missing=sorted(set(body.cv_ids)-set(byid))
    if missing: raise HTTPException(status_code=404,detail=f"CV introuvables : {missing}")
    unnamed=sorted(c.id for c in cvs if c.name_status!="extracted")
    if unnamed: raise HTTPException(status_code=422,detail=f"Nom du propriétaire à confirmer avant analyse (CV {unnamed}). Corrigez-le depuis la fiche du CV.")
    batch=AnalysisBatch(offer_id=offer.id,items=[AnalysisItem(cv_id=cv_id,status="pending") for cv_id in dict.fromkeys(body.cv_ids)])
    db.add(batch); db.commit(); db.refresh(batch)
    ids=[i.id for i in batch.items]
    for item_id in ids: _worker.submit(_run_item,item_id)
    return {"batch_id":batch.id,"offer_id":offer.id,"items":[{"id":i.id,"cv_id":i.cv_id,"status":i.status} for i in batch.items]}
@router.delete("/analyses/{batch_id}",status_code=204)
def delete_batch(batch_id:int,db:Session=Depends(get_db)):
    """Supprime un lot d'analyse EN CASCADE : ses éléments, résultats et relectures. L'offre, les CV et les candidats ne sont pas touchés."""
    b=db.scalar(select(AnalysisBatch).options(joinedload(AnalysisBatch.items)).where(AnalysisBatch.id==batch_id))
    if not b: _not_found("Lot d’analyse")
    if _batch_is_active(b):
        raise HTTPException(status_code=409,detail="Cette analyse est en cours : attendez la fin du traitement avant de la supprimer.")
    db.delete(b); db.commit(); return None
@router.get("/analyses/{batch_id}",response_model=BatchOut)
def get_batch(batch_id:int,db:Session=Depends(get_db)):
    b=db.scalar(select(AnalysisBatch).options(joinedload(AnalysisBatch.items).joinedload(AnalysisItem.results)).where(AnalysisBatch.id==batch_id))
    if not b: _not_found("Lot d’analyse")
    return _batch_out(b)
@router.get("/analyses/{batch_id}/results",response_model=ComparativeResponse)
def comparative_results(batch_id:int,db:Session=Depends(get_db)):
    b=db.scalar(select(AnalysisBatch).options(joinedload(AnalysisBatch.items).joinedload(AnalysisItem.results).joinedload(MatchResult.requirement)).where(AnalysisBatch.id==batch_id))
    if not b: _not_found("Lot d’analyse")
    offer=db.scalar(select(Offer).options(joinedload(Offer.requirements)).where(Offer.id==b.offer_id))
    cvs=[]
    for item in b.items:
        cv=db.scalar(select(CV).options(joinedload(CV.candidate)).where(CV.id==item.cv_id))
        results=[{**_result_out(r),"review_status":r.review_status} for r in item.results]
        cvs.append({"cv_id":cv.id,"candidate_id":cv.candidate_id,"candidate_name":cv.candidate.name,"filename":cv.filename,"item_id":item.id,"item_status":item.status,"results":results})
    return {"batch_id":b.id,"offer":{"id":offer.id,"title":offer.title,"description":offer.description},"requirements":[{"id":r.id,"skill":r.skill,"required":r.required,"expected_level":r.expected_level} for r in offer.requirements],"cvs":cvs}
@router.post("/analyses/{batch_id}/items/{item_id}/retry",status_code=202)
def retry_item(batch_id:int,item_id:int,db:Session=Depends(get_db)):
    item=db.scalar(select(AnalysisItem).where(AnalysisItem.id==item_id,AnalysisItem.batch_id==batch_id))
    if not item: _not_found("Élément de lot")
    if item.status!="error": raise HTTPException(status_code=409,detail="Seuls les éléments en erreur peuvent être relancés.")
    for r in list(item.results): db.delete(r)
    item.status="pending"; item.error=None; item.completed_at=None; db.commit(); db.refresh(item)
    _worker.submit(_run_item,item.id)
    return {"batch_id":batch_id,"item_id":item.id,"status":item.status}

@router.get("/results/{result_id}")
def get_result(result_id:int,db:Session=Depends(get_db)):
    r=db.scalar(select(MatchResult).options(joinedload(MatchResult.requirement),joinedload(MatchResult.item).joinedload(AnalysisItem.batch)).where(MatchResult.id==result_id))
    if not r: _not_found("Résultat")
    cv=db.scalar(select(CV).options(joinedload(CV.candidate)).where(CV.id==r.item.cv_id))
    offer=db.get(Offer,r.item.batch.offer_id)
    return {**_result_out(r),"cv_id":cv.id,"candidate_name":cv.candidate.name,"filename":cv.filename,"extracted_text":cv.extracted_text,"offer_id":r.item.batch.offer_id,"offer_title":offer.title if offer else None,"batch_id":r.item.batch_id,"corrections":[{"id":c.id,"action":c.action,"evidence_text":c.evidence_text,"note":c.note,"truth_match":c.truth_match,"corrected_at":c.corrected_at} for c in r.corrections]}
_explain_cache={}
@router.get("/results/{result_id}/ai-explanation")
def result_ai_explanation(result_id:int,refresh:bool=False,db:Session=Depends(get_db)):
    """L'IA présente, à la première personne, ce qu'elle a trouvé dans le CV pour cette exigence (mise en cache tant que le résultat ne change pas)."""
    r=db.scalar(select(MatchResult).options(joinedload(MatchResult.requirement),joinedload(MatchResult.item)).where(MatchResult.id==result_id))
    if not r: _not_found("Résultat")
    cv=db.scalar(select(CV).options(joinedload(CV.candidate)).where(CV.id==r.item.cv_id))
    key=(result_id,r.status,r.evidence,r.method,len(cv.extracted_text or ""))
    if not refresh and key in _explain_cache: return _explain_cache[key]
    out=explain_result(r.requirement.skill,r.requirement.required,r.requirement.expected_level,r.status,r.evidence,r.explanation,cv.extracted_text or "",cv.candidate.name)
    if out["source"]=="ai":
        if len(_explain_cache)>=256: _explain_cache.pop(next(iter(_explain_cache)))
        _explain_cache[key]=out
    return out
@router.post("/results/{result_id}/review")
def review_result(result_id:int,body:ReviewIn,db:Session=Depends(get_db)):
    r=db.scalar(select(MatchResult).options(joinedload(MatchResult.item)).where(MatchResult.id==result_id))
    if not r: _not_found("Résultat")
    cv=db.get(CV,r.item.cv_id)
    evidence_log=body.evidence_text
    if body.action in ("REMOVE", "ADD") and (not body.note or len(body.note.strip()) < 3):
        raise HTTPException(status_code=422,detail="Une note d’au moins 3 caractères est obligatoire pour cette correction.")
    if body.action=="ADD":
        if not body.evidence_text or not verify_ai_evidence(body.evidence_text,cv.extracted_text): raise HTTPException(status_code=422,detail="ADD exige une preuve non vide, présente à l’identique dans le texte du CV.")
        r.status="found"
        r.evidence=body.evidence_text; r.method="human"; r.explanation="Ajout humain fondé sur une citation littérale du CV."
        truth=True
    elif body.action=="SET_STATUS":
        if not body.final_status: raise HTTPException(status_code=422,detail="Le statut final est obligatoire.")
        if body.final_status != r.status and (not body.note or len(body.note.strip()) < 3):
            raise HTTPException(status_code=422,detail="Une note d’au moins 3 caractères est obligatoire lorsque le statut change.")
        if body.final_status != "not_found" and not r.evidence and not body.evidence_text:
            raise HTTPException(status_code=422,detail="Un statut Trouvé ou Partiel exige une preuve littérale.")
        if body.evidence_text and not verify_ai_evidence(body.evidence_text, cv.extracted_text):
            raise HTTPException(status_code=422,detail="La preuve doit être présente à l’identique dans le texte du CV.")
        if body.evidence_text: r.evidence=body.evidence_text
        r.status=body.final_status
        truth=body.final_status in ("found", "partial")
    elif body.action=="CONFIRM":
        # « Confirmer » valide le résultat tel qu'affiché (trouvé/partiel = présent ; non trouvé = absent). Aucune preuve n'est créée.
        truth=r.status in ("found","partial")
    else:
        if r.status=="not_found":
            raise HTTPException(status_code=409,detail="Ce résultat est déjà « non trouvé » : il n’y a rien à retirer. Utilisez « Ajouter une preuve » si le CV contient bien la compétence.")
        evidence_log=body.evidence_text or r.evidence
        truth=False; r.status="not_found"; r.evidence=None; r.explanation="Résultat retiré lors de la relecture humaine."
    r.review_status="reviewed"
    r.reviewed_by_human=True
    correction=ReviewCorrection(result_id=r.id,action=body.action,evidence_text=evidence_log,note=body.note,truth_match=truth)
    db.add(correction); db.commit(); db.refresh(r)
    return {**_result_out(r),"correction_id":correction.id,"truth_match":truth}

def _load_truth_records(db:Session):
    """Charge la vérité terrain et aligne chaque fiche sur le CV en base.

    Les CV importés sont renommés (ex. cv1.pdf) alors que la vérité terrain est indexée par le nom
    d'origine (CV_01_Prénom_Nom_….pdf). Le nom de fichier est utilisé s'il correspond; sinon on
    se rabat sur le nom du candidat (comparaison normalisée, uniquement si non ambigu)."""
    truth_path=Path(__file__).resolve().parents[3]/"data"/"ground_truth.json"
    try: records=json.loads(truth_path.read_text(encoding="utf-8")).get("records",[])
    except Exception: return []
    cvs=db.scalars(select(CV).options(joinedload(CV.candidate))).all()
    filenames={cv.filename for cv in cvs}
    by_name={}
    for cv in cvs:
        key=normalize_label(cv.candidate.name if cv.candidate else "")
        if key: by_name.setdefault(key,[]).append(cv.filename)
    aligned=[]
    for rec in records:
        if not isinstance(rec,dict): continue
        if rec.get("filename") not in filenames:
            matches=by_name.get(normalize_label(rec.get("candidate")),[])
            if len(matches)==1: rec={**rec,"filename":matches[0]}
        aligned.append(rec)
    return aligned

def _extraction_metrics(db:Session):
    records=_load_truth_records(db)
    if not records:
        return evaluate_extraction([], {}, {}, {}, {})
    cvs={cv.filename:(cv.id,cv.candidate.name) for cv in db.scalars(select(CV).options(joinedload(CV.candidate))).all()}
    skills={}
    for row in db.scalars(select(CVSkillAuto)).all():
        skills.setdefault(row.cv_id,[]).append((row.name,row.evidence))
    education={}
    for row in db.scalars(select(CVEducationAuto)).all():
        education.setdefault(row.cv_id,[]).append(row.text)
    experiences={}
    for row in db.scalars(select(CVExperienceAuto)).all():
        experiences.setdefault(row.cv_id,[]).append(row.text)
    return evaluate_extraction(records,cvs,skills,education,experiences)

def _matching_reference(db:Session):
    records=_load_truth_records(db)
    rows=[]
    q=select(MatchResult,CV,Requirement).join(AnalysisItem,AnalysisItem.id==MatchResult.item_id).join(CV,CV.id==AnalysisItem.cv_id).join(Requirement,Requirement.id==MatchResult.requirement_id).options(joinedload(CV.candidate)).order_by(MatchResult.id)
    for m,cv,req in db.execute(q).unique().all():
        rows.append({"id":m.id,"filename":cv.filename,"candidate":cv.candidate.name if cv.candidate else "","skill":req.skill,"initial_status":m.initial_status,"initial_method":m.initial_method})
    return evaluate_matching_reference(records,rows)

@router.get("/evaluation")
def evaluation(db:Session=Depends(get_db)):
    corrections=db.scalars(select(ReviewCorrection).order_by(ReviewCorrection.corrected_at)).all()
    latest={}
    for c in corrections: latest[c.result_id]=c
    if not latest: return {"annotations":0,"metrics":None,"extraction":_extraction_metrics(db),"reference":_matching_reference(db),"by_method":{},"message":"Aucune annotation humaine disponible; aucune métrique de matching calculée."}
    results={r.id:r for r in db.scalars(select(MatchResult).where(MatchResult.id.in_(latest))).all()}
    tp=fp=fn=tn=0
    for rid,c in latest.items():
        r=results.get(rid)
        if not r: continue
        predicted=r.initial_status in ("found","partial"); actual=c.truth_match
        if predicted and actual: tp+=1
        elif predicted and not actual: fp+=1
        elif not predicted and actual: fn+=1
        else: tn+=1
    precision=tp/(tp+fp) if tp+fp else None
    recall=tp/(tp+fn) if tp+fn else None
    f1=(2*precision*recall/(precision+recall)) if precision is not None and recall is not None and precision+recall else (0.0 if precision==0 and recall==0 else None)
    metrics={}
    if precision is not None: metrics["precision"]=precision
    if recall is not None: metrics["recall"]=recall
    if f1 is not None: metrics["f1"]=f1
    # Une métrique « non calculable » n'est pas égale à 0 % : le diviseur est nul. On explique laquelle manque et pourquoi.
    reasons={}
    if precision is None: reasons["precision"]="Aucun résultat « trouvé » ou « partiel » n’a encore été relu."
    if recall is None: reasons["recall"]="Aucune compétence réellement présente dans un CV n’a encore été relevée par la relecture."
    if f1 is None: reasons["f1"]="Nécessite la précision et le rappel."
    by_method={}
    for method in ("keyword", "spacy", "embeddings", "llm", "qwen"):
        mtp=mfp=mfn=0
        for rid,c in latest.items():
            r=results.get(rid)
            if not r or r.initial_method != method: continue
            predicted=r.initial_status in ("found", "partial")
            if predicted and c.truth_match: mtp += 1
            elif predicted and not c.truth_match: mfp += 1
            elif not predicted and c.truth_match: mfn += 1
        mp=mtp/(mtp+mfp) if mtp+mfp else None
        mr=mtp/(mtp+mfn) if mtp+mfn else None
        mf=(2*mp*mr/(mp+mr)) if mp is not None and mr is not None and mp+mr else None
        by_method[method]={"precision":mp,"recall":mr,"f1":mf,"annotations":sum(1 for rid in latest if results.get(rid) and results[rid].initial_method==method)}
    message=None if not reasons else "Certaines métriques ne sont pas encore calculables : elles le seront dès que les relectures couvriront les cas manquants."
    return {"annotations":len(results),"confusion":{"true_positive":tp,"false_positive":fp,"false_negative":fn,"true_negative":tn},"metrics":metrics or None,"by_method":by_method,"extraction":_extraction_metrics(db),"reference":_matching_reference(db),"reasons":reasons,"message":message}