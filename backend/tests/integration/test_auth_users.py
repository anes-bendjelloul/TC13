from app.core.enums import Role
from tests.conftest import PASSWORD
from tests.flow import API, ok


# ------------------------------------------------------------------ auth
def test_login_success_and_me(client, make_user):
    hr = make_user(Role.HR, email="drh@doxa-test.dz")
    body = ok(client.post(f"{API}/auth/login", json={"email": "DRH@doxa-test.dz", "password": PASSWORD}))
    assert body["token_type"] == "bearer" and body["access_token"]
    assert body["user"]["role"] == "HR"
    assert "password_hash" not in body["user"]
    me = ok(client.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {body['access_token']}"}))
    assert me["id"] == hr.id


def test_login_wrong_password_and_unknown_email_same_error(client, make_user):
    make_user(Role.HR, email="drh@doxa-test.dz")
    r1 = client.post(f"{API}/auth/login", json={"email": "drh@doxa-test.dz", "password": "nope"})
    r2 = client.post(f"{API}/auth/login", json={"email": "ghost@doxa-test.dz", "password": "nope"})
    assert r1.status_code == r2.status_code == 401
    assert r1.json()["error"]["code"] == r2.json()["error"]["code"] == "INVALID_CREDENTIALS"


def test_login_inactive_account_forbidden(client, make_user):
    make_user(Role.RECRUITER, active=False, email="off@doxa-test.dz")
    r = client.post(f"{API}/auth/login", json={"email": "off@doxa-test.dz", "password": PASSWORD})
    assert r.status_code == 403 and r.json()["error"]["code"] == "ACCOUNT_DISABLED"


def test_login_missing_fields_422(client):
    r = client.post(f"{API}/auth/login", json={"email": "x@doxa-test.dz"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "VALIDATION_ERROR"


def test_protected_route_requires_token(client):
    assert client.get(f"{API}/auth/me").status_code == 401
    r = client.get(f"{API}/auth/me", headers={"Authorization": "Bearer garbage"})
    assert r.status_code == 401 and r.json()["error"]["code"] == "UNAUTHORIZED"


def test_token_of_deactivated_user_is_rejected(client, actors):
    ok(client.patch(f"{API}/users/{actors.recruiter.id}", json={"is_active": False}, headers=actors.hr.h))
    r = client.get(f"{API}/auth/me", headers=actors.recruiter.h)
    assert r.status_code == 403 and r.json()["error"]["code"] == "ACCOUNT_DISABLED"


def test_change_password(client, make_user):
    u = make_user(Role.MANAGER, email="m@doxa-test.dz")
    r = client.post(f"{API}/auth/change-password", json={"current_password": "bad", "new_password": "NewPass123!"},
                    headers=u.h)
    assert r.status_code == 401
    r = client.post(f"{API}/auth/change-password",
                    json={"current_password": PASSWORD, "new_password": "NewPass123!"}, headers=u.h)
    assert r.status_code == 204
    ok(client.post(f"{API}/auth/login", json={"email": "m@doxa-test.dz", "password": "NewPass123!"}))


# ----------------------------------------------------------------- users
def test_hr_creates_user_email_lowercased_no_hash_exposed(client, actors):
    body = ok(client.post(f"{API}/users", json={"first_name": "Inès", "last_name": "R", "email": "Ines@Doxa-Test.DZ",
                                                "password": "Password123!", "role": "RECRUITER"}, headers=actors.hr.h), 201)
    assert body["email"] == "ines@doxa-test.dz"
    assert "password_hash" not in body and "password" not in body


def test_duplicate_email_409(client, actors):
    payload = {"first_name": "A", "last_name": "B", "email": "dup@doxa-test.dz", "password": "Password123!",
               "role": "MANAGER"}
    ok(client.post(f"{API}/users", json=payload, headers=actors.hr.h), 201)
    r = client.post(f"{API}/users", json=payload, headers=actors.hr.h)
    assert r.status_code == 409 and r.json()["error"]["code"] == "EMAIL_ALREADY_USED"


def test_invalid_role_and_short_password_422(client, actors):
    r = client.post(f"{API}/users", json={"first_name": "A", "last_name": "B", "email": "a@doxa-test.dz",
                                          "password": "short", "role": "ADMIN"}, headers=actors.hr.h)
    assert r.status_code == 422
    fields = {tuple(d["loc"])[-1] for d in r.json()["error"]["details"]}
    assert {"password", "role"} <= fields


def test_non_hr_cannot_create_users(client, actors):
    r = client.post(f"{API}/users", json={"first_name": "A", "last_name": "B", "email": "a@doxa-test.dz",
                                          "password": "Password123!", "role": "HR"}, headers=actors.manager.h)
    assert r.status_code == 403 and r.json()["error"]["code"] == "FORBIDDEN"


def test_list_users_filters_and_pagination(client, actors):
    body = ok(client.get(f"{API}/users", params={"role": "OPERATIONAL_EVALUATOR", "size": 2},
                         headers=actors.internal.h))
    assert body["total"] == 3 and len(body["items"]) == 2 and body["page"] == 1
    assert all(u["role"] == "OPERATIONAL_EVALUATOR" for u in body["items"])
    assert client.get(f"{API}/users", headers=actors.evaluator.h).status_code == 403
    assert client.get(f"{API}/users", params={"size": 500}, headers=actors.hr.h).status_code == 422


def test_get_user_self_or_hr_only(client, actors):
    ok(client.get(f"{API}/users/{actors.manager.id}", headers=actors.manager.h))
    assert client.get(f"{API}/users/{actors.hr.id}", headers=actors.manager.h).status_code == 404
    assert client.get(f"{API}/users/not-a-uuid", headers=actors.hr.h).status_code == 422


def test_hr_cannot_deactivate_self(client, actors):
    r = client.patch(f"{API}/users/{actors.hr.id}", json={"is_active": False}, headers=actors.hr.h)
    assert r.status_code == 422


def test_unknown_fields_rejected(client, actors):
    r = client.patch(f"{API}/users/{actors.manager.id}", json={"password_hash": "x"}, headers=actors.hr.h)
    assert r.status_code == 422


def test_reset_password(client, actors):
    r = client.post(f"{API}/users/{actors.manager.id}/reset-password", json={"new_password": "Another123!"},
                    headers=actors.hr.h)
    assert r.status_code == 204


# ------------------------------------------------------------ structures
def test_structures_crud_and_cycle_protection(client, actors):
    parent = ok(client.post(f"{API}/structures", json={"name": "Direction"}, headers=actors.hr.h), 201)
    child = ok(client.post(f"{API}/structures", json={"name": "Commercial", "parent_structure_id": parent["id"]},
                           headers=actors.hr.h), 201)
    r = client.patch(f"{API}/structures/{parent['id']}", json={"parent_structure_id": child["id"]},
                     headers=actors.hr.h)
    assert r.status_code == 422  # cycle
    listing = ok(client.get(f"{API}/structures", params={"parent_id": parent["id"]}, headers=actors.manager.h))
    assert [s["name"] for s in listing["items"]] == ["Commercial"]
    assert client.post(f"{API}/structures", json={"name": "X"}, headers=actors.manager.h).status_code == 403
    r = client.post(f"{API}/structures", json={"name": "X", "parent_structure_id":
                                               "00000000-0000-0000-0000-000000000000"}, headers=actors.hr.h)
    assert r.status_code == 422
    assert client.get(f"{API}/structures/00000000-0000-0000-0000-000000000000",
                      headers=actors.hr.h).status_code == 404


def test_health(client):
    assert ok(client.get("/health")) == {"status": "ok", "database": "ok"}
