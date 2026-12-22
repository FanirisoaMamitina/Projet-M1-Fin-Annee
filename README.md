# CvScan

Assistant d'aide à l'analyse de CV face à une offre de stage. CvScan extrait les compétences, formations et expériences d'un CV, les compare aux exigences d'une offre et présente une **grille de correspondance factuelle** : pour chaque exigence, un statut (`found`, `partial`, `not_found`), une **preuve littérale** tirée du CV et une explication.

> **L'outil ne prend aucune décision de recrutement.** Il n'attribue ni score global ni recommandation d'embauche ou de rejet. Il prépare une analyse qu'une personne relit, confirme ou corrige.

```
cvscan/
├── frontend/   # interface web (Next.js)
└── backend/    # API et analyse (FastAPI, SQLite, IA locale)
```

Pour tout lancer : démarrer le backend (port 8000), puis le frontend (port 3000), et ouvrir `http://localhost:3000`.

---

# Frontend

Interface web en français pour importer des CV, définir des offres, lancer les analyses et relire les résultats.

## Stack

Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS 4, TanStack Query (appels API), Zustand (état de l'interface), React Hook Form + Zod (formulaires), Recharts (graphiques), Motion, Sonner (notifications), thème clair / sombre.

## Pages

| Page | Rôle |
|---|---|
| Tableau de bord | vue d'ensemble : activité des analyses, analyses récentes, CV récemment importés |
| CV | liste, import (PDF / DOCX), fiche détaillée avec compétences, formations, expériences extraites et synthèse rédigée par l'IA ; correction du nom et des extractions |
| Offres | création et modification d'une offre et de ses exigences (compétence, niveau attendu, obligatoire ou non) |
| Analyses | lancement d'une analyse (CV sélectionnés × une offre), suivi de l'avancement, résultats comparatifs par candidat avec preuves et explications |
| Vérification | relecture humaine : confirmer, retirer, ajouter une preuve ou changer le statut d'un résultat |
| Paramètres | URL de l'API et état des services d'IA (LLM, spaCy, embeddings) |

## Installation et lancement

Prérequis : **Node.js ≥ 20.9**.

```bash
cd frontend
npm install
npm run dev          # http://localhost:3000
```

Autres commandes : `npm run build` (compilation de production), `npm start` (serveur de production), `npm run typecheck` (vérification TypeScript).

## Configuration

Créez `frontend/.env.local` si le backend n'est pas à l'adresse par défaut :

```env
NEXT_PUBLIC_API_URL=http://127.0.0.1:8000/api/v1
```

Le backend autorise par défaut les origines `localhost` et `127.0.0.1` (voir `FRONTEND_ORIGIN` côté backend). Si l'API est injoignable, l'interface affiche un bandeau « API hors ligne ».

## Organisation du code

```
frontend/
├── app/            # routes Next.js : app/(dashboard)/{dashboard,cvs,offers,analyses,review,settings}
├── features/       # un dossier par fonctionnalité : components/, hooks/, services/ (appels API), schemas/ (Zod), types/
├── components/     # ui/ (composants de base), layout/ (barre latérale, en-tête, recherche rapide), shared/ (états de chargement, d'erreur…)
├── lib/            # client HTTP (lib/api/), formatage, utilitaires
├── providers/      # React Query, thème
├── stores/         # état de l'interface (barre latérale)
└── public/         # icône et logo
```

Les appels à l'API passent tous par `lib/api/client.ts` (délai maximal, erreurs normalisées) et les routes sont listées dans `lib/api/endpoints.ts`. Les réponses sont validées avec Zod avant d'être affichées.

---

# Backend

API FastAPI avec base SQLite locale. Tout le traitement, y compris le modèle de langage, se fait sur votre machine.

## Architecture

```
backend/
├── app/
│   ├── main.py              # application FastAPI, CORS, erreurs, /health
│   ├── api/v1/router.py     # toutes les routes (préfixe /api/v1)
│   ├── core/config.py       # réglages lus depuis .env
│   ├── db/ models/ schemas/ # base de données, tables, schémas Pydantic
│   └── services/
│       ├── documents.py     # lecture PDF/DOCX, extraction, nom du candidat
│       ├── matching.py      # correspondance exigence ↔ CV
│       ├── llm.py           # accès au LLM local (Ollama)
│       └── cv_summary.py    # synthèses rédigées pour la fiche CV
├── alembic/                 # migrations
├── data/ground_truth.json   # annotations manuelles des 40 CV de démonstration
├── demo_cvs/                # 40 CV fictifs (PDF)
├── scripts/                 # seed, réinitialisation, génération de CV, recalcul des noms
├── tests/                   # tests pytest
└── uploads/                 # fichiers téléversés (créé automatiquement)
```

## Installation

Prérequis : **Python 3.12**.

```bash
cd backend
python -m venv .venv
# Windows : .venv\Scripts\activate        Linux / macOS : source .venv/bin/activate
pip install -r requirements.txt
```

Composants **optionnels** (sans eux, l'application fonctionne avec des méthodes plus simples) :

| Composant | Rôle | Installation |
|---|---|---|
| Modèles spaCy | lemmatisation, repli pour le nom du candidat | `python -m spacy download fr_core_news_sm` et `python -m spacy download en_core_web_sm` |
| Embeddings | proximité sémantique | modèle `paraphrase-multilingual-MiniLM-L12-v2`, téléchargé à la première utilisation |
| Ollama | confirmation des compétences et explications | installer [Ollama](https://ollama.com), puis `ollama pull <modèle>` |

## Configuration (`.env`)

Fichier `backend/.env` (modèle dans `.env.example`) ; un redémarrage est nécessaire après modification.

| Variable | Défaut | Rôle |
|---|---|---|
| `DATABASE_URL` | `sqlite:///./cv_match.db` | base de données |
| `FRONTEND_ORIGIN` | `http://localhost:3000` | origine autorisée par CORS |
| `UPLOAD_DIR` / `MAX_UPLOAD_SIZE_MB` | `./uploads` / `10` | dossier et taille maximale des CV |
| `OLLAMA_ENABLED` | `true` | interrupteur général du LLM |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | serveur Ollama |
| `OLLAMA_MODEL` | `qwen2.5:3b` | modèle, exactement tel qu'affiché par `ollama list` |
| `OLLAMA_TIMEOUT` / `OLLAMA_NUM_CTX` | `240` / `4096` | délai (secondes) et contexte |
| `EMBEDDING_DEVICE` | `cpu` | périphérique des embeddings |

Si le modèle indiqué est introuvable, le LLM est considéré comme indisponible et l'analyse continue avec les mots-clés, spaCy et les embeddings.

## Lancement

```bash
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

Documentation interactive : `http://127.0.0.1:8000/docs` · état des moteurs d'IA : `GET /api/v1/ai/status`.

## Jeu de démonstration

`demo_cvs/` contient 40 CV fictifs (sans donnée personnelle réelle), annotés à la main dans `data/ground_truth.json`. Le seed les importe et les compare à six offres (Full Stack Web, Java Backend, Data & IA, DevOps & Systèmes, Réseaux & Cybersécurité, Mobile / QA) :

```bash
python scripts/seed_demo.py              # hors ligne : LLM, spaCy et embeddings désactivés
python scripts/seed_demo.py --with-ai    # active les moteurs locaux disponibles
```

Le seed est idempotent. Pour comparer des moteurs d'IA, utilisez une base vierge ou relancez les analyses depuis l'application.

## Comment fonctionne l'analyse

**Import.** PDF et DOCX uniquement (pas d'OCR : un PDF scanné est refusé). Le texte est segmenté en rubriques, puis les compétences, formations et expériences sont extraites. Les compétences hors vocabulaire sont marquées « à vérifier ». Le nom du candidat est déduit du document (champ libellé, en-tête confirmé par l'e-mail, puis replis IA, spaCy, e-mail, nom de fichier) ; si le nom est incertain, une personne doit le confirmer avant l'analyse.

**Correspondance.** Pour chaque exigence : recherche littérale (alias compris) → `found` ; sinon spaCy ou embeddings peuvent proposer `partial` ; si le LLM répond de façon valide, sa réponse prime.

**Garde-fous.**
- Toute preuve doit être copiée mot pour mot du CV, sinon elle est rejetée (`not_found`).
- Un `found` sans lien lexical entre la preuve et la compétence est plafonné à `partial`.
- La similarité sémantique ne produit jamais de `found` automatique.
- Les explications sont écrites à la troisième personne, sans inférence sur l'âge, le genre, la santé ou l'origine, et sans jugement d'adéquation.

**Relecture humaine** (`POST /results/{id}/review`). L'analyse initiale est conservée et chaque relecture est historisée.

| Action | Conditions |
|---|---|
| `CONFIRM` | valide le résultat tel qu'affiché |
| `REMOVE` | note ≥ 3 caractères ; impossible sur un `not_found` |
| `ADD` | note ≥ 3 caractères ; preuve présente à l'identique dans le CV |
| `SET_STATUS` | note ≥ 3 caractères si le statut change ; preuve littérale pour `found` / `partial` |

## API (préfixe `/api/v1`)

| Domaine | Routes |
|---|---|
| IA | `GET /ai/status` |
| Candidats | `GET` · `POST /candidates` ; `GET` · `PATCH` · `DELETE /candidates/{id}` |
| CV | `POST /cvs` ; `GET /cvs` ; `GET` · `PATCH` · `DELETE /cvs/{id}` ; `GET /cvs/{id}/ai-summary` ; `POST` · `GET /cvs/{id}/extraction-corrections` |
| Offres | `GET` · `POST /offers` ; `GET` · `PATCH` · `DELETE /offers/{id}` ; `PUT /offers/{id}/requirements` |
| Analyses | `GET /analyses` ; `POST /analyses/batch` ; `GET` · `DELETE /analyses/{id}` ; `GET /analyses/{id}/results` ; `POST /analyses/{id}/items/{item_id}/retry` |
| Résultats | `GET /results/{id}` ; `GET /results/{id}/ai-explanation` ; `POST /results/{id}/review` |

Les erreurs suivent une enveloppe stable `{"detail": …, "error": {"code", "message"}}`. L'application n'offre aucune fonction d'export.

## Scripts et tests

À lancer depuis `backend/`.

| Commande | Usage |
|---|---|
| `python scripts/reset_cvs.py [--import-dir DOSSIER] [--yes]` | supprime **tous** les CV et leurs analyses (les offres sont conservées), puis importe éventuellement un dossier |
| `python -m scripts.reextract_names [--apply] [--all]` | recalcule les noms douteux (simulation par défaut) |
| `python scripts/generate_heterogeneous_cvs.py` | régénère les CV fictifs CV_31 à CV_40 |
| `pytest` | lance les tests |

---

# Limites, biais et confidentialité

- **Pas de décision automatique** : la grille décrit le contenu du CV, elle ne dit pas si un candidat convient.
- **Absence de mention ≠ absence de compétence** : les alias, abréviations et formulations non prévus produisent des faux négatifs.
- **Biais possibles** : le vocabulaire et la table d'alias sont des choix humains ; la mise en page et la langue du CV influencent l'extraction ; le corpus de démonstration est petit, fictif et homogène.
- **Inférence abusive évitée** : les consignes au LLM l'interdisent et toute preuve non littérale est rejetée.
- **Confidentialité** : un CV contient des données personnelles ; le traitement reste sur votre machine (LLM local, base SQLite, dossier `uploads/`). En production, prévoir durée de conservation, suppression sur demande et journalisation des accès (RGPD).