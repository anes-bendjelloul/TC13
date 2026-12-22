from fastapi import APIRouter

from app.modules.applications.router import router as applications
from app.modules.audit.router import router as audit
from app.modules.auth.router import router as auth
from app.modules.candidates.router import router as candidates
from app.modules.decisions.router import router as decisions
from app.modules.documents.router import router as documents
from app.modules.employees.router import router as employees
from app.modules.evaluations.router import router as evaluations
from app.modules.interviews.router import router as interviews
from app.modules.job_postings.router import router as job_postings
from app.modules.matching.router import router as matching
from app.modules.notifications.router import router as notifications
from app.modules.recruitment_requests.router import router as recruitment_requests
from app.modules.structures.router import router as structures
from app.modules.users.router import router as users

api_router = APIRouter()
for r in (auth, users, structures, recruitment_requests, job_postings, candidates, documents, applications,
          matching, interviews, evaluations, decisions, employees, notifications, audit):
    api_router.include_router(r)
