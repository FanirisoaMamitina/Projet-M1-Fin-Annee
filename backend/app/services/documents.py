import io, json, re, unicodedata, zipfile
from dataclasses import dataclass
from pathlib import Path
from docx import Document
from pypdf import PdfReader

EXTENSIONS = {".pdf", ".docx"}

def validate_upload(filename: str, data: bytes, max_bytes: int) -> str:
    ext = Path(filename).suffix.lower()
    if ext not in EXTENSIONS:
        raise ValueError("Format refusé : seuls PDF et DOCX sont acceptés.")
    if not data or len(data) > max_bytes:
        raise ValueError(f"Fichier vide ou supérieur à la limite de {max_bytes} octets.")
    if ext == ".pdf" and not data.startswith(b"%PDF-"):
        raise ValueError("La signature du fichier ne correspond pas à un PDF.")
    if ext == ".docx":
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                if "word/document.xml" not in archive.namelist():
                    raise ValueError("Le document DOCX est invalide (document.xml manquant).")
        except zipfile.BadZipFile as exc:
            raise ValueError("La signature du fichier ne correspond pas à un DOCX valide.") from exc
    return ext

def extract_text(data: bytes, ext: str) -> str:
    if ext == ".pdf":
        reader = PdfReader(io.BytesIO(data))
        return "\n".join(page.extract_text() or "" for page in reader.pages).strip()
    document = Document(io.BytesIO(data))
    lines = [p.text.strip() for p in document.paragraphs if p.text.strip()]
    for table in document.tables:
        lines.extend(" | ".join(cell.text.strip() for cell in row.cells) for row in table.rows)
    return "\n".join(lines).strip()

SKILLS = ["Python", "Java", "JavaScript", "TypeScript", "SQL", "PostgreSQL", "FastAPI", "Django", "React", "Docker", "Git", "Linux", "Machine Learning", "TensorFlow", "PyTorch", "AWS", "Azure", "C++", "C#", "HTML", "CSS", "Pandas", "NumPy", "scikit-learn", "Kubernetes", "API REST", "communication"]

_HEADING_NAMES = {
    "skills": "skills", "skill": "skills", "technical skills": "skills", "hard skills": "skills",
    "competences": "skills", "competence": "skills", "competences techniques": "skills",
    "competences informatiques": "skills", "competences cles": "skills", "technologies": "skills",
    "technical stack": "skills", "outils": "skills", "stack technique": "skills",
    "education": "education", "educations": "education", "formation": "education",
    "formations": "education", "parcours academique": "education", "education certifications": "education",
    "academic background": "education", "qualifications": "education", "etudes": "education",
    "experience": "experience", "experiences": "experience", "experience professionnelle": "experience",
    "experiences professionnelles": "experience", "professional experience": "experience",
    "work experience": "experience", "employment history": "experience", "employment": "experience",
    "parcours": "experience", "parcours professionnel": "experience", "projets": "experience",
    "projects": "experience", "stages": "experience", "internships": "experience",
    "profile": "profile", "profil": "profile", "summary": "profile", "about me": "profile",
    "objectif": "profile", "objective": "profile", "titre vise": "target_title",
    "poste recherche": "target_title", "desired role": "target_title", "target position": "target_title",
}

def _section_key(value: str) -> str:
    value = unicodedata.normalize("NFKD", value.casefold())
    value = "".join(char for char in value if not unicodedata.combining(char))
    return " ".join(re.sub(r"[^a-z0-9]+", " ", value).split())

def _heading(line: str) -> tuple[str, str] | None:
    clean = line.strip().strip("•▪◦*- ")
    if ":" in clean:
        title, remainder = clean.split(":", 1)
        section = _HEADING_NAMES.get(_section_key(title))
        if section:
            return section, remainder.strip()
    section = _HEADING_NAMES.get(_section_key(clean))
    return (section, "") if section else None

@dataclass
class ExtractionResult:
    skills: list[tuple[str, str]]
    education: list[dict[str, str]]
    experiences: list[dict[str, str]]
    skill_candidates: list[tuple[str, str]]
    target_title: str | None = None

    def __iter__(self):
        # Compatibilité avec la migration antérieure qui sérialise les snapshots en texte.
        yield self.skills
        yield [json.dumps(item, ensure_ascii=False) for item in self.education]
        yield [json.dumps(item, ensure_ascii=False) for item in self.experiences]

def _sections(text: str) -> dict[str, list[str]]:
    result: dict[str, list[str]] = {key: [] for key in ("skills", "education", "experience", "profile", "target_title")}
    active: str | None = None
    for raw in (text or "").splitlines():
        line = raw.strip().strip("•▪◦*- ")
        if not line:
            continue
        head = _heading(line)
        if head:
            active, inline = head
            if inline:
                result[active].append(inline)
            continue
        if active:
            result[active].append(line)
    return result

_DEGREE = re.compile(r"(?i)\b(licence|licenci[ée]|master|bachelor|bsc|msc|beng|meng|dipl[oô]me|diploma|certificat|doctorat|phd|associate degree|degree|baccalaureat)\b")
_INSTITUTION = re.compile(r"(?i)\b(universit[ée]|university|[ée]cole|school|institut|institute|acad[ée]mie|academy|polytechnic|polytechnique|college|campus|lyc[ée]e)\b")
_YEAR = re.compile(r"\b(?:19|20)\d{2}\b")
_PERIOD = re.compile(r"(?i)\b(?:19|20)\d{2}\s*(?:[-–—/]|\bto\b|\bà\b)\s*(?:(?:19|20)\d{2}|present|current|aujourd'hui|actuellement)?\b|\b(?:19|20)\d{2}\b")

def _education_items(lines: list[str]) -> list[dict[str, str]]:
    items: list[dict[str, str]] = []
    current: dict[str, str] | None = None
    for line in lines:
        line = line.strip(" •▪◦*-\t")
        if not line or _heading(line):
            continue
        if not _DEGREE.search(line) and not _INSTITUTION.search(line):
            if current and _YEAR.search(line):
                years = _YEAR.findall(line)
                current["year"] = "–".join(years)
                continuation = _YEAR.sub("", line).strip(" ,—–|;")
                if continuation:
                    current["institution"] = (current["institution"] + " " + continuation).strip()
                current["evidence"] += "\n" + line
            continue
        if _DEGREE.search(line):
            if current and (current["degree"] or current["institution"]):
                items.append(current)
            year_match = _YEAR.search(line)
            year = year_match.group(0) if year_match else ""
            pieces = [part.strip() for part in re.split(r"\s*[—–|;]\s*|\s*,\s*", line) if part.strip()]
            institution_piece = next((part for part in pieces if _INSTITUTION.search(part)), "")
            degree_piece = next((part for part in pieces if _DEGREE.search(part)), line)
            degree_piece = _YEAR.sub("", degree_piece).strip(" ,—–|;")
            institution_piece = _YEAR.sub("", institution_piece).strip(" ,—–|;")
            current = {"degree": degree_piece, "institution": institution_piece, "year": year, "evidence": line}
        elif current:
            current["institution"] = (current["institution"] + " " + line).strip()
            current["evidence"] += "\n" + line
        else:
            year_match = _YEAR.search(line)
            institution = _YEAR.sub("", line).strip(" ,—–|;")
            current = {"degree": "", "institution": institution, "year": year_match.group(0) if year_match else "", "evidence": line}
    if current and (current["degree"] or current["institution"]):
        items.append(current)
    unique = []
    seen = set()
    for item in items:
        key = (_section_key(item["degree"]), _section_key(item["institution"]), item["year"])
        if key not in seen:
            seen.add(key)
            unique.append(item)
    return unique

_ORG_CUE = re.compile(r"(?i)\b(chez|at|for|@)\s+([^,;|]+)")
_EXPERIENCE_PROFILE = re.compile(
    r"(?i)\b(?:candidat(?:e)?\b|int[ée]ress[ée]e?\s+(?:par\s+)?(?:le\s+)?poste\b|"
    r"recherche\s+(?:un\s+)?(?:poste|emploi)\b|looking\s+for\s+(?:a\s+)?(?:position|role)\b)"
)
def _experience_items(lines: list[str]) -> list[dict[str, str]]:
    items: list[dict[str, str]] = []
    current: dict[str, str] | None = None
    for raw in lines:
        line = raw.strip(" •▪◦*-\t")
        if not line or _heading(line):
            continue
        # Certaines mises en page malformées rangent le profil après « Expérience ».
        # Ces phrases ne décrivent pas un emploi, même si elles contiennent une année.
        if _EXPERIENCE_PROFILE.search(line):
            continue
        date = _PERIOD.search(line) if not _DEGREE.search(line) else None
        if date:
            if current:
                items.append(current)
            period = date.group(0).strip(" -–—/toà")
            rest = (line[:date.start()] + line[date.end():]).strip(" |—–-:,")
            position = organization = ""
            if "|" in rest:
                position, remainder = [part.strip(" —–-,:|") for part in rest.split("|", 1)]
            else:
                position, remainder = rest, rest
            parts = re.split(r"\s+[—–]\s+", remainder, maxsplit=1)
            if len(parts) > 1:
                position, organization = parts[0].strip(" ,—–-:"), parts[1].strip(" ,—–-:")
            elif "," in remainder:
                position, organization = [part.strip(" ,—–-:") for part in remainder.split(",", 1)]
            if not organization:
                cue = _ORG_CUE.search(rest)
                if cue:
                    organization = cue.group(2).strip(" ,—–-:")
                    position = rest[:cue.start()].strip(" ,—–-:")
            current = {"position": position, "organization": organization, "period": period,
                       "description": "", "evidence": line}
        elif _ORG_CUE.search(line):
            if current:
                items.append(current)
            cue = _ORG_CUE.search(line)
            current = {"position": line[:cue.start()].strip(" ,—–-:"),
                       "organization": cue.group(2).strip(" ,—–-:"), "period": "",
                       "description": "", "evidence": line}
        elif re.match(r"(?i)^\s*(?:projet|project|stage|internship)\b", line):
            if current:
                items.append(current)
            current = {"position": line.strip(" ,—–-:"), "organization": "", "period": "",
                       "description": "", "evidence": line}
        elif current:
            current["description"] = (current["description"] + " " + line).strip()
            current["evidence"] += "\n" + line
        # Sans période, organisme et rôle, un titre de poste seul ne devient jamais une expérience.
    if current:
        items.append(current)
    unique = []
    seen = set()
    for item in items:
        explicit_project = bool(re.match(r"(?i)^\s*(?:projet|project|stage|internship)\b", item["position"]))
        if not (item["organization"] or item["period"] or explicit_project):
            continue
        key = (_section_key(item["position"]), _section_key(item["organization"]), _section_key(item["period"]))
        if key not in seen:
            seen.add(key)
            unique.append(item)
    return unique

_SKILL_SPLIT = re.compile(r"[,;|•▪◦]|\s+/\s+|\s+\.\s+|\s+(?:and|et|&|plus|with|using|used|utilise|utilisé|utilisée|avec)\s+", re.I)
_SKILL_PREFIX = re.compile(r"(?i)^.*?\b(?:with|using|used|utilise|utilisé|utilisée|comprend|comprennent|include|includes|including|toolkit|toolbox|bo[iî]te [àa] outils|stack technique|technologies|comp[ée]tences?)\b\s*:?\s*")
_SKILL_STOP = {"i", "my", "daily", "toolkit", "toolbox", "build", "built", "working", "workflows", "quality", "assurance", "used", "using", "include", "includes", "including", "with", "and", "et", "dans", "mes", "ateliers", "reseau", "j", "ai", "utilise", "utilisé", "ma", "boite", "a", "outils", "comprend", "des", "sur", "small", "demo", "applications", "clear", "written", "communication", "practices", "test", "cases", "report", "defects", "et", "d", "l"}

def _skill_sections(lines: list[str]) -> list[str]:
    return [line for line in lines if line.strip()]

def _candidate_skill_units(lines: list[str]) -> list[tuple[str, str]]:
    candidates: list[tuple[str, str]] = []
    joined_lines = [" ".join(lines)] if lines else []
    for line in joined_lines:
        # Retire un libellé court (« Quality assurance: », « Daily toolkit: »), pas la phrase entière.
        source = line.replace("(", ", ").replace(")", ", ")
        if ":" in source and len(source.split(":", 1)[0]) <= 55:
            source = source.split(":", 1)[1]
        units = _SKILL_SPLIT.split(source)
        for unit in units:
            unit = re.sub(r"(?i)^\s*(?:i have used|i have|i build|i document|comfortable writing|daily toolkit|ma boite a outils|dans mes ateliers reseau|j'ai|j’ai|administr[eé]|configure|configur[eé]|travaill[eé])\s+", "", unit).strip(" .:()[]{}\t")
            if not unit:
                continue
            unit = re.sub(r"(?i)^.*?\b(?:utilise|utilisé|utilisée|used|using|with|avec|comprend|include|includes|including)\b\s+", "", unit)
            unit = re.sub(r"(?i)^\s*(?:un|une|the|a|an|des|les|le|la)\s+", "", unit)
            unit = unit.strip(" .:()[]{}\t")
            if not unit or len(unit) > 70 or len(unit.split()) > 4:
                continue
            if re.search(r"(?i)\b(build|built|document|seeking|comfortable|developed|prepared|daily|small|demo|applications|written|clear|ateliers|reseau)\b", unit):
                continue
            if _section_key(unit) in {"i", "dans", "j ai", "i have", "first", "role", "quality assurance", "daily toolkit", "small demo applications", "avec", "and", "et"}:
                continue
            candidates.append((unit, unit))
    return candidates

def _spacy_skill_candidates(lines: list[str]) -> list[tuple[str, str]]:
    try:
        from app.core.config import settings
        if not settings.spacy_enabled:
            return []
        from app.services.matching import run_nlp
        text = "\n".join(lines)
        result = []
        for lang in ("fr_core_news_sm", "en_core_web_sm"):
            doc = run_nlp(lang, text)
            if doc is None:
                continue
            spans = list(doc.ents)
            try:
                spans.extend(doc.noun_chunks)
            except Exception:
                pass
            for span in spans:
                candidate = span.text.strip(" ,;:.()[]{}")
                if len(candidate.split()) <= 4 and candidate and not any(_section_key(candidate) == _section_key(skill) for skill in SKILLS):
                    result.append((candidate, candidate))
        return result
    except Exception:
        return []

def _skills(lines: list[str]) -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
    text = "\n".join(lines)
    known: list[tuple[str, str]] = []
    known_spans = []
    for skill in sorted(SKILLS, key=len, reverse=True):
        pattern = re.compile(rf"(?i)(?<![\w]){re.escape(skill)}(?![\w])")
        for match in pattern.finditer(text):
            known.append((skill, match.group(0)))
            known_spans.append((match.start(), match.end()))
    # Les candidats open-vocabulary sont suggestions, pas des faits validés.
    candidates = _candidate_skill_units(lines) + _spacy_skill_candidates(lines)
    # Dédupliquer sur égalité normalisée uniquement : une sous-chaîne peut être
    # une compétence distincte (p. ex. « SQL » et « NoSQL »), et spaCy peut
    # renvoyer le même syntagme que le découpage par séparateurs.
    unique_candidates = []
    candidate_keys = set()
    known_keys = {_section_key(name) for name, _ in known}
    for name, evidence in candidates:
        key = _section_key(name)
        if not key or key in candidate_keys or key in known_keys:
            continue
        candidate_keys.add(key)
        unique_candidates.append((name, evidence))
    candidates = unique_candidates
    known_labels = {_section_key(name) for name, _ in known}
    result = []
    seen = set(known_labels)
    for name, evidence in candidates:
        key = _section_key(name)
        if key and key not in seen:
            seen.add(key)
            result.append((name, evidence))
    return known, result

def _target_title(sections: dict[str, list[str]], experiences: list[dict[str, str]]) -> str | None:
    explicit = [line.strip() for line in sections["target_title"] if line.strip()]
    if explicit:
        return explicit[0][:200]
    for line in sections["profile"]:
        match = re.search(r"(?i)(?:seeking|looking for)\s+(?:a |an )?(.+?)\s+(?:position|role)\b", line)
        if not match:
            match = re.search(r"(?i)(?:recherche|souhaite|à la recherche d['’]un)\s+(?:un poste de|une fonction de|le poste de)\s+(.+?)(?:[.;,]|$)", line)
        if match:
            value = match.group(1).strip(" .,:;-")
            if value and not re.match(r"(?i)^(?:first|next|premi[eè]re?|future)\b", value) and len(value.split()) <= 7:
                return value[:200]
    for line in sections["experience"]:
        if not _PERIOD.search(line) and not _ORG_CUE.search(line) and re.search(r"(?i)\b(junior|developer|developpeur|développeur|tester|testeur|engineer|ing[ée]nieur|analyste|designer)\b", line):
            if len(line.split()) <= 8:
                return line.strip(" .:;-")[:200]
    return None

def extract_structured(text: str) -> ExtractionResult:
    """Segmente le CV, renvoie les entités structurées et des compétences candidates à valider."""
    sections = _sections(text)
    skills, candidates = _skills(_skill_sections(sections["skills"]))
    # « Parcours » varie selon les CV : une ligne de diplôme/établissement sous ce titre
    # est traitée comme formation, sans confondre les dates d’un emploi ou d’un projet.
    education_from_parcours = [line for line in sections["experience"] if _DEGREE.search(line)]
    education = _education_items(sections["education"] + education_from_parcours)
    experience_lines = [line for line in sections["experience"] if line not in education_from_parcours]
    experiences = _experience_items(experience_lines)
    return ExtractionResult(skills, education, experiences, candidates, _target_title(sections, experiences))


# ---------------------------------------------------------------------------
# Extraction du NOM du propriétaire du CV (obligatoire pour chaque CV).
# Stratégie, du plus fiable au moins fiable :
#   1. champs libellés (« Nom : … », « Prénom : … ») ;
#   2. ligne(s) du CV qui ressemblent à un nom ET que l'adresse e-mail confirme
#      (ex. andriamifidy…mamitina@gmail.com ↔ « ANDRIAMIFIDY… / MAMITINA », même coupé sur deux lignes) ;
#   3. première ligne de l'en-tête qui ressemble à un nom (≤ 12 premières lignes, nom sur 1 ou 2 lignes) ;
#   4. repli IA (Ollama) : le nom proposé doit figurer littéralement dans le CV ;
#   5. entité PERSON de spaCy dans l'en-tête (modèles facultatifs) ;
#   6. adresse e-mail prenom.nom@… ; 7. nom du fichier.
# Les niveaux 1 à 3 donnent le statut « extracted » ; tout le reste donne
# « needs_confirmation » : une personne doit alors valider le nom.
# ---------------------------------------------------------------------------
NAME_PLACEHOLDER = "Nom à confirmer"
_PARTICLES = {"de", "du", "des", "del", "della", "di", "da", "dos", "van", "von", "der", "den", "la", "le", "el", "al", "ben", "bin", "ibn", "ep", "d", "l"}
# Mots qui trahissent un titre de section, un métier, un lieu ou une technologie : jamais un nom.
_NOT_NAME_WORDS = {w.casefold() for w in (
    "curriculum vitae cv resume résumé profil profile contact contacts coordonnées informations personnelles personnel "
    "compétences competences compétence skills formation formations education éducation expérience experience expériences experiences "
    "projets projet projects langues languages stage stages stagiaire alternance développeur developpeur développeuse developer "
    "ingénieur ingenieur engineer étudiant etudiant étudiante student licence master bachelor doctorat diplôme diplome université universite "
    "university école ecole institut faculté faculte objectif objective summary about propos intérêts interets centres loisirs hobbies "
    "références references certifications certification candidat candidate poste emploi recherche junior senior full stack fullstack "
    "front back end frontend backend web mobile data science analyste analyst chef manager responsable technicien technicienne "
    "informatique numérique digital réseaux réseau systèmes système sécurité telecom télécommunications fictif fictive démonstration "
    "madagascar antananarivo tananarive toamasina fianarantsoa mahajanga antsiranana toliara france paris lyon nantes lille toulouse grenoble "
    "python java javascript typescript sql react docker git linux aws azure html css django fastapi pandas numpy tensorflow pytorch kubernetes "
    "propos apropos moi qualité qualités qualite qualites intérêt intérêts interet lycée lycee collège college privé prive public publique "\
    "nationale national demande langages langage programmation bases base données donnees framework frameworks bibliothèque bibliotheque "\
    "travail équipe equipe relation autonome curieux malagasy français francais anglais parcours mention bien assez passable cin cepe bepc bacc bac "\
    "série serie générale generale génerale ecole epp gestion vente stock chambre hôtel hotel voiture matériel materiel jouer écouter ecouter musique films football "\
    "next node php laravel mysql sqlite postgres postegres postgresql expo tailwind native express desktop outils tools logiciel logiciels langue niveau atouts atout "\
    "points forts qualification qualifications professionnel professionnelle présent present actuel actuellement bénévole benevole association "\
    "adresse téléphone telephone email mail tel mobile né née naissance nationalité permis célibataire"
).split()}
def _fold(text: str) -> str:
    """Minuscules, sans accents ni séparateurs : sert aux comparaisons (liste noire, e-mail, texte du CV)."""
    text = unicodedata.normalize("NFKD", text.casefold())
    return re.sub(r"[^a-z0-9]", "", "".join(c for c in text if not unicodedata.combining(c)))
_NOT_NAME_FOLDED = {_fold(w) for w in _NOT_NAME_WORDS}
_LABEL_NAME = re.compile(r"(?i)^\s*(?:nom(?:\s+et\s+pr[ée]noms?)?|nom\s+complet|full\s+name|name|candidat(?:e)?)\s*[:：\-–]\s*(.+?)\s*$")
_LABEL_LAST = re.compile(r"(?i)^\s*nom(?:\s+de\s+famille)?\s*[:：\-–]\s*(.+?)\s*$")
_LABEL_FIRST = re.compile(r"(?i)^\s*pr[ée]noms?\s*[:：\-–]\s*(.+?)\s*$")
_EMAIL = re.compile(r"([A-Za-zÀ-ÿ]+)[._-]([A-Za-zÀ-ÿ]+)@[\w.-]+\.\w+")
_TOKEN = re.compile(r"^[^\W\d_](?:[^\W\d_]|['’.-])*$", re.UNICODE)

def _tidy_token(token: str) -> str:
    """Majuscule initiale pour les mots tout en MAJUSCULES ou tout en minuscules (Jean-Pierre, O'Neil…)."""
    if token.casefold() in _PARTICLES:
        return token.lower()
    if token.isupper() or token.islower():
        return re.sub(r"(^|[-'’])([^\W\d_])", lambda m: m.group(1) + m.group(2).upper(), token.lower())
    return token

def _normalize_name(tokens: list[str]) -> str:
    out = [_tidy_token(t) for t in tokens]
    if out and out[0].casefold() in _PARTICLES:
        out[0] = out[0].capitalize()
    return " ".join(out)

def _name_from_text(segment: str, relaxed: bool = False) -> str | None:
    """Retourne un nom normalisé si `segment` ressemble à un nom de personne, sinon None."""
    segment = re.sub(r"(?i)^\s*(?:curriculum\s+vitae|resume|résumé|cv)\s*[:\-–—|]?\s*", "", segment).strip(" \t•·-–—|*_#")
    if not segment or "@" in segment or "http" in segment.casefold() or ":" in segment or "," in segment:
        return None
    if sum(ch.isdigit() for ch in segment) > 0 or len(segment) > 60:
        return None
    tokens = segment.split()
    if not 2 <= len(tokens) <= 5:
        return None
    content = [t for t in tokens if t.casefold().strip(".") not in _PARTICLES]
    if len(content) < 2 and not relaxed:
        return None
    for t in tokens:
        if not _TOKEN.match(t):
            return None
        if _fold(t) in _NOT_NAME_FOLDED:
            return None
        # Chaque mot « plein » doit commencer par une majuscule (sauf particules) ; "j." (initiale) toléré.
        if t.casefold() not in _PARTICLES and not t[0].isupper():
            return None
    if len(content) > 4:
        return None
    return _normalize_name(tokens)

def _name_from_labels(lines: list[str]) -> str | None:
    last = first = None
    for line in lines[:30]:
        if (m := _LABEL_FIRST.match(line)) and first is None:
            first = m.group(1)
        elif (m := _LABEL_LAST.match(line)) and last is None:
            last = m.group(1)
        elif (m := _LABEL_NAME.match(line)):
            found = _name_from_text(m.group(1), relaxed=True)
            if found:
                return found
    if first and last:
        return _name_from_text(f"{first} {last}", relaxed=True)
    if last and not first:
        # « Nom : RANDRIA Faly » : le champ « Nom » contient déjà le nom complet.
        return _name_from_text(last, relaxed=True)
    return None

def _name_candidates(lines: list[str], limit: int):
    """Génère (index_de_ligne, nom) pour chaque ligne, puis pour chaque paire de lignes consécutives
    (les PDF en colonnes coupent souvent « NOM » et « Prénom » sur deux lignes)."""
    for i, line in enumerate(lines[:limit]):
        for segment in re.split(r"\s[|•·\-–—/]\s|\t", line):
            found = _name_from_text(segment)
            if found:
                yield i, found
        if i + 1 < len(lines):
            found = _name_from_text(f"{line} {lines[i + 1]}")
            if found:
                yield i, found

def _name_from_header(lines: list[str]) -> str | None:
    for _, found in _name_candidates(lines, 12):
        return found
    return None

def _email_locals(text: str) -> set[str]:
    """Parties locales (avant @) des e-mails de l'en-tête, y compris ceux coupés sur deux lignes par la mise en page."""
    head = (text or "")[:3000]
    found = {_fold(m.group(1)) for m in re.finditer(r"([\w.+-]+)@[\w-]+(?:\.[\w-]+)+", head)}
    found |= {_fold(m.group(1) + m.group(2)) for m in re.finditer(r"(?m)^(\S+)\n([\w.+-]*)@[\w-]+(?:\.[\w-]+)+", head)}
    return {f for f in found if len(f) >= 6}

def _confirmed_by_email(name: str, locals_: set[str]) -> bool:
    tokens = [_fold(t) for t in name.split() if t.casefold() not in _PARTICLES]
    strong = [t for t in tokens if len(t) >= 3]
    return len(strong) >= 2 and any(all(t in loc for t in strong) for loc in locals_)

def _name_from_email_match(lines: list[str], text: str) -> str | None:
    """Cherche, dans les 60 premières lignes, un nom plausible dont les mots figurent dans l'adresse e-mail."""
    locals_ = _email_locals(text)
    if not locals_:
        return None
    for _, found in _name_candidates(lines, 60):
        if _confirmed_by_email(found, locals_):
            return found
    return None

def _name_from_ai(lines: list[str], text: str) -> str | None:
    """Repli IA (Ollama). Le nom doit être plausible ET apparaître littéralement dans le début du CV."""
    try:
        from app.services import matching
        answer = matching.ask_ollama_name("\n".join(lines[:60]))
    except Exception:
        return None
    if not answer or "@" in answer or any(ch.isdigit() for ch in answer):
        return None
    tokens = answer.replace(",", " ").split()
    if not 2 <= len(tokens) <= 5 or any(not (_TOKEN.match(t) or t.casefold() in _PARTICLES) for t in tokens):
        return None
    if any(_fold(t) in _NOT_NAME_FOLDED for t in tokens):
        return None
    if _fold(answer) not in _fold("\n".join(lines[:60])):
        return None
    return _normalize_name(tokens)

def _name_from_spacy(text: str) -> tuple[str | None, bool]:
    """(nom, nom_aussi_ligne_entière). Utilise les modèles spaCy s'ils sont installés."""
    header = text[:600]
    try:
        from app.services import matching
        for lang in ("fr_core_news_sm", "en_core_web_sm"):
            doc = matching.run_nlp(lang, header)
            if doc is None:
                continue
            for ent in doc.ents:
                if ent.label_ not in ("PER", "PERSON"):
                    continue
                found = _name_from_text(ent.text.strip(), relaxed=False) or _name_from_text(ent.text.strip().title(), relaxed=False)
                if found:
                    return found, False
    except Exception:
        pass
    return None, False

def _name_from_email(text: str) -> str | None:
    m = _EMAIL.search(text[:2000])
    if not m:
        return None
    first, last = m.group(1), m.group(2)
    if len(first) < 2 or len(last) < 2 or _fold(first) in _NOT_NAME_FOLDED or _fold(last) in _NOT_NAME_FOLDED:
        return None
    return _normalize_name([first.lower(), last.lower()])

def _name_from_filename(filename: str) -> str | None:
    stem = re.sub(r"\.[A-Za-z0-9]{2,5}$", "", Path(filename or "").name)
    stem = re.sub(r"(?i)\b(cv|curriculum|vitae|resume|résumé|lettre|motivation|final|scan|scanné|scanne|document|doc|nouveau|copie|sans|titre|inconnu|inconnue|v\d+|\d{2,})\b", " ", stem)
    words = [w for w in re.split(r"[\s_.\-+]+", stem) if w]
    words = [w for w in words if _TOKEN.match(w) and _fold(w) not in _NOT_NAME_FOLDED]
    if 2 <= len(words) <= 4:
        return _normalize_name([w if not (w.isupper() or w.islower()) else w.lower() for w in words])
    return None

def extract_candidate_name(text: str, filename: str = "") -> tuple[str, str]:
    """Retourne (nom, statut) ; statut = « extracted » ou « needs_confirmation »."""
    lines = [re.sub(r"\s+", " ", l).strip() for l in (text or "").splitlines()]
    lines = [l for l in lines if l]
    if (name := _name_from_labels(lines)):
        return name, "extracted"
    if (name := _name_from_email_match(lines, text or "")):
        return name, "extracted"
    if (name := _name_from_header(lines)):
        return name, "extracted"
    if (name := _name_from_ai(lines, text or "")):
        return name, "needs_confirmation"
    spacy_name, _ = _name_from_spacy("\n".join(lines))
    if spacy_name:
        return spacy_name, "needs_confirmation"
    if (name := _name_from_email(text or "")):
        return name, "needs_confirmation"
    if (name := _name_from_filename(filename)):
        return name, "needs_confirmation"
    return NAME_PLACEHOLDER, "needs_confirmation"
