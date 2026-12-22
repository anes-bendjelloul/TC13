from tests.flow import API, ok

RR = f"{API}/recruitment-requests"


def _draft(client, flow, actors, **overrides):
    s = flow.structure()
    payload = flow.request_payload(s["id"]) | overrides
    return ok(client.post(RR, json=payload, headers=actors.manager.h), 201)


def test_manager_creates_request_with_skills(client, flow, actors):
    req = _draft(client, flow, actors)
    assert req["status"] == "DRAFT" and req["manager_id"] == actors.manager.id
    assert len(req["skills"]) == 3
    crm = next(s for s in req["skills"] if s["name"] == "CRM")
    assert crm["learnable_after_hiring"] is True and crm["category"] == "NICE_TO_HAVE"


def test_only_manager_creates(client, flow, actors):
    s = flow.structure()
    r = client.post(RR, json=flow.request_payload(s["id"]), headers=actors.recruiter.h)
    assert r.status_code == 403


def test_validation_errors(client, flow, actors):
    s = flow.structure()
    bad = flow.request_payload(s["id"]) | {"number_of_positions": 0, "urgency": "ASAP"}
    r = client.post(RR, json=bad, headers=actors.manager.h)
    assert r.status_code == 422
    bad_skill = flow.request_payload(s["id"])
    bad_skill["skills"][0]["family"] = "SOFT"
    assert client.post(RR, json=bad_skill, headers=actors.manager.h).status_code == 422
    unknown_structure = flow.request_payload("00000000-0000-0000-0000-000000000000")
    assert client.post(RR, json=unknown_structure, headers=actors.manager.h).status_code == 422


def test_submit_incomplete_request_rejected(client, flow, actors):
    req = _draft(client, flow, actors, skills=[], missions=None)
    r = client.post(f"{RR}/{req['id']}/submit", headers=actors.manager.h)
    assert r.status_code == 422 and r.json()["error"]["code"] == "INCOMPLETE_REQUEST"


def test_visibility_rules(client, flow, actors):
    req = _draft(client, flow, actors)
    # brouillon : invisible pour la DRH et le recruteur, et pour un autre manager
    for actor in (actors.hr, actors.recruiter, actors.manager2):
        assert client.get(f"{RR}/{req['id']}", headers=actor.h).status_code == 404
    ok(client.post(f"{RR}/{req['id']}/submit", headers=actors.manager.h))
    ok(client.get(f"{RR}/{req['id']}", headers=actors.hr.h))
    assert client.get(f"{RR}/{req['id']}", headers=actors.recruiter.h).status_code == 404
    ok(client.post(f"{RR}/{req['id']}/review", json={"action": "APPROVE"}, headers=actors.hr.h))
    assert ok(client.get(RR, headers=actors.recruiter.h))["total"] == 1
    assert ok(client.get(RR, headers=actors.manager2.h))["total"] == 0
    assert client.get(RR, headers=actors.evaluator.h).json()["total"] == 0


def test_clarification_cycle_is_not_a_refusal(client, flow, actors):
    req = _draft(client, flow, actors)
    ok(client.post(f"{RR}/{req['id']}/submit", headers=actors.manager.h))
    r = client.post(f"{RR}/{req['id']}/review", json={"action": "REQUEST_CLARIFICATION"}, headers=actors.hr.h)
    assert r.status_code == 422  # commentaire obligatoire
    body = ok(client.post(f"{RR}/{req['id']}/review",
                          json={"action": "REQUEST_CLARIFICATION", "comment": "Préciser le profil"},
                          headers=actors.hr.h))
    assert body["status"] == "NEEDS_CLARIFICATION" and body["hr_comment"] == "Préciser le profil"
    assert body["decided_by"] is None
    ok(client.patch(f"{RR}/{req['id']}", json={"experience_level": "3 ans"}, headers=actors.manager.h))
    assert ok(client.post(f"{RR}/{req['id']}/submit", headers=actors.manager.h))["status"] == "SUBMITTED"
    final = ok(client.post(f"{RR}/{req['id']}/review", json={"action": "REJECT", "comment": "Budget gelé"},
                           headers=actors.hr.h))
    assert final["status"] == "REJECTED" and final["decided_by"] == actors.hr.id and final["decision_date"]


def test_invalid_transitions(client, flow, actors):
    req = _draft(client, flow, actors)
    r = client.post(f"{RR}/{req['id']}/review", json={"action": "APPROVE"}, headers=actors.hr.h)
    assert r.status_code == 404  # brouillon invisible pour la DRH
    ok(client.post(f"{RR}/{req['id']}/submit", headers=actors.manager.h))
    ok(client.post(f"{RR}/{req['id']}/review", json={"action": "APPROVE"}, headers=actors.hr.h))
    r = client.post(f"{RR}/{req['id']}/review", json={"action": "REJECT", "comment": "x"}, headers=actors.hr.h)
    assert r.status_code == 409 and r.json()["error"]["code"] == "INVALID_STATE"
    assert client.patch(f"{RR}/{req['id']}", json={"title": "X"}, headers=actors.manager.h).status_code == 409
    assert client.post(f"{RR}/{req['id']}/cancel", headers=actors.manager.h).status_code == 409


def test_only_hr_reviews_and_only_owner_edits(client, flow, actors):
    req = _draft(client, flow, actors)
    ok(client.post(f"{RR}/{req['id']}/submit", headers=actors.manager.h))
    r = client.post(f"{RR}/{req['id']}/review", json={"action": "APPROVE"}, headers=actors.manager.h)
    assert r.status_code == 403
    assert client.post(f"{RR}/{req['id']}/cancel", headers=actors.manager2.h).status_code == 404


def test_skill_crud(client, flow, actors):
    req = _draft(client, flow, actors)
    skill = ok(client.post(f"{RR}/{req['id']}/skills", json={"name": "Power BI", "family": "TECHNICAL",
                                                            "category": "NICE_TO_HAVE"}, headers=actors.manager.h), 201)
    upd = ok(client.patch(f"{RR}/{req['id']}/skills/{skill['id']}", json={"category": "MUST_HAVE"},
                          headers=actors.manager.h))
    assert upd["category"] == "MUST_HAVE"
    assert client.delete(f"{RR}/{req['id']}/skills/{skill['id']}", headers=actors.manager.h).status_code == 204
    assert len(ok(client.get(f"{RR}/{req['id']}/skills", headers=actors.manager.h))) == 3
    other = _draft(client, flow, actors)
    first = other["skills"][0]["id"]
    assert client.delete(f"{RR}/{req['id']}/skills/{first}", headers=actors.manager.h).status_code == 404


def test_cancel(client, flow, actors):
    req = _draft(client, flow, actors)
    assert ok(client.post(f"{RR}/{req['id']}/cancel", headers=actors.manager.h))["status"] == "CANCELLED"
