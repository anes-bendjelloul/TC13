import pytest
from sqlalchemy.exc import IntegrityError

from app.db.models import CriterionScore
from tests.flow import API, ok


def _decide(client, actors, app_id, decision="HIRE", reason="Bon profil"):
    return client.post(f"{API}/applications/{app_id}/decisions", json={"decision": decision, "reason": reason},
                       headers=actors.hr.h)


# -------------------------------------------------------------- décisions
def test_decision_requires_evaluated_application(client, flow, actors):
    ctx = flow.interviewed()
    r = _decide(client, actors, ctx["app"]["id"])
    assert r.status_code == 409


def test_only_hr_decides_and_only_requesting_manager_approves(client, flow, actors):
    ctx = flow.evaluated()
    app_id = ctx["app"]["id"]
    r = client.post(f"{API}/applications/{app_id}/decisions", json={"decision": "HIRE"}, headers=actors.manager.h)
    assert r.status_code == 403
    assert client.post(f"{API}/applications/{app_id}/decisions", json={"decision": "REJECT"},
                       headers=actors.hr.h).status_code == 422  # motif obligatoire
    d = ok(_decide(client, actors, app_id), 201)
    assert client.post(f"{API}/decisions/{d['id']}/approve", headers=actors.hr.h).status_code == 403
    assert client.post(f"{API}/decisions/{d['id']}/approve", headers=actors.manager2.h).status_code == 404
    pending = ok(client.get(f"{API}/decisions", params={"pending_manager_approval": True}, headers=actors.manager.h))
    assert pending["total"] == 1
    ok(client.post(f"{API}/decisions/{d['id']}/approve", headers=actors.manager.h))
    r = client.post(f"{API}/decisions/{d['id']}/approve", headers=actors.manager.h)
    assert r.status_code == 409 and r.json()["error"]["code"] == "DECISION_ALREADY_FINAL"
    assert _decide(client, actors, app_id).status_code == 409  # dossier clôturé


def test_new_hr_decision_supersedes_pending_one(client, flow, actors):
    ctx = flow.evaluated()
    app_id = ctx["app"]["id"]
    first = ok(_decide(client, actors, app_id), 201)
    second = ok(_decide(client, actors, app_id, "REJECT", "Entretien complémentaire décevant"), 201)
    r = client.post(f"{API}/decisions/{first['id']}/approve", headers=actors.manager.h)
    assert r.status_code == 409 and r.json()["error"]["code"] == "DECISION_SUPERSEDED"
    final = ok(client.post(f"{API}/decisions/{second['id']}/approve", headers=actors.manager.h))
    assert final["decision"] == "REJECT" and final["employee_id"] is None
    hist = ok(client.get(f"{API}/applications/{app_id}/decisions", headers=actors.hr.h))
    assert [h["is_current"] for h in hist] == [True, False]
    assert ok(client.get(f"{API}/applications/{app_id}", headers=actors.hr.h))["status"] == "NOT_SELECTED"


def test_positions_limit(client, flow, actors):
    posting = flow.posting(positions=1)
    a = flow.evaluated(posting=posting, email="a@example.com")
    b = flow.evaluated(posting=posting, email="b@example.com")
    d = ok(_decide(client, actors, a["app"]["id"]), 201)
    ok(client.post(f"{API}/decisions/{d['id']}/approve", headers=actors.manager.h))
    r = _decide(client, actors, b["app"]["id"])
    assert r.status_code == 422 and r.json()["error"]["code"] == "POSITIONS_FILLED"


def test_no_hire_decision_recorded_on_each_application(client, flow, actors):
    posting = flow.posting()
    a = flow.evaluated(posting=posting, email="a@example.com")
    b = flow.evaluated(posting=posting, email="b@example.com")
    url = f"{API}/job-postings/{posting['id']}/no-hire-decisions"
    assert client.post(url, json={"reason": "x"}, headers=actors.hr.h).status_code == 422
    decisions = ok(client.post(url, json={"reason": "Aucun profil au niveau attendu"}, headers=actors.hr.h), 201)
    assert {d["application_id"] for d in decisions} == {a["app"]["id"], b["app"]["id"]}
    assert all(d["decision"] == "NO_HIRE" and not d["is_final"] for d in decisions)
    for d in decisions:  # final seulement après validation du manager
        ok(client.post(f"{API}/decisions/{d['id']}/approve", headers=actors.manager.h))
    for ctx in (a, b):
        assert ok(client.get(f"{API}/applications/{ctx['app']['id']}", headers=actors.hr.h))["status"] == "NOT_SELECTED"
    assert client.post(url, json={"reason": "Encore ?"}, headers=actors.hr.h).status_code == 409


def test_request_complement_returns_to_evaluation(client, flow, actors):
    ctx = flow.evaluated()
    app_id = ctx["app"]["id"]
    url = f"{API}/applications/{app_id}/request-complement"
    assert client.post(url, json={"reason": "Test technique"}, headers=actors.manager2.h).status_code == 404
    body = ok(client.post(url, json={"reason": "Entretien supplémentaire demandé"}, headers=actors.manager.h))
    assert body["status"] == "IN_EVALUATION"
    assert _decide(client, actors, app_id).status_code == 409


def test_employee_endpoints(client, flow, actors, make_user):
    ctx = flow.evaluated(account=True)
    d = ok(_decide(client, actors, ctx["app"]["id"]), 201)
    emp_id = ok(client.post(f"{API}/decisions/{d['id']}/approve", headers=actors.manager.h))["employee_id"]
    listing = ok(client.get(f"{API}/employees", headers=actors.hr.h))
    assert listing["total"] == 1
    upd = ok(client.patch(f"{API}/employees/{emp_id}", json={"employment_status": "ON_PROBATION"},
                          headers=actors.hr.h))
    assert upd["employment_status"] == "ON_PROBATION"
    assert client.get(f"{API}/employees", headers=actors.manager.h).status_code == 403
    me = ok(client.get(f"{API}/employees/me", headers=ctx["candidate_actor"].h))
    assert me["id"] == emp_id
    # Régression : devenu EMPLOYEE, l'ex-candidat garde l'accès à SA candidature (trouvé via Bruno)
    own = ok(client.get(f"{API}/applications/{ctx['app']['id']}", headers=ctx["candidate_actor"].h))
    assert own["status"] == "HIRED"
    assert ok(client.get(f"{API}/applications", headers=ctx["candidate_actor"].h))["total"] == 1
    assert client.get(f"{API}/employees/me", headers=actors.recruiter.h).status_code == 404


# ------------------------------------------------------------------ audit
def test_audit_logs_hr_only_and_filterable(client, flow, actors):
    ctx = flow.application()
    logs = ok(client.get(f"{API}/audit-logs", params={"entity_type": "application", "entity_id": ctx["app"]["id"]},
                         headers=actors.hr.h))
    assert logs["total"] >= 1
    assert logs["items"][0]["action"] == "application.created"
    assert logs["items"][0]["user_id"] == actors.recruiter.id
    assert client.get(f"{API}/audit-logs", headers=actors.manager.h).status_code == 403


def test_screening_reason_kept_in_audit(client, flow, actors):
    ctx = flow.shortlisted()
    logs = ok(client.get(f"{API}/audit-logs", params={"action": "application.shortlisted"}, headers=actors.hr.h))
    assert logs["items"][0]["details"]["reason"] == "Profil conforme aux critères"


# ------------------------------------------- contraintes BD (schéma de test)
def test_db_unique_criterion_score_constraint(flow, session, actors):
    """Le filet de sécurité BD fonctionne même si le service était contourné.
    NB : on teste le schéma de TEST dérivé de l'ERD, pas encore le DDL officiel."""
    ctx = flow.interviewed()
    c0 = ctx["posting"]["criteria"][0]["id"]
    import uuid

    row = dict(application_id=uuid.UUID(ctx["app"]["id"]), criterion_id=uuid.UUID(c0),
               author_id=actors.evaluator.user.id, score=3)
    session.add(CriterionScore(**row))
    session.commit()
    session.add(CriterionScore(**row))
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()


def test_db_score_range_constraint(flow, session, actors):
    ctx = flow.interviewed()
    import uuid

    session.add(CriterionScore(application_id=uuid.UUID(ctx["app"]["id"]),
                               criterion_id=uuid.UUID(ctx["posting"]["criteria"][0]["id"]),
                               author_id=actors.evaluator.user.id, score=9))
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()


def test_integrity_error_handler_returns_409():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app.core.errors import register_error_handlers

    mini = FastAPI()
    register_error_handlers(mini)

    @mini.get("/boom")
    def boom():
        raise IntegrityError("INSERT", {}, Exception("duplicate key"))

    r = TestClient(mini).get("/boom")
    assert r.status_code == 409 and r.json()["error"]["code"] == "CONSTRAINT_VIOLATION"
