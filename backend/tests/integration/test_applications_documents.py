import uuid

from app.db.models import Document
from tests.flow import API, ok


# ------------------------------------------------------------ candidates
def test_candidate_crud_and_permissions(client, actors):
    c = ok(client.post(f"{API}/candidates", json={"first_name": "Sarah", "last_name": "B",
                                                   "email": "Sarah@Example.com", "phone_number": "+213 555 12 34"},
                       headers=actors.recruiter.h), 201)
    assert c["email"] == "sarah@example.com"
    assert client.post(f"{API}/candidates", json={"first_name": "A", "last_name": "B", "email": "nope"},
                       headers=actors.recruiter.h).status_code == 422
    assert client.get(f"{API}/candidates", headers=actors.manager.h).status_code == 403
    found = ok(client.get(f"{API}/candidates", params={"search": "sar"}, headers=actors.hr.h))
    assert found["total"] == 1
    upd = ok(client.patch(f"{API}/candidates/{c['id']}", json={"phone_number": "0555000000"},
                          headers=actors.recruiter.h))
    assert upd["phone_number"] == "0555000000"


def test_candidate_account_creation(client, flow, actors):
    cand, actor = flow.candidate(account=True)
    me = ok(client.get(f"{API}/candidates/me", headers=actor.h))
    assert me["id"] == cand["id"]
    r = client.post(f"{API}/candidates/{cand['id']}/account", json={"password": "Password123!"}, headers=actors.hr.h)
    assert r.status_code == 409 and r.json()["error"]["code"] == "CANDIDATE_ALREADY_HAS_ACCOUNT"


def test_candidate_account_is_linked_by_email(client, flow, actors):
    """ERD sans candidates.user_id : le compte est rattaché à la fiche par l'email."""
    cand, actor = flow.candidate(email="Linked.Case@example.com", account=True)
    assert actor.user.email == "linked.case@example.com"
    # Une fiche avec l'email d'un compte du personnel ne peut pas recevoir de compte
    staff_cand, _ = flow.candidate(email=actors.recruiter.user.email)
    r = client.post(f"{API}/candidates/{staff_cand['id']}/account", json={"password": "Password123!"},
                    headers=actors.hr.h)
    assert r.status_code == 409 and r.json()["error"]["code"] == "EMAIL_ALREADY_USED"
    # Le membre du personnel ne voit pas pour autant cette fiche comme la sienne
    assert client.get(f"{API}/employees/me", headers=actors.recruiter.h).status_code in (403, 404)


def test_candidate_email_locked_once_account_exists(client, flow, actors):
    free, _ = flow.candidate(email="free@example.com")
    ok(client.patch(f"{API}/candidates/{free['id']}", json={"email": "free2@example.com"},
                    headers=actors.recruiter.h))
    cand, _ = flow.candidate(email="locked@example.com", account=True)
    r = client.patch(f"{API}/candidates/{cand['id']}", json={"email": "other@example.com"},
                     headers=actors.recruiter.h)
    assert r.status_code == 409 and r.json()["error"]["code"] == "CANDIDATE_HAS_ACCOUNT"
    # Même email avec une autre casse : autorisé (le lien est insensible à la casse)
    ok(client.patch(f"{API}/candidates/{cand['id']}", json={"email": "LOCKED@example.com"},
                    headers=actors.recruiter.h))


# ------------------------------------------------------------- documents
def test_upload_and_download_document(client, flow, actors, session):
    cand, _ = flow.candidate()
    doc = flow.upload_cv(cand["id"], name="../../CV Sarah.pdf", content=b"%PDF data")
    assert doc["file_name"] == "CV_Sarah.pdf" and "storage_key" not in doc
    assert "storage_provider" not in doc and "storage_bucket" not in doc
    assert doc["mime_type"] == "application/pdf" and doc["file_size"] == len(b"%PDF data")
    stored = session.get(Document, uuid.UUID(doc["id"]))
    assert stored.storage_provider == "local" and stored.storage_bucket is None
    r = client.get(f"{API}/documents/{doc['id']}/download", headers=actors.recruiter.h)
    assert r.status_code == 200 and r.content == b"%PDF data"
    assert r.headers["content-type"] == "application/pdf"


def test_upload_rejects_bad_type_and_missing_fields(client, flow, actors):
    cand, _ = flow.candidate()
    r = client.post(f"{API}/documents", data={"candidate_id": cand["id"], "document_type": "CV"},
                    files={"file": ("malware.exe", b"MZ", "application/octet-stream")}, headers=actors.recruiter.h)
    assert r.status_code == 400 and r.json()["error"]["code"] == "UNSUPPORTED_FILE_TYPE"
    r = client.post(f"{API}/documents", data={"candidate_id": cand["id"]},
                    files={"file": ("cv.pdf", b"x", "application/pdf")}, headers=actors.recruiter.h)
    assert r.status_code == 422
    r = client.post(f"{API}/documents", data={"candidate_id": cand["id"], "document_type": "CV"},
                    files={"file": ("cv.pdf", b"", "application/pdf")}, headers=actors.recruiter.h)
    assert r.status_code == 400 and r.json()["error"]["code"] == "EMPTY_FILE"
    r = client.post(f"{API}/documents", data={"candidate_id": cand["id"], "document_type": "CV"},
                    files={"file": ("cv.pdf", b"x", "application/pdf")}, headers=actors.manager.h)
    assert r.status_code == 403


def test_document_access_is_scoped(client, flow, actors):
    ctx = flow.interviewed(account=True)
    cv = ctx["cv"]["id"]
    # évaluateur affecté : accès ; évaluateur non affecté : 404
    assert client.get(f"{API}/documents/{cv}/download", headers=actors.evaluator.h).status_code == 200
    assert client.get(f"{API}/documents/{cv}", headers=actors.outsider_evaluator.h).status_code == 404
    assert client.get(f"{API}/documents/{cv}", headers=actors.manager2.h).status_code == 404
    ok(client.get(f"{API}/documents/{cv}", headers=actors.manager.h))
    ok(client.get(f"{API}/documents/{cv}", headers=ctx["candidate_actor"].h))
    assert ok(client.get(f"{API}/documents", headers=actors.outsider_evaluator.h))["total"] == 0


def test_evaluator_loses_access_when_posting_closed(client, flow, actors):
    """Annexe, entretien 4 : plus d'accès aux candidatures d'une campagne terminée."""
    ctx = flow.interviewed()
    ok(client.post(f"{API}/job-postings/{ctx['posting']['id']}/close", headers=actors.recruiter.h))
    assert client.get(f"{API}/documents/{ctx['cv']['id']}", headers=actors.evaluator.h).status_code == 404
    assert client.get(f"{API}/applications/{ctx['app']['id']}", headers=actors.evaluator.h).status_code == 404


# ---------------------------------------------------------- applications
def test_application_rules(client, flow, actors):
    posting = flow.posting()
    cand, _ = flow.candidate()
    other, _ = flow.candidate(email="other@example.com")
    foreign_cv = flow.upload_cv(other["id"])
    letter = flow.upload_cv(cand["id"], name="lettre.pdf", doc_type="COVER_LETTER")
    base = {"candidate_id": cand["id"], "job_posting_id": posting["id"]}
    r = client.post(f"{API}/applications", json=base | {"cv_id": foreign_cv["id"]}, headers=actors.recruiter.h)
    assert r.status_code == 422 and r.json()["error"]["code"] == "CV_NOT_OWNED"
    r = client.post(f"{API}/applications", json=base | {"cv_id": letter["id"]}, headers=actors.recruiter.h)
    assert r.status_code == 422 and r.json()["error"]["code"] == "NOT_A_CV"
    app = ok(client.post(f"{API}/applications", json=base, headers=actors.recruiter.h), 201)
    assert app["status"] == "RECEIVED" and app["candidate"]["email"] == "sarah@example.com"
    r = client.post(f"{API}/applications", json=base, headers=actors.recruiter.h)
    assert r.status_code == 409 and r.json()["error"]["code"] == "DUPLICATE_APPLICATION"
    r = client.post(f"{API}/applications", json=base | {"job_posting_id": "00000000-0000-0000-0000-000000000000"},
                    headers=actors.recruiter.h)
    assert r.status_code == 404


def test_application_on_unpublished_posting_refused(client, flow, actors):
    p = flow.posting(publish=False)
    cand, _ = flow.candidate()
    r = client.post(f"{API}/applications", json={"candidate_id": cand["id"], "job_posting_id": p["id"]},
                    headers=actors.recruiter.h)
    assert r.status_code == 409


def test_screening_requires_reason_and_is_one_shot(client, flow, actors):
    ctx = flow.application()
    url = f"{API}/applications/{ctx['app']['id']}/screen"
    assert client.post(url, json={"decision": "REJECT"}, headers=actors.recruiter.h).status_code == 422
    assert client.post(url, json={"decision": "REJECT", "reason": "Pas d'anglais"},
                       headers=actors.manager.h).status_code == 403
    body = ok(client.post(url, json={"decision": "REJECT", "reason": "Pas d'anglais"}, headers=actors.recruiter.h))
    assert body["status"] == "REJECTED"
    r = client.post(url, json={"decision": "SHORTLIST", "reason": "Erreur"}, headers=actors.recruiter.h)
    assert r.status_code == 409


def test_application_scopes(client, flow, actors):
    ctx = flow.application(account=True)
    app_id = ctx["app"]["id"]
    assert ok(client.get(f"{API}/applications", headers=ctx["candidate_actor"].h))["total"] == 1
    assert client.get(f"{API}/applications/{app_id}", headers=actors.internal.h).status_code == 404  # pas présélectionnée
    assert client.get(f"{API}/applications/{app_id}", headers=actors.manager2.h).status_code == 404
    ok(client.get(f"{API}/applications/{app_id}", headers=actors.manager.h))
    other = flow.candidate(email="x2@example.com", account=True)[1]
    assert client.get(f"{API}/applications/{app_id}", headers=other.h).status_code == 404


def test_forward_requires_submitted_evaluation(client, flow, actors):
    ctx = flow.interviewed()
    r = client.post(f"{API}/applications/{ctx['app']['id']}/forward-to-hr", json={}, headers=actors.recruiter.h)
    assert r.status_code == 422 and r.json()["error"]["code"] == "NO_SUBMITTED_EVALUATION"


def test_withdraw_and_cv_update(client, flow, actors):
    ctx = flow.application()
    new_cv = flow.upload_cv(ctx["candidate"]["id"], name="cv2.pdf")
    body = ok(client.patch(f"{API}/applications/{ctx['app']['id']}/cv", json={"cv_id": new_cv["id"]},
                           headers=actors.recruiter.h))
    assert body["cv_id"] == new_cv["id"]
    body = ok(client.post(f"{API}/applications/{ctx['app']['id']}/withdraw", json={"reason": "A accepté ailleurs"},
                          headers=actors.recruiter.h))
    assert body["status"] == "WITHDRAWN"


# --------------------------------------------------------------- matching
def test_match_assessments_are_history_and_never_change_status(client, flow, actors):
    ctx = flow.application()
    url = f"{API}/applications/{ctx['app']['id']}/match-assessments"
    a1 = ok(client.post(url, json={"score": 91.5, "scoring_version": "rag-v1",
                                   "explanation": {"passages": ["5 ans Power BI"]}}, headers=actors.recruiter.h), 201)
    assert len(a1["criteria_snapshot"]) == 3  # critères figés automatiquement
    ok(client.post(url, json={"score": 40, "scoring_version": "rag-v2"}, headers=actors.recruiter.h), 201)
    hist = ok(client.get(url, headers=actors.hr.h))
    assert [h["scoring_version"] for h in hist] == ["rag-v2", "rag-v1"]
    app = ok(client.get(f"{API}/applications/{ctx['app']['id']}", headers=actors.hr.h))
    assert app["status"] == "RECEIVED" and app["latest_match_score"] == 40
    assert client.post(url, json={"score": 150, "scoring_version": "x"}, headers=actors.recruiter.h).status_code == 422
    assert client.post(url, json={"score": 50, "scoring_version": "x"}, headers=actors.hr.h).status_code == 403


def test_match_ranking_advisory(client, flow, actors):
    posting = flow.posting()
    a = flow.application(posting=posting, email="a@example.com")
    b = flow.application(posting=posting, email="b@example.com")
    flow.application(posting=posting, email="c@example.com")
    for ctx, score in ((a, 55), (b, 88)):
        ok(client.post(f"{API}/applications/{ctx['app']['id']}/match-assessments",
                       json={"score": score, "scoring_version": "v1"}, headers=actors.recruiter.h), 201)
    ranking = ok(client.get(f"{API}/job-postings/{posting['id']}/match-ranking", headers=actors.recruiter.h))
    assert [i["score"] for i in ranking["items"]] == [88, 55, None]
    assert "jamais" in ranking["advisory_notice"]
    assert client.get(f"{API}/job-postings/{posting['id']}/match-ranking",
                      headers=actors.evaluator.h).status_code == 403
