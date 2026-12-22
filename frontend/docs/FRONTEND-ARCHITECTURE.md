# DOXA Frontend Architecture (React + TypeScript)

## 1. Tech Stack

- **Framework**: React 19 + TypeScript 5 (strict mode)
- **Bundler**: Vite 6 with `/api` and `/health` dev proxy to `http://localhost:8000`
- **Routing**: React Router v7 (`ProtectedRoute`, `PublicOnlyRoute`, `RoleGuard`)
- **Server State**: TanStack Query v5 (`@tanstack/react-query`)
- **Styling**: Tailwind CSS v4 + CSS custom properties (`src/styles/tokens.css`)
- **Icons**: `lucide-react`

## 2. Directory Structure

```text
src/
├── config/          # Typed runtime env (VITE_API_BASE_URL)
├── styles/          # Design tokens (tokens.css) and global Tailwind entry (index.css)
├── types/           # Enums, API pagination/error envelopes, auth & domain DTOs
├── lib/
│   ├── api/         # Fetch-based apiClient (Bearer auth, 204, ApiError normalization) & endpoints
│   ├── auth/        # tokenStorage (session/local) & RBAC permission helpers
│   └── query/       # TanStack QueryClient configuration
├── context/         # AuthContext (session hydration via /api/v1/auth/me)
├── components/
│   ├── layout/      # AppShell (role-filtered sidebar + sign out)
│   └── routing/     # Route guards (ProtectedRoute, PublicOnlyRoute, RoleGuard)
├── features/        # Feature-sliced modules aligned to the 9 DOXA workflow steps
│   ├── auth/        # LoginPage (Figma 01.1–01.3) & validation
│   ├── dashboard/   # Role-aware overview
│   └── common/      # Shared placeholders for upcoming modules
└── routes/          # Central route table with role-based access control
```

## 3. Mapping to Backend Roles & 9-Step Workflow

| Route | Allowed Roles | Workflow Scope |
|---|---|---|
| `/login` | Public only | `POST /api/v1/auth/login` |
| `/dashboard` | `MANAGER`, `HR`, `RECRUITER` | Role overview |
| `/requests` | `MANAGER`, `HR`, `RECRUITER` | Steps 1–2: Recruitment requests & HR review |
| `/postings` | `MANAGER`, `HR`, `RECRUITER` | Steps 3–4: Job postings, criteria & AHP |
| `/candidates` | `HR`, `RECRUITER` | Steps 5–6: Candidates, CVs, screening, AI match |
| `/interviews` | `HR`, `RECRUITER`, `INTERNAL_EVALUATOR`, `OPERATIONAL_EVALUATOR` | Steps 7–8: Scheduling & evaluations |
| `/decisions` | `MANAGER`, `HR`, `RECRUITER` | Step 9: Synthesis & dual-approved decisions |
| `/admin` | `HR` | Users, structures, employees, audit logs |
| `/portal` | `CANDIDATE`, `EMPLOYEE` | Candidate self-service |
