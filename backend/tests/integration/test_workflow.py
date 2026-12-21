"""Parcours complet des 9 étapes du CDC, de la demande du manager à l'embauche."""

from sqlmodel import select

from app.db.models import AuditLog, Candidate, Employee, User
from tests.flow import API, ok


def _account_of_employee(session, employee):
    """Le compte est rattaché à l'employé via la fiche candidat, par l'email (pas de clé dans l'ERD)."""
    candidate = session.get(Candidate, employee.candidate_id)
    return session.exec(select(User).where(User.email == candidate.email.lower())).one()


def test_full_recruitment_workflow_hire(client, flow, actors, session):
    ctx = flow.evaluated(account=True)
    app_id = ctx["app"]["id"]
    hr, manager = actors.hr, actors.manager

    # Étape 9 : la DRH décide, le manager approuve
    decision = ok(client.post(f"{API}/applications/{app_id}/decisions",
                              json={"decision": "HIRE", "reason": "Meilleur dossier"}, headers=hr.h), 201)
    assert decision["is_final"] is False
    assert ok(client.get(f"{API}/applications/{app_id}", headers=hr.h))["status"] == "EVALUATED"

    final = ok(client.post(f"{API}/decisions/{decision['id']}/approve", headers=manager.h))
    assert final["is_final"] is True
    assert final["employee_id"]

    app = ok(client.get(f"{API}/applications/{app_id}", headers=hr.h))
    assert app["status"] == "HIRED"

    employee = session.get(Employee, final["employee_id"])
    user = _account_of_employee(session, employee)
    assert user.role == "EMPLOYEE"  # le compte candidat devient employé
    assert employee.job_title == ctx["posting"]["title"]
    assert employee.employee_number.startswith("EMP-")

    # Traçabilité : les actions importantes sont journalisées
    actions = set(session.exec(select(AuditLog.action)).all())
    for expected in ("recruitment_request.submitted", "recruitment_request.approved", "job_posting.ahp_set",
                     "job_posting.weights_validated", "job_posting.approved", "application.shortlisted",
                     "interview.scheduled", "evaluation.submitted", "criterion_scores.created",
                     "application.evaluated", "decision.recorded", "decision.finalized", "employee.created"):
        assert expected in actions, expected


def test_hire_without_candidate_account_creates_inactive_employee_user(client, flow, actors, session):
    ctx = flow.evaluated()
    d = ok(client.post(f"{API}/applications/{ctx['app']['id']}/decisions", json={"decision": "HIRE"},
                       headers=actors.hr.h), 201)
    final = ok(client.post(f"{API}/decisions/{d['id']}/approve", headers=actors.manager.h))
    employee = session.get(Employee, final["employee_id"])
    user = _account_of_employee(session, employee)
    assert user.role == "EMPLOYEE" and user.is_active is False
    assert user.email == ctx["candidate"]["email"]
