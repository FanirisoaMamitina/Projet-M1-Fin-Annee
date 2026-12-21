# Backend CV Match AI

## Vérité terrain et limites du corpus

`data/ground_truth.json` contient les annotations manuelles des 40 PDF fictifs de `demo_cvs/` : les 30 CV d’origine et 10 nouveaux CV hétérogènes. Chaque annotation est reliée au document par son nom de fichier, sans `cv_id`, et conserve une citation littérale dans `evidence`. Les labels ont été établis par lecture des PDF, indépendamment de la sortie de l’extracteur; les tests vérifient leur présence littérale et la couverture de l’ensemble des fichiers. Les dix nouveaux PDF ont du texte extractible et ne contiennent pas de données personnelles réelles.

Les compétences sont transcrites depuis la rubrique Compétences ou ses variantes, y compris les éléments hors dictionnaire et les abréviations effectivement écrites. Les formations portent les champs diplôme, établissement et année lorsque le document les donne; les expériences portent poste, organisme, période et description lorsqu’ils sont identifiables. Un intitulé de poste isolé ou un titre de poste visé n’est pas transformé en expérience. Les tests `tests/test_ground_truth_labels.py` contrôlent les citations et les exemples hors vocabulaire; `tests/test_structured_extraction.py` couvre les rubriques FR/EN, la normalisation et les cas de titre seul.

L’évaluation relie les prédictions et labels par `filename`. Pour les compétences, la comparaison est normalisée en casse, accents et ponctuation. Pour les formations, une correspondance exige diplôme + établissement; pour les expériences, poste + organisme, chaque champ étant comparé séparément après normalisation stricte, sans synonymes appris. Deux mesures d’expériences sont affichées : **stricte**, qui exige un poste et un organisme non vides des deux côtés; et **organisme absent toléré**, qui autorise `organisme vide == organisme vide` si les postes correspondent. Un organisme vide d’un seul côté ou différent des deux côtés demeure une non-correspondance. **Limite à prendre en compte :** 18 labels d’expérience des CV d’origine ne nomment pas d’organisme (ils indiquent seulement « Projet académique en informatique »). Leur score strict est donc pénalisé par l’information absente des documents; la mesure tolérante isole cette limite de complétude, sans changer les labels ni l’extraction. La précision, le rappel et le F1 sont calculés séparément pour ces deux conventions. Les faux négatifs de compétences (compétence manuelle absente des snapshots automatiques) incluent le fichier et la citation de preuve, visibles dans la page Évaluations. Le dictionnaire de l’extracteur n’est pas dérivé des labels; les candidats hors vocabulaire restent à vérifier.

## Seed de démonstration et analyses par méthode

Depuis ce dossier backend, avec les dépendances Python du projet installées et la base configurée via `.env` si nécessaire, lancer le seed hors ligne (mode par défaut; Ollama, spaCy et embeddings sont désactivés) :

```bash
python scripts/seed_demo.py
```

Pour activer Ollama, spaCy et les embeddings lorsque les services et modèles locaux sont disponibles :

```bash
python scripts/seed_demo.py --with-ai
```

Le seed applique les migrations Alembic, importe les 40 CV et crée ou met à niveau six offres : Full Stack Web (JavaScript, TypeScript, React, SQL, API REST), Java Backend, Data & IA, DevOps & Systèmes, Réseaux & Cybersécurité (notamment TCP/IP, Wireshark, Linux, pare-feu et sécurité réseau), et Développeur Mobile / QA (React Native, Flutter, Selenium, Postman). Il compare chaque CV aux six offres et enregistre les analyses par méthode réellement exécutée. Pour comparer les moteurs IA à une précédente exécution, utilisez une base fraîche ou relancez les analyses depuis l’application : le seed réutilise les lots existants pour le même ensemble de CV.

`--with-ai` active les moteurs sans installer les dépendances ni télécharger les modèles. Leur disponibilité dépend de la configuration locale; consultez `/api/v1/ai/status` avant d’interpréter les résultats comme une comparaison effective de méthodes. Les métriques d’extraction sont indépendantes des analyses d’offres et sont accessibles dans la page Évaluations et via `/api/v1/evaluation`. Cette même réponse contient le bloc `reference` : le matching évalué automatiquement contre la vérité terrain (précision, rappel, F1, global et par méthode), sans relecture humaine. L’application ne propose aucune fonction d’export (ni CSV, ni PDF).