"""Jeu de données de démonstration DOXA, créé EN PASSANT PAR L'API (aucune insertion SQL directe).

    python -m scripts.seed_demo_data                       # API Docker : http://localhost:8001
    python -m scripts.seed_demo_data --base-url http://localhost:8000

Prérequis : l'API tourne et les 7 comptes de scripts/seed_dev.py existent (mot de passe DevPassword123!).

Chaque donnée passe donc par les mêmes contrôles qu'en usage réel (rôles, périmètres, transitions de
statut, AHP, limite de postes) et apparaît dans le journal d'audit. Le script refuse de tourner deux fois
(il détecte la structure « Direction générale ») pour ne pas créer de doublons.

Contenu : un organigramme sur 3 niveaux, des demandes et des offres dans tous les statuts, 15 candidats
avec CV, des candidatures à chaque étape (reçue → embauchée), des scores IA, des entretiens, des
évaluations, des notes par critère (dont un désaccord), des décisions (HIRE, REJECT, NO_HIRE) et un employé.
Données FICTIVES : emails en @example.com (domaine réservé), mots de passe de développement uniquement.
"""

import argparse
import sys
from datetime import UTC, datetime, timedelta

import httpx

DEV_PASSWORD = "DevPassword123!"
CANDIDATE_PASSWORD = "CandidatePass123!"
STAFF = {
    "hr": "drh@dev.doxa.dz",
    "manager": "manager@dev.doxa.dz",
    "manager2": "manager2@dev.doxa.dz",
    "recruiter": "recruiter@dev.doxa.dz",
    "internal": "internal@dev.doxa.dz",
    "evaluator": "evaluator@dev.doxa.dz",
    "evaluator2": "evaluator2@dev.doxa.dz",
}


class SeedError(RuntimeError):
    pass


class Api:
    def __init__(self, base_url: str):
        self.c = httpx.Client(base_url=base_url.rstrip("/") + "/api/v1", timeout=30)
        self.tokens: dict[str, str] = {}
        self.ids: dict[str, str] = {}
        self.calls = 0

    def login(self, who: str, email: str, password: str) -> None:
        r = self.c.post("/auth/login", json={"email": email, "password": password})
        if r.status_code != 200:
            raise SeedError(f"Connexion impossible pour {email} ({r.status_code}) : {r.text}")
        body = r.json()
        self.tokens[who] = body["access_token"]
        self.ids[who] = body["user"]["id"]

    def call(self, method: str, path: str, who: str, expect: int = 200, **kw):
        self.calls += 1
        r = self.c.request(method, path, headers={"Authorization": f"Bearer {self.tokens[who]}"}, **kw)
        if r.status_code != expect:
            raise SeedError(f"{method} {path} ({who}) : attendu {expect}, reçu {r.status_code}\n{r.text}")
        return r.json() if r.content and r.headers.get("content-type", "").startswith("application/json") else None


def days(n: int, hour: int = 10) -> str:
    d = datetime.now(UTC) + timedelta(days=n)
    return d.replace(hour=hour, minute=0, second=0, microsecond=0).isoformat()


def fake_pdf(title: str, lines: list[str]) -> bytes:
    """PDF minimal mais valide, avec du texte lisible (utile pour l'extraction côté IA)."""
    text = " ".join(f"({line.replace('(', '[').replace(')', ']')}) Tj 0 -16 Td" for line in [title, *lines])
    stream = f"BT /F1 12 Tf 50 780 Td {text} ET".encode("latin-1", "replace")
    objs = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out, offsets = bytearray(b"%PDF-1.4\n"), []
    for i, o in enumerate(objs, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + o + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{off:010d} 00000 n \n".encode() for off in offsets)
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(out)


# ===================================================================== scénario
class Seeder:
    def __init__(self, api: Api):
        self.api = api
        self.summary: list[str] = []

    # ------------------------------------------------------------ utilitaires
    def note(self, line: str) -> None:
        self.summary.append(line)
        print("  •", line)

    def structure(self, name: str, description: str, parent: str | None = None) -> str:
        body = {"name": name, "description": description}
        if parent:
            body["parent_structure_id"] = parent
        return self.api.call("POST", "/structures", "hr", 201, json=body)["id"]

    def request(self, manager: str, structure_id: str, title: str, skills: list[dict], **extra) -> str:
        body = {"structure_id": structure_id, "title": title, "skills": skills, **extra}
        return self.api.call("POST", "/recruitment-requests", manager, 201, json=body)["id"]

    def submit_request(self, manager: str, rid: str) -> None:
        self.api.call("POST", f"/recruitment-requests/{rid}/submit", manager)

    def review_request(self, rid: str, action: str, comment: str | None = None) -> None:
        body = {"action": action} | ({"comment": comment} if comment else {})
        self.api.call("POST", f"/recruitment-requests/{rid}/review", "hr", json=body)

    def posting(self, rid: str, manager: str, *, location: str, channels: list[str], importance: dict[str, float],
                min_scores: dict[str, int], publish: bool = True, closing_in: int = 30,
                description: str | None = None, set_ahp: bool = True) -> dict:
        p = self.api.call("POST", "/job-postings", "recruiter", 201, json={
            "recruitment_request_id": rid, "location": location, "distribution_channels": channels,
            "required_documents": ["CV", "COVER_LETTER"], "description": description})
        pid = p["id"]
        self.api.call("PATCH", f"/job-postings/{pid}", "recruiter",
                      json={"closing_date": (datetime.now(UTC) + timedelta(days=closing_in)).date().isoformat()})
        criteria = self.api.call("POST", f"/job-postings/{pid}/criteria/from-skills", "recruiter")
        for c in criteria:
            if c["value"] in min_scores:
                self.api.call("PATCH", f"/job-postings/{pid}/criteria/{c['id']}", "recruiter",
                              json={"min_score": min_scores[c["value"]]})
        if set_ahp:
            # Matrice parfaitement cohérente (a_ij = w_i / w_j) construite depuis l'importance voulue : CR = 0.
            ids = [c["id"] for c in criteria]
            w = [importance.get(c["value"], 1.0) for c in criteria]
            matrix = [[round(wi / wj, 6) for wj in w] for wi in w]
            self.api.call("PUT", f"/job-postings/{pid}/ahp", manager, json={"criteria_ids": ids, "matrix": matrix})
            self.api.call("POST", f"/job-postings/{pid}/ahp/validate", "hr")
        if publish:
            self.api.call("POST", f"/job-postings/{pid}/submit", "recruiter")
            self.api.call("POST", f"/job-postings/{pid}/review", "hr", json={"action": "APPROVE"})
        return self.api.call("GET", f"/job-postings/{pid}", "hr")

    def candidate(self, first: str, last: str, phone: str, profile: list[str], *, account: bool = False,
                  letter: bool = False) -> dict:
        email = f"{first}.{last}@example.com".lower().replace(" ", "")
        cand = self.api.call("POST", "/candidates", "recruiter", 201, json={
            "first_name": first, "last_name": last, "email": email, "phone_number": phone})
        cv = self.api.call("POST", "/documents", "recruiter", 201,
                           data={"candidate_id": cand["id"], "document_type": "CV"},
                           files={"file": (f"CV_{first}_{last}.pdf", fake_pdf(f"CV - {first} {last}", profile),
                                           "application/pdf")})
        cand["cv_id"] = cv["id"]
        if letter:
            self.api.call("POST", "/documents", "recruiter", 201,
                          data={"candidate_id": cand["id"], "document_type": "COVER_LETTER"},
                          files={"file": (f"Lettre_{first}_{last}.pdf",
                                          fake_pdf(f"Lettre de motivation - {first} {last}",
                                                   ["Madame, Monsieur,", "Votre offre a retenu toute mon attention."]),
                                          "application/pdf")})
        if account:
            self.api.call("POST", f"/candidates/{cand['id']}/account", "hr", 201,
                          json={"password": CANDIDATE_PASSWORD})
            key = f"cand:{email}"
            self.api.login(key, email, CANDIDATE_PASSWORD)
            cand["actor"] = key
        return cand

    def apply(self, cand: dict, posting: dict, applied_days_ago: int) -> str:
        return self.api.call("POST", "/applications", "recruiter", 201, json={
            "candidate_id": cand["id"], "job_posting_id": posting["id"], "cv_id": cand["cv_id"],
            "applied_at": days(-applied_days_ago, 9)})["id"]

    def match(self, aid: str, score: float, summary: str, posting: dict, matched: dict[str, bool]) -> None:
        crit = [{"criterion_id": c["id"], "matched": matched.get(c["value"], False),
                 "evidence": f"Mention de « {c['value']} » dans le CV" if matched.get(c["value"]) else None}
                for c in posting["criteria"]]
        self.api.call("POST", f"/applications/{aid}/match-assessments", "recruiter", 201, json={
            "score": score, "scoring_version": "demo-seed-v1",
            "explanation": {"summary": summary, "criteria": crit,
                            "warnings": ["Score de démonstration, non calculé par un modèle"]}})

    def screen(self, aid: str, decision: str, reason: str) -> None:
        self.api.call("POST", f"/applications/{aid}/screen", "recruiter", json={"decision": decision, "reason": reason})

    def interview(self, aid: str, in_days: int, evaluators: list[str], location: str, notes: str) -> str:
        return self.api.call("POST", "/interviews", "internal", 201, json={
            "application_id": aid, "scheduled_at": days(in_days), "location": location, "notes": notes,
            "evaluator_ids": [self.api.ids[e] for e in evaluators]})["id"]

    def evaluate(self, iid: str, who: str, overall: float, reco: str, comments: str, submit: bool = True) -> str:
        return self.api.call("POST", f"/interviews/{iid}/evaluations", who, 201, json={
            "overall_score": overall, "recommendation": reco, "comments": comments, "submit": submit})["id"]

    def scores(self, aid: str, who: str, posting: dict, values: dict[str, int], default: int = 4) -> None:
        self.api.call("POST", f"/applications/{aid}/criterion-scores", who, 201, json={"scores": [
            {"criterion_id": c["id"], "score": values.get(c["value"], default),
             "comment": "Point fort confirmé en entretien" if values.get(c["value"], default) >= 5 else None}
            for c in posting["criteria"]]})

    def to_evaluated(self, aid: str, posting: dict, evaluators: dict[str, dict[str, int]], *, in_days: int,
                     manager: str | None = None, manager_scores: dict[str, int] | None = None,
                     reco: str = "RECOMMENDED", overall: float = 4.0, summary: str = "Dossier complet") -> str:
        iid = self.interview(aid, in_days, list(evaluators), "Siège, salle de réunion 3",
                             "Entretien technique et mise en situation (1 h)")
        self.api.call("POST", f"/interviews/{iid}/confirm", "internal")
        self.api.call("POST", f"/interviews/{iid}/complete", "internal")
        for ev, values in evaluators.items():
            self.evaluate(iid, ev, overall, reco, "Entretien structuré, réponses précises.")
            self.scores(aid, ev, posting, values)
        if manager and manager_scores is not None:
            self.scores(aid, manager, posting, manager_scores)
        self.api.call("POST", f"/applications/{aid}/forward-to-hr", "recruiter", json={"summary": summary})
        return iid

    # --------------------------------------------------------------- scénario
    def run(self) -> None:
        a = self.api
        existing = a.call("GET", "/structures", "hr", params={"search": "Direction générale"})
        if existing["total"]:
            raise SeedError("Des données de démonstration existent déjà (structure « Direction générale »). "
                            "Rien n'a été modifié.")

        print("\n[1/6] Organigramme")
        dg = self.structure("Direction générale", "Sommet de l'organigramme")
        dcom = self.structure("Direction commerciale", "Ventes et relation client", dg)
        oran = self.structure("Agence Oran", "Agence régionale Ouest", dcom)
        dsi = self.structure("Direction des systèmes d'information", "Informatique et données", dg)
        dev = self.structure("Service développement", "Applications métier", dsi)
        drh = self.structure("Direction des ressources humaines", "Recrutement, paie, formation", dg)
        dfin = self.structure("Direction financière", "Comptabilité et contrôle de gestion", dg)
        self.note("7 structures sur 3 niveaux (Direction générale → directions → services/agences)")

        print("\n[2/6] Demandes de recrutement (tous les statuts)")
        backend_skills = [
            {"name": "Python", "family": "TECHNICAL", "category": "MUST_HAVE", "needed_day_one": True,
             "required_level": "Confirmé", "justification": "Langage principal de nos API"},
            {"name": "PostgreSQL", "family": "TECHNICAL", "category": "MUST_HAVE", "required_level": "Intermédiaire"},
            {"name": "Docker", "family": "TECHNICAL", "category": "NICE_TO_HAVE", "learnable_after_hiring": True,
             "learning_time": "1 mois", "internal_training": True},
            {"name": "Travail en équipe", "family": "BEHAVIORAL", "category": "MUST_HAVE"},
        ]
        r_backend = self.request(
            "manager", dev, "Développeur backend Python", backend_skills, reason="NEW_POSITION",
            number_of_positions=2, contract_type="CDI", urgency="HIGH", desired_start_date=days(60)[:10],
            need_summary="Renforcer l'équipe qui développe la plateforme de recrutement",
            missions=["Développer les API REST", "Écrire les tests automatisés", "Participer aux revues de code"],
            experience_level="3 à 5 ans", required_education="Bac+5 informatique",
            team_context="Équipe de 6 développeurs, méthode agile", constraints="Présentiel 3 jours par semaine")
        self.submit_request("manager", r_backend)
        self.review_request(r_backend, "APPROVE")

        client_skills = [
            {"name": "Relation client", "family": "BEHAVIORAL", "category": "MUST_HAVE", "needed_day_one": True},
            {"name": "Anglais", "family": "TECHNICAL", "category": "MUST_HAVE", "required_level": "B2"},
            {"name": "CRM", "family": "TECHNICAL", "category": "NICE_TO_HAVE", "learnable_after_hiring": True,
             "learning_time": "3 semaines"},
        ]
        r_client = self.request(
            "manager", oran, "Chargé de clientèle", client_skills, reason="DEPARTURE", number_of_positions=1,
            contract_type="CDI", urgency="NORMAL", missions=["Suivre un portefeuille de 150 clients",
                                                            "Prospecter dans la région Ouest"])
        self.submit_request("manager", r_client)
        self.review_request(r_client, "APPROVE")

        logi_skills = [
            {"name": "Gestion des stocks", "family": "TECHNICAL", "category": "MUST_HAVE"},
            {"name": "Organisation", "family": "BEHAVIORAL", "category": "MUST_HAVE"},
        ]
        r_logi = self.request("manager", dcom, "Responsable logistique", logi_skills, reason="ACTIVITY_INCREASE",
                              number_of_positions=1, contract_type="CDD", urgency="LOW",
                              responsibilities="Piloter les flux entre l'entrepôt et les agences")
        self.submit_request("manager", r_logi)
        self.review_request(r_logi, "APPROVE")

        cg_skills = [
            {"name": "Contrôle de gestion", "family": "TECHNICAL", "category": "MUST_HAVE"},
            {"name": "Excel avancé", "family": "TECHNICAL", "category": "MUST_HAVE"},
            {"name": "Rigueur", "family": "BEHAVIORAL", "category": "MUST_HAVE"},
        ]
        r_cg = self.request("manager2", dfin, "Contrôleur de gestion", cg_skills, reason="NEW_POSITION",
                            number_of_positions=1, contract_type="CDI", urgency="NORMAL",
                            missions=["Produire les tableaux de bord mensuels", "Suivre les budgets"])
        self.submit_request("manager2", r_cg)
        self.review_request(r_cg, "APPROVE")

        data_skills = [
            {"name": "SQL", "family": "TECHNICAL", "category": "MUST_HAVE"},
            {"name": "Power BI", "family": "TECHNICAL", "category": "NICE_TO_HAVE"},
            {"name": "Curiosité", "family": "BEHAVIORAL", "category": "NICE_TO_HAVE"},
        ]
        r_data = self.request("manager", dsi, "Data analyst", data_skills, reason="NEW_POSITION",
                              number_of_positions=1, contract_type="CDI", urgency="NORMAL",
                              missions=["Analyser les indicateurs de recrutement"])
        self.submit_request("manager", r_data)
        self.review_request(r_data, "APPROVE")

        r_rh = self.request("manager2", drh, "Assistant RH", [
            {"name": "Droit du travail", "family": "TECHNICAL", "category": "MUST_HAVE"}],
            reason="ACTIVITY_INCREASE", number_of_positions=1, contract_type="CDD", urgency="NORMAL",
            missions=["Gérer les dossiers administratifs du personnel"])
        self.submit_request("manager2", r_rh)  # en attente de la DRH

        r_net = self.request("manager", dsi, "Technicien réseau", [
            {"name": "Cisco", "family": "TECHNICAL", "category": "MUST_HAVE"}],
            reason="DEPARTURE", number_of_positions=1, contract_type="CDI", urgency="CRITICAL",
            missions=["Maintenir le réseau des agences"])
        self.submit_request("manager", r_net)
        self.review_request(r_net, "REQUEST_CLARIFICATION",
                            "Préciser le niveau d'astreinte attendu et le budget salarial.")

        r_mkt = self.request("manager", dcom, "Stagiaire marketing", [
            {"name": "Réseaux sociaux", "family": "TECHNICAL", "category": "NICE_TO_HAVE"}],
            reason="OTHER", number_of_positions=1, contract_type="INTERNSHIP", urgency="LOW",
            missions=["Animer les réseaux sociaux"])
        self.submit_request("manager", r_mkt)
        self.review_request(r_mkt, "REJECT", "Budget stages déjà consommé pour cette année.")

        self.request("manager", dcom, "Commercial terrain", [
            {"name": "Négociation", "family": "BEHAVIORAL", "category": "MUST_HAVE"}],
            reason="ACTIVITY_INCREASE", number_of_positions=2, contract_type="CDI", urgency="HIGH")  # brouillon

        r_compta = self.request("manager2", dfin, "Comptable", [
            {"name": "Comptabilité générale", "family": "TECHNICAL", "category": "MUST_HAVE"}],
            reason="DEPARTURE", number_of_positions=1, contract_type="CDI", urgency="NORMAL",
            missions=["Tenir la comptabilité générale"])
        self.api.call("POST", f"/recruitment-requests/{r_compta}/cancel", "manager2")
        self.note("10 demandes : 5 APPROVED, 1 SUBMITTED, 1 NEEDS_CLARIFICATION, 1 REJECTED, 1 DRAFT, 1 CANCELLED")

        print("\n[3/6] Offres d'emploi, critères et pondération AHP")
        p_backend = self.posting(r_backend, "manager", location="Alger (hybride)",
                                 channels=["INTERNAL", "JOB_BOARD", "PROFESSIONAL_NETWORK"],
                                 importance={"Python": 4, "PostgreSQL": 3, "Docker": 1, "Travail en équipe": 2},
                                 min_scores={"Python": 3, "PostgreSQL": 3},
                                 description="Rejoignez l'équipe qui construit DOXA.")
        p_client = self.posting(r_client, "manager", location="Oran", channels=["INTERNAL", "JOB_BOARD"],
                                importance={"Relation client": 3, "Anglais": 2, "CRM": 1},
                                min_scores={"Relation client": 3})
        p_logi = self.posting(r_logi, "manager", location="Blida", channels=["JOB_BOARD"],
                              importance={"Gestion des stocks": 2, "Organisation": 1}, min_scores={})
        p_cg = self.posting(r_cg, "manager2", location="Alger", channels=["PROFESSIONAL_NETWORK"],
                            importance={"Contrôle de gestion": 3, "Excel avancé": 2, "Rigueur": 1},
                            min_scores={}, publish=False)
        self.api.call("POST", f"/job-postings/{p_cg['id']}/submit", "recruiter")  # en attente de la DRH
        self.posting(r_data, "manager", location="Alger", channels=["INTERNAL"], importance={}, min_scores={},
                     publish=False, set_ahp=False)  # brouillon, AHP non saisi
        self.note("5 offres : 3 PUBLISHED (poids AHP validés, CR = 0), 1 PENDING_APPROVAL, "
                  "1 DRAFT sans AHP (la logistique sera clôturée plus bas)")

        print("\n[4/6] Candidats, CV et candidatures")
        amine = self.candidate("Amine", "Benali", "0550 11 22 33",
                               ["5 ans de Python (FastAPI, Django)", "PostgreSQL, Docker", "Travail en équipe agile"],
                               account=True, letter=True)
        sara = self.candidate("Sara", "Haddad", "0551 22 33 44",
                              ["4 ans de Python", "PostgreSQL avancé", "Encadrement de stagiaires"],
                              account=True, letter=True)
        yanis = self.candidate("Yanis", "Meziane", "0552 33 44 55", ["3 ans de Python", "Notions de Docker"])
        lydia = self.candidate("Lydia", "Cherif", "0553 44 55 66", ["Python, PostgreSQL", "Docker en production"],
                               account=True)
        rayan = self.candidate("Rayan", "Kaci", "0554 55 66 77", ["2 ans de Python", "MySQL"])
        nour = self.candidate("Nour", "Belkacem", "0555 66 77 88", ["Développeuse front-end React"])
        walid = self.candidate("Walid", "Saidi", "0556 77 88 99", ["Python, Flask", "PostgreSQL"])
        imane = self.candidate("Imane", "Rahmani", "0557 88 99 00", ["Python, data engineering", "Airflow"])
        karima = self.candidate("Karima", "Ziani", "0560 10 20 30", ["Conseillère clientèle 3 ans", "Anglais C1"],
                                letter=True)
        farid = self.candidate("Farid", "Bouzid", "0561 20 30 40", ["Téléconseiller 5 ans", "CRM Salesforce"],
                               account=True)
        meriem = self.candidate("Meriem", "Lounis", "0562 30 40 50", ["Vendeuse en boutique", "Anglais B1"])
        sofiane = self.candidate("Sofiane", "Hamdi", "0563 40 50 60", ["Chargé de clientèle bancaire"])
        hakim = self.candidate("Hakim", "Ferhat", "0564 50 60 70", ["Magasinier 6 ans", "Gestion des stocks SAP"])
        celia = self.candidate("Celia", "Amrani", "0565 60 70 80", ["Assistante logistique"])
        self.candidate("Omar", "Talbi", "0566 70 80 90", ["Contrôleur de gestion junior"])  # vivier, sans candidature
        self.note("15 candidats avec CV (PDF), 3 lettres de motivation, 4 comptes candidats")

        apps = {}
        for cand, posting, ago in [(amine, p_backend, 20), (sara, p_backend, 18), (yanis, p_backend, 15),
                                   (lydia, p_backend, 12), (rayan, p_backend, 6), (nour, p_backend, 10),
                                   (walid, p_backend, 9), (imane, p_backend, 2), (karima, p_client, 14),
                                   (farid, p_client, 11), (meriem, p_client, 3), (sofiane, p_client, 8),
                                   (hakim, p_logi, 16), (celia, p_logi, 13)]:
            apps[cand["first_name"]] = self.apply(cand, posting, ago)

        print("\n[5/6] Scores IA (indicatifs) et présélection")
        for name, score, summary, matched in [
            ("Amine", 91.5, "Python et PostgreSQL confirmés, Docker en production",
             {"Python": True, "PostgreSQL": True, "Docker": True, "Travail en équipe": True}),
            ("Sara", 86.0, "Solide expérience Python, encadrement", {"Python": True, "PostgreSQL": True,
                                                                    "Travail en équipe": True}),
            ("Yanis", 72.0, "Python confirmé, PostgreSQL non mentionné", {"Python": True, "Docker": True}),
            ("Lydia", 80.5, "Profil complet, moins d'expérience", {"Python": True, "PostgreSQL": True,
                                                                  "Docker": True}),
            ("Rayan", 58.0, "Expérience courte, MySQL au lieu de PostgreSQL", {"Python": True}),
            ("Nour", 31.0, "Profil front-end, peu de backend", {}),
            ("Imane", 77.0, "Python orienté data", {"Python": True}),
        ]:
            self.match(apps[name], score, summary, p_backend, matched)
        for name, score, matched in [("Karima", 88.0, {"Relation client": True, "Anglais": True}),
                                     ("Farid", 83.5, {"Relation client": True, "CRM": True}),
                                     ("Meriem", 61.0, {"Relation client": True}),
                                     ("Sofiane", 79.0, {"Relation client": True})]:
            self.match(apps[name], score, "Analyse du CV", p_client, matched)
        self.match(apps["Amine"], 92.0, "Recalcul après ajout de la lettre de motivation", p_backend,
                   {"Python": True, "PostgreSQL": True, "Docker": True, "Travail en équipe": True})

        for name in ("Amine", "Sara", "Yanis", "Lydia", "Karima", "Farid", "Sofiane", "Hakim", "Celia"):
            self.screen(apps[name], "SHORTLIST", "Profil conforme aux critères obligatoires")
        self.screen(apps["Nour"], "REJECT", "Expérience backend insuffisante pour le poste")
        self.api.call("POST", f"/applications/{apps['Walid']}/withdraw", "recruiter",
                      json={"reason": "Le candidat a accepté une autre offre"})
        self.note("12 scores IA (dont un historique de 2 scores pour Amine) ; 9 présélections, 1 rejet, 1 retrait")

        print("\n[6/6] Entretiens, évaluations, décisions")
        # Amine : parcours complet jusqu'à l'embauche
        self.to_evaluated(apps["Amine"], p_backend,
                          {"evaluator": {"Python": 5, "PostgreSQL": 4}, "evaluator2": {"Python": 5, "Docker": 5}},
                          in_days=1, manager="manager", manager_scores={"Python": 5, "Travail en équipe": 5},
                          overall=4.5, summary="Excellent profil, unanimité des évaluateurs")
        d = a.call("POST", f"/applications/{apps['Amine']}/decisions", "hr", 201,
                   json={"decision": "HIRE", "reason": "Meilleur score pondéré, critères obligatoires validés"})
        final = a.call("POST", f"/decisions/{d['id']}/approve", "manager")
        a.call("PATCH", f"/employees/{final['employee_id']}", "hr",
               json={"employment_status": "ON_PROBATION", "job_title": "Développeur backend Python"})

        # Sara : évaluée, désaccord entre évaluateurs, décision HIRE en attente du manager
        self.to_evaluated(apps["Sara"], p_backend,
                          {"evaluator": {"PostgreSQL": 5, "Docker": 2}, "evaluator2": {"PostgreSQL": 2, "Docker": 2}},
                          in_days=2, manager="manager", manager_scores={"PostgreSQL": 4},
                          reco="RECOMMENDED_WITH_RESERVATIONS", overall=3.5,
                          summary="Bon profil, avis partagés sur PostgreSQL")
        a.call("POST", f"/applications/{apps['Sara']}/decisions", "hr", 201,
               json={"decision": "HIRE", "reason": "Second poste ouvert ; réserves levées par le manager"})

        # Yanis : entretien réalisé, évaluation en brouillon (pas encore soumise)
        i_yanis = self.interview(apps["Yanis"], 3, ["evaluator"], "Visioconférence (Teams)", "Entretien technique")
        a.call("POST", f"/interviews/{i_yanis}/confirm", "internal")
        a.call("POST", f"/interviews/{i_yanis}/complete", "evaluator")
        self.evaluate(i_yanis, "evaluator", 3.0, "RECOMMENDED_WITH_RESERVATIONS", "Brouillon à compléter",
                      submit=False)

        # Lydia : entretien proposé, à confirmer par la candidate (compte candidat)
        self.interview(apps["Lydia"], 6, ["evaluator", "evaluator2"], "Siège, salle 2",
                       "Entretien technique ; apporter une pièce d'identité")

        # Karima : évaluée, complément demandé par la DRH, retransmise, puis REJECT approuvé
        self.to_evaluated(apps["Karima"], p_client, {"evaluator2": {"Relation client": 4, "Anglais": 5}},
                          in_days=2, summary="Très bon anglais")
        a.call("POST", f"/applications/{apps['Karima']}/request-complement", "hr",
               json={"reason": "Vérifier la disponibilité pour des déplacements"})
        a.call("POST", f"/applications/{apps['Karima']}/forward-to-hr", "recruiter",
               json={"summary": "Déplacements acceptés"})
        d = a.call("POST", f"/applications/{apps['Karima']}/decisions", "hr", 201,
                   json={"decision": "REJECT", "reason": "Prétentions salariales hors budget"})
        a.call("POST", f"/decisions/{d['id']}/approve", "manager")

        # Farid : premier entretien annulé, nouveau créneau, report demandé par le candidat
        i1 = self.interview(apps["Farid"], 4, ["evaluator2"], "Oran, agence", "Entretien de motivation")
        a.call("POST", f"/interviews/{i1}/cancel", "internal", json={"reason": "Évaluateur indisponible"})
        i2 = self.interview(apps["Farid"], 7, ["evaluator2"], "Oran, agence", "Entretien de motivation")
        a.call("POST", f"/interviews/{i2}/request-reschedule", farid["actor"],
               json={"reason": "Examen universitaire ce jour-là", "preferred_dates": "la semaine suivante, le matin"})

        # Sofiane : entretien confirmé par l'évaluateur interne, à venir
        i_sof = self.interview(apps["Sofiane"], 5, ["evaluator"], "Oran, agence", "Entretien de motivation")
        a.call("POST", f"/interviews/{i_sof}/confirm", "internal")

        # Logistique : Hakim évalué, aucun candidat retenu (NO_HIRE), offre clôturée
        self.to_evaluated(apps["Hakim"], p_logi, {"evaluator": {"Gestion des stocks": 3, "Organisation": 2}},
                          in_days=1, reco="NOT_RECOMMENDED", overall=2.5, summary="Organisation insuffisante")
        no_hire = a.call("POST", f"/job-postings/{p_logi['id']}/no-hire-decisions", "hr", 201,
                         json={"reason": "Aucun profil ne répond au besoin ; poste à redéfinir"})
        for dec in no_hire:
            a.call("POST", f"/decisions/{dec['id']}/approve", "manager")
        a.call("POST", f"/job-postings/{p_logi['id']}/close", "recruiter")
        self.note("9 entretiens (réalisé, confirmé, proposé, report demandé, annulé) ; 7 évaluations dont 1 brouillon")
        self.note("Décisions : HIRE approuvée (Amine → employé), HIRE en attente du manager (Sara), "
                  "REJECT approuvée (Karima), NO_HIRE approuvée (logistique, offre clôturée)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base-url", default="http://localhost:8001", help="URL de l'API (sans /api/v1)")
    args = parser.parse_args()
    api = Api(args.base_url)
    try:
        httpx.get(args.base_url.rstrip("/") + "/health", timeout=10).raise_for_status()
    except httpx.HTTPError as exc:
        sys.exit(f"API injoignable sur {args.base_url} : {exc}")
    try:
        for who, email in STAFF.items():
            api.login(who, email, DEV_PASSWORD)
        seeder = Seeder(api)
        seeder.run()
    except SeedError as exc:
        sys.exit(f"\nÉCHEC du seed : {exc}")
    print(f"\nTerminé : {api.calls} appels à l'API, tous réussis.")
    print(f"Comptes candidats : mot de passe « {CANDIDATE_PASSWORD} » "
          "(amine.benali, sara.haddad, lydia.cherif, farid.bouzid @example.com).")


if __name__ == "__main__":
    main()
