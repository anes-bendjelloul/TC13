from tests.flow import API, ok

JP = f"{API}/job-postings"


def _draft_posting(client, flow, actors):
    req = flow.request()
    p = ok(client.post(JP, json={"recruitment_request_id": req["id"], "distribution_channels": ["INTERNAL"]},
                       headers=actors.recruiter.h), 201)
    return req, p


def test_posting_requires_approved_request(client, flow, actors):
    req = flow.request(approve=False)
    r = client.post(JP, json={"recruitment_request_id": req["id"]}, headers=actors.recruiter.h)
    assert r.status_code == 409
    r = client.post(JP, json={"recruitment_request_id": "00000000-0000-0000-0000-000000000000"},
                    headers=actors.recruiter.h)
    assert r.status_code == 404


def test_posting_defaults_from_request_and_role_check(client, flow, actors):
    req, p = _draft_posting(client, flow, actors)
    assert p["title"] == req["title"] and p["contract_type"] == "CDI"
    assert p["status"] == "DRAFT" and p["version"] == 1 and p["required_documents"] == ["CV"]
    r = client.post(JP, json={"recruitment_request_id": req["id"]}, headers=actors.hr.h)
    assert r.status_code == 403


def test_criteria_from_skills_idempotent(client, flow, actors):
    _, p = _draft_posting(client, flow, actors)
    crit = ok(client.post(f"{JP}/{p['id']}/criteria/from-skills", headers=actors.recruiter.h))
    assert len(crit) == 3
    assert sum(c["is_mandatory"] for c in crit) == 2  # MUST_HAVE -> obligatoire
    assert all(c["requirement_id"] for c in crit)
    again = ok(client.post(f"{JP}/{p['id']}/criteria/from-skills", headers=actors.recruiter.h))
    assert len(again) == 3


def test_criterion_requirement_must_belong_to_request(client, flow, actors):
    _, p = _draft_posting(client, flow, actors)
    other_req = flow.request()
    foreign_skill = other_req["skills"][0]["id"]
    r = client.post(f"{JP}/{p['id']}/criteria", json={"value": "X", "requirement_id": foreign_skill},
                    headers=actors.recruiter.h)
    assert r.status_code == 422
    r = client.post(f"{JP}/{p['id']}/criteria", json={"value": "X", "min_score": 7}, headers=actors.recruiter.h)
    assert r.status_code == 422


def test_ahp_only_requesting_manager(client, flow, actors):
    _, p = _draft_posting(client, flow, actors)
    crit = ok(client.post(f"{JP}/{p['id']}/criteria/from-skills", headers=actors.recruiter.h))
    body = {"criteria_ids": [c["id"] for c in crit], "matrix": [[1, 1, 1]] * 3}
    assert client.put(f"{JP}/{p['id']}/ahp", json=body, headers=actors.manager2.h).status_code == 404
    assert client.put(f"{JP}/{p['id']}/ahp", json=body, headers=actors.recruiter.h).status_code == 403
    res = ok(client.put(f"{JP}/{p['id']}/ahp", json=body, headers=actors.manager.h))
    assert res["consistency_ratio"] == 0 and res["validated"] is False
    detail = ok(client.get(f"{JP}/{p['id']}", headers=actors.manager.h))
    assert abs(sum(c["weight"] for c in detail["criteria"]) - 1) < 1e-9


def test_ahp_matrix_validation(client, flow, actors):
    _, p = _draft_posting(client, flow, actors)
    crit = ok(client.post(f"{JP}/{p['id']}/criteria/from-skills", headers=actors.recruiter.h))
    ids = [c["id"] for c in crit]
    r = client.put(f"{JP}/{p['id']}/ahp", json={"criteria_ids": ids[:2], "matrix": [[1, 1], [1, 1]]},
                   headers=actors.manager.h)
    assert r.status_code == 422 and r.json()["error"]["code"] == "AHP_CRITERIA_MISMATCH"
    r = client.put(f"{JP}/{p['id']}/ahp", json={"criteria_ids": ids, "matrix": [[1, 2, 1], [2, 1, 1], [1, 1, 1]]},
                   headers=actors.manager.h)
    assert r.status_code == 422 and r.json()["error"]["code"] == "AHP_INVALID_MATRIX"


def test_hr_cannot_validate_inconsistent_weights(client, flow, actors):
    _, p = _draft_posting(client, flow, actors)
    crit = ok(client.post(f"{JP}/{p['id']}/criteria/from-skills", headers=actors.recruiter.h))
    ids = [c["id"] for c in crit]
    bad = [[1, 9, 1 / 9], [1 / 9, 1, 9], [9, 1 / 9, 1]]
    res = ok(client.put(f"{JP}/{p['id']}/ahp", json={"criteria_ids": ids, "matrix": bad}, headers=actors.manager.h))
    assert res["is_consistent"] is False
    r = client.post(f"{JP}/{p['id']}/ahp/validate", headers=actors.hr.h)
    assert r.status_code == 422 and r.json()["error"]["code"] == "AHP_INCONSISTENT"
    assert client.post(f"{JP}/{p['id']}/ahp/validate", headers=actors.manager.h).status_code == 403


def test_publish_requires_validated_weights_and_channels(client, flow, actors):
    req = flow.request()
    p = ok(client.post(JP, json={"recruitment_request_id": req["id"]}, headers=actors.recruiter.h), 201)
    r = client.post(f"{JP}/{p['id']}/submit", headers=actors.recruiter.h)
    assert r.status_code == 422 and r.json()["error"]["code"] == "INCOMPLETE_POSTING"
    ok(client.patch(f"{JP}/{p['id']}", json={"distribution_channels": ["PROFESSIONAL_NETWORK"]},
                    headers=actors.recruiter.h))
    ok(client.post(f"{JP}/{p['id']}/criteria/from-skills", headers=actors.recruiter.h))
    ok(client.post(f"{JP}/{p['id']}/submit", headers=actors.recruiter.h))
    r = client.post(f"{JP}/{p['id']}/review", json={"action": "APPROVE"}, headers=actors.hr.h)
    assert r.status_code == 422 and r.json()["error"]["code"] == "WEIGHTS_NOT_VALIDATED"
    back = ok(client.post(f"{JP}/{p['id']}/review", json={"action": "REQUEST_CHANGES", "comment": "Lieu ?"},
                          headers=actors.hr.h))
    assert back["status"] == "DRAFT"


def test_full_publication_and_version_increment(client, flow, actors):
    p = flow.posting()
    assert p["status"] == "PUBLISHED" and p["approved_by"] == actors.hr.id
    assert p["weights_validated_by"] == actors.hr.id
    assert p["version"] > 1  # les critères ont été modifiés
    assert client.patch(f"{JP}/{p['id']}", json={"title": "X"}, headers=actors.recruiter.h).status_code == 409


def test_criteria_change_resets_weight_validation(client, flow, actors):
    p = flow.posting(publish=False)
    assert p["weights_validated_at"]
    ok(client.post(f"{JP}/{p['id']}/criteria", json={"value": "Permis B"}, headers=actors.recruiter.h), 201)
    p2 = ok(client.get(f"{JP}/{p['id']}", headers=actors.hr.h))
    assert p2["weights_validated_at"] is None and p2["ahp"] is None
    assert all(c["weight"] is None for c in p2["criteria"])


def test_criteria_locked_after_first_score(client, flow, actors):
    ctx = flow.interviewed()
    p = ctx["posting"]
    c0 = p["criteria"][0]
    ok(client.post(f"{API}/applications/{ctx['app']['id']}/criterion-scores",
                   json={"scores": [{"criterion_id": c0["id"], "score": 4}]}, headers=actors.evaluator.h), 201)
    r = client.patch(f"{JP}/{p['id']}/criteria/{c0['id']}", json={"min_score": 2}, headers=actors.recruiter.h)
    assert r.status_code == 409 and r.json()["error"]["code"] == "CRITERIA_LOCKED"
    assert client.delete(f"{JP}/{p['id']}/criteria/{c0['id']}", headers=actors.recruiter.h).status_code == 409
    ids = [c["id"] for c in p["criteria"]]
    r = client.put(f"{JP}/{p['id']}/ahp", json={"criteria_ids": ids, "matrix": [[1] * len(ids)] * len(ids)},
                   headers=actors.manager.h)
    assert r.status_code == 409
    assert ok(client.get(f"{JP}/{p['id']}", headers=actors.hr.h))["locked"] is True


def test_posting_visibility(client, flow, actors):
    p = flow.posting()
    assert client.get(f"{JP}/{p['id']}", headers=actors.manager2.h).status_code == 404
    assert client.get(f"{JP}/{p['id']}", headers=actors.evaluator.h).status_code == 404  # non affecté
    ok(client.get(f"{JP}/{p['id']}", headers=actors.internal.h))
    assert ok(client.get(JP, params={"status": "PUBLISHED"}, headers=actors.recruiter.h))["total"] == 1


def test_close_and_cancel(client, flow, actors):
    p = flow.posting()
    assert client.post(f"{JP}/{p['id']}/cancel", headers=actors.recruiter.h).status_code == 409
    assert ok(client.post(f"{JP}/{p['id']}/close", headers=actors.hr.h))["status"] == "CLOSED"
    draft = flow.posting(publish=False)
    assert ok(client.post(f"{JP}/{draft['id']}/cancel", headers=actors.recruiter.h))["status"] == "CANCELLED"
