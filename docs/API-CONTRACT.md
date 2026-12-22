# TC-13 — Contrat API Backend

| Élément | Valeur |
|---|---|
| Statut | **🟡 PROPOSÉ** — aucun endpoint n'est figé tant qu'il n'a pas été validé avec le **Frontend** et l'**équipe Agentic AI** |
| Version du contrat | 0.4 (revue finale de la Phase 0) |
| Version d'API | `v1` |
| Lecteurs | Développeurs Backend, Frontend et Agentic AI |
| Documents liés | [PRD](../PRD.md) · [ERD](architecture/ERD.md) · [Architecture](architecture/BACKEND-ARCHITECTURE.md) · [Décisions](ARCHITECTURE-DECISIONS.md) · [Roadmap](ROADMAP.md) |

Ce document est la **source de vérité** pour : les endpoints, les formats de requête/réponse, les permissions par rôle et le format des erreurs. Les noms de champs et de statuts sont ceux de l'[ERD](architecture/ERD.md#6-statuts-et-transitions).

> **Source de vérité finale** : une fois implémentés, les schémas exacts sont ceux publiés par FastAPI dans `/openapi.json` et `/docs`. Ce document sert à **se mettre d'accord avant** d'implémenter. Toute divergence découverte pendant l'implémentation est corrigée ici.

**Comment lire ce document (Frontend / IA)** : §1 à §3 donnent les règles communes (URL, dates, authentification, pagination) ; §4 dit qui a le droit de faire quoi ; §5 liste les endpoints par étape du processus, avec des exemples ; §6 décrit les erreurs ; §8 liste ce que nous devons décider ensemble.

Statut de chaque groupe d'endpoints : **Proposé** → **Validé Frontend/IA** → **Implémenté** (phase X).

---

## 1. Conventions

| Sujet | Règle |
|---|---|
| URL de base (local) | `http://localhost:8000/api/v1` |
| Versionnement | Préfixe `/api/v1`. Un changement incompatible crée `/api/v2` ; les ajouts compatibles (nouveau champ optionnel) restent en v1 |
| Format | JSON (`application/json`) ; `multipart/form-data` pour l'upload de documents |
| Nommage des URL | ressources au pluriel, en `kebab-case` : `/recruitment-requests` |
| Nommage des champs JSON | `snake_case` (identique à la base et à Python) |
| Identifiants | UUID v4 sous forme de chaîne |
| Dates | ISO 8601 avec fuseau, renvoyées en UTC : `2027-01-15T09:00:00Z` |
| Actions métier | Endpoints explicites `POST /ressource/{id}/action` (ex. `/submit`, `/approve`) plutôt qu'un `PATCH status` libre |
| Mise à jour partielle | `PATCH` avec uniquement les champs modifiables |
| Suppression | Pas de suppression physique des données métier : actions `/cancel` |
| Champs jamais renvoyés | `password_hash`, `token_hash`, token d'invitation brut, `storage_key`, secrets |
| Identité | Toujours déduite du JWT ; le client n'envoie jamais `user_id`, `author_id`, `actor_id` pour prouver son identité |
| Origine du client | En-tête optionnel `X-Client-Source` avec la valeur `web` ou `ai_assistant` (🟡 A8, utilisé pour l'audit) |

### Codes HTTP utilisés

| Code | Usage |
|---|---|
| 200 | Lecture ou action réussie |
| 201 | Création réussie (corps = ressource créée) |
| 204 | Action réussie sans corps |
| 400 | Requête mal formée (rare ; la validation renvoie 422) |
| 401 | Non authentifié, token invalide ou expiré |
| 403 | Authentifié mais rôle insuffisant |
| 404 | Ressource inexistante **ou** non accessible à cet utilisateur |
| 409 | Conflit d'état : transition interdite, doublon, créneau déjà pris |
| 413 | Fichier trop volumineux |
| 415 | Type de fichier non autorisé |
| 422 | Validation des données ou règle métier violée |
| 500 | Erreur interne (sans détail technique) |

---

## 2. Authentification

- `POST /auth/login` renvoie un jeton d'accès JWT.
- Toutes les routes, sauf mention **Public**, exigent `Authorization: Bearer <access_token>`.
- Durée de validité du jeton et besoin d'un refresh token : à décider ensemble (A3, [ADR-005](ARCHITECTURE-DECISIONS.md#adr-005--jwt-rbac-et-contrôle-par-ressource)). Les exemples ci-dessous utilisent 3600 secondes à titre d'illustration.

**Requête**

```http
POST /api/v1/auth/login
Content-Type: application/json

{
  "email": "manager@doxa.test",
  "password": "MotDePasse!2027"
}
```

**Réponse 200**

```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer",
  "expires_in": 3600
}
```

**Réponse 401**

```json
{
  "error": {
    "code": "INVALID_CREDENTIALS",
    "message": "Email ou mot de passe incorrect.",
    "details": null
  }
}
```

> Le message est identique que l'email existe ou non (ne pas révéler les comptes existants).

`GET /auth/me` — **Réponse 200**

```json
{
  "id": "3b0b1a8e-6f0e-4a8f-9a7f-1f2c3d4e5f60",
  "email": "manager@doxa.test",
  "first_name": "Amina",
  "last_name": "Benali",
  "roles": ["MANAGER"],
  "is_active": true,
  "candidate_id": null
}
```

---

## 3. Pagination, tri, filtres

Toutes les listes sont paginées.

| Paramètre | Défaut | Règle |
|---|---|---|
| `page` | 1 | ≥ 1 |
| `page_size` | 20 | 1 à 100 |
| `sort` | selon la ressource (souvent `-created_at`) | champ autorisé, `-` = décroissant |
| `q` | — | recherche texte simple quand précisé |
| filtres | — | ex. `status=submitted`, `job_posting_id=…` |

**Réponse paginée**

```json
{
  "items": [ { "id": "…" } ],
  "total": 42,
  "page": 1,
  "page_size": 20
}
```

---

## 4. Rôles et permissions

Codes de rôle : `MANAGER`, `HR` (DRH), `RECRUITER`, `EVALUATION_COORDINATOR`, `EVALUATOR`, `CANDIDATE`. **Un seul rôle par utilisateur** ([ADR-018](ARCHITECTURE-DECISIONS.md#adr-018--un-seul-rôle-par-utilisateur)) : le JWT porte ce rôle unique.

Légende : ✅ autorisé · 🔸 autorisé avec restriction sur la ressource · — interdit.

| Domaine / action | MANAGER | HR | RECRUITER | COORD. | EVALUATOR | CANDIDATE |
|---|---|---|---|---|---|---|
| Créer / modifier / soumettre une demande | 🔸 ses demandes | — | — | — | — | — |
| Lire les demandes | 🔸 les siennes | ✅ | ✅ approuvées | — | — | — |
| Demander précision / approuver / refuser une demande | — | ✅ | — | — | — | — |
| Créer offre, versions, exigences, stratégie | — | — | ✅ | — | — | — |
| Valider profil et stratégie | — | ✅ | — | — | — | — |
| Lire offres et versions | 🔸 de ses demandes | ✅ | ✅ | ✅ | 🔸 entretiens affectés | — |
| Lire candidats, candidatures, documents | 🔸 ses demandes, après présélection (❓ Q16) | ✅ | ✅ | ✅ | 🔸 entretiens affectés | 🔸 les siens (sans documents internes) |
| Présélectionner / écarter | — | — | ✅ | — | — | — |
| Inviter / révoquer une invitation | — | — | ✅ | — | — | — |
| Déclarer ses disponibilités | — | — | — | — | ✅ | — |
| Créer entretien, affecter évaluateurs, générer créneaux | — | — | — | ✅ | — | — |
| Choisir un créneau, demander un report | — | — | — | — | — | 🔸 ses entretiens |
| Traiter une demande de report | — | — | — | ✅ | — | — |
| Préparer la grille de critères | 🔸 manager de la demande | ❓ Q26 | ❓ Q26 | — | — | — |
| Remplir / soumettre une évaluation | — | — | — | — | 🔸 entretiens affectés | — |
| Lire les évaluations | 🔸 ses demandes | ✅ | ✅ | ✅ | 🔸 la sienne | — |
| Préparer et soumettre une décision | — | — | ✅ | — | — | — |
| Approuver une décision | 🔸 manager de la demande | ✅ | — | — | — | — |
| Lire ses notifications | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| Lire l'audit | — | ✅ | — | — | — | — |
| Gérer les utilisateurs et rôles | — | 🟡 ❓ Q1 | — | — | — | — |

---

## 5. Endpoints par module

Pour chaque module : méthode, chemin, rôle(s), phase d'implémentation prévue. Tous les chemins sont relatifs à `/api/v1`.

### 5.1 Système — Phase 1

| Méthode | Chemin | Accès | Description |
|---|---|---|---|
| GET | `/` (hors `/api/v1`) | Public | Message d'accueil |
| GET | `/health` (hors `/api/v1`) | Public | `{"status": "ok"}` ; Phase 2 : ajoute l'état de la base |

### 5.2 Auth et utilisateurs — Phase 3

Modules backend : `auth`, `users`.

| Méthode | Chemin | Accès | Description |
|---|---|---|---|
| POST | `/auth/login` | Public | Connexion, renvoie un JWT |
| GET | `/auth/me` | Authentifié | Profil + rôles de l'utilisateur courant |
| GET | `/roles` | HR / ADMIN 🟡 | Liste des rôles |
| GET | `/users` | HR / ADMIN 🟡 | Liste paginée (`role`, `is_active`, `q`) |
| POST | `/users` | HR / ADMIN 🟡 | Créer un compte interne |
| GET | `/users/{user_id}` | HR / ADMIN 🟡 | Détail |
| PATCH | `/users/{user_id}` | HR / ADMIN 🟡 | Modifier nom, `is_active` |
| PUT | `/users/{user_id}/roles` | HR / ADMIN 🟡 | Remplacer les rôles (`{"roles": ["EVALUATOR"]}`) |

### 5.3 Demandes de recrutement (étapes 1–2) — Phase 4

Module backend : `recruitment`.

| Méthode | Chemin | Accès | Description |
|---|---|---|---|
| POST | `/recruitment-requests` | MANAGER | Créer en `draft` |
| GET | `/recruitment-requests` | MANAGER (siennes), HR, RECRUITER | Liste (`status`, `department`, `q`) |
| GET | `/recruitment-requests/{id}` | idem | Détail avec compétences |
| PATCH | `/recruitment-requests/{id}` | MANAGER auteur | Si `draft` ou `needs_clarification` ; `locations` remplace la liste complète des lieux |
| PUT | `/recruitment-requests/{id}/skills` | MANAGER auteur | Remplacer les compétences attendues |
| POST | `/recruitment-requests/{id}/submit` | MANAGER auteur | `draft`/`needs_clarification` → `submitted` (`comment` obligatoire si réponse à une clarification) |
| POST | `/recruitment-requests/{id}/request-clarification` | HR | `submitted` → `needs_clarification` (`comment` obligatoire) |
| POST | `/recruitment-requests/{id}/approve` | HR | `submitted` → `approved` |
| POST | `/recruitment-requests/{id}/reject` | HR | `submitted` → `rejected` (`comment` obligatoire) |
| POST | `/recruitment-requests/{id}/cancel` | MANAGER auteur | `draft`/`needs_clarification` → `cancelled` |
| GET | `/recruitment-requests/{id}/reviews` | MANAGER auteur, HR | Historique des échanges |

**Exemple — création**

```http
POST /api/v1/recruitment-requests
Authorization: Bearer <token MANAGER>

{
  "title": "Développeur Backend Python",
  "department": "Direction des Systèmes d'Information",
  "locations": [
    { "location": "Oran", "positions_count": 2 },
    { "location": "Tlemcen", "positions_count": 1 }
  ],
  "reason": "Renforcement de l'équipe plateforme",
  "missions": "Concevoir et maintenir les API internes.",
  "skills": [
    { "skill_id": "9a1e…", "requirement_level": "mandatory" },
    { "skill_id": "4c2b…", "requirement_level": "trainable", "notes": "Docker" }
  ]
}
```

`locations` : au moins un lieu pour soumettre ; un lieu n'apparaît qu'une fois par demande ; `positions_count` ≥ 1 par lieu.

**Réponse 201** — `positions_count` est **calculé** (somme des lieux) et en lecture seule.

```json
{
  "id": "b5f3c0d2-…",
  "manager_id": "3b0b1a8e-…",
  "title": "Développeur Backend Python",
  "department": "Direction des Systèmes d'Information",
  "locations": [
    { "id": "l1…", "location": "Oran", "positions_count": 2 },
    { "id": "l2…", "location": "Tlemcen", "positions_count": 1 }
  ],
  "positions_count": 3,
  "reason": "Renforcement de l'équipe plateforme",
  "missions": "Concevoir et maintenir les API internes.",
  "status": "draft",
  "skills": [
    { "skill_id": "9a1e…", "skill_name": "Python", "requirement_level": "mandatory", "notes": null },
    { "skill_id": "4c2b…", "skill_name": "Conteneurisation", "requirement_level": "trainable", "notes": "Docker" }
  ],
  "submitted_at": null,
  "decided_at": null,
  "created_at": "2027-01-10T08:30:00Z",
  "updated_at": "2027-01-10T08:30:00Z"
}
```

**Exemple — demande de précision (HR)**

```http
POST /api/v1/recruitment-requests/b5f3c0d2-…/request-clarification

{ "comment": "Merci de préciser le niveau d'expérience attendu." }
```

**Réponse 409 — transition interdite**

```json
{
  "error": {
    "code": "INVALID_STATUS_TRANSITION",
    "message": "La demande doit être au statut 'submitted' pour cette action.",
    "details": { "current_status": "approved", "action": "request_clarification" }
  }
}
```

### 5.4 Offres, profils, stratégies (étapes 3–4) — Phase 4

Module backend : `job_postings` (le référentiel `/skills` appartient au module `recruitment`).

| Méthode | Chemin | Accès | Description |
|---|---|---|---|
| GET | `/skills` | Authentifié interne | Référentiel (`q`) |
| POST | `/skills` | RECRUITER, HR, MANAGER | Ajouter une compétence |
| POST | `/job-postings` | RECRUITER | Créer depuis une demande `approved` (`recruitment_request_id`) ; crée la version 1 en `draft` |
| GET | `/job-postings` | internes selon §4 | Liste (`status`, `q`) |
| GET | `/job-postings/{id}` | idem | Détail + version courante |
| POST | `/job-postings/{id}/versions` | RECRUITER | Nouvelle version (copie de la dernière) |
| GET | `/job-postings/{id}/versions` | idem | Historique des versions |
| GET | `/job-posting-versions/{version_id}` | idem | Détail avec exigences |
| PATCH | `/job-posting-versions/{version_id}` | RECRUITER | Si `draft`/`changes_requested` |
| PUT | `/job-posting-versions/{version_id}/requirements` | RECRUITER | Remplacer les exigences |
| POST | `/job-posting-versions/{version_id}/submit` | RECRUITER | → `pending_validation` |
| POST | `/job-posting-versions/{version_id}/approve` | HR | → `approved` (précédente → `superseded`) |
| POST | `/job-posting-versions/{version_id}/request-changes` | HR | → `changes_requested` (`comment`) |
| POST | `/job-postings/{id}/search-strategies` | RECRUITER | Créer en `draft` avec canaux |
| GET | `/job-postings/{id}/search-strategies` | idem | Historique |
| PATCH | `/search-strategies/{id}` | RECRUITER | Si `draft`/`needs_revision` |
| POST | `/search-strategies/{id}/propose` | RECRUITER | → `proposed` |
| POST | `/search-strategies/{id}/approve` | HR | → `approved` |
| POST | `/search-strategies/{id}/request-revision` | HR | → `needs_revision` (`comment`) |
| POST | `/search-strategies/{id}/reject` | HR | → `rejected` (`comment`) |
| POST | `/job-postings/{id}/close` | RECRUITER, HR | → `closed` (hors finalisation de décision) |

**Exemple — exigences d'une version**

```http
PUT /api/v1/job-posting-versions/7d2e…/requirements

{
  "requirements": [
    { "skill_id": "9a1e…", "requirement_type": "mandatory", "description": "3 ans d'expérience" },
    { "skill_id": "4c2b…", "requirement_type": "trainable" },
    { "skill_id": "1f8d…", "requirement_type": "optional" }
  ]
}
```

### 5.5 Candidats, candidatures, documents (étapes 5–6) — Phase 5

Modules backend : `candidates`, `applications`, `documents`.

| Méthode | Chemin | Accès | Description |
|---|---|---|---|
| POST | `/candidates` | RECRUITER | Créer un profil (ou via script d'import) |
| GET | `/candidates` | RECRUITER, HR, COORD. | Liste (`q` nom/email) |
| GET | `/candidates/{id}` | selon §4 | Détail + candidatures |
| PATCH | `/candidates/{id}` | RECRUITER | Coordonnées |
| POST | `/applications` | RECRUITER | Associer un candidat à une offre (`candidate_id`, `job_posting_id`, `applied_at`) |
| GET | `/applications` | selon §4 | Liste (`job_posting_id`, `status`, `q`, `skill_id`) |
| GET | `/applications/{id}` | selon §4 | Détail + documents + entretiens |
| POST | `/applications/{id}/start-review` | RECRUITER | `received` → `under_review` |
| POST | `/applications/{id}/screening` | RECRUITER | Présélection : `{"decision": "preselected"}` ou `{"decision": "rejected", "reason": "…"}` |
| POST | `/candidates/{id}/documents` | RECRUITER | Upload `multipart` (`file`, `document_type`, `application_id?`) |
| GET | `/candidates/{id}/documents` | selon §4 | Métadonnées |
| GET | `/documents/{id}` | selon §4 | Métadonnées |
| GET | `/documents/{id}/download` | selon §4 | Flux du fichier après contrôle d'accès |

**Exemple — présélection refusée sans motif → 422**

```json
{
  "error": {
    "code": "SCREENING_REASON_REQUIRED",
    "message": "Un motif est obligatoire pour écarter une candidature.",
    "details": [ { "field": "reason", "issue": "required" } ]
  }
}
```

### 5.6 Invitations et espace candidat — Phase 5

Module backend : `candidates` — création et révocation des invitations, **vérification et acceptation du token**, création du compte `CANDIDATE` (via le service `users`), espace candidat. Le module `auth` ne gère que `/auth/login` et `/auth/me`.

Email : l'invitation est le **seul email** envoyé au MVP. Les étapes suivantes (créneaux proposés, confirmation, report) sont signalées au candidat par notifications in-app.

| Méthode | Chemin | Accès | Description |
|---|---|---|---|
| POST | `/candidates/{id}/invitations` | RECRUITER | Créer et envoyer (`triggering_application_id?`) ; révoque l'invitation active précédente |
| GET | `/candidates/{id}/invitations` | RECRUITER | Historique (état dérivé) |
| POST | `/candidate-invitations/{id}/revoke` | RECRUITER | Révoquer |
| POST | `/candidate-invitations/verify` | **Public** | `{"token": "…"}` → `{ "valid": true, "email": "c***@mail.com", "first_name": "…" }` |
| POST | `/candidate-invitations/accept` | **Public** | `{"token": "…", "password": "…"}` → crée le compte, renvoie un JWT |
| GET | `/candidate/me` | CANDIDATE | Profil candidat |
| GET | `/candidate/me/applications` | CANDIDATE | Ses candidatures (statut simplifié) |
| GET | `/candidate/me/interviews` | CANDIDATE | Ses entretiens |
| GET | `/candidate/me/interviews/{interview_id}/slots` | CANDIDATE | Créneaux `proposed` non expirés |

Le token passe dans le **corps** d'une requête POST, pas dans l'URL de l'API (évite qu'il apparaisse dans les logs d'accès). Le lien email pointe vers le Frontend, qui appelle ces endpoints.

**Réponses d'erreur de l'acceptation** : `409 INVITATION_ALREADY_USED`, `409 INVITATION_EXPIRED`, `409 INVITATION_REVOKED`, `404 INVITATION_NOT_FOUND`, `409 ACCOUNT_ALREADY_EXISTS`.

### 5.7 Disponibilités et entretiens (étape 7) — Phase 6

Module backend : `interviews`.

| Méthode | Chemin | Accès | Description |
|---|---|---|---|
| POST | `/availability-slots` | EVALUATOR | Déclarer une plage |
| GET | `/availability-slots/me` | EVALUATOR | Ses plages (`from`, `to`) |
| POST | `/availability-slots/{id}/cancel` | EVALUATOR propriétaire | Annuler (refusé si un entretien confirmé l'utilise ❓) |
| GET | `/users/{user_id}/availability-slots` | COORD. | Plages d'un évaluateur |
| POST | `/applications/{id}/interviews` | COORD. | Créer un entretien `draft` |
| GET | `/interviews` | COORD., EVALUATOR (affectés) | Liste (`status`, `application_id`, `evaluator_id`, `from`, `to`) |
| GET | `/interviews/{id}` | selon §4 | Détail + évaluateurs + créneau confirmé |
| PATCH | `/interviews/{id}` | COORD. | Type, durée, fenêtre, lieu (si non `scheduled`) |
| PUT | `/interviews/{id}/evaluators` | COORD. | Remplacer la liste (`{"evaluator_ids": [...]}`) |
| POST | `/interviews/{id}/generate-slots` | COORD. | Calculer et proposer des créneaux (`max_slots`, `time_request_id?`) : disponibilités de chaque évaluateur affecté, sans chevauchement avec un entretien confirmé d'un évaluateur ou du candidat |
| GET | `/interviews/{id}/slots` | COORD., CANDIDATE concerné | Créneaux |
| POST | `/interviews/{id}/select-slot` | CANDIDATE concerné | `{"slot_id": "…"}` — transactionnel ; revérifie les conflits du candidat et des évaluateurs |
| POST | `/interviews/{id}/time-requests` | CANDIDATE concerné | Aucun créneau ne convient / report, avec plages préférées |
| GET | `/interview-time-requests` | COORD. | File des demandes (`status=pending`) |
| POST | `/interview-time-requests/{id}/accept` | COORD. | → `accepted` (puis génération de créneaux → `fulfilled`) |
| POST | `/interview-time-requests/{id}/reject` | COORD. | → `rejected` (`comment`) |
| POST | `/interviews/{id}/reschedule` | COORD. | Report initié par le coordinateur → `needs_rescheduling` |
| POST | `/interviews/{id}/complete` | COORD., EVALUATOR affecté | → `completed` |
| POST | `/interviews/{id}/cancel` | COORD. | → `cancelled` |

**Exemple — génération de créneaux**

```http
POST /api/v1/interviews/aa11…/generate-slots

{ "max_slots": 4, "slot_validity_hours": 48 }
```

**Réponse 200**

```json
{
  "interview_id": "aa11…",
  "status": "awaiting_candidate",
  "slots": [
    { "id": "s1…", "starts_at": "2027-02-03T09:00:00Z", "ends_at": "2027-02-03T10:00:00Z", "status": "proposed", "expires_at": "2027-02-01T09:00:00Z" },
    { "id": "s2…", "starts_at": "2027-02-04T13:00:00Z", "ends_at": "2027-02-04T14:00:00Z", "status": "proposed", "expires_at": "2027-02-01T09:00:00Z" }
  ]
}
```

Si aucune intersection : `422 NO_COMMON_AVAILABILITY` avec `details.evaluators_without_availability`.

**Exemple — sélection d'un créneau déjà pris**

```json
{
  "error": {
    "code": "SLOT_NO_LONGER_AVAILABLE",
    "message": "Ce créneau n'est plus disponible. Merci d'en choisir un autre.",
    "details": { "slot_id": "s1…", "reason": "evaluator_conflict" }
  }
}
```

Valeurs possibles de `details.reason` : `expired` (créneau expiré), `already_selected` (un autre créneau de l'entretien est déjà confirmé), `evaluator_conflict` (un évaluateur affecté a un entretien confirmé qui chevauche), `candidate_conflict` (le candidat a déjà un entretien confirmé qui chevauche, pour n'importe laquelle de ses candidatures), `availability_removed` (une disponibilité a été annulée).

Notifications in-app envoyées au candidat : créneaux proposés, entretien confirmé, entretien à replanifier. Aucun email au MVP.

**Exemple — demande de report**

```http
POST /api/v1/interviews/aa11…/time-requests

{
  "request_type": "no_suitable_slot",
  "reason": "Indisponible la semaine proposée",
  "preferred_slots": [
    { "starts_at": "2027-02-10T08:00:00Z", "ends_at": "2027-02-10T12:00:00Z" },
    { "starts_at": "2027-02-11T13:00:00Z", "ends_at": "2027-02-11T17:00:00Z" }
  ]
}
```

### 5.8 Évaluations (étape 8) — Phase 7

Module backend : `evaluations`.

| Méthode | Chemin | Accès | Description |
|---|---|---|---|
| GET | `/job-posting-versions/{version_id}/evaluation-criteria` | internes selon §4 | Grille |
| PUT | `/job-posting-versions/{version_id}/evaluation-criteria` | MANAGER auteur de la demande (autres rôles : ❓ Q26) | Préparer ou remplacer la grille (refusé si une évaluation soumise l'utilise) |
| POST | `/interviews/{id}/evaluations` | EVALUATOR affecté | Créer son évaluation `draft` |
| GET | `/interviews/{id}/evaluations` | selon §4 | Évaluations de l'entretien |
| GET | `/evaluations/{id}` | selon §4 | Détail avec notes |
| PATCH | `/evaluations/{id}` | EVALUATOR auteur | Notes, commentaires (si `draft`) |
| POST | `/evaluations/{id}/submit` | EVALUATOR auteur | → `submitted` (toutes les notes requises) |
| GET | `/applications/{id}/evaluation-summary` | RECRUITER, HR, MANAGER 🔸 | Moyennes par critère, score pondéré, recommandations |
| GET | `/job-postings/{id}/evaluation-comparison` | RECRUITER, HR, MANAGER 🔸 | Comparaison des candidatures évaluées |

**Exemple — mise à jour d'une évaluation**

```http
PATCH /api/v1/evaluations/e9…

{
  "scores": [
    { "criterion_id": "c1…", "score": 4, "comment": "Bonne maîtrise de FastAPI" },
    { "criterion_id": "c2…", "score": 3 }
  ],
  "recommendation": "recommended",
  "comments": "Profil solide, à confirmer sur l'architecture."
}
```

### 5.9 Décisions (étape 9) — Phase 7

Module backend : `decisions`.

| Méthode | Chemin | Accès | Description |
|---|---|---|---|
| POST | `/job-postings/{id}/decisions` | RECRUITER | Créer une décision `draft` |
| GET | `/job-postings/{id}/decisions` | RECRUITER, HR, MANAGER 🔸 | Historique |
| GET | `/decisions/{id}` | idem | Détail + sélections + approbations |
| PATCH | `/decisions/{id}` | RECRUITER | `outcome`, `summary`, `reason`, `selections` (si `draft`) |
| POST | `/decisions/{id}/submit` | RECRUITER | → `pending_approvals` ; ouvre un nouveau tour (`approval_round` + 1) avec exactement une approbation HR et une approbation MANAGER `pending` |
| POST | `/decisions/{id}/approvals` | HR, ou MANAGER **auteur de la demande** | `{"status": "approved" | "rejected" | "revision_requested", "comment": "…"}` pour le tour en cours. `revision_requested` ramène la décision en `draft` ; après correction, la resoumission redemande **les deux** approbations |
| POST | `/decisions/{id}/cancel` | RECRUITER | Si `draft` |

**Exemple — décision avec deux candidats retenus** (pas de suppléants au MVP)

```http
POST /api/v1/job-postings/jp1…/decisions

{
  "outcome": "candidates_selected",
  "summary": "Deux profils se distinguent nettement sur les critères techniques.",
  "selections": [
    { "application_id": "ap1…", "comment": "Meilleur score technique" },
    { "application_id": "ap2…" }
  ]
}
```

**Exemple — aucun candidat retenu**

```json
{
  "outcome": "no_candidate_selected",
  "summary": "Aucun profil ne satisfait les compétences indispensables.",
  "reason": "Relancer la recherche avec une stratégie élargie.",
  "selections": []
}
```

**Réponse après la première approbation (HR)**

```json
{
  "id": "d1…",
  "status": "pending_approvals",
  "approval_round": 1,
  "approvals": [
    { "required_role": "HR", "approval_round": 1, "status": "approved", "approver_id": "u-hr…", "decided_at": "2027-03-01T10:00:00Z" },
    { "required_role": "MANAGER", "approval_round": 1, "status": "pending", "approver_id": null, "decided_at": null }
  ],
  "finalized_at": null
}
```

### 5.10 Notifications — Phase 6

Module backend : `notifications`. ✅ **Implémenté le 2026-12-22** (`backend/app/modules/notifications/`, tests `backend/tests/integration/test_notifications.py`) ; reste 🟡 à valider par le Frontend et l'IA.

Réponse d'une notification : `id`, `event_type`, `title`, `message`, `related_entity_type`, `related_entity_id`, `read_at`, `created_at`. `POST /notifications/me/read-all` renvoie `{"updated": n}`. Une notification d'un autre utilisateur renvoie **404**.

Événements émis (destinataires) : `recruitment_request.submitted` (DRH) · `recruitment_request.approved` / `.rejected` / `.clarification_requested` (manager) · `job_posting.submitted` (DRH) · `job_posting.approved` / `.changes_requested` (recruteur) · `application.forwarded_to_hr` (DRH) · `interview.proposed` / `.confirmed` / `.cancelled` (candidat + évaluateurs affectés) · `interview.evaluator_assigned` / `.evaluator_removed` (évaluateur) · `interview.reschedule_requested` (coordinateurs) · `decision.approval_requested` (manager) · `decision.finalized` (DRH + recruteur). L'auteur d'une action n'est jamais notifié de sa propre action.

| Méthode | Chemin | Accès | Description |
|---|---|---|---|
| GET | `/notifications/me` | Authentifié | Liste paginée (`unread_only`) |
| GET | `/notifications/me/unread-count` | Authentifié | `{"count": 3}` |
| PATCH | `/notifications/{id}/read` | Destinataire | Marquer comme lue |
| POST | `/notifications/me/read-all` | Authentifié | Tout marquer comme lu |

### 5.11 Audit — Phase 8

Module backend : `audit` (🟡 ADR-017).

| Méthode | Chemin | Accès | Description |
|---|---|---|---|
| GET | `/audit-logs` | HR | Filtres `entity_type`, `entity_id`, `actor_user_id`, `action`, `from`, `to` |

---

## 6. Format des erreurs

Toutes les erreurs ([ADR-014](ARCHITECTURE-DECISIONS.md#adr-014--format-derreur-et-pagination)) :

```json
{
  "error": {
    "code": "CODE_STABLE_EN_MAJUSCULES",
    "message": "Message lisible en français.",
    "details": null
  }
}
```

- `code` : stable, utilisé par le Frontend/IA pour la logique et la traduction.
- `message` : pour l'humain ; peut évoluer.
- `details` : objet ou liste ; pour la validation, liste `{ "field", "issue", "message" }`.

**Erreur de validation 422**

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Certaines données sont invalides.",
    "details": [
      { "field": "locations[0].positions_count", "issue": "greater_than_equal", "message": "Doit être supérieur ou égal à 1." },
      { "field": "title", "issue": "missing", "message": "Champ obligatoire." }
    ]
  }
}
```

### Catalogue initial des codes

| Code | HTTP |
|---|---|
| `VALIDATION_ERROR` | 422 |
| `UNAUTHENTICATED`, `TOKEN_EXPIRED`, `INVALID_CREDENTIALS` | 401 |
| `FORBIDDEN` | 403 |
| `<RESOURCE>_NOT_FOUND` (ex. `APPLICATION_NOT_FOUND`) | 404 |
| `INVALID_STATUS_TRANSITION` | 409 |
| `DUPLICATE_APPLICATION`, `CANDIDATE_EMAIL_ALREADY_EXISTS`, `ACCOUNT_ALREADY_EXISTS` | 409 |
| `INVITATION_EXPIRED`, `INVITATION_ALREADY_USED`, `INVITATION_REVOKED` | 409 |
| `SLOT_NO_LONGER_AVAILABLE`, `SLOT_EXPIRED` | 409 |
| `NO_COMMON_AVAILABILITY` | 422 |
| `SCREENING_REASON_REQUIRED`, `COMMENT_REQUIRED`, `INCOMPLETE_EVALUATION` | 422 |
| `EVALUATOR_NOT_ASSIGNED` | 403 |
| `TOO_MANY_SELECTIONS` (plus de candidats retenus que de postes, tous lieux confondus) | 422 |
| `LOCATION_REQUIRED` (soumission d'une demande sans lieu) | 422 |
| `FILE_TOO_LARGE` | 413 |
| `UNSUPPORTED_FILE_TYPE` | 415 |
| `INTERNAL_ERROR` | 500 |

---

## 7. Règles d'intégration

1. Le Frontend n'envoie jamais d'identifiant d'utilisateur comme preuve d'identité ; l'identité vient du JWT.
2. Le Backend filtre les résultats selon le rôle **et** les liens de propriété/affectation.
3. L'assistant IA réutilise ces routes avec le JWT de l'utilisateur ; aucun accès direct à la base ni au stockage. Les actions modifiantes sont confirmées par l'utilisateur côté IA.
4. Toute action avec effet métier a un endpoint explicite et une validation côté serveur.
5. Le choix d'un créneau gère les doubles clics, les requêtes simultanées et les créneaux expirés (réponse 409 claire).
6. Les endpoints, champs et schémas sont figés module par module avec le Frontend et l'IA **avant** l'implémentation de chaque phase.

---

## 8. Points à valider avec le Frontend et l'IA

| # | Point | Équipe |
|---|---|---|
| A1 | Format d'erreur et catalogue de codes | Frontend, IA |
| A2 | Pagination par page vs curseur | Frontend |
| A3 | Durée du JWT, besoin d'un refresh token | Frontend |
| A4 | 404 au lieu de 403 pour une ressource non accessible | Frontend |
| A5 | URL de la page d'activation (lien d'invitation) | Frontend |
| A6 | Champs nécessaires à chaque écran (listes, détails, tableaux de bord) | Frontend, UI/UX |
| A7 | Endpoints de lecture nécessaires au RAG ; accès au contenu textuel des CV | IA |
| A8 | En-tête `X-Client-Source` pour tracer les actions de l'assistant | IA |
| A9 | Fuseau d'affichage et format des dates | Frontend |
| A10 | Besoin de temps réel (WebSocket) pour les notifications, ou rafraîchissement périodique | Frontend |
