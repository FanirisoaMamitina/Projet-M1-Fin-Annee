"""Synthèses rédigées par l'IA pour la fiche CV : onglet « Compétences » et onglet « Formations / Expériences ».

Principes :
- Le modèle local (Ollama) lit le texte du CV et rédige une réponse structurée, à la TROISIÈME personne
  (« Le candidat … », « Le CV montre … »), sans jamais parler de lui-même (« J'ai trouvé … » est interdit).
- Rien n'est inventé : chaque compétence citée doit figurer dans le texte du CV, chaque extrait doit être
  copié mot pour mot, et toute phrase à la première personne est remplacée par une phrase sûre.
- Si Ollama est indisponible, une synthèse de repli (déterministe, aussi à la troisième personne) est renvoyée.
"""
import json, re, unicodedata, urllib.request
from app.core.config import settings
from app.services import llm
from app.services.matching import verify_ai_evidence

SUMMARY_TIMEOUT = 90  # secondes ; le frontend attend un peu plus longtemps.
_CV_CHARS = 12000

# Catalogue de repli (utilisé seulement sans IA) : catégorie -> compétences recherchées littéralement dans le CV.
CATALOG = {
    "Langages de programmation": ["Python", "Java", "JavaScript", "TypeScript", "PHP", "C++", "C#", "C", "Kotlin", "Swift", "Dart", "Go", "Rust", "Ruby", "Bash", "R", "Scala"],
    "Développement web": ["HTML", "CSS", "React", "Next.js", "Vue.js", "Angular", "Node.js", "Express", "Laravel", "Symfony", "Django", "Flask", "FastAPI", "Tailwind", "Bootstrap", "WordPress", "API REST"],
    "Développement mobile": ["Flutter", "React Native", "Android", "iOS", "Expo", "Kotlin"],
    "Bases de données": ["SQL", "MySQL", "PostgreSQL", "SQLite", "MongoDB", "Oracle", "Firebase", "Redis", "MariaDB"],
    "Data et intelligence artificielle": ["Machine Learning", "Deep Learning", "TensorFlow", "PyTorch", "Pandas", "NumPy", "scikit-learn", "NLP", "Power BI", "Tableau", "Excel"],
    "DevOps, systèmes et réseaux": ["Docker", "Kubernetes", "Git", "GitHub", "GitLab", "Linux", "Windows Server", "AWS", "Azure", "CI/CD", "Jenkins", "Ansible", "Cisco", "Proxmox"],
    "Méthodes et outils": ["Scrum", "Agile", "UML", "Merise", "Jira", "Figma", "Postman", "VS Code"],
    "Compétences transversales": ["communication", "travail en équipe", "autonomie", "gestion de projet", "esprit d'équipe"],
}

_FIRST_PERSON = re.compile(r"(?i)(?:\bj['’]|\bje\b|\bj\b|\bnous\b|\bnotre\b|\bnos\b|\bmon\b|\bma\b|\bmes\b|\bmoi\b|\bm['’])")
_GENDERED = re.compile(r"(?i)\b(?:il|elle|ils|elles)\b")

_COMMON_RULES = (
    "Tu es l'assistant d'analyse de CV de l'application. Tu rédiges, en français, une réponse claire, neutre et bien ordonnée pour une personne qui relit l'analyse. "
    "Tu parles du CV et du candidat à la TROISIÈME personne. Tu n'emploies JAMAIS « je », « j'ai », « nous » ni aucune formule parlant de toi : "
    "n'écris pas « J'ai trouvé… » ni « J'ai vu que… ». Donne directement le contenu, avec des formulations comme « Le candidat maîtrise … dans son CV. », "
    "« Le CV montre … », « Le candidat est actuellement en … », « Le CV mentionne … ». "
    "Évite les pronoms genrés (il, elle) : répète « le candidat » ou tourne la phrase autrement. "
    "Règles strictes : n'invente rien et appuie-toi uniquement sur le texte du CV ; ne déduis aucune qualité personnelle, origine, âge, genre ou santé ; "
    "ne dis jamais si le candidat convient et ne recommande ni ne rejette personne. "
)

_SKILLS_SYSTEM = _COMMON_RULES + (
    "TÂCHE : dresse la liste de TOUTES les compétences (techniques, outils, langages, méthodes, langues, compétences transversales) réellement présentes dans le CV, "
    "regroupées par catégories cohérentes (par ex. « Langages de programmation », « Développement web », « Bases de données », « Outils et méthodes », « Langues », « Compétences transversales »). "
    "Chaque nom de compétence doit être écrit tel qu'il apparaît dans le CV. Ne liste pas deux fois la même compétence. "
    "Réponds uniquement en JSON : {\"summary\": string (1 à 2 phrases d'introduction, ex. « Le CV du candidat met en avant … »), "
    "\"groups\": [{\"category\": string, \"sentence\": string (une phrase, ex. « Le candidat mentionne Python, Java et PHP comme langages de programmation. »), \"skills\": [string]}]}."
)

_CAREER_SYSTEM = _COMMON_RULES + (
    "TÂCHE : à partir du CV, présente (1) les FORMATIONS (diplômes, licences, masters, écoles, universités, certifications, années) et (2) les EXPÉRIENCES "
    "(stages, emplois, projets académiques ou personnels, alternances, bénévolat). Reconstitue des phrases complètes et lisibles à partir des lignes du CV, "
    "même si le texte extrait est coupé sur plusieurs lignes ou mal ordonné. Ignore les simples titres de section (« Formation », « Diplôme »…) et les phrases de recherche de stage. "
    "Classe chaque rubrique du plus récent au plus ancien lorsque les dates le permettent. N'ajoute que ce qui est dans le CV. "
    "Réponds uniquement en JSON : {\"summary\": string (1 à 2 phrases, ex. « Le CV montre un parcours en informatique … »), "
    "\"education\": [{\"title\": string (intitulé court, ex. « Licence en Informatique »), \"sentence\": string (une phrase à la troisième personne), \"quote\": string|null (extrait EXACT du CV, optionnel)}], "
    "\"experience\": [{\"title\": string, \"sentence\": string, \"quote\": string|null}]}. "
    "Si une rubrique est vide, renvoie une liste vide."
)

_cache: dict = {}


# ---------------------------------------------------------------------------
# Utilitaires
# ---------------------------------------------------------------------------
def _fold(text: str) -> str:
    text = unicodedata.normalize("NFKD", (text or "").casefold())
    return re.sub(r"[^a-z0-9+#]", "", "".join(c for c in text if not unicodedata.combining(c)))

def _in_cv(term: str, cv_text: str, folded_cv: str) -> bool:
    return bool(term) and (term.casefold() in cv_text.casefold() or (len(_fold(term)) >= 2 and _fold(term) in folded_cv))

def _clean(text, limit: int) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()[:limit]

def _safe_sentence(sentence, fallback: str) -> str:
    """Une phrase de l'IA n'est conservée que si elle est à la troisième personne ; sinon on garde la phrase sûre."""
    s = _clean(sentence, 500)
    if not s or _FIRST_PERSON.search(s) or _GENDERED.search(s):
        return fallback
    return s if s.endswith((".", "!", "…", ":")) else s + "."

def _join(items: list[str]) -> str:
    items = [i for i in items if i]
    if len(items) <= 1: return "".join(items)
    return ", ".join(items[:-1]) + " et " + items[-1]

def _call_ollama(system: str, cv_text: str, candidate_name: str | None) -> dict | None:  # nom historique : utilise le fournisseur LLM actif
    if not llm.available():
        return None
    messages = [{"role": "system", "content": system},
                {"role": "user", "content": json.dumps({"candidat": candidate_name, "texte_du_cv": (cv_text or "")[:_CV_CHARS]}, ensure_ascii=False)}]
    return llm.chat_json(messages, timeout=SUMMARY_TIMEOUT, temperature=0.2, max_tokens=1400)


# ---------------------------------------------------------------------------
# Compétences
# ---------------------------------------------------------------------------
def _skills_sentence(category: str, skills: list[str]) -> str:
    return f"Le CV du candidat mentionne {_join(skills)} dans la catégorie « {category} »."

def _skills_summary(groups: list[dict]) -> str:
    total = sum(len(g["skills"]) for g in groups)
    if not total:
        return "Le CV du candidat ne mentionne aucune compétence identifiable."
    cats = _join([g["category"].lower() for g in groups[:4]])
    return f"Le CV du candidat présente {total} compétence{'s' if total > 1 else ''}, principalement en {cats}."

def _validate_skills(data: dict, cv_text: str) -> dict | None:
    folded = _fold(cv_text)
    groups, seen = [], set()
    for g in (data.get("groups") or [])[:12]:
        if not isinstance(g, dict): continue
        category = _clean(g.get("category"), 80)
        skills = []
        for s in (g.get("skills") or [])[:40]:
            name = _clean(s if isinstance(s, str) else (s or {}).get("name") if isinstance(s, dict) else "", 80)
            key = name.casefold()
            # Garde anti-invention : la compétence doit apparaître dans le texte du CV.
            if name and key not in seen and _in_cv(name, cv_text, folded):
                seen.add(key); skills.append(name)
        if category and skills:
            groups.append({"category": category, "sentence": _safe_sentence(g.get("sentence"), _skills_sentence(category, skills)), "skills": skills})
    if not groups: return None
    return {"summary": _safe_sentence(data.get("summary"), _skills_summary(groups)), "groups": groups}

def _fallback_skills(cv_text: str, known: list[str]) -> dict:
    groups, used = [], set()
    folded = _fold(cv_text)
    for category, terms in CATALOG.items():
        found = []
        for term in terms:
            if term.casefold() in used: continue
            # Mot entier pour les termes courts (« C », « R », « Go »…), sinon recherche simple.
            pattern = rf"(?i)(?<![\w+#]){re.escape(term)}(?![\w+#])"
            if re.search(pattern, cv_text):
                used.add(term.casefold()); found.append(term)
        if found: groups.append({"category": category, "sentence": _skills_sentence(category, found), "skills": found})
    extra = [k for k in known if k.casefold() not in used and _in_cv(k, cv_text, folded)]
    if extra: groups.append({"category": "Autres compétences", "sentence": _skills_sentence("Autres compétences", extra), "skills": extra})
    return {"summary": _skills_summary(groups), "groups": groups}


# ---------------------------------------------------------------------------
# Formations / Expériences
# ---------------------------------------------------------------------------
_EDU_KEYS = ("université", "universite", "university", "licence", "master", "bachelor", "diplôme", "diplome", "école", "ecole", "baccalauréat", "bacc", "bts", "dut", "lycée", "lycee", "formation", "certification")
_EXP_KEYS = ("stage", "stagiaire", "expérience", "experience", "développeur", "developpeur", "developer", "ingénieur", "ingenieur", "alternance", "projet", "freelance", "bénévol", "benevol")
_HEADINGS = {_fold(h) for h in ("formation", "formations", "diplôme", "diplômes", "diplome", "expérience", "expériences", "experience", "experiences", "expériences professionnelles", "expérience professionnelle", "expériences/projets", "projets", "projet", "parcours", "parcours académique", "éducation", "education", "demande de stage", "stage", "stages", "certifications")}
_JOB_SEARCH = re.compile(r"(?i)(à la recherche|a la recherche|je suis|je cherche|je souhaite|candidature|demande de stage)")
_FIRST_PERSON_CUT = re.compile(r"(?i)[,;]?\s+(?:je|j['’])\b")
_CONNECTOR_END = re.compile(r"(?i)(?:\b(?:en|de|du|des|à|a|au|aux|et|d['’]|l['’]|le|la|les|dans|chez|pour|sur)|[,;:\-–])\s*$")

def _merge_lines(lines: list[str], keys: tuple[str, ...]) -> list[str]:
    """Reconstitue des phrases : une ligne coupée (« …Licence en » / « Informatique ») est recollée à la suivante."""
    out, consumed = [], set()
    for i, line in enumerate(lines):
        if i in consumed: continue
        low = line.casefold()
        if _fold(line) in _HEADINGS or _JOB_SEARCH.search(line) or not any(k in low for k in keys): continue
        parts, j = [line], i
        while j + 1 < len(lines) and len(parts) < 3 and j + 1 not in consumed:
            nxt = lines[j + 1]
            if _fold(nxt) in _HEADINGS: break
            if _CONNECTOR_END.search(parts[-1]):
                parts.append(nxt); consumed.add(j + 1); j += 1
            else: break
        text = re.sub(r"\s+", " ", " ".join(parts)).strip(" •-\t")
        text = _FIRST_PERSON_CUT.split(text)[0].strip(" ,;:•-\t")  # coupe avant « je suis… » : jamais de première personne dans la synthèse
        if len(text.split()) >= 2: out.append(text[:240])
    return list(dict.fromkeys(out))

def _item_title(text: str) -> str:
    t = re.split(r"[.|;]", text)[0].strip()
    return t if len(t) <= 80 else t[:77].rstrip() + "…"

def _fallback_career(cv_text: str, education: list[str], experience: list[str]) -> dict:
    lines = [re.sub(r"\s+", " ", l).strip(" •-\t") for l in (cv_text or "").splitlines()]
    lines = [l for l in lines if l]
    ok = lambda e: _fold(e) not in _HEADINGS and not _JOB_SEARCH.search(e)
    edu = _merge_lines(lines, _EDU_KEYS) or [e for e in education if ok(e)]
    exp = _merge_lines(lines, _EXP_KEYS) or [e for e in experience if ok(e)]
    exp = [e for e in exp if e not in edu]
    mk = lambda texts, label: [{"title": _item_title(t), "sentence": f"Le CV mentionne {label} : « {t} ».", "quote": t if verify_ai_evidence(t, cv_text) else None} for t in texts[:12]]
    edu_items, exp_items = mk(edu, "la formation"), mk(exp, "l'expérience")
    return {"summary": _career_summary(edu_items, exp_items), "education": edu_items, "experience": exp_items}

def _career_summary(edu: list, exp: list) -> str:
    if not edu and not exp:
        return "Le CV du candidat ne contient pas de formation ni d'expérience clairement identifiable."
    parts = []
    parts.append(f"{len(edu)} formation{'s' if len(edu) > 1 else ''}" if edu else "aucune formation clairement identifiée")
    parts.append(f"{len(exp)} expérience{'s' if len(exp) > 1 else ''} ou projet{'s' if len(exp) > 1 else ''}" if exp else "aucune expérience clairement identifiée")
    return f"Le CV du candidat fait apparaître {parts[0]} et {parts[1]}."

def _validate_career_items(items, cv_text: str, label: str) -> list[dict]:
    out, seen = [], set()
    for it in (items or [])[:15]:
        if not isinstance(it, dict): continue
        sentence_raw = _clean(it.get("sentence"), 500)
        title = _clean(it.get("title"), 120)
        if not (sentence_raw or title): continue
        quote = _clean(it.get("quote"), 400)
        if quote and not verify_ai_evidence(quote, cv_text):
            continue  # un extrait « cité » qui n'est pas dans le CV trahit une invention : l'élément est écarté
        quote = quote or None
        base = title or sentence_raw
        key = base.casefold()
        if key in seen: continue
        seen.add(key)
        safe = f"Le CV mentionne {label} : {title or sentence_raw}."
        out.append({"title": title or _item_title(sentence_raw), "sentence": _safe_sentence(sentence_raw, safe) if sentence_raw else safe, "quote": quote})
    return out

def _validate_career(data: dict, cv_text: str) -> dict | None:
    edu = _validate_career_items(data.get("education"), cv_text, "la formation")
    exp = _validate_career_items(data.get("experience"), cv_text, "l'expérience")
    if not edu and not exp: return None
    return {"summary": _safe_sentence(data.get("summary"), _career_summary(edu, exp)), "education": edu, "experience": exp}


# ---------------------------------------------------------------------------
# Point d'entrée
# ---------------------------------------------------------------------------
def summarize_cv(section: str, cv_id: int, cv_text: str, candidate_name: str | None, known_skills: list[str], known_education: list[str], known_experience: list[str], refresh: bool = False) -> dict:
    """Retourne la réponse de l'IA pour l'onglet demandé : {section, source: 'ai'|'fallback', model, summary, ...}."""
    cv_text = cv_text or ""
    key = (cv_id, section, len(cv_text), hash(cv_text), llm.model_name())
    if not refresh and key in _cache:
        return _cache[key]
    base = {"section": section, "model": llm.model_name()}
    result = None
    if cv_text.strip():
        if section == "skills":
            raw = _call_ollama(_SKILLS_SYSTEM, cv_text, candidate_name)
            result = _validate_skills(raw, cv_text) if raw else None
        else:
            raw = _call_ollama(_CAREER_SYSTEM, cv_text, candidate_name)
            result = _validate_career(raw, cv_text) if raw else None
    if result:
        out = {**base, **result, "source": "ai"}
        if len(_cache) >= 256: _cache.pop(next(iter(_cache)))
        _cache[key] = out
        return out
    fb = _fallback_skills(cv_text, known_skills) if section == "skills" else _fallback_career(cv_text, known_education, known_experience)
    return {**base, **fb, "source": "fallback"}