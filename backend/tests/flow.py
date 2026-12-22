"""Raccourcis qui amènent un dossier à une étape donnée EN PASSANT PAR L'API (pas d'insertion directe)."""

import uuid
from datetime import UTC, datetime, timedelta

from app.db.models import User
from tests.actor import Actor

API = "/api/v1"


def ok(resp, code=200):
    assert resp.status_code == code, f"{resp.status_code} {resp.text}"
    return resp.json()


def future(days=7) -> str:
    return (datetime.now(UTC) + timedelta(days=days)).isoformat()


class Flow:
    def __init__(self, client, actors, make_user, session):
        self.c = client
        self.a = actors
        self.make_user = make_user
        self.session = session

    # --------------------------------------------------------------- demande
    def structure(self, name="Département Commercial"):
        return ok(self.c.post(f"{API}/structures", json={"name": name}, headers=self.a.hr.h), 201)

    def request_payload(self, structure_id, positions=1):
        return {
            "structure_id": structure_id,
            "title": "Chargé de clientèle",
            "reason": "ACTIVITY_INCREASE",
            "number_of_positions": positions,
            "contract_type": "CDI",
            "urgency": "HIGH",
            "missions": ["Suivre le portefeuille clients", "Prospecter dans l'Ouest"],
            "skills": [
                {"name": "CRM", "family": "TECHNICAL", "category": "NICE_TO_HAVE", "learnable_after_hiring": True,
                 "learning_time": "3 semaines"},
                {"name": "Anglais", "family": "TECHNICAL", "category": "MUST_HAVE", "needed_day_one": True},
                {"name": "Relation client", "family": "BEHAVIORAL", "category": "MUST_HAVE"},
            ],
        }

    def request(self, approve=True, positions=1, manager=None):
        manager = manager or self.a.manager
        s = self.structure()
        req = ok(self.c.post(f"{API}/recruitment-requests", json=self.request_payload(s["id"], positions),
                             headers=manager.h), 201)
        ok(self.c.post(f"{API}/recruitment-requests/{req['id']}/submit", headers=manager.h))
        if approve:
            req = ok(self.c.post(f"{API}/recruitment-requests/{req['id']}/review", json={"action": "APPROVE"},
                                 headers=self.a.hr.h))
        return req

    # ----------------------------------------------------------------- offre
    def posting(self, publish=True, validate_weights=True, positions=1, matrix=None):
        req = self.request(positions=positions)
        p = ok(self.c.post(f"{API}/job-postings", json={
            "recruitment_request_id": req["id"], "location": "Oran",
            "distribution_channels": ["INTERNAL", "JOB_BOARD"]}, headers=self.a.recruiter.h), 201)
        criteria = ok(self.c.post(f"{API}/job-postings/{p['id']}/criteria/from-skills", headers=self.a.recruiter.h))
        # seuil sur le premier critère obligatoire
        mandatory = next(c for c in criteria if c["is_mandatory"])
        ok(self.c.patch(f"{API}/job-postings/{p['id']}/criteria/{mandatory['id']}", json={"min_score": 3},
                        headers=self.a.recruiter.h))
        criteria = ok(self.c.get(f"{API}/job-postings/{p['id']}/criteria", headers=self.a.recruiter.h))
        ids = [c["id"] for c in criteria]
        n = len(ids)
        m = matrix or [[1.0] * n for _ in range(n)]
        if validate_weights:
            ok(self.c.put(f"{API}/job-postings/{p['id']}/ahp", json={"criteria_ids": ids, "matrix": m},
                          headers=self.a.manager.h))
            ok(self.c.post(f"{API}/job-postings/{p['id']}/ahp/validate", headers=self.a.hr.h))
        if publish:
            ok(self.c.post(f"{API}/job-postings/{p['id']}/submit", headers=self.a.recruiter.h))
            ok(self.c.post(f"{API}/job-postings/{p['id']}/review", json={"action": "APPROVE"}, headers=self.a.hr.h))
        return ok(self.c.get(f"{API}/job-postings/{p['id']}", headers=self.a.hr.h))

    # ----------------------------------------------------------- candidature
    def candidate(self, email="sarah@example.com", account=False):
        cand = ok(self.c.post(f"{API}/candidates", json={"first_name": "Sarah", "last_name": "B",
                                                          "email": email}, headers=self.a.recruiter.h), 201)
        actor = None
        if account:
            linked = ok(self.c.post(f"{API}/candidates/{cand['id']}/account", json={"password": "Password123!"},
                                    headers=self.a.hr.h), 201)
            actor = Actor(self.session.get(User, uuid.UUID(linked["user_id"])))
        return cand, actor

    def upload_cv(self, candidate_id, name="cv.pdf", content=b"%PDF-1.4 CV", doc_type="CV"):
        return ok(self.c.post(f"{API}/documents", data={"candidate_id": candidate_id, "document_type": doc_type},
                              files={"file": (name, content, "application/pdf")}, headers=self.a.recruiter.h), 201)

    def application(self, posting=None, email="sarah@example.com", account=False):
        posting = posting or self.posting()
        cand, actor = self.candidate(email=email, account=account)
        cv = self.upload_cv(cand["id"])
        app = ok(self.c.post(f"{API}/applications", json={"candidate_id": cand["id"], "job_posting_id": posting["id"],
                                                          "cv_id": cv["id"]}, headers=self.a.recruiter.h), 201)
        return {"posting": posting, "candidate": cand, "cv": cv, "app": app, "candidate_actor": actor}

    def shortlisted(self, **kw):
        ctx = self.application(**kw)
        ok(self.c.post(f"{API}/applications/{ctx['app']['id']}/screen",
                       json={"decision": "SHORTLIST", "reason": "Profil conforme aux critères"},
                       headers=self.a.recruiter.h))
        return ctx

    def interviewed(self, evaluators=None, **kw):
        ctx = self.shortlisted(**kw)
        evaluators = evaluators or [self.a.evaluator]
        itw = ok(self.c.post(f"{API}/interviews", json={
            "application_id": ctx["app"]["id"], "scheduled_at": future(), "location": "Oran, salle 2",
            "notes": "Entretien technique", "evaluator_ids": [e.id for e in evaluators]},
            headers=self.a.internal.h), 201)
        ok(self.c.post(f"{API}/interviews/{itw['id']}/confirm", headers=self.a.internal.h))
        ok(self.c.post(f"{API}/interviews/{itw['id']}/complete", headers=self.a.internal.h))
        ctx["interview"] = itw
        ctx["evaluators"] = evaluators
        return ctx

    def evaluated(self, scores=None, manager_scores=None, **kw):
        ctx = self.interviewed(**kw)
        app_id = ctx["app"]["id"]
        criteria = ctx["posting"]["criteria"]
        for ev in ctx["evaluators"]:
            ok(self.c.post(f"{API}/interviews/{ctx['interview']['id']}/evaluations", json={
                "overall_score": 4, "recommendation": "RECOMMENDED", "comments": "Bon profil", "submit": True},
                headers=ev.h), 201)
            ok(self.c.post(f"{API}/applications/{app_id}/criterion-scores", json={"scores": [
                {"criterion_id": c["id"], "score": (scores or {}).get(c["value"], 4)} for c in criteria]},
                headers=ev.h), 201)
        if manager_scores is not None:
            ok(self.c.post(f"{API}/applications/{app_id}/criterion-scores", json={"scores": [
                {"criterion_id": c["id"], "score": manager_scores.get(c["value"], 4)} for c in criteria]},
                headers=self.a.manager.h), 201)
        ok(self.c.post(f"{API}/applications/{app_id}/forward-to-hr", json={"summary": "Dossier complet"},
                       headers=self.a.recruiter.h))
        return ctx
