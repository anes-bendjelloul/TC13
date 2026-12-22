"""Vérification de bout en bout sur le jeu de démonstration (scripts/seed_demo_data.py).

    python -m scripts.check_demo_data                      # API Docker : http://localhost:8001

Ne modifie aucune donnée métier : uniquement des lectures et des actions interdites (que l'API doit refuser).
Seule trace écrite : une ligne d'audit « document.downloaded » par exécution (le téléchargement est tracé).
Contrôle : l'état des dossiers, le périmètre de chaque rôle, les règles métier, les validations,
les calculs (AHP, synthèse, classement IA) et la traçabilité.
"""

import argparse
import sys

import httpx

DEV, CAND = "DevPassword123!", "CandidatePass123!"
ACCOUNTS = {
    "hr": ("drh@dev.doxa.dz", DEV), "manager": ("manager@dev.doxa.dz", DEV),
    "manager2": ("manager2@dev.doxa.dz", DEV), "recruiter": ("recruiter@dev.doxa.dz", DEV),
    "internal": ("internal@dev.doxa.dz", DEV), "evaluator": ("evaluator@dev.doxa.dz", DEV),
    "evaluator2": ("evaluator2@dev.doxa.dz", DEV), "amine": ("amine.benali@example.com", CAND),
    "lydia": ("lydia.cherif@example.com", CAND), "farid": ("farid.bouzid@example.com", CAND),
}


class Checker:
    def __init__(self, base: str):
        self.base = base.rstrip("/")
        self.c = httpx.Client(base_url=self.base + "/api/v1", timeout=30)
        self.h: dict[str, dict] = {}
        self.results: list[tuple[str, str, bool, str]] = []
        self.section = ""

    def login(self) -> None:
        for who, (email, pwd) in ACCOUNTS.items():
            r = self.c.post("/auth/login", json={"email": email, "password": pwd})
            if r.status_code != 200:
                sys.exit(f"Connexion impossible pour {email} : {r.status_code} {r.text}")
            self.h[who] = {"Authorization": f"Bearer {r.json()['access_token']}"}

    def req(self, method, path, who=None, **kw):
        return self.c.request(method, path, headers=self.h.get(who, {}), **kw)

    def get(self, path, who="hr", **params):
        r = self.req("GET", path, who, params=params)
        r.raise_for_status()
        return r.json()

    def items(self, path, who="hr", **params):
        return self.get(path, who, size=100, **params)["items"]

    def check(self, label: str, cond: bool, detail: str = "") -> None:
        self.results.append((self.section, label, bool(cond), detail))
        print(f"  {'✔' if cond else '✘'} {label}" + (f"  [{detail}]" if detail and not cond else ""))

    def expect(self, label, resp, status, code=None):
        body = resp.json() if resp.content and "json" in resp.headers.get("content-type", "") else {}
        got = body.get("error", {}).get("code") if isinstance(body, dict) else None
        ok = resp.status_code == status and (code is None or got == code)
        self.check(label, ok, f"reçu {resp.status_code} {got or ''}".strip())

    def start(self, name):
        self.section = name
        print(f"\n== {name}")

    # ====================================================================
    def run(self) -> None:
        r = httpx.get(self.base + "/health", timeout=10)
        self.start("0. Disponibilité")
        self.check("GET /health → API et base OK", r.status_code == 200 and r.json() == {"status": "ok", "database": "ok"})
        self.check("Swagger /docs accessible", httpx.get(self.base + "/docs", timeout=10).status_code == 200)
        self.login()
        self.check("Connexion des 7 comptes du personnel et de 3 comptes candidats/employé", len(self.h) == 10)

        # --------------------------------------------------------- données
        self.start("1. État des données de démonstration")
        reqs = {r["title"]: r for r in self.items("/recruitment-requests", "manager")}
        reqs |= {r["title"]: r for r in self.items("/recruitment-requests", "manager2")}
        by_status = {t: r["status"] for t, r in reqs.items()}
        self.check("10 demandes, tous les statuts représentés",
                   len(reqs) == 10 and set(by_status.values()) == {"DRAFT", "SUBMITTED", "NEEDS_CLARIFICATION",
                                                                    "APPROVED", "REJECTED", "CANCELLED"},
                   str(by_status))
        postings = {p["title"]: p for p in self.items("/job-postings")}
        self.check("5 offres : PUBLISHED ×2, CLOSED, PENDING_APPROVAL, DRAFT",
                   sorted(p["status"] for p in postings.values())
                   == ["CLOSED", "DRAFT", "PENDING_APPROVAL", "PUBLISHED", "PUBLISHED"])
        apps = self.items("/applications")
        names = {f"{a['candidate']['first_name']}": a for a in apps}
        self.check("14 candidatures", len(apps) == 14, str(len(apps)))
        expected = {"Amine": "HIRED", "Sara": "EVALUATED", "Yanis": "IN_EVALUATION", "Lydia": "IN_EVALUATION",
                    "Rayan": "RECEIVED", "Nour": "REJECTED", "Walid": "WITHDRAWN", "Imane": "RECEIVED",
                    "Karima": "NOT_SELECTED", "Farid": "IN_EVALUATION", "Meriem": "RECEIVED",
                    "Sofiane": "IN_EVALUATION", "Hakim": "NOT_SELECTED", "Celia": "SHORTLISTED"}
        wrong = {n: names[n]["status"] for n, s in expected.items() if names.get(n, {}).get("status") != s}
        self.check("Statut de chaque candidature conforme au scénario", not wrong, str(wrong))
        itws = self.items("/interviews")
        self.check("9 entretiens, statuts COMPLETED/CONFIRMED/PROPOSED/RESCHEDULE_REQUESTED/CANCELLED",
                   len(itws) == 9 and {i["status"] for i in itws} == {"COMPLETED", "CONFIRMED", "PROPOSED",
                                                                       "RESCHEDULE_REQUESTED", "CANCELLED"})
        decs = self.items("/decisions")
        self.check("4 décisions (HIRE ×2, REJECT, NO_HIRE)",
                   sorted(d["decision"] for d in decs) == ["HIRE", "HIRE", "NO_HIRE", "REJECT"])
        self.check("1 seule décision encore en attente du manager (Sara)",
                   sum(1 for d in decs if d["manager_approved_at"] is None) == 1)
        emps = self.items("/employees")
        self.check("1 employé (Amine), en période d'essai",
                   len(emps) == 1 and emps[0]["employment_status"] == "ON_PROBATION"
                   and emps[0]["employee_number"].startswith("EMP-"))
        structs = self.items("/structures")
        roots = [s for s in structs if s["parent_structure_id"] is None]
        self.check("7 structures, une seule racine (Direction générale)",
                   len(structs) == 7 and [s["name"] for s in roots] == ["Direction générale"])

        evaluator_id = self.items("/users", "hr", role="OPERATIONAL_EVALUATOR")[0]["id"]
        p_backend = self.get(f"/job-postings/{postings['Développeur backend Python']['id']}")
        p_logi = postings["Responsable logistique"]
        a = {n: names[n]["id"] for n in names}

        # ------------------------------------------------------ périmètres
        self.start("2. Périmètre de chaque rôle (sur données réelles)")
        mine = {r["title"] for r in self.items("/recruitment-requests", "manager")}
        self.check("Manager : ne voit que ses demandes", "Contrôleur de gestion" not in mine and len(mine) == 7)
        hr_titles = {r["title"] for r in self.items("/recruitment-requests", "hr")}
        self.check("DRH : voit tout sauf les brouillons", "Commercial terrain" not in hr_titles and len(hr_titles) == 9)
        rec = self.items("/recruitment-requests", "recruiter")
        self.check("Recruteur : ne voit que les demandes approuvées",
                   len(rec) == 5 and all(r["status"] == "APPROVED" for r in rec))
        m2_apps = self.items("/applications", "manager2")
        self.check("Manager2 : aucune candidature (son offre n'est pas publiée)", m2_apps == [])
        ev = {x["candidate"]["first_name"] for x in self.items("/applications", "evaluator")}
        self.check("Évaluateur Mehdi : seulement ses dossiers, offre clôturée masquée",
                   ev == {"Amine", "Sara", "Yanis", "Lydia", "Sofiane"}, str(sorted(ev)))
        ev2 = {x["candidate"]["first_name"] for x in self.items("/applications", "evaluator2")}
        self.check("Évaluatrice Lina : seulement ses dossiers", ev2 == {"Amine", "Sara", "Lydia", "Karima", "Farid"},
                   str(sorted(ev2)))
        internal = self.items("/applications", "internal")
        self.check("Évaluateur interne : seulement les dossiers en phase d'évaluation",
                   {x["status"] for x in internal} <= {"SHORTLISTED", "IN_EVALUATION", "EVALUATED", "HIRED",
                                                       "NOT_SELECTED"}
                   and not {"Rayan", "Nour", "Walid"} & {x["candidate"]["first_name"] for x in internal},
                   str(sorted({x["status"] for x in internal})))
        ly = self.items("/applications", "lydia")
        self.check("Candidate Lydia : uniquement sa candidature", len(ly) == 1 and ly[0]["id"] == a["Lydia"])
        self.expect("Candidate Lydia : dossier d'Amine → 404 (existence non révélée)",
                    self.req("GET", f"/applications/{a['Amine']}", "lydia"), 404)
        ly_docs = self.items("/documents", "lydia")
        self.check("Candidate Lydia : uniquement ses documents",
                   len(ly_docs) == 1 and all(d["candidate_id"] == ly[0]["candidate_id"] for d in ly_docs))
        self.expect("Candidat : liste des candidats interdite → 403", self.req("GET", "/candidates", "lydia"), 403)
        self.check("Candidate Lydia : voit son entretien proposé",
                   [i["status"] for i in self.items("/interviews", "lydia")] == ["PROPOSED"])
        self.expect("Candidate Lydia : évaluations de son entretien interdites",
                    self.req("GET", f"/interviews/{self.items('/interviews', 'lydia')[0]['id']}/evaluations",
                             "lydia"), 403)
        me = self.get("/auth/me", "amine")
        emp = self.get("/employees/me", "amine")
        self.check("Amine embauché : rôle EMPLOYEE et profil employé accessible",
                   me["role"] == "EMPLOYEE" and emp["id"] == emps[0]["id"])
        self.check("Amine (EMPLOYEE) : garde l'accès à sa candidature",
                   [x["id"] for x in self.items("/applications", "amine")] == [a["Amine"]])
        self.expect("Recruteur : /employees/me → 404 (pas de rattachement par email pour le personnel)",
                    self.req("GET", "/employees/me", "recruiter"), 404)
        self.expect("Recruteur : journal d'audit interdit → 403", self.req("GET", "/audit-logs", "recruiter"), 403)
        self.expect("Évaluateur : synthèse interdite → 403",
                    self.req("GET", f"/applications/{a['Sara']}/synthesis", "evaluator"), 403)
        own = self.get(f"/applications/{a['Sara']}/criterion-scores", "evaluator")
        self.check("Évaluateur : ne voit que ses propres notes",
                   own and all(s["author_id"] == own[0]["author_id"] for s in own))

        # --------------------------------------------------- règles métier
        self.start("3. Règles métier (actions refusées, rien n'est modifié)")
        self.expect("Candidature en double → 409 DUPLICATE_APPLICATION",
                    self.req("POST", "/applications", "recruiter", json={
                        "candidate_id": names["Rayan"]["candidate_id"], "job_posting_id": p_backend["id"]}),
                    409, "DUPLICATE_APPLICATION")
        self.expect("Candidature sur une offre clôturée → refusée",
                    self.req("POST", "/applications", "recruiter", json={
                        "candidate_id": names["Rayan"]["candidate_id"], "job_posting_id": p_logi["id"]}), 409)
        self.expect("Présélectionner une candidature déjà embauchée → 409 INVALID_STATE",
                    self.req("POST", f"/applications/{a['Amine']}/screen", "recruiter",
                             json={"decision": "SHORTLIST", "reason": "test"}), 409, "INVALID_STATE")
        self.expect("Entretien sur une candidature non présélectionnée → 404 (hors périmètre de l'évaluateur interne)",
                    self.req("POST", "/interviews", "internal", json={
                        "application_id": a["Rayan"], "scheduled_at": "2099-01-01T10:00:00Z",
                        "evaluator_ids": [evaluator_id]}), 404)
        self.expect("Entretien dans le passé → 422",
                    self.req("POST", "/interviews", "internal", json={
                        "application_id": a["Celia"], "scheduled_at": "2020-01-01T10:00:00Z",
                        "evaluator_ids": [evaluator_id]}), 422, "VALIDATION_ERROR")
        crit = p_backend["criteria"][0]
        self.expect("Critères verrouillés après les premières notes → refusé",
                    self.req("PATCH", f"/job-postings/{p_backend['id']}/criteria/{crit['id']}", "recruiter",
                             json={"value": "Modifié"}), 409)
        ids = [c["id"] for c in p_backend["criteria"]]
        self.expect("AHP verrouillé après les premières notes → refusé",
                    self.req("PUT", f"/job-postings/{p_backend['id']}/ahp", "manager",
                             json={"criteria_ids": ids, "matrix": [[1.0] * len(ids) for _ in ids]}), 409)
        sara_dec = next(d for d in decs if d["manager_approved_at"] is None)
        self.expect("Un autre manager ne peut pas approuver la décision de Sara",
                    self.req("POST", f"/decisions/{sara_dec['id']}/approve", "manager2"), 404)
        self.expect("La DRH ne peut pas approuver à la place du manager → 403",
                    self.req("POST", f"/decisions/{sara_dec['id']}/approve", "hr"), 403)
        self.expect("Score IA sur une candidature clôturée (embauchée) → 409",
                    self.req("POST", f"/applications/{a['Amine']}/match-assessments", "recruiter",
                             json={"score": 50, "scoring_version": "x"}), 409, "INVALID_STATE")
        self.expect("Email d'un candidat qui a un compte non modifiable → 409 CANDIDATE_HAS_ACCOUNT",
                    self.req("PATCH", f"/candidates/{names['Lydia']['candidate_id']}", "recruiter",
                             json={"email": "autre@example.com"}), 409, "CANDIDATE_HAS_ACCOUNT")
        self.expect("Évaluateur non affecté : noter Karima → refusé",
                    self.req("POST", f"/applications/{a['Karima']}/criterion-scores", "evaluator",
                             json={"scores": [{"criterion_id": crit["id"], "score": 3}]}), 404)
        draft = [e for e in self.get(f"/interviews/{[i for i in self.items('/interviews', 'evaluator') if i['application_id'] == a['Yanis']][0]['id']}/evaluations", "evaluator")]
        self.check("Évaluation de Yanis toujours en brouillon", draft and draft[0]["submitted_at"] is None)
        self.expect("Transmettre Yanis à la DRH sans évaluation soumise → 422",
                    self.req("POST", f"/applications/{a['Yanis']}/forward-to-hr", "recruiter", json={}), 422)
        self.expect("Décision sur une candidature non évaluée (Celia) → 409",
                    self.req("POST", f"/applications/{a['Celia']}/decisions", "hr", json={"decision": "HIRE"}), 409)
        self.expect("Manager qui crée une offre → 403 (réservé au recruteur)",
                    self.req("POST", "/job-postings", "manager",
                             json={"recruitment_request_id": reqs["Data analyst"]["id"]}), 403)
        # Constat de revue : 409 (et non 404) alors que le brouillon est hors périmètre du recruteur.
        self.expect("Créer une offre sur une demande non approuvée → 409 INVALID_STATE",
                    self.req("POST", "/job-postings", "recruiter",
                             json={"recruitment_request_id": reqs["Commercial terrain"]["id"]}), 409, "INVALID_STATE")

        # ------------------------------------------------------ validations
        self.start("4. Validations des entrées et sécurité")
        self.expect("Sans jeton → 401", self.req("GET", "/applications"), 401, "UNAUTHORIZED")
        self.expect("Jeton invalide → 401", self.c.get("/applications", headers={"Authorization": "Bearer x.y.z"}),
                    401, "UNAUTHORIZED")
        self.expect("Mauvais mot de passe → 401 INVALID_CREDENTIALS",
                    self.c.post("/auth/login", json={"email": "drh@dev.doxa.dz", "password": "faux"}),
                    401, "INVALID_CREDENTIALS")
        self.expect("Enum invalide + champ manquant → 422 VALIDATION_ERROR",
                    self.req("POST", "/recruitment-requests", "manager",
                             json={"structure_id": structs[0]["id"], "number_of_positions": 0, "urgency": "ASAP"}),
                    422, "VALIDATION_ERROR")
        self.expect("Champ inconnu refusé (status forcé) → 422",
                    self.req("POST", "/recruitment-requests", "manager", json={
                        "structure_id": structs[0]["id"], "title": "x", "number_of_positions": 1,
                        "status": "APPROVED"}), 422, "VALIDATION_ERROR")
        self.expect("Note hors échelle (6/5) → 422",
                    self.req("POST", f"/applications/{a['Sara']}/criterion-scores", "evaluator",
                             json={"scores": [{"criterion_id": crit["id"], "score": 6}]}), 422, "VALIDATION_ERROR")
        self.expect("Score IA > 100 → 422",
                    self.req("POST", f"/applications/{a['Rayan']}/match-assessments", "recruiter",
                             json={"score": 150, "scoring_version": "x"}), 422, "VALIDATION_ERROR")
        self.expect("Fichier .exe refusé → 400 UNSUPPORTED_FILE_TYPE",
                    self.req("POST", "/documents", "recruiter",
                             data={"candidate_id": names["Rayan"]["candidate_id"], "document_type": "OTHER"},
                             files={"file": ("virus.exe", b"MZ", "application/octet-stream")}),
                    400, "UNSUPPORTED_FILE_TYPE")
        users = self.items("/users", "hr")
        self.check("Aucun hash de mot de passe exposé", all("password_hash" not in u for u in users))
        doc = self.items("/documents", "hr", candidate_id=names["Amine"]["candidate_id"])[0]
        self.check("Documents : storage_key / provider / bucket non exposés ; MIME et taille présents",
                   not {"storage_key", "storage_provider", "storage_bucket"} & doc.keys()
                   and doc["mime_type"] == "application/pdf" and doc["file_size"] > 0)
        dl = self.req("GET", f"/documents/{doc['id']}/download", "recruiter")
        self.check("Téléchargement d'un CV : PDF valide, type application/pdf",
                   dl.status_code == 200 and dl.content.startswith(b"%PDF")
                   and dl.headers["content-type"] == "application/pdf")

        # ----------------------------------------------------------- calculs
        self.start("5. Calculs : AHP, synthèse, classement IA")
        ahp = self.get(f"/job-postings/{p_backend['id']}/ahp")
        w = ahp["weights"]
        self.check("AHP : CR = 0 (≤ 0,10), somme des poids = 1",
                   ahp["consistency_ratio"] <= 0.10 and abs(sum(w.values()) - 1) < 1e-9, str(ahp["consistency_ratio"]))
        by_value = {c["value"]: c["weight"] for c in p_backend["criteria"]}
        self.check("AHP : Python (importance 4/10) a le poids le plus fort = 0,4",
                   abs(by_value["Python"] - 0.4) < 1e-6 and max(by_value, key=by_value.get) == "Python",
                   str(by_value))
        syn = self.get(f"/applications/{a['Sara']}/synthesis")
        flagged = {c["value"]: c["flag_reasons"] for c in syn["criteria"] if c["flagged"]}
        self.check("Synthèse de Sara : désaccord signalé sur PostgreSQL (SCORE_GAP)",
                   "SCORE_GAP" in flagged.get("PostgreSQL", []), str(flagged))
        self.check("Synthèse : score pondéré évaluateurs et manager calculés, avertissement IA présent",
                   syn["evaluator_weighted_score"] and syn["manager_weighted_score"] and syn["ai_notice"])
        rank = self.get(f"/job-postings/{p_backend['id']}/match-ranking", "recruiter")
        scores = [i["score"] for i in rank["items"] if i["score"] is not None]
        self.check("Classement IA trié par score décroissant, avertissement présent",
                   scores == sorted(scores, reverse=True) and "jamais" in rank["advisory_notice"])
        top = rank["items"][0]
        self.check("Classement : dernier score d'Amine retenu (92,0, pas 91,5)",
                   top["candidate_name"] == "Amine Benali" and top["score"] == 92.0)
        hist = self.get(f"/applications/{a['Amine']}/match-assessments", "recruiter")
        self.check("Historique IA conservé (2 scores pour Amine)", [h["score"] for h in hist] == [92.0, 91.5])
        self.check("Le score IA n'a jamais changé un statut (Rayan, meilleur que Nour, reste RECEIVED)",
                   names["Rayan"]["status"] == "RECEIVED")

        # ------------------------------------------------------ traçabilité
        self.start("6. Traçabilité (journal d'audit)")
        logs = self.get("/audit-logs", "hr", size=100)
        actions = set()
        page = 1
        while True:
            batch = self.get("/audit-logs", "hr", size=100, page=page)
            actions |= {x["action"] for x in batch["items"]}
            if page * 100 >= batch["total"]:
                break
            page += 1
        self.check(f"{logs['total']} entrées d'audit", logs["total"] >= 200)
        needed = {"structure.created", "recruitment_request.approved", "recruitment_request.rejected",
                  "recruitment_request.needs_clarification", "job_posting.weights_validated", "job_posting.approved",
                  "document.uploaded", "match_assessment.created", "application.shortlisted",
                  "application.rejected", "application.withdrawn", "interview.scheduled", "evaluation.submitted",
                  "decision.recorded", "decision.finalized", "employee.created"}
        self.check("Toutes les étapes clés sont journalisées", needed <= actions, str(sorted(needed - actions)))
        self.check("Les téléchargements de documents sont journalisés", "document.downloaded" in actions)

    def report(self) -> int:
        ok = sum(1 for r in self.results if r[2])
        print(f"\nRésultat : {ok}/{len(self.results)} vérifications réussies")
        for sec, label, passed, detail in self.results:
            if not passed:
                print(f"  ✘ [{sec}] {label} — {detail}")
        return 0 if ok == len(self.results) else 1


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://localhost:8001")
    checker = Checker(parser.parse_args().base_url)
    checker.run()
    sys.exit(checker.report())


if __name__ == "__main__":
    main()
