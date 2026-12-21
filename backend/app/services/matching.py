import json, re, threading, urllib.request, urllib.error
from pathlib import Path
from app.core.config import settings
from app.services import llm

_ollama_lock = llm._lock  # compatibilite : verrou unique des appels LLM
_nlp_lock = threading.Lock()
_nlp_run_lock = threading.RLock()
_nlp_cache = {}
_embedding_lock = threading.Lock()
_embedding_model = None
_embedding_loaded = False

ALIASES = {
 "python": ["py", "python3", "python 3"], "java": ["jdk", "j2ee"], "javascript": ["js", "ecmascript", "es6"], "typescript": ["ts"],
 "machine learning": ["ml", "apprentissage automatique", "apprentissage machine"], "postgresql": ["postgres", "pgsql", "postgre sql"],
 "mysql": ["sql mysql"], "fastapi": ["fast api"], "react": ["reactjs", "react.js", "react js"], "docker": ["conteneurisation", "docker compose"],
 "git": ["gestion de versions", "gitlab", "github"], "linux": ["ubuntu", "debian", "gnu linux"], "pytorch": ["torch"],
 "tensorflow": ["tf"], "scikit-learn": ["sklearn", "scikit learn"], "api rest": ["rest api", "restful", "api restful"],
 "communication": ["communication orale", "communication écrite"], "c++": ["cpp"], "c#": ["c sharp", ".net"],
 "sql": ["structured query language", "base de données relationnelle"], "aws": ["amazon web services"], "azure": ["microsoft azure"],
 "html": ["html5"], "css": ["css3"], "kubernetes": ["k8s"], "pandas": ["python pandas"], "numpy": ["numerical python"],
}

def normalize_requirement(skill: str, expected_level: str | None = None) -> tuple[str, str | None]:
    """Normalise une exigence sans perdre le niveau, qui reste un champ séparé."""
    value = re.sub(r"\s+", " ", (skill or "").strip())
    level = expected_level.strip() if isinstance(expected_level, str) and expected_level.strip() else None
    articles = r"(?:de\s+la|du|des|de|d['’]|en)"
    patterns = [
        (rf"^(?:bonne|très bonne|excellente|solide) ma(?:î|i)trise\s+{articles}\s*(.+)$", "bonne maîtrise"),
        (rf"^(?:ma(?:î|i)trise|connaissance|expérience)\s+{articles}\s*(.+)$", None),
        (r"^(.+?)\s*[-–—:]\s*(débutant|intermédiaire|avancé|expert|junior|senior)$", None),
    ]
    for pattern, inferred in patterns:
        match = re.match(pattern, value, re.I)
        if match:
            value = match.group(1).strip()
            if match.lastindex and match.lastindex >= 2:
                level = level or match.group(2).strip().lower()
            else:
                level = level or inferred
            break
    value = re.sub(r"^(?:le|la|les)\s+SGBD\s+", "", value, flags=re.I)
    value = re.sub(r"^SGBD\s+", "", value, flags=re.I)
    if re.fullmatch(r"React\s+JS", value, re.I): value = "React"
    known = {key.casefold(): key for key in (
        "Python", "Java", "JavaScript", "TypeScript", "Machine Learning", "PostgreSQL", "MySQL", "FastAPI", "React", "Docker", "Git", "Linux", "PyTorch", "TensorFlow", "scikit-learn", "API REST", "Communication", "C++", "C#", "SQL", "AWS", "Azure", "HTML", "CSS", "Kubernetes", "Pandas", "NumPy"
    )}
    return known.get(value.casefold(), value[:150]), level

def _ollama_probe(timeout=3):
    return llm.ollama_probe(timeout)

def _spacy_status():
    # find_spec ne charge pas spaCy (l'import prenait plusieurs secondes et faisait expirer le test de connexion).
    import importlib.util
    try: has_spacy = importlib.util.find_spec("spacy") is not None
    except Exception: has_spacy = False
    out = []
    for name in ("fr_core_news_sm", "en_core_web_sm"):
        try: installed = has_spacy and importlib.util.find_spec(name) is not None
        except Exception: installed = False
        out.append({"name": name, "installed": installed, "loaded": name in _nlp_cache})
    return out

def _embedding_status():
    cache=Path.home()/".cache"/"huggingface"/"hub"
    try: cached=cache.exists() and any("paraphrase-multilingual-MiniLM-L12-v2" in p.name for p in cache.iterdir())
    except OSError: cached=False
    return {"available":bool(cached or _embedding_loaded),"cached":bool(cached),"loaded":_embedding_loaded,"device":settings.embedding_device,"model":"sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"}

def ai_status():
    # La cle "ollama" est conservee pour le frontend ; elle decrit le fournisseur LLM actif (champ "provider").
    return {"ollama":llm.status(_ollama_probe),"spacy":_spacy_status(),"embeddings":_embedding_status()}

def _normal(s): return re.sub(r"[^\w+#.]", " ", s.casefold(), flags=re.UNICODE).strip()
def get_nlp(lang):
    if not settings.spacy_enabled: return None
    try:
        import spacy
        with _nlp_lock:
            if lang not in _nlp_cache: _nlp_cache[lang] = spacy.load(lang)
            return _nlp_cache[lang]
    except Exception: return None
def run_nlp(lang, text):
    nlp=get_nlp(lang)
    if nlp is None: return None
    with _nlp_run_lock: return nlp(text)
def _lemma(text, lang):
    try:
        doc=run_nlp(lang,text)
        return " ".join(t.lemma_.casefold() for t in doc if not t.is_space) if doc is not None else None
    except Exception: return None

def _embedding_similarity(skill,text):
    global _embedding_model,_embedding_loaded
    if not settings.embeddings_enabled: return None,None
    try:
        with _embedding_lock:
            if _embedding_model is None:
                from sentence_transformers import SentenceTransformer
                _embedding_model=SentenceTransformer("sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",device=settings.embedding_device); _embedding_loaded=True
            model=_embedding_model
        candidates=[s.strip() for s in re.split(r"[\n.!?;]",text) if s.strip()]; best_score=best_text=None
        for i in range(0,len(candidates),7):
            chunk=candidates[i:i+7]; em=model.encode([skill,*chunk],normalize_embeddings=True,batch_size=8)
            import numpy as np
            scores=(em[1:] @ em[0]).tolist()
            if scores:
                local=max(range(len(scores)),key=scores.__getitem__)
                if best_score is None or scores[local]>best_score: best_score,best_text=scores[local],chunk[local]
        return best_score,best_text
    except Exception: return None,None

def verify_ai_evidence(evidence: str | None, cv_text: str) -> bool:
    return bool(evidence) and evidence in cv_text

def _lexical_link(skill: str, evidence: str | None, aliases=None) -> bool:
    if not evidence: return False
    terms=[skill,*ALIASES.get(skill.casefold(),[]),*(aliases or [])]
    return any(re.search(rf"(?i)(?<![\w]){re.escape(term.strip())}(?![\w])", evidence) for term in terms if term.strip())

def _validate_llm_answer(result,skill,cv_text,aliases=None):
    try:
        status=result.get("status"); evidence=result.get("evidence")
        if status not in {"found","partial","not_found"} or (evidence is not None and not verify_ai_evidence(evidence,cv_text)) or (status != "not_found" and not evidence): return None
        if status == "found" and not _lexical_link(skill,evidence,aliases): status="partial"
        return {"status":status,"evidence":evidence,"explanation":str(result.get("explanation","")).strip()[:500] or "Le lien lexical dans la preuve doit être vérifié par une personne."}
    except Exception: return None

def _ask_ollama(skill,cv_text,candidate_evidence,aliases=None):
    messages=[{"role":"system","content":"Tu es un assistant d'analyse textuelle non décisionnel. N'infère rien. Évalue uniquement la présence textuelle. Une réponse found exige que la preuve littérale contienne la compétence demandée, un alias ou un synonyme fourni. Sans lien lexical, réponds partial ou not_found. Réponds uniquement en français et en JSON: {\"status\":\"found|partial|not_found\",\"evidence\":string|null,\"explanation\":string}."},{"role":"user","content":json.dumps({"requirement":skill,"aliases":aliases or ALIASES.get(skill.casefold(),[]),"candidate_evidence":candidate_evidence,"cv_text":cv_text[:12000]},ensure_ascii=False)}]
    result=llm.chat_json(messages,timeout=llm.timeout(settings.ollama_timeout))
    if result is None: return None
    return _validate_llm_answer(result,skill,cv_text,aliases)

def ask_ollama_name(header_text):  # nom historique : utilise le fournisseur LLM actif
    if not llm.enabled(): return None
    messages=[{"role":"system","content":"Trouve le nom complet du propriétaire du CV. Ignore titres, métiers, lieux et technologies. Copie exactement. JSON: {\"name\": string|null}."},{"role":"user","content":header_text[:2500]}]
    result=llm.chat_json(messages,timeout=llm.timeout(settings.ollama_name_timeout,settings.openrouter_name_timeout),temperature=0)
    name=(result or {}).get("name")
    return name.strip() if isinstance(name,str) and name.strip() else None

def _prepare(skill,cv_text,aliases=None):
    skill, _ = normalize_requirement(skill)
    terms=[skill,*ALIASES.get(skill.casefold(),[]),*(aliases or [])]
    literal=next((m.group(0) for term in terms if (m:=re.search(rf"(?i)(?<![\w]){re.escape(term)}(?![\w])",cv_text))),None)
    status="found" if literal else "not_found"; method="keyword"; evidence=literal
    explanation=(f"La preuve contient une occurrence littérale de « {skill} »." if literal else f"La preuve ne contient ni « {skill} » ni alias connu.")
    if not literal and settings.spacy_enabled:
        for lang in ("fr_core_news_sm","en_core_web_sm"):
            lemma=_lemma(skill,lang)
            if lemma and _normal(lemma) in _normal(_lemma(cv_text,lang) or ""):
                token=re.search(rf"(?i)\b{re.escape(skill.split()[0])}\w*\b",cv_text)
                if token: status="partial";method="spacy";evidence=token.group(0);explanation="La lemmatisation suggère une proximité ; elle ne confirme pas la compétence.";break
    sim,sim_evidence=_embedding_similarity(skill,cv_text) if not literal and settings.embeddings_enabled else (None,None)
    if not literal and sim is not None and sim >= 0.50:
        method="embeddings"; evidence=sim_evidence if verify_ai_evidence(sim_evidence,cv_text) else None; status="partial" if evidence else "not_found"; explanation="Proximité sémantique indicative uniquement ; aucun found automatique n’en découle."
    return {"skill":skill,"aliases":aliases,"status":status,"method":method,"evidence":evidence,"explanation":explanation,"sim":sim}

def _finalize(p,cv_text,ai=None):
    """Applique la réponse du LLM (si valide) puis les garde-fous : plafond « partiel » sans lien lexical, preuve littérale obligatoire."""
    skill,aliases=p["skill"],p["aliases"]
    status,method,evidence,explanation,sim=p["status"],p["method"],p["evidence"],p["explanation"],p["sim"]
    if ai is not None: status,evidence,explanation=ai["status"],ai["evidence"],ai["explanation"];method="llm"
    if status=="found" and not _lexical_link(skill,evidence,aliases): status="partial"; explanation="Le statut est plafonné à « partiel » : la preuve ne contient pas la compétence ou un alias lexical connu."
    if evidence and not verify_ai_evidence(evidence,cv_text): status="not_found";evidence=None;method="keyword";explanation="Preuve invalide rejetée : aucun extrait littéral vérifiable n’a été retenu."
    return {"status":status,"method":method,"evidence":evidence,"explanation":explanation,"similarity":float(sim) if sim is not None else None}

def analyze_requirement(skill,cv_text,aliases=None):
    """Une exigence : un appel au LLM par exigence (mode historique, adapté à Ollama en local)."""
    p=_prepare(skill,cv_text,aliases)
    ai=_ask_ollama(p["skill"],cv_text,p["evidence"],aliases=aliases) if llm.available() else None
    return _finalize(p,cv_text,ai)

# Mode groupé : un seul appel au LLM pour toutes les exigences d'un CV (indispensable avec les quotas des offres gratuites).
_BATCH_SYSTEM=("Tu es un assistant d'analyse textuelle non décisionnel. N'infère rien. Évalue uniquement la présence textuelle. "
    "Une réponse found exige que la preuve littérale contienne la compétence demandée, un alias ou un synonyme fourni. Sans lien lexical, réponds partial ou not_found. "
    "Tu reçois le texte d'un CV et une liste d'exigences numérotées : traite chaque exigence séparément, sans que l'une influence l'autre. "
    "La preuve (evidence) doit être copiée mot pour mot depuis le CV (null si not_found). "
    'Réponds uniquement en français et en JSON : {"results":[{"id":number,"status":"found|partial|not_found","evidence":string|null,"explanation":string}]} '
    "avec une entrée par exigence et le même id que celui reçu.")
_BATCH_SIZE=12

def _ask_llm_batch(prepared,cv_text):
    """Renvoie {index: réponse validée}. Les exigences sans réponse valide retombent sur la méthode sans LLM (aucun appel supplémentaire)."""
    answers={}
    for start in range(0,len(prepared),_BATCH_SIZE):
        chunk=prepared[start:start+_BATCH_SIZE]
        payload={"cv_text":cv_text[:12000],"exigences":[{"id":n,"requirement":p["skill"],"aliases":p["aliases"] or ALIASES.get(p["skill"].casefold(),[]),"candidate_evidence":p["evidence"]} for n,p in enumerate(chunk)]}
        result=llm.chat_json([{"role":"system","content":_BATCH_SYSTEM},{"role":"user","content":json.dumps(payload,ensure_ascii=False)}],timeout=llm.timeout(settings.ollama_timeout))
        items=(result or {}).get("results")
        if not isinstance(items,list): continue
        for item in items:
            if not isinstance(item,dict): continue
            try: n=int(item.get("id"))
            except (TypeError,ValueError): continue
            if 0<=n<len(chunk) and start+n not in answers:
                ai=_validate_llm_answer(item,chunk[n]["skill"],cv_text,chunk[n]["aliases"])
                if ai is not None: answers[start+n]=ai
    return answers

def analyze_requirements(specs,cv_text):
    """Analyse toutes les exigences d'un CV : specs = [(compétence, alias), ...].
    LLM en ligne : un seul appel pour tout le CV (économise le quota). Ollama : une exigence à la fois."""
    specs=list(specs)
    if specs and llm.batch_enabled() and llm.available():
        prepared=[_prepare(skill,cv_text,aliases) for skill,aliases in specs]
        answers=_ask_llm_batch(prepared,cv_text)
        return [_finalize(p,cv_text,answers.get(n)) for n,p in enumerate(prepared)]
    return [analyze_requirement(skill,cv_text,aliases=aliases) for skill,aliases in specs]

# ---------------------------------------------------------------------------
# Explication « à la première personne » : l'IA présente elle-même ce qu'elle a trouvé dans le CV.
# ---------------------------------------------------------------------------
_EXPLAIN_TIMEOUT = 60  # secondes : durée maximale d'une explication (alignée sur le délai d'attente du frontend)
_EXPLAIN_SYSTEM = (
    "Tu es l'assistant d'analyse de CV de l'application. Tu rédiges, en français, une réponse courte, claire et neutre pour une personne qui relit l'analyse. "
    "Tu parles du CV et du candidat à la TROISIÈME personne et tu n'emploies jamais « je », « j'ai », « nous » ni aucune formule parlant de toi. "
    "Exemples de formulations attendues : « Le CV du candidat montre une utilisation de Java dans un projet académique. », "
    "« Le candidat mentionne MySQL dans la rubrique Compétences de son CV. », « Le CV ne mentionne pas cette compétence. ». "
    "Évite les pronoms genrés (il, elle) : répète « le candidat » ou tourne la phrase autrement. "
    "Règles strictes : n'invente rien et appuie-toi uniquement sur le texte du CV ; chaque extrait cité doit être copié mot pour mot depuis le CV ; "
    "ne cite pas deux fois le même passage ; n'infère aucune qualité personnelle, origine, âge, genre ou santé ; ne dis jamais si le candidat convient et ne recommande ni ne rejette personne ; "
    "si la compétence est absente, dis-le simplement et mentionne seulement des éléments proches qui existent réellement dans le CV. "
    "Réponds uniquement en JSON : {\"message\": string (1 à 3 phrases), \"passages\": [{\"quote\": string (extrait exact du CV), \"comment\": string (une courte phrase)}]} avec 0 à 2 passages."
)

def _fallback_explanation(skill, status, evidence, explanation):
    if status == "found" and evidence:
        message = f"Le CV du candidat mentionne « {evidence} », ce qui correspond à l'exigence « {skill} »."
    elif status == "partial" and evidence:
        message = f"Le CV du candidat contient un élément proche de « {skill} » (« {evidence} »), mais il ne suffit pas à confirmer pleinement l'exigence : le contexte mérite d'être vérifié."
    else:
        message = f"Le CV du candidat ne mentionne pas « {skill} »."
    passages = [{"quote": evidence, "comment": "Extrait sur lequel repose l'analyse."}] if evidence else []
    return {"message": message, "passages": passages}

def explain_result(skill, required, expected_level, status, evidence, explanation, cv_text, candidate_name=None):
    """Retourne {message, passages, source: 'ai'|'fallback', model}. Les extraits non littéraux sont toujours écartés."""
    base = {"model": llm.model_name()}
    if llm.available():
        messages = [{"role": "system", "content": _EXPLAIN_SYSTEM},
                                {"role": "user", "content": json.dumps({"candidat": candidate_name, "competence_demandee": skill, "obligatoire": bool(required), "niveau_attendu": expected_level,
                                                                       "resultat_actuel": {"statut": status, "preuve": evidence, "explication": explanation}, "texte_du_cv": (cv_text or "")[:12000]}, ensure_ascii=False)}]
        try:
            data = llm.chat_json(messages, timeout=_EXPLAIN_TIMEOUT, temperature=0.2) or {}
            message = str(data.get("message", "")).strip()[:1200]
            passages, seen = [], set()
            for p in (data.get("passages") or [])[:4]:
                quote = str((p or {}).get("quote") or "").strip()
                if quote and quote.casefold() not in seen and verify_ai_evidence(quote, cv_text or ""):
                    seen.add(quote.casefold())
                    passages.append({"quote": quote[:400], "comment": str((p or {}).get("comment") or "").strip()[:300]})
                    if len(passages) == 2: break
            if message:
                return {**base, "message": message, "passages": passages, "source": "ai"}
        except Exception:
            pass
    return {**base, **_fallback_explanation(skill, status, evidence if verify_ai_evidence(evidence, cv_text or "") else None, explanation), "source": "fallback"}