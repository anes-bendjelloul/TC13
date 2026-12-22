from tests.flow import API, future, ok

IV = f"{API}/interviews"


def _new_interview(client, flow, actors, account=False, evaluators=None):
    ctx = flow.shortlisted(account=account)
    evaluators = evaluators or [actors.evaluator]
    itw = ok(client.post(IV, json={"application_id": ctx["app"]["id"], "scheduled_at": future(),
                                   "evaluator_ids": [e.id for e in evaluators]}, headers=actors.internal.h), 201)
    return ctx, itw


# ------------------------------------------------------------ interviews
def test_schedule_interview_moves_application_to_evaluation(client, flow, actors):
    ctx, itw = _new_interview(client, flow, actors)
    assert itw["status"] == "PROPOSED" and [e["id"] for e in itw["evaluators"]] == [actors.evaluator.id]
    app = ok(client.get(f"{API}/applications/{ctx['app']['id']}", headers=actors.hr.h))
    assert app["status"] == "IN_EVALUATION"


def test_schedule_validation(client, flow, actors):
    ctx = flow.application()  # non présélectionnée
    body = {"application_id": ctx["app"]["id"], "scheduled_at": future(), "evaluator_ids": [actors.evaluator.id]}
    assert client.post(IV, json=body, headers=actors.internal.h).status_code == 404  # hors périmètre éval. interne
    flow_ctx = flow.shortlisted(email="z@example.com")
    body["application_id"] = flow_ctx["app"]["id"]
    assert client.post(IV, json=body, headers=actors.recruiter.h).status_code == 403
    past = body | {"scheduled_at": "2020-01-01T10:00:00+00:00"}
    assert client.post(IV, json=past, headers=actors.internal.h).status_code == 422
    naive = body | {"scheduled_at": "2030-01-01T10:00:00"}
    assert client.post(IV, json=naive, headers=actors.internal.h).status_code == 422
    wrong_role = body | {"evaluator_ids": [actors.manager.id]}
    r = client.post(IV, json=wrong_role, headers=actors.internal.h)
    assert r.status_code == 422 and r.json()["error"]["code"] == "INVALID_EVALUATOR"
    assert client.post(IV, json=body | {"evaluator_ids": []}, headers=actors.internal.h).status_code == 422


def test_candidate_confirms_or_requests_reschedule(client, flow, actors):
    ctx, itw = _new_interview(client, flow, actors, account=True)
    cand = ctx["candidate_actor"]
    other = flow.candidate(email="intrus@example.com", account=True)[1]
    assert client.post(f"{IV}/{itw['id']}/confirm", headers=other.h).status_code == 404
    assert client.post(f"{IV}/{itw['id']}/confirm", headers=actors.evaluator.h).status_code == 403
    assert ok(client.post(f"{IV}/{itw['id']}/confirm", headers=cand.h))["status"] == "CONFIRMED"
    assert client.post(f"{IV}/{itw['id']}/confirm", headers=cand.h).status_code == 409
    body = ok(client.post(f"{IV}/{itw['id']}/request-reschedule",
                          json={"reason": "Examen ce jour-là", "preferred_dates": "jeudi matin"}, headers=cand.h))
    assert body["status"] == "RESCHEDULE_REQUESTED" and "jeudi matin" in body["notes"]
    moved = ok(client.patch(f"{IV}/{itw['id']}", json={"scheduled_at": future(10)}, headers=actors.internal.h))
    assert moved["status"] == "PROPOSED"  # le candidat doit reconfirmer
    assert ok(client.get(IV, headers=cand.h))["total"] == 1


def test_evaluator_withdrawal_and_reassignment(client, flow, actors):
    _, itw = _new_interview(client, flow, actors)
    r = client.post(f"{IV}/{itw['id']}/evaluators", json={"evaluator_id": actors.evaluator.id},
                    headers=actors.internal.h)
    assert r.status_code == 409
    ok(client.post(f"{IV}/{itw['id']}/evaluators", json={"evaluator_id": actors.evaluator2.id},
                   headers=actors.internal.h), 201)
    body = ok(client.delete(f"{IV}/{itw['id']}/evaluators/{actors.evaluator.id}", headers=actors.internal.h))
    assert [e["id"] for e in body["evaluators"]] == [actors.evaluator2.id]
    assert client.get(f"{IV}/{itw['id']}", headers=actors.evaluator.h).status_code == 404
    assert client.delete(f"{IV}/{itw['id']}/evaluators/{actors.evaluator.id}",
                         headers=actors.internal.h).status_code == 404


def test_complete_and_cancel_transitions(client, flow, actors):
    _, itw = _new_interview(client, flow, actors)
    assert client.post(f"{IV}/{itw['id']}/complete", headers=actors.internal.h).status_code == 409  # non confirmé
    ok(client.post(f"{IV}/{itw['id']}/confirm", headers=actors.internal.h))
    assert client.post(f"{IV}/{itw['id']}/complete", headers=actors.outsider_evaluator.h).status_code == 404
    assert ok(client.post(f"{IV}/{itw['id']}/complete", headers=actors.evaluator.h))["status"] == "COMPLETED"
    r = client.post(f"{IV}/{itw['id']}/cancel", json={"reason": "Trop tard"}, headers=actors.internal.h)
    assert r.status_code == 409


def test_interview_listing_scope(client, flow, actors):
    _new_interview(client, flow, actors)
    assert ok(client.get(IV, headers=actors.evaluator.h))["total"] == 1
    assert ok(client.get(IV, headers=actors.outsider_evaluator.h))["total"] == 0
    assert ok(client.get(IV, params={"evaluator_id": actors.evaluator.id}, headers=actors.internal.h))["total"] == 1


# ------------------------------------------------------------ évaluations
def test_evaluation_lifecycle(client, flow, actors):
    ctx = flow.interviewed(evaluators=[actors.evaluator, actors.evaluator2])
    url = f"{IV}/{ctx['interview']['id']}/evaluations"
    r = client.post(url, json={"comments": "x"}, headers=actors.outsider_evaluator.h)
    assert r.status_code == 404
    draft = ok(client.post(url, json={"comments": "Raisonnement solide"}, headers=actors.evaluator.h), 201)
    assert draft["submitted_at"] is None
    assert client.post(url, json={}, headers=actors.evaluator.h).status_code == 409  # unique
    r = client.post(f"{API}/evaluations/{draft['id']}/submit", headers=actors.evaluator.h)
    assert r.status_code == 422 and r.json()["error"]["code"] == "INCOMPLETE_EVALUATION"
    ok(client.patch(f"{API}/evaluations/{draft['id']}", json={"overall_score": 4.5, "recommendation": "RECOMMENDED"},
                    headers=actors.evaluator.h))
    assert client.patch(f"{API}/evaluations/{draft['id']}", json={"comments": "pirate"},
                        headers=actors.evaluator2.h).status_code == 404  # invisible pour un autre évaluateur
    sub = ok(client.post(f"{API}/evaluations/{draft['id']}/submit", headers=actors.evaluator.h))
    assert sub["submitted_at"]
    assert ok(client.get(f"{API}/evaluations/{draft['id']}", headers=actors.hr.h))["id"] == draft["id"]
    assert ok(client.get(f"{API}/evaluations/{draft['id']}", headers=actors.evaluator.h))["id"] == draft["id"]
    assert client.get(f"{API}/evaluations/{draft['id']}", headers=actors.evaluator2.h).status_code == 404
    assert client.get(f"{API}/evaluations/{draft['id']}", headers=actors.recruiter.h).status_code == 200
    assert client.patch(f"{API}/evaluations/{draft['id']}", json={"comments": "x"},
                        headers=actors.evaluator.h).status_code == 409
    ok(client.post(url, json={"overall_score": 2, "recommendation": "NOT_RECOMMENDED", "submit": True},
                   headers=actors.evaluator2.h), 201)
    # un évaluateur ne voit que sa propre évaluation ; la DRH voit tout
    assert len(ok(client.get(url, headers=actors.evaluator.h))) == 1
    assert len(ok(client.get(url, headers=actors.hr.h))) == 2
    assert client.post(url, json={"overall_score": 9}, headers=actors.evaluator.h).status_code == 422


def test_evaluation_requires_completed_interview(client, flow, actors):
    _, itw = _new_interview(client, flow, actors)
    r = client.post(f"{IV}/{itw['id']}/evaluations", json={}, headers=actors.evaluator.h)
    assert r.status_code == 409


# ---------------------------------------------------- scores par critère
def test_scoring_permissions_and_constraints(client, flow, actors):
    ctx = flow.interviewed()
    app_id = ctx["app"]["id"]
    url = f"{API}/applications/{app_id}/criterion-scores"
    c0 = ctx["posting"]["criteria"][0]["id"]
    one = {"scores": [{"criterion_id": c0, "score": 4}]}
    assert client.post(url, json=one, headers=actors.outsider_evaluator.h).status_code == 404
    assert client.post(url, json=one, headers=actors.manager2.h).status_code == 404
    assert client.post(url, json=one, headers=actors.recruiter.h).status_code == 403
    assert client.post(url, json={"scores": [{"criterion_id": c0, "score": 6}]},
                       headers=actors.evaluator.h).status_code == 422
    foreign = flow.posting()["criteria"][0]["id"]
    r = client.post(url, json={"scores": [{"criterion_id": foreign, "score": 3}]}, headers=actors.evaluator.h)
    assert r.status_code == 422 and r.json()["error"]["code"] == "CRITERION_NOT_IN_POSTING"
    created = ok(client.post(url, json=one, headers=actors.evaluator.h), 201)
    r = client.post(url, json=one, headers=actors.evaluator.h)
    assert r.status_code == 409 and r.json()["error"]["code"] == "DUPLICATE_SCORE"
    ok(client.post(url, json=one, headers=actors.manager.h), 201)  # le manager demandeur note aussi
    fixed = ok(client.patch(f"{API}/criterion-scores/{created[0]['id']}", json={"score": 2},
                            headers=actors.evaluator.h))
    assert fixed["score"] == 2
    assert client.patch(f"{API}/criterion-scores/{created[0]['id']}", json={"score": 5},
                        headers=actors.manager.h).status_code == 404


def test_synthesis_highlights_disagreements(client, flow, actors):
    ctx = flow.evaluated(evaluators=[actors.evaluator, actors.evaluator2],
                         scores={"Anglais": 2, "Relation client": 4, "CRM": 3},
                         manager_scores={"Anglais": 5, "Relation client": 4, "CRM": 3})
    syn = ok(client.get(f"{API}/applications/{ctx['app']['id']}/synthesis", headers=actors.hr.h))
    flagged = {c["value"]: c for c in syn["flagged_criteria"]}
    assert "Anglais" in flagged  # évaluateurs 2/2 vs manager 5 ; seuil 3
    assert set(flagged["Anglais"]["flag_reasons"]) == {"SCORE_GAP", "THRESHOLD_SPLIT"}
    assert flagged["Anglais"]["evaluator_average"] == 2 and flagged["Anglais"]["manager_score"] == 5
    assert syn["evaluator_weighted_score"] is not None and syn["manager_weighted_score"] is not None
    assert syn["evaluator_weighted_score"] != syn["manager_weighted_score"]
    assert len(syn["evaluations"]) == 2
    assert syn["criteria"][0]["is_mandatory"] is True
    assert client.get(f"{API}/applications/{ctx['app']['id']}/synthesis",
                      headers=actors.evaluator.h).status_code == 403
