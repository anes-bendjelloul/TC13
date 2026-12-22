"""Notifications in-app (PRD FR-NOT-01, AC-01 ; contrat API §5.10)."""

import uuid

from tests.flow import API, future, ok

N = f"{API}/notifications"


def _mine(client, actor, **params):
    return ok(client.get(f"{N}/me", params=params, headers=actor.h))


def _events(client, actor):
    return [n["event_type"] for n in _mine(client, actor, size=100)["items"]]


# --------------------------------------------------------------- AC-01
def test_ac01_clarification_notifies_manager(client, flow, actors):
    req = flow.request(approve=False)
    assert "recruitment_request.submitted" in _events(client, actors.hr)  # la DRH est prévenue
    ok(client.post(f"{API}/recruitment-requests/{req['id']}/review",
                   json={"action": "REQUEST_CLARIFICATION", "comment": "Préciser le profil"}, headers=actors.hr.h))
    items = _mine(client, actors.manager)["items"]
    assert len(items) == 1
    n = items[0]
    assert n["event_type"] == "recruitment_request.clarification_requested"
    assert n["related_entity_type"] == "recruitment_request" and n["related_entity_id"] == req["id"]
    assert "refus" not in n["message"].lower()  # BR-03 : jamais présenté comme un refus
    assert n["read_at"] is None


def test_actor_is_not_notified_of_own_action(client, flow, actors):
    flow.request(approve=False)
    assert _events(client, actors.manager) == []  # le manager a soumis : rien pour lui


def test_failed_transition_creates_no_notification(client, flow, actors):
    req = flow.request(approve=True)
    before = _mine(client, actors.manager)["total"]
    r = client.post(f"{API}/recruitment-requests/{req['id']}/review", json={"action": "APPROVE"}, headers=actors.hr.h)
    assert r.status_code == 409
    assert _mine(client, actors.manager)["total"] == before  # même transaction : rien n'est écrit


# ------------------------------------------------------- lecture / statut
def test_unread_count_mark_read_and_read_all(client, flow, actors):
    flow.request(approve=False)
    flow.request(approve=False)
    assert ok(client.get(f"{N}/me/unread-count", headers=actors.hr.h)) == {"count": 2}
    first = _mine(client, actors.hr)["items"][0]
    read = ok(client.patch(f"{N}/{first['id']}/read", headers=actors.hr.h))
    assert read["read_at"] is not None
    again = ok(client.patch(f"{N}/{first['id']}/read", headers=actors.hr.h))
    assert again["read_at"] == read["read_at"]  # idempotent
    assert ok(client.get(f"{N}/me/unread-count", headers=actors.hr.h)) == {"count": 1}
    assert _mine(client, actors.hr, unread_only=True)["total"] == 1
    assert ok(client.post(f"{N}/me/read-all", headers=actors.hr.h)) == {"updated": 1}
    assert ok(client.get(f"{N}/me/unread-count", headers=actors.hr.h)) == {"count": 0}
    assert _mine(client, actors.hr)["total"] == 2  # rien n'est supprimé


# ------------------------------------------------------------ accès refusé
def test_notifications_require_authentication(client):
    assert client.get(f"{N}/me").status_code == 401
    assert client.get(f"{N}/me/unread-count").status_code == 401
    assert client.post(f"{N}/me/read-all").status_code == 401
    assert client.patch(f"{N}/{uuid.uuid4()}/read").status_code == 401


def test_cannot_read_or_mark_someone_elses_notification(client, flow, actors):
    flow.request(approve=False)
    hr_notif = _mine(client, actors.hr)["items"][0]
    r = client.patch(f"{N}/{hr_notif['id']}/read", headers=actors.recruiter.h)
    assert r.status_code == 404  # ressource d'un autre : 404, pas 403
    assert _mine(client, actors.recruiter)["total"] == 0
    ok(client.post(f"{N}/me/read-all", headers=actors.recruiter.h))
    assert ok(client.get(f"{N}/me/unread-count", headers=actors.hr.h)) == {"count": 1}  # intacte


def test_unknown_notification_is_404_and_bad_id_is_422(client, actors):
    assert client.patch(f"{N}/{uuid.uuid4()}/read", headers=actors.hr.h).status_code == 404
    assert client.patch(f"{N}/not-a-uuid/read", headers=actors.hr.h).status_code == 422


# ------------------------------------------------- événements du workflow
def test_job_posting_submission_and_review_notifications(client, flow, actors):
    flow.posting(publish=True)
    assert "job_posting.submitted" in _events(client, actors.hr)
    assert "job_posting.approved" in _events(client, actors.recruiter)


def test_interview_notifications_for_candidate_evaluators_and_coordinator(client, flow, actors):
    ctx = flow.shortlisted(account=True)
    cand = ctx["candidate_actor"]
    itw = ok(client.post(f"{API}/interviews", json={
        "application_id": ctx["app"]["id"], "scheduled_at": future(), "evaluator_ids": [actors.evaluator.id]},
        headers=actors.internal.h), 201)
    assert _events(client, cand) == ["interview.proposed"]
    assert _events(client, actors.evaluator) == ["interview.proposed"]
    assert _events(client, actors.outsider_evaluator) == []

    ok(client.post(f"{API}/interviews/{itw['id']}/request-reschedule", json={"reason": "Indisponible"},
                   headers=cand.h))
    assert "interview.reschedule_requested" in _events(client, actors.internal)

    ok(client.post(f"{API}/interviews/{itw['id']}/cancel", json={"reason": "Poste gelé"}, headers=actors.internal.h))
    assert _events(client, cand)[0] == "interview.cancelled"
    assert _events(client, actors.evaluator)[0] == "interview.cancelled"


def test_evaluator_assignment_notification(client, flow, actors):
    ctx = flow.shortlisted()
    itw = ok(client.post(f"{API}/interviews", json={
        "application_id": ctx["app"]["id"], "scheduled_at": future(), "evaluator_ids": [actors.evaluator.id]},
        headers=actors.internal.h), 201)
    ok(client.post(f"{API}/interviews/{itw['id']}/evaluators", json={"evaluator_id": actors.evaluator2.id},
                   headers=actors.internal.h), 201)
    assert _events(client, actors.evaluator2) == ["interview.evaluator_assigned"]


def test_decision_notifications(client, flow, actors):
    ctx = flow.evaluated()
    assert "application.forwarded_to_hr" in _events(client, actors.hr)
    d = ok(client.post(f"{API}/applications/{ctx['app']['id']}/decisions", json={"decision": "HIRE"},
                       headers=actors.hr.h), 201)
    pending = _mine(client, actors.manager)["items"][0]
    assert pending["event_type"] == "decision.approval_requested" and pending["related_entity_id"] == d["id"]
    assert _events(client, actors.manager2) == []  # autre manager : rien
    ok(client.post(f"{API}/decisions/{d['id']}/approve", headers=actors.manager.h))
    assert _events(client, actors.hr)[0] == "decision.finalized"
    assert _events(client, actors.recruiter)[0] == "decision.finalized"
