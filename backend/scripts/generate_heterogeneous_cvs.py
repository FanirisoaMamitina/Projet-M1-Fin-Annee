#!/usr/bin/env python3
"""Génère dix CV de démonstration entièrement fictifs (CV_31 à CV_40)."""
from pathlib import Path
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from xml.sax.saxutils import escape

OUT = Path(__file__).resolve().parents[1] / "demo_cvs"

# Tous les noms et organismes portant la mention « Démo/Fictif/Mock » sont inventés.
CVS = [
    {
        "file": "CV_31_Alex_Exemple_QA_Automation.pdf", "name": "Alex Exemple",
        "blocks": [
            ("Professional Experience", ["2023–2024 | QA Automation Assistant — Studio Pixel Démo", "Created browser smoke checks and API regression cases; maintained release notes."]),
            ("Education", ["Diploma in Software Quality — Institut Numérique Démo, 2023"]),
            ("Technical Skills", ["I build QA workflows with Selenium, Postman, SQL and Git; I document test cases and report defects."]),
            ("Profile", ["Fictional demo profile. Seeking a first role in quality assurance."]),
        ],
    },
    {
        "file": "CV_32_Sam_Rakoto_Reseaux.pdf", "name": "Sam Rakoto Démo",
        "blocks": [
            ("Nom", ["Sam Rakoto Démo"]),
            ("Compétences", ["Dans mes ateliers réseau, j'ai utilisé Wireshark et TCP/IP, administré Linux, configuré un pare-feu et travaillé avec Postgres."]),
            ("Parcours", ["Licence Réseaux et Sécurité — École Tech Démo — 2022"]),
            ("Expérience professionnelle", ["2022–2024 | Technicien réseau junior — Réseau Fictif Lab", "Surveillé des captures de paquets, documenté les incidents et appliqué les règles de pare-feu."]),
        ],
    },
    {
        "file": "CV_33_Charlie_Demo_Design_Web.pdf", "name": "Charlie Démo",
        "blocks": [
            ("Profil", ["CV fictif de démonstration — aucun candidat réel."]),
            ("Expérience", ["2024–2025 | Intégratrice UI — Atelier Interface Fictif", "Prototypage d'écrans, intégration de pages responsives et revue d'accessibilité."]),
            ("Compétences", ["Ma boîte à outils comprend Figma, Tailwind CSS, React, TypeScript, Git et design systems."]),
            ("Formation", ["Bachelor en design numérique — Académie Créative Démo, 2024"]),
        ],
    },
    {
        "file": "CV_34_Riley_Test_Mobile_Kotlin.pdf", "name": "Riley Test",
        "blocks": [
            ("Compétences techniques", ["Kotlin, Android Studio, Jetpack Compose, SQLite, Git; développement d'interfaces mobiles et tests sur émulateur."]),
            ("Formation", ["Certificat de développement Android — Campus Mobile Démo — 2023"]),
            ("Projets", ["2023–2024 | Développeur Android — Projet Mobile Fictif", "Application de démonstration pour suivi de tâches, avec stockage local et tests manuels."]),
            ("Poste recherché", ["Développeur mobile junior"]),
        ],
    },
    {
        "file": "CV_35_Jules_Exemple_TestLogiciel.pdf", "name": "Jules Exemple",
        "blocks": [
            ("Compétences", ["Quality assurance: Selenium, Playwright, Postman, Jira and SQL. Comfortable writing test plans, bug reports and API checks."]),
            ("Formation", ["Licence en informatique — Université Fictive des Technologies, 2021"]),
            ("Expérience professionnelle", ["2021–2023 | Testeur logiciel — Qualité Logicielle Démo", "Exécution de tests exploratoires, suivi des anomalies et validation de correctifs."]),
        ],
    },
    {
        "file": "CV_36_Morgan_Example_Data_English.pdf", "name": "Morgan Example",
        "blocks": [
            ("PROFILE", ["Fictional software graduate for extraction evaluation; no real personal details."]),
            ("WORK EXPERIENCE", ["2022–2024 | Junior Data Analyst — Mock Metrics Studio", "Prepared reports, validated source data and documented repeatable analysis steps."]),
            ("EDUCATION", ["BSc in Information Systems — Demo State Institute, 2022"]),
            ("SKILLS", ["Daily toolkit: Python, Pandas, SQL, Jupyter and Looker Studio; clear written communication."]),
        ],
    },
    {
        "file": "CV_37_Taylor_Demo_Deux_Colonnes.pdf", "name": "Taylor Démo",
        "two_columns": True,
        "left": [
            ("Compétences", ["JavaScript, Vue.js, Node.js, CSS Grid, Cypress"]),
            ("Formation", ["Licence pro développement web — École Web Démo, 2023"]),
            ("Langues", ["Français, anglais"]),
        ],
        "right": [
            ("Expériences", ["2023–2025 | Développeur front-end — Studio Web Fictif", "Développé des écrans accessibles et des tests de composants; participé aux revues de code."]),
            ("Projets", ["2022–2023 | Portfolio d'interface — Projet Démo", "Création d'un catalogue de composants adaptatifs."]),
        ],
    },
    {
        "file": "CV_38_Chris_Exemple_DevOps.pdf", "name": "Chris Exemple",
        "blocks": [
            ("Expérience professionnelle", ["2020–2022 | Assistant DevOps — Cloud Atelier Démo", "Containerized internal test services with Docker Compose; documented CI jobs and Linux operations.", "2022–2024 | Ingénieur plateforme junior — Infrastructure Fictive", "Maintained Kubernetes manifests, reviewed deployments and improved monitoring runbooks."]),
            ("Éducation", ["Master professionnel systèmes cloud — Institut Démo du Numérique, 2020"]),
            ("Compétences", ["Docker, k8s (Kubernetes), Linux, Bash, Git, Prometheus."]),
        ],
    },
    {
        "file": "CV_39_Camille_Demo_Produit.pdf", "name": "Camille Démo",
        "blocks": [
            ("PARCOURS", ["2022–2024 | Analyste produit — Laboratoire Produit Fictif", "Rédaction de spécifications, entretiens utilisateurs simulés et coordination des retours d'équipe."]),
            ("EDUCATION & CERTIFICATIONS", ["Bachelor gestion de produits numériques — Institut Créatif Démo, 2022"]),
            ("PROFIL", ["Candidat fictif. Recherche une première expérience complémentaire en produit numérique."]),
            ("COMPETENCES", ["Ateliers produit : Miro, Figma, Notion, facilitation, analyse fonctionnelle."]),
        ],
    },
    {
        "file": "CV_40_Ari_Exemple_Developpement.pdf", "name": "Ari Exemple",
        "blocks": [
            ("Titre visé", ["Développeur full-stack junior"]),
            ("Skills", ["I have used JavaScript, JS, TypeScript, PostgreSQL (Postgres), REST APIs and Tailwind in small demo applications."]),
            ("Work experience", ["2024–2025 | Web Application Developer — Mock Product Lab", "Implemented responsive forms, integrated a REST service and maintained a Postgres test dataset."]),
            ("Education", ["BEng in Software Development — Fictional Polytechnic, 2024"]),
        ],
    },
]

styles = getSampleStyleSheet()
styles.add(ParagraphStyle(name="CVName", parent=styles["Title"], fontSize=17, leading=21, textColor=colors.HexColor("#17324d"), spaceAfter=6))
styles.add(ParagraphStyle(name="CVHeading", parent=styles["Heading3"], fontSize=10, leading=12, textColor=colors.HexColor("#22577a"), spaceBefore=7, spaceAfter=3))
styles.add(ParagraphStyle(name="CVBody", parent=styles["BodyText"], fontSize=9, leading=12, spaceAfter=3))


def para(text, style="CVBody"):
    return Paragraph(escape(text), styles[style])


def section(title, lines):
    result = [para(title.upper(), "CVHeading")]
    result.extend(para(line) for line in lines)
    return result


def build_single(cv):
    path = OUT / cv["file"]
    doc = SimpleDocTemplate(str(path), pagesize=A4, rightMargin=18*mm, leftMargin=18*mm, topMargin=15*mm, bottomMargin=15*mm)
    story = [para(cv["name"], "CVName"), para("CV fictif de démonstration — toutes les identités et organisations sont inventées.")]
    for title, lines in cv["blocks"]:
        story.extend(section(title, lines))
        story.append(Spacer(1, 2))
    doc.build(story)


def build_two_columns(cv):
    path = OUT / cv["file"]
    doc = SimpleDocTemplate(str(path), pagesize=A4, rightMargin=14*mm, leftMargin=14*mm, topMargin=14*mm, bottomMargin=14*mm)
    left = [para(cv["name"], "CVName"), para("CV fictif · format deux colonnes")]
    right = [para("PARCOURS PROFESSIONNEL", "CVHeading")]
    for title, lines in cv["left"]:
        left.extend(section(title, lines))
    for title, lines in cv["right"]:
        right.extend(section(title, lines))
    grid = Table([[left, right]], colWidths=[78*mm, 104*mm])
    grid.setStyle(TableStyle([
        ("VALIGN", (0,0), (-1,-1), "TOP"), ("BACKGROUND", (0,0), (0,0), colors.HexColor("#f2f6fa")),
        ("BOX", (0,0), (-1,-1), 0.5, colors.HexColor("#c8d3df")),
        ("INNERGRID", (0,0), (-1,-1), 0.5, colors.HexColor("#c8d3df")),
        ("LEFTPADDING", (0,0), (-1,-1), 9), ("RIGHTPADDING", (0,0), (-1,-1), 9),
        ("TOPPADDING", (0,0), (-1,-1), 8), ("BOTTOMPADDING", (0,0), (-1,-1), 8),
    ]))
    doc.build([grid])


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for cv in CVS:
        build_two_columns(cv) if cv.get("two_columns") else build_single(cv)
        print(OUT / cv["file"])

if __name__ == "__main__":
    main()
