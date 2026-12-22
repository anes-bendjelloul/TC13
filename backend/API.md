# DOXA — Référence de l'API

> Fichier **généré depuis l'OpenAPI réel** de l'application (`app.openapi()`), puis complété.
> Documentation interactive : `http://localhost:8000/docs` (Swagger) et `/redoc`.

## Conventions

- **Base URL** : `http://localhost:8000/api/v1` (sauf `/health`).
- **Authentification** : `POST /api/v1/auth/login`, puis l'en-tête `Authorization: Bearer <access_token>` sur chaque requête.
  Le jeton JWT (HS256) expire après `ACCESS_TOKEN_EXPIRE_MINUTES`. Un compte désactivé est refusé immédiatement, même avec un jeton encore valide.
- **Rôles** (un seul par utilisateur, ERD) : `MANAGER`, `HR`, `RECRUITER`, `INTERNAL_EVALUATOR`, `OPERATIONAL_EVALUATOR`, `CANDIDATE`, `EMPLOYEE`.
- **Périmètre** : une ressource hors du périmètre de l'utilisateur renvoie **404** (pour ne pas révéler son existence). Un rôle non autorisé pour l'action renvoie **403**.
- **Pagination** des collections : `?page=1&size=20` (`size` ≤ 100). Réponse `{"items": [...], "total", "page", "size"}`.
- **Dates** : ISO 8601 avec fuseau horaire (ex. `2027-01-15T10:00:00+01:00`).
- **Champs inconnus** refusés (422) dans les corps de requête.

## Format des erreurs

```json
{"error": {"code": "INVALID_STATE", "message": "Seule une demande soumise peut être examinée", "details": null}}
```

| HTTP | Codes `error.code` principaux | Signification |
|---|---|---|
| 400 | `UNSUPPORTED_FILE_TYPE`, `FILE_TOO_LARGE`, `EMPTY_FILE` | Fichier refusé |
| 401 | `UNAUTHORIZED`, `INVALID_CREDENTIALS` | Jeton absent, invalide ou expiré ; identifiants faux |
| 403 | `FORBIDDEN`, `ACCOUNT_DISABLED` | Rôle insuffisant ; compte désactivé |
| 404 | `NOT_FOUND`, `FILE_MISSING` | Ressource inexistante ou hors périmètre |
| 409 | `INVALID_STATE`, `CONFLICT`, `DUPLICATE_*`, `EMAIL_ALREADY_USED`, `CRITERIA_LOCKED`, `DECISION_ALREADY_FINAL`, `DECISION_SUPERSEDED`, `CONSTRAINT_VIOLATION` | Transition de workflow impossible, doublon, contrainte BD |
| 422 | `VALIDATION_ERROR` (avec `details`), `BUSINESS_RULE_VIOLATION`, `INCOMPLETE_REQUEST`, `INCOMPLETE_POSTING`, `WEIGHTS_NOT_VALIDATED`, `AHP_*`, `CV_NOT_OWNED`, `NOT_A_CV`, `INVALID_EVALUATOR`, `CRITERION_NOT_IN_POSTING`, `POSITIONS_FILLED`, `NO_SUBMITTED_EVALUATION`, `INCOMPLETE_EVALUATION` | Données invalides ou règle métier non respectée |

## Cycles de vie (statuts)

> Les valeurs de statut sont **à confirmer** avec le coéquipier BD (voir `app/core/enums.py`).

- **Demande** : `DRAFT → SUBMITTED → APPROVED | REJECTED | NEEDS_CLARIFICATION` ; `NEEDS_CLARIFICATION → SUBMITTED` ; `DRAFT|SUBMITTED|NEEDS_CLARIFICATION → CANCELLED`.
- **Offre** : `DRAFT → PENDING_APPROVAL → PUBLISHED → CLOSED` ; `PENDING_APPROVAL → DRAFT` (modifications demandées) ; `DRAFT|PENDING_APPROVAL → CANCELLED`.
- **Candidature** : `RECEIVED → SHORTLISTED | REJECTED` ; `SHORTLISTED → IN_EVALUATION` (1er entretien) ; `IN_EVALUATION → EVALUATED` (transmise à la DRH) ; `EVALUATED → IN_EVALUATION` (complément) ; `EVALUATED → HIRED | NOT_SELECTED` (décision finale) ; non finale `→ WITHDRAWN`.
- **Entretien** : `PROPOSED → CONFIRMED → COMPLETED` ; `PROPOSED|CONFIRMED → RESCHEDULE_REQUESTED` ; nouvelle date `→ PROPOSED` ; non terminé `→ CANCELLED`.
- **Évaluation** : brouillon (`submitted_at = null`) → soumise (définitive).
- **Décision** : enregistrée par la DRH → finale quand le manager demandeur l'approuve (`manager_approved_at`). Une nouvelle décision DRH remplace la précédente non approuvée.

## Matrice des permissions (résumé)

| Action | MANAGER | HR | RECRUITER | INTERNAL_EVAL. | OPERATIONAL_EVAL. | CANDIDATE |
|---|---|---|---|---|---|---|
| Créer des comptes, structures | | ✔ | | | | |
| Créer / soumettre une demande, ses compétences | ✔ (ses demandes) | | | | | |
| Examiner une demande | | ✔ | | | | |
| Créer l'offre, les critères, la stratégie de diffusion | | | ✔ | | | |
| Comparaisons AHP | ✔ (demandeur) | | | | | |
| Valider les poids AHP, publier l'offre | | ✔ | | | | |
| Enregistrer candidats, documents, candidatures ; présélectionner | | candidats, documents | ✔ | | | |
| Enregistrer un score IA | | | ✔ (ou l'assistant IA avec son jeton) | | | |
| Planifier les entretiens, affecter les évaluateurs | | | | ✔ | | |
| Confirmer un créneau / demander un report | | | | confirmer pour lui | | ✔ (ses entretiens) |
| Rédiger une évaluation | | | | | ✔ (affecté) | |
| Noter les critères (1-5) | ✔ (demandeur) | | | | ✔ (affecté) | |
| Synthèse des désaccords | ✔ (demandeur) | ✔ | ✔ | | | |
| Transmettre à la DRH | | | ✔ | | | |
| Demander un complément | ✔ (demandeur) | ✔ | | | | |
| Enregistrer la décision | | ✔ | | | | |
| Approuver la décision (la rendre finale) | ✔ (demandeur) | | | | | |
| Employés, journal d'audit | | ✔ | | | | |
| Lire / marquer ses notifications | ✔ (les siennes) | ✔ (les siennes) | ✔ (les siennes) | ✔ (les siennes) | ✔ (les siennes) | ✔ (les siennes) |

Visibilité des candidatures : la DRH et le recruteur voient tout ; le manager, celles des offres de ses demandes ; l'évaluateur interne, celles en phase d'évaluation ; l'évaluateur opérationnel, celles de ses entretiens, tant que l'offre n'est pas clôturée ; le candidat, les siennes (il les garde une fois devenu EMPLOYEE).

## Récapitulatif des endpoints

| # | Méthode | Chemin | Description |
|---|---|---|---|
| 1 | `GET` | `/health` | État de l'API et de la base de données |
| 2 | `POST` | `/api/v1/auth/login` | Se connecter |
| 3 | `GET` | `/api/v1/auth/me` | Profil de l'utilisateur connecté |
| 4 | `POST` | `/api/v1/auth/change-password` | Changer son mot de passe |
| 5 | `POST` | `/api/v1/users` | Créer un compte (DRH) |
| 6 | `GET` | `/api/v1/users` | Lister les utilisateurs |
| 7 | `GET` | `/api/v1/users/{user_id}` | Consulter un utilisateur (DRH, ou soi-même) |
| 8 | `PATCH` | `/api/v1/users/{user_id}` | Modifier un compte : nom, rôle, activation (DRH) |
| 9 | `POST` | `/api/v1/users/{user_id}/reset-password` | Réinitialiser le mot de passe d'un compte (DRH) |
| 10 | `POST` | `/api/v1/structures` | Créer une structure (DRH) |
| 11 | `GET` | `/api/v1/structures` | Lister les structures (personnel interne) |
| 12 | `GET` | `/api/v1/structures/{structure_id}` | Consulter une structure |
| 13 | `PATCH` | `/api/v1/structures/{structure_id}` | Modifier une structure (DRH) |
| 14 | `POST` | `/api/v1/recruitment-requests` | Créer une demande de recrutement avec ses compétences (manager) |
| 15 | `GET` | `/api/v1/recruitment-requests` | Lister les demandes visibles |
| 16 | `GET` | `/api/v1/recruitment-requests/{request_id}` | Consulter une demande et ses compétences |
| 17 | `PATCH` | `/api/v1/recruitment-requests/{request_id}` | Modifier sa demande (DRAFT ou NEEDS_CLARIFICATION) |
| 18 | `POST` | `/api/v1/recruitment-requests/{request_id}/submit` | Soumettre la demande à la DRH |
| 19 | `POST` | `/api/v1/recruitment-requests/{request_id}/cancel` | Annuler sa demande |
| 20 | `POST` | `/api/v1/recruitment-requests/{request_id}/review` | Examiner une demande : approuver, refuser ou demander des précisions (DRH) |
| 21 | `GET` | `/api/v1/recruitment-requests/{request_id}/skills` | Lister les compétences d'une demande |
| 22 | `POST` | `/api/v1/recruitment-requests/{request_id}/skills` | Ajouter une compétence (manager auteur) |
| 23 | `PATCH` | `/api/v1/recruitment-requests/{request_id}/skills/{skill_id}` | Modifier une compétence |
| 24 | `DELETE` | `/api/v1/recruitment-requests/{request_id}/skills/{skill_id}` | Supprimer une compétence |
| 25 | `POST` | `/api/v1/job-postings` | Créer une offre depuis une demande approuvée (recruteur) |
| 26 | `GET` | `/api/v1/job-postings` | Lister les offres visibles |
| 27 | `GET` | `/api/v1/job-postings/{posting_id}` | Consulter une offre, ses critères et l'AHP |
| 28 | `PATCH` | `/api/v1/job-postings/{posting_id}` | Modifier une offre en brouillon (recruteur) |
| 29 | `POST` | `/api/v1/job-postings/{posting_id}/submit` | Soumettre l'offre et sa stratégie de diffusion à la DRH (recruteur) |
| 30 | `POST` | `/api/v1/job-postings/{posting_id}/review` | Valider (publier) l'offre ou demander des modifications (DRH) |
| 31 | `POST` | `/api/v1/job-postings/{posting_id}/close` | Clôturer une offre publiée |
| 32 | `POST` | `/api/v1/job-postings/{posting_id}/cancel` | Annuler une offre non publiée |
| 33 | `GET` | `/api/v1/job-postings/{posting_id}/criteria` | Lister les critères |
| 34 | `POST` | `/api/v1/job-postings/{posting_id}/criteria` | Ajouter un critère (recruteur) |
| 35 | `POST` | `/api/v1/job-postings/{posting_id}/criteria/from-skills` | Générer les critères à partir des compétences de la demande (recruteur) |
| 36 | `PATCH` | `/api/v1/job-postings/{posting_id}/criteria/{criterion_id}` | Modifier un critère (recruteur) |
| 37 | `DELETE` | `/api/v1/job-postings/{posting_id}/criteria/{criterion_id}` | Supprimer un critère (recruteur) |
| 38 | `GET` | `/api/v1/job-postings/{posting_id}/ahp` | Consulter la matrice AHP, les poids et le CR |
| 39 | `PUT` | `/api/v1/job-postings/{posting_id}/ahp` | Saisir les comparaisons par paires (manager demandeur) |
| 40 | `POST` | `/api/v1/job-postings/{posting_id}/ahp/validate` | Valider les poids (DRH, seulement si CR ≤ 0,10) |
| 41 | `POST` | `/api/v1/candidates` | Enregistrer un candidat (recruteur, DRH) |
| 42 | `GET` | `/api/v1/candidates` | Rechercher des candidats (recruteur, DRH) |
| 43 | `GET` | `/api/v1/candidates/me` | Mon profil candidat (candidat) |
| 44 | `GET` | `/api/v1/candidates/{candidate_id}` | Consulter un candidat (recruteur, DRH) |
| 45 | `PATCH` | `/api/v1/candidates/{candidate_id}` | Modifier un candidat (recruteur, DRH) |
| 46 | `POST` | `/api/v1/candidates/{candidate_id}/account` | Créer le compte de connexion du candidat (DRH) |
| 47 | `POST` | `/api/v1/documents` | Déposer un document : CV, lettre, diplôme (recruteur, DRH) |
| 48 | `GET` | `/api/v1/documents` | Rechercher des documents (dans son périmètre) |
| 49 | `GET` | `/api/v1/documents/{document_id}` | Métadonnées d'un document |
| 50 | `GET` | `/api/v1/documents/{document_id}/download` | Télécharger le fichier |
| 51 | `POST` | `/api/v1/applications` | Enregistrer une candidature sur une offre publiée (recruteur) |
| 52 | `GET` | `/api/v1/applications` | Lister les candidatures visibles |
| 53 | `GET` | `/api/v1/applications/{application_id}` | Consulter une candidature |
| 54 | `PATCH` | `/api/v1/applications/{application_id}/cv` | Sélectionner le CV (recruteur) |
| 55 | `POST` | `/api/v1/applications/{application_id}/screen` | Présélectionner ou écarter, avec motif (recruteur) |
| 56 | `POST` | `/api/v1/applications/{application_id}/forward-to-hr` | Transmettre la candidature évaluée à la DRH (recruteur) |
| 57 | `POST` | `/api/v1/applications/{application_id}/request-complement` | Demander une évaluation complémentaire (DRH, manager demandeur) |
| 58 | `POST` | `/api/v1/applications/{application_id}/withdraw` | Enregistrer le retrait du candidat (recruteur) |
| 59 | `POST` | `/api/v1/applications/{application_id}/match-assessments` | Enregistrer un résultat de matching IA (recruteur ou assistant IA avec son jeton) |
| 60 | `GET` | `/api/v1/applications/{application_id}/match-assessments` | Historique des scores de matching (DRH, recruteur, manager demandeur) |
| 61 | `GET` | `/api/v1/job-postings/{posting_id}/match-ranking` | Classement indicatif des candidatures par dernier score IA |
| 62 | `POST` | `/api/v1/interviews` | Planifier un entretien et désigner les évaluateurs (évaluateur interne) |
| 63 | `GET` | `/api/v1/interviews` | Lister les entretiens visibles (calendrier) |
| 64 | `GET` | `/api/v1/interviews/{interview_id}` | Consulter un entretien |
| 65 | `PATCH` | `/api/v1/interviews/{interview_id}` | Modifier ou reprogrammer un entretien (évaluateur interne) |
| 66 | `POST` | `/api/v1/interviews/{interview_id}/evaluators` | Affecter un évaluateur (évaluateur interne) |
| 67 | `DELETE` | `/api/v1/interviews/{interview_id}/evaluators/{evaluator_id}` | Retirer un évaluateur, par exemple en cas de désistement (évaluateur interne) |
| 68 | `POST` | `/api/v1/interviews/{interview_id}/confirm` | Confirmer le créneau (candidat, ou évaluateur interne pour lui) |
| 69 | `POST` | `/api/v1/interviews/{interview_id}/request-reschedule` | Demander une autre date (candidat) |
| 70 | `POST` | `/api/v1/interviews/{interview_id}/complete` | Marquer l'entretien comme réalisé (évaluateur interne ou évaluateur affecté) |
| 71 | `POST` | `/api/v1/interviews/{interview_id}/cancel` | Annuler un entretien (évaluateur interne) |
| 72 | `POST` | `/api/v1/interviews/{interview_id}/evaluations` | Rédiger son rapport d'évaluation (évaluateur affecté) |
| 73 | `GET` | `/api/v1/interviews/{interview_id}/evaluations` | Évaluations d'un entretien |
| 74 | `GET` | `/api/v1/evaluations/{evaluation_id}` | Consulter une évaluation |
| 75 | `PATCH` | `/api/v1/evaluations/{evaluation_id}` | Modifier son brouillon d'évaluation |
| 76 | `POST` | `/api/v1/evaluations/{evaluation_id}/submit` | Soumettre son évaluation (définitif) |
| 77 | `POST` | `/api/v1/applications/{application_id}/criterion-scores` | Noter des critères de 1 à 5 (évaluateur affecté ou manager demandeur) |
| 78 | `GET` | `/api/v1/applications/{application_id}/criterion-scores` | Scores par critère d'une candidature |
| 79 | `PATCH` | `/api/v1/criterion-scores/{score_id}` | Corriger son score (avant la décision finale) |
| 80 | `GET` | `/api/v1/applications/{application_id}/synthesis` | Synthèse : scores pondérés évaluateurs et manager, points de désaccord |
| 81 | `POST` | `/api/v1/applications/{application_id}/decisions` | Enregistrer une décision HIRE ou REJECT (DRH) |
| 82 | `GET` | `/api/v1/applications/{application_id}/decisions` | Historique des décisions d'une candidature |
| 83 | `POST` | `/api/v1/job-postings/{posting_id}/no-hire-decisions` | Décider de ne retenir personne sur une offre (DRH) |
| 84 | `POST` | `/api/v1/decisions/{decision_id}/approve` | Approuver la décision (manager demandeur) : elle devient finale |
| 85 | `GET` | `/api/v1/decisions` | Lister les décisions (DRH, manager, recruteur) |
| 86 | `GET` | `/api/v1/decisions/{decision_id}` | Consulter une décision |
| 87 | `GET` | `/api/v1/employees` | Lister les employés recrutés (DRH) |
| 88 | `GET` | `/api/v1/employees/me` | Mon profil employé |
| 89 | `GET` | `/api/v1/employees/{employee_id}` | Consulter un employé (DRH) |
| 90 | `PATCH` | `/api/v1/employees/{employee_id}` | Compléter ou modifier un profil employé (DRH) |
| 91 | `GET` | `/api/v1/audit-logs` | Consulter le journal d'audit (DRH) |
| 92 | `GET` | `/api/v1/notifications/me` | Mes notifications (plus récentes d'abord) |
| 93 | `GET` | `/api/v1/notifications/me/unread-count` | Nombre de notifications non lues |
| 94 | `POST` | `/api/v1/notifications/me/read-all` | Tout marquer comme lu |
| 95 | `PATCH` | `/api/v1/notifications/{notification_id}/read` | Marquer une notification comme lue |

**Total : 95 endpoints.**


---

## Module `health`

### `GET /health`

**État de l'API et de la base de données**

- Authentification : non
- Réponse `200` : `vide / fichier`


---

## Module `auth`

### `POST /api/v1/auth/login`

**Se connecter**

Renvoie un jeton JWT à placer dans l'en-tête `Authorization: Bearer <jeton>`.

- Authentification : non
- Corps (`application/json`) : `LoginRequest`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `email` | string (email) | oui |  |
| `password` | string | oui | min 1, max 128 |

- Réponse `200` : `TokenResponse`
- Erreurs documentées : 401, 403, 422

### `GET /api/v1/auth/me`

**Profil de l'utilisateur connecté**

- Authentification : oui (Bearer)
- Réponse `200` : `UserRead`
- Erreurs documentées : 401, 403

### `POST /api/v1/auth/change-password`

**Changer son mot de passe**

- Authentification : oui (Bearer)
- Corps (`application/json`) : `ChangePasswordRequest`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `current_password` | string | oui | min 1, max 128 |
| `new_password` | string | oui | min 8, max 128 |

- Réponse `204` : `vide / fichier`
- Erreurs documentées : 401, 403, 422


---

## Module `users`

### `POST /api/v1/users`

**Créer un compte (DRH)**

Il n'y a pas d'inscription publique : la DRH crée les comptes avec leur rôle unique.

- Authentification : oui (Bearer)
- Corps (`application/json`) : `UserCreate`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `first_name` | string | oui | min 1, max 255 |
| `last_name` | string | oui | min 1, max 255 |
| `email` | string (email) | oui |  |
| `password` | string | oui | min 8, max 128 |
| `role` | Role | oui |  |

- Réponse `201` : `UserRead`
- Erreurs documentées : 401, 403, 409, 422

### `GET /api/v1/users`

**Lister les utilisateurs**

- Authentification : oui (Bearer)
- Paramètres :
  - `role` (query, Role \| null)
  - `is_active` (query, boolean \| null)
  - `search` (query, string \| null)
  - `page` (query, integer)
  - `size` (query, integer)
- Réponse `200` : `Page_UserRead_`
- Erreurs documentées : 401, 403, 422

### `GET /api/v1/users/{user_id}`

**Consulter un utilisateur (DRH, ou soi-même)**

- Authentification : oui (Bearer)
- Paramètres :
  - `user_id` (path, string (uuid)) — requis
- Réponse `200` : `UserRead`
- Erreurs documentées : 401, 403, 404, 422

### `PATCH /api/v1/users/{user_id}`

**Modifier un compte : nom, rôle, activation (DRH)**

Désactiver un compte (is_active=false) bloque immédiatement ses jetons.

- Authentification : oui (Bearer)
- Paramètres :
  - `user_id` (path, string (uuid)) — requis
- Corps (`application/json`) : `UserUpdate`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `first_name` | string \| null | non |  |
| `last_name` | string \| null | non |  |
| `role` | Role \| null | non |  |
| `is_active` | boolean \| null | non |  |

- Réponse `200` : `UserRead`
- Erreurs documentées : 401, 403, 404, 422

### `POST /api/v1/users/{user_id}/reset-password`

**Réinitialiser le mot de passe d'un compte (DRH)**

- Authentification : oui (Bearer)
- Paramètres :
  - `user_id` (path, string (uuid)) — requis
- Corps (`application/json`) : `PasswordReset`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `new_password` | string | oui | min 8, max 128 |

- Réponse `204` : `vide / fichier`
- Erreurs documentées : 401, 403, 404, 422


---

## Module `structures`

### `POST /api/v1/structures`

**Créer une structure (DRH)**

- Authentification : oui (Bearer)
- Corps (`application/json`) : `StructureCreate`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `name` | string | oui | min 1, max 255 |
| `description` | string \| null | non |  |
| `parent_structure_id` | string (uuid) \| null | non |  |

- Réponse `201` : `StructureRead`
- Erreurs documentées : 401, 403, 422

### `GET /api/v1/structures`

**Lister les structures (personnel interne)**

- Authentification : oui (Bearer)
- Paramètres :
  - `parent_id` (query, string (uuid) \| null)
  - `search` (query, string \| null)
  - `page` (query, integer)
  - `size` (query, integer)
- Réponse `200` : `Page_StructureRead_`
- Erreurs documentées : 401, 403, 422

### `GET /api/v1/structures/{structure_id}`

**Consulter une structure**

- Authentification : oui (Bearer)
- Paramètres :
  - `structure_id` (path, string (uuid)) — requis
- Réponse `200` : `StructureRead`
- Erreurs documentées : 401, 403, 404, 422

### `PATCH /api/v1/structures/{structure_id}`

**Modifier une structure (DRH)**

- Authentification : oui (Bearer)
- Paramètres :
  - `structure_id` (path, string (uuid)) — requis
- Corps (`application/json`) : `StructureUpdate`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `name` | string \| null | non |  |
| `description` | string \| null | non |  |
| `parent_structure_id` | string (uuid) \| null | non |  |

- Réponse `200` : `StructureRead`
- Erreurs documentées : 401, 403, 404, 422


---

## Module `recruitment_requests`

### `POST /api/v1/recruitment-requests`

**Créer une demande de recrutement avec ses compétences (manager)**

La demande est créée au statut DRAFT. Elle doit être soumise pour être examinée par la DRH.

- Authentification : oui (Bearer)
- Corps (`application/json`) : `RequestCreate`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `reason` | RequestReason \| null | non |  |
| `responsibilities` | string \| null | non |  |
| `contract_type` | ContractType \| null | non |  |
| `desired_start_date` | string (date) \| null | non |  |
| `urgency` | Urgency \| null | non |  |
| `need_summary` | string \| null | non |  |
| `missions` | list[string] \| null | non |  |
| `experience_level` | string \| null | non |  |
| `required_education` | string \| null | non |  |
| `team_context` | string \| null | non |  |
| `constraints` | string \| null | non |  |
| `structure_id` | string (uuid) | oui |  |
| `title` | string | oui | min 1, max 255 |
| `number_of_positions` | integer | oui | ≥ 1.0, ≤ 1000.0 |
| `skills` | list[SkillCreate] | non |  |

- Réponse `201` : `RequestDetail`
- Erreurs documentées : 401, 403, 422

### `GET /api/v1/recruitment-requests`

**Lister les demandes visibles**

Manager : ses demandes. DRH : toutes sauf les brouillons. Recruteur : demandes approuvées.

- Authentification : oui (Bearer)
- Paramètres :
  - `status` (query, RequestStatus \| null)
  - `structure_id` (query, string (uuid) \| null)
  - `page` (query, integer)
  - `size` (query, integer)
- Réponse `200` : `Page_RequestRead_`
- Erreurs documentées : 401, 422

### `GET /api/v1/recruitment-requests/{request_id}`

**Consulter une demande et ses compétences**

- Authentification : oui (Bearer)
- Paramètres :
  - `request_id` (path, string (uuid)) — requis
- Réponse `200` : `RequestDetail`
- Erreurs documentées : 401, 404, 422

### `PATCH /api/v1/recruitment-requests/{request_id}`

**Modifier sa demande (DRAFT ou NEEDS_CLARIFICATION)**

- Authentification : oui (Bearer)
- Paramètres :
  - `request_id` (path, string (uuid)) — requis
- Corps (`application/json`) : `RequestUpdate`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `reason` | RequestReason \| null | non |  |
| `responsibilities` | string \| null | non |  |
| `contract_type` | ContractType \| null | non |  |
| `desired_start_date` | string (date) \| null | non |  |
| `urgency` | Urgency \| null | non |  |
| `need_summary` | string \| null | non |  |
| `missions` | list[string] \| null | non |  |
| `experience_level` | string \| null | non |  |
| `required_education` | string \| null | non |  |
| `team_context` | string \| null | non |  |
| `constraints` | string \| null | non |  |
| `structure_id` | string (uuid) \| null | non |  |
| `title` | string \| null | non |  |
| `number_of_positions` | integer \| null | non |  |

- Réponse `200` : `RequestDetail`
- Erreurs documentées : 401, 403, 404, 409, 422

### `POST /api/v1/recruitment-requests/{request_id}/submit`

**Soumettre la demande à la DRH**

- Authentification : oui (Bearer)
- Paramètres :
  - `request_id` (path, string (uuid)) — requis
- Réponse `200` : `RequestDetail`
- Erreurs documentées : 401, 403, 404, 409, 422

### `POST /api/v1/recruitment-requests/{request_id}/cancel`

**Annuler sa demande**

- Authentification : oui (Bearer)
- Paramètres :
  - `request_id` (path, string (uuid)) — requis
- Réponse `200` : `RequestDetail`
- Erreurs documentées : 401, 403, 404, 409, 422

### `POST /api/v1/recruitment-requests/{request_id}/review`

**Examiner une demande : approuver, refuser ou demander des précisions (DRH)**

Le commentaire est obligatoire pour REJECT et REQUEST_CLARIFICATION.

- Authentification : oui (Bearer)
- Paramètres :
  - `request_id` (path, string (uuid)) — requis
- Corps (`application/json`) : `ReviewAction`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `action` | APPROVE \| REJECT \| REQUEST_CLARIFICATION | oui |  |
| `comment` | string \| null | non |  |

- Réponse `200` : `RequestDetail`
- Erreurs documentées : 401, 403, 404, 409, 422

### `GET /api/v1/recruitment-requests/{request_id}/skills`

**Lister les compétences d'une demande**

- Authentification : oui (Bearer)
- Paramètres :
  - `request_id` (path, string (uuid)) — requis
- Réponse `200` : `list[SkillRead]`
- Erreurs documentées : 401, 404, 422

### `POST /api/v1/recruitment-requests/{request_id}/skills`

**Ajouter une compétence (manager auteur)**

- Authentification : oui (Bearer)
- Paramètres :
  - `request_id` (path, string (uuid)) — requis
- Corps (`application/json`) : `SkillCreate`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `name` | string | oui | min 1, max 255 |
| `family` | SkillFamily | oui |  |
| `category` | SkillCategory | oui |  |
| `required_level` | string \| null | non |  |
| `needed_day_one` | boolean | non | défaut false |
| `learnable_after_hiring` | boolean | non | défaut false |
| `learning_time` | string \| null | non |  |
| `internal_training` | boolean | non | défaut false |
| `justification` | string \| null | non |  |

- Réponse `201` : `SkillRead`
- Erreurs documentées : 401, 403, 404, 409, 422

### `PATCH /api/v1/recruitment-requests/{request_id}/skills/{skill_id}`

**Modifier une compétence**

- Authentification : oui (Bearer)
- Paramètres :
  - `request_id` (path, string (uuid)) — requis
  - `skill_id` (path, string (uuid)) — requis
- Corps (`application/json`) : `SkillUpdate`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `name` | string \| null | non |  |
| `family` | SkillFamily \| null | non |  |
| `category` | SkillCategory \| null | non |  |
| `required_level` | string \| null | non |  |
| `needed_day_one` | boolean \| null | non |  |
| `learnable_after_hiring` | boolean \| null | non |  |
| `learning_time` | string \| null | non |  |
| `internal_training` | boolean \| null | non |  |
| `justification` | string \| null | non |  |

- Réponse `200` : `SkillRead`
- Erreurs documentées : 401, 403, 404, 409, 422

### `DELETE /api/v1/recruitment-requests/{request_id}/skills/{skill_id}`

**Supprimer une compétence**

- Authentification : oui (Bearer)
- Paramètres :
  - `request_id` (path, string (uuid)) — requis
  - `skill_id` (path, string (uuid)) — requis
- Réponse `204` : `vide / fichier`
- Erreurs documentées : 401, 403, 404, 409, 422


---

## Module `job_postings`

### `POST /api/v1/job-postings`

**Créer une offre depuis une demande approuvée (recruteur)**

- Authentification : oui (Bearer)
- Corps (`application/json`) : `PostingCreate`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `recruitment_request_id` | string (uuid) | oui |  |
| `title` | string \| null | non |  |
| `description` | string \| null | non |  |
| `responsibilities` | string \| null | non |  |
| `location` | string \| null | non |  |
| `contract_type` | ContractType \| null | non |  |
| `required_documents` | list[DocumentType] | non |  |
| `distribution_channels` | list[DistributionChannel] | non |  |
| `closing_date` | string (date) \| null | non |  |

- Réponse `201` : `PostingDetail`
- Erreurs documentées : 401, 403, 404, 409, 422

### `GET /api/v1/job-postings`

**Lister les offres visibles**

- Authentification : oui (Bearer)
- Paramètres :
  - `status` (query, JobPostingStatus \| null)
  - `recruitment_request_id` (query, string (uuid) \| null)
  - `search` (query, string \| null)
  - `page` (query, integer)
  - `size` (query, integer)
- Réponse `200` : `Page_PostingRead_`
- Erreurs documentées : 401, 422

### `GET /api/v1/job-postings/{posting_id}`

**Consulter une offre, ses critères et l'AHP**

- Authentification : oui (Bearer)
- Paramètres :
  - `posting_id` (path, string (uuid)) — requis
- Réponse `200` : `PostingDetail`
- Erreurs documentées : 401, 404, 422

### `PATCH /api/v1/job-postings/{posting_id}`

**Modifier une offre en brouillon (recruteur)**

Chaque modification incrémente `version`.

- Authentification : oui (Bearer)
- Paramètres :
  - `posting_id` (path, string (uuid)) — requis
- Corps (`application/json`) : `PostingUpdate`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `title` | string \| null | non |  |
| `description` | string \| null | non |  |
| `responsibilities` | string \| null | non |  |
| `location` | string \| null | non |  |
| `contract_type` | ContractType \| null | non |  |
| `required_documents` | list[DocumentType] \| null | non |  |
| `distribution_channels` | list[DistributionChannel] \| null | non |  |
| `closing_date` | string (date) \| null | non |  |

- Réponse `200` : `PostingDetail`
- Erreurs documentées : 401, 403, 404, 409, 422

### `POST /api/v1/job-postings/{posting_id}/submit`

**Soumettre l'offre et sa stratégie de diffusion à la DRH (recruteur)**

- Authentification : oui (Bearer)
- Paramètres :
  - `posting_id` (path, string (uuid)) — requis
- Réponse `200` : `PostingDetail`
- Erreurs documentées : 401, 403, 404, 409, 422

### `POST /api/v1/job-postings/{posting_id}/review`

**Valider (publier) l'offre ou demander des modifications (DRH)**

APPROVE exige que les poids AHP aient été validés.

- Authentification : oui (Bearer)
- Paramètres :
  - `posting_id` (path, string (uuid)) — requis
- Corps (`application/json`) : `PostingReview`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `action` | APPROVE \| REQUEST_CHANGES | oui |  |
| `comment` | string \| null | non |  |

- Réponse `200` : `PostingDetail`
- Erreurs documentées : 401, 403, 404, 409, 422

### `POST /api/v1/job-postings/{posting_id}/close`

**Clôturer une offre publiée**

- Authentification : oui (Bearer)
- Paramètres :
  - `posting_id` (path, string (uuid)) — requis
- Réponse `200` : `PostingDetail`
- Erreurs documentées : 401, 403, 404, 409, 422

### `POST /api/v1/job-postings/{posting_id}/cancel`

**Annuler une offre non publiée**

- Authentification : oui (Bearer)
- Paramètres :
  - `posting_id` (path, string (uuid)) — requis
- Réponse `200` : `PostingDetail`
- Erreurs documentées : 401, 403, 404, 409, 422

### `GET /api/v1/job-postings/{posting_id}/criteria`

**Lister les critères**

- Authentification : oui (Bearer)
- Paramètres :
  - `posting_id` (path, string (uuid)) — requis
- Réponse `200` : `list[CriterionRead]`
- Erreurs documentées : 401, 404, 422

### `POST /api/v1/job-postings/{posting_id}/criteria`

**Ajouter un critère (recruteur)**

Efface la matrice AHP et la validation des poids. Refusé après le premier score.

- Authentification : oui (Bearer)
- Paramètres :
  - `posting_id` (path, string (uuid)) — requis
- Corps (`application/json`) : `CriterionCreate`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `requirement_id` | string (uuid) \| null | non |  |
| `category` | string \| null | non |  |
| `value` | string | oui | min 1, max 2000 |
| `synonyms` | list[string] | non |  |
| `is_mandatory` | boolean | non | défaut false |
| `minimum_level` | string \| null | non |  |
| `min_score` | integer \| null | non |  |

- Réponse `201` : `CriterionRead`
- Erreurs documentées : 401, 403, 404, 409, 422

### `POST /api/v1/job-postings/{posting_id}/criteria/from-skills`

**Générer les critères à partir des compétences de la demande (recruteur)**

MUST_HAVE devient un critère obligatoire ; la famille devient la catégorie du critère.

- Authentification : oui (Bearer)
- Paramètres :
  - `posting_id` (path, string (uuid)) — requis
- Réponse `200` : `list[CriterionRead]`
- Erreurs documentées : 401, 403, 404, 409, 422

### `PATCH /api/v1/job-postings/{posting_id}/criteria/{criterion_id}`

**Modifier un critère (recruteur)**

- Authentification : oui (Bearer)
- Paramètres :
  - `posting_id` (path, string (uuid)) — requis
  - `criterion_id` (path, string (uuid)) — requis
- Corps (`application/json`) : `CriterionUpdate`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `category` | string \| null | non |  |
| `value` | string \| null | non |  |
| `synonyms` | list[string] \| null | non |  |
| `is_mandatory` | boolean \| null | non |  |
| `minimum_level` | string \| null | non |  |
| `min_score` | integer \| null | non |  |

- Réponse `200` : `CriterionRead`
- Erreurs documentées : 401, 403, 404, 409, 422

### `DELETE /api/v1/job-postings/{posting_id}/criteria/{criterion_id}`

**Supprimer un critère (recruteur)**

- Authentification : oui (Bearer)
- Paramètres :
  - `posting_id` (path, string (uuid)) — requis
  - `criterion_id` (path, string (uuid)) — requis
- Réponse `204` : `vide / fichier`
- Erreurs documentées : 401, 403, 404, 409, 422

### `GET /api/v1/job-postings/{posting_id}/ahp`

**Consulter la matrice AHP, les poids et le CR**

- Authentification : oui (Bearer)
- Paramètres :
  - `posting_id` (path, string (uuid)) — requis
- Réponse `200` : `AHPRead`
- Erreurs documentées : 401, 404, 422

### `PUT /api/v1/job-postings/{posting_id}/ahp`

**Saisir les comparaisons par paires (manager demandeur)**

Le système calcule les poids (vecteur propre) et le ratio de cohérence (CR). Les poids sont écrits dans job_criteria.weight et la validation DRH est remise à zéro.

- Authentification : oui (Bearer)
- Paramètres :
  - `posting_id` (path, string (uuid)) — requis
- Corps (`application/json`) : `AHPInput`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `criteria_ids` | list[string (uuid)] | oui |  |
| `matrix` | list[list[number]] | oui |  |

- Réponse `200` : `AHPRead`
- Erreurs documentées : 401, 403, 404, 409, 422

### `POST /api/v1/job-postings/{posting_id}/ahp/validate`

**Valider les poids (DRH, seulement si CR ≤ 0,10)**

- Authentification : oui (Bearer)
- Paramètres :
  - `posting_id` (path, string (uuid)) — requis
- Réponse `200` : `AHPRead`
- Erreurs documentées : 401, 403, 404, 409, 422


---

## Module `candidates`

### `POST /api/v1/candidates`

**Enregistrer un candidat (recruteur, DRH)**

- Authentification : oui (Bearer)
- Corps (`application/json`) : `CandidateCreate`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `first_name` | string | oui | min 1, max 255 |
| `last_name` | string | oui | min 1, max 255 |
| `email` | string (email) | oui |  |
| `phone_number` | string \| null | non |  |

- Réponse `201` : `CandidateRead`
- Erreurs documentées : 401, 403, 422

### `GET /api/v1/candidates`

**Rechercher des candidats (recruteur, DRH)**

- Authentification : oui (Bearer)
- Paramètres :
  - `search` (query, string \| null)
  - `page` (query, integer)
  - `size` (query, integer)
- Réponse `200` : `Page_CandidateRead_`
- Erreurs documentées : 401, 403, 422

### `GET /api/v1/candidates/me`

**Mon profil candidat (candidat)**

- Authentification : oui (Bearer)
- Réponse `200` : `CandidateRead`
- Erreurs documentées : 401, 403, 404

### `GET /api/v1/candidates/{candidate_id}`

**Consulter un candidat (recruteur, DRH)**

- Authentification : oui (Bearer)
- Paramètres :
  - `candidate_id` (path, string (uuid)) — requis
- Réponse `200` : `CandidateRead`
- Erreurs documentées : 401, 403, 404, 422

### `PATCH /api/v1/candidates/{candidate_id}`

**Modifier un candidat (recruteur, DRH)**

- Authentification : oui (Bearer)
- Paramètres :
  - `candidate_id` (path, string (uuid)) — requis
- Corps (`application/json`) : `CandidateUpdate`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `first_name` | string \| null | non |  |
| `last_name` | string \| null | non |  |
| `email` | string (email) \| null | non |  |
| `phone_number` | string \| null | non |  |

- Réponse `200` : `CandidateRead`
- Erreurs documentées : 401, 403, 404, 409, 422

### `POST /api/v1/candidates/{candidate_id}/account`

**Créer le compte de connexion du candidat (DRH)**

Crée un utilisateur CANDIDATE avec l'email du candidat. Le compte est rattaché à la fiche par l'email : celui-ci ne peut plus être modifié ensuite.

- Authentification : oui (Bearer)
- Paramètres :
  - `candidate_id` (path, string (uuid)) — requis
- Corps (`application/json`) : `CandidateAccountCreate`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `password` | string | oui | min 8, max 128 |

- Réponse `201` : `CandidateAccountRead`
- Erreurs documentées : 401, 403, 404, 409, 422


---

## Module `documents`

### `POST /api/v1/documents`

**Déposer un document : CV, lettre, diplôme (recruteur, DRH)**

Formulaire multipart. Extensions autorisées : pdf, doc, docx, odt, txt, png, jpg. Taille maximale : MAX_UPLOAD_MB.

- Authentification : oui (Bearer)
- Corps (`multipart/form-data`) : `Body_upload_document_api_v1_documents_post`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `candidate_id` | string (uuid) | oui |  |
| `document_type` | DocumentType | oui |  |
| `file` | string (binary) | oui |  |
| `application_id` | string (uuid) \| null | non |  |

- Réponse `201` : `DocumentRead`
- Erreurs documentées : 400, 401, 403, 404, 422

### `GET /api/v1/documents`

**Rechercher des documents (dans son périmètre)**

- Authentification : oui (Bearer)
- Paramètres :
  - `candidate_id` (query, string (uuid) \| null)
  - `application_id` (query, string (uuid) \| null)
  - `document_type` (query, DocumentType \| null)
  - `search` (query, string \| null)
  - `page` (query, integer)
  - `size` (query, integer)
- Réponse `200` : `Page_DocumentRead_`
- Erreurs documentées : 401, 422

### `GET /api/v1/documents/{document_id}`

**Métadonnées d'un document**

- Authentification : oui (Bearer)
- Paramètres :
  - `document_id` (path, string (uuid)) — requis
- Réponse `200` : `DocumentRead`
- Erreurs documentées : 401, 404, 422

### `GET /api/v1/documents/{document_id}/download`

**Télécharger le fichier**

Chaque téléchargement est tracé dans le journal d'audit.

- Authentification : oui (Bearer)
- Paramètres :
  - `document_id` (path, string (uuid)) — requis
- Réponse `200` : `vide / fichier`
- Erreurs documentées : 401, 404, 422


---

## Module `applications`

### `POST /api/v1/applications`

**Enregistrer une candidature sur une offre publiée (recruteur)**

Unique par (candidat, offre). Le CV doit appartenir au candidat.

- Authentification : oui (Bearer)
- Corps (`application/json`) : `ApplicationCreate`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `candidate_id` | string (uuid) | oui |  |
| `job_posting_id` | string (uuid) | oui |  |
| `cv_id` | string (uuid) \| null | non |  |
| `applied_at` | string (date-time) \| null | non |  |

- Réponse `201` : `ApplicationDetail`
- Erreurs documentées : 401, 403, 404, 409, 422

### `GET /api/v1/applications`

**Lister les candidatures visibles**

Le périmètre dépend du rôle. Par exemple, un candidat ne voit que ses candidatures et un évaluateur opérationnel que celles de ses entretiens en cours.

- Authentification : oui (Bearer)
- Paramètres :
  - `job_posting_id` (query, string (uuid) \| null)
  - `status` (query, ApplicationStatus \| null)
  - `candidate_id` (query, string (uuid) \| null)
  - `page` (query, integer)
  - `size` (query, integer)
- Réponse `200` : `Page_ApplicationListItem_`
- Erreurs documentées : 401, 422

### `GET /api/v1/applications/{application_id}`

**Consulter une candidature**

- Authentification : oui (Bearer)
- Paramètres :
  - `application_id` (path, string (uuid)) — requis
- Réponse `200` : `ApplicationDetail`
- Erreurs documentées : 401, 404, 422

### `PATCH /api/v1/applications/{application_id}/cv`

**Sélectionner le CV (recruteur)**

- Authentification : oui (Bearer)
- Paramètres :
  - `application_id` (path, string (uuid)) — requis
- Corps (`application/json`) : `CVUpdate`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `cv_id` | string (uuid) | oui |  |

- Réponse `200` : `ApplicationDetail`
- Erreurs documentées : 401, 403, 404, 409, 422

### `POST /api/v1/applications/{application_id}/screen`

**Présélectionner ou écarter, avec motif (recruteur)**

- Authentification : oui (Bearer)
- Paramètres :
  - `application_id` (path, string (uuid)) — requis
- Corps (`application/json`) : `ScreeningDecision`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `decision` | SHORTLIST \| REJECT | oui |  |
| `reason` | string | oui | min 3, max 5000 |

- Réponse `200` : `ApplicationDetail`
- Erreurs documentées : 401, 403, 404, 409, 422

### `POST /api/v1/applications/{application_id}/forward-to-hr`

**Transmettre la candidature évaluée à la DRH (recruteur)**

- Authentification : oui (Bearer)
- Paramètres :
  - `application_id` (path, string (uuid)) — requis
- Corps (`application/json`) : `ForwardToHR`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `summary` | string \| null | non |  |

- Réponse `200` : `ApplicationDetail`
- Erreurs documentées : 401, 403, 404, 409, 422

### `POST /api/v1/applications/{application_id}/request-complement`

**Demander une évaluation complémentaire (DRH, manager demandeur)**

- Authentification : oui (Bearer)
- Paramètres :
  - `application_id` (path, string (uuid)) — requis
- Corps (`application/json`) : `ReasonInput`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `reason` | string | oui | min 3, max 5000 |

- Réponse `200` : `ApplicationDetail`
- Erreurs documentées : 401, 403, 404, 409, 422

### `POST /api/v1/applications/{application_id}/withdraw`

**Enregistrer le retrait du candidat (recruteur)**

- Authentification : oui (Bearer)
- Paramètres :
  - `application_id` (path, string (uuid)) — requis
- Corps (`application/json`) : `ReasonInput`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `reason` | string | oui | min 3, max 5000 |

- Réponse `200` : `ApplicationDetail`
- Erreurs documentées : 401, 403, 404, 409, 422


---

## Module `matching`

### `POST /api/v1/applications/{application_id}/match-assessments`

**Enregistrer un résultat de matching IA (recruteur ou assistant IA avec son jeton)**

Crée toujours une nouvelle ligne (historique). Sans criteria_snapshot, le backend fige les critères actuels de l'offre. Le score n'a aucun effet sur le workflow.

- Authentification : oui (Bearer)
- Paramètres :
  - `application_id` (path, string (uuid)) — requis
- Corps (`application/json`) : `MatchAssessmentCreate`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `score` | number | oui | ≥ 0.0, ≤ 100.0 |
| `scoring_version` | string | oui | min 1, max 255 |
| `explanation` | object \| list[any] \| null | non |  |
| `criteria_snapshot` | list[object] \| null | non |  |

- Réponse `201` : `MatchAssessmentRead`
- Erreurs documentées : 401, 403, 404, 409, 422

### `GET /api/v1/applications/{application_id}/match-assessments`

**Historique des scores de matching (DRH, recruteur, manager demandeur)**

- Authentification : oui (Bearer)
- Paramètres :
  - `application_id` (path, string (uuid)) — requis
- Réponse `200` : `list[MatchAssessmentRead]`
- Erreurs documentées : 401, 403, 404, 422

### `GET /api/v1/job-postings/{posting_id}/match-ranking`

**Classement indicatif des candidatures par dernier score IA**

- Authentification : oui (Bearer)
- Paramètres :
  - `posting_id` (path, string (uuid)) — requis
- Réponse `200` : `Ranking`
- Erreurs documentées : 401, 403, 404, 422


---

## Module `interviews`

### `POST /api/v1/interviews`

**Planifier un entretien et désigner les évaluateurs (évaluateur interne)**

La candidature passe de SHORTLISTED à IN_EVALUATION.

- Authentification : oui (Bearer)
- Corps (`application/json`) : `InterviewCreate`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `application_id` | string (uuid) | oui |  |
| `scheduled_at` | string (date-time) | oui |  |
| `location` | string \| null | non |  |
| `notes` | string \| null | non |  |
| `evaluator_ids` | list[string (uuid)] | oui |  |

- Réponse `201` : `InterviewDetail`
- Erreurs documentées : 401, 403, 404, 409, 422

### `GET /api/v1/interviews`

**Lister les entretiens visibles (calendrier)**

- Authentification : oui (Bearer)
- Paramètres :
  - `application_id` (query, string (uuid) \| null)
  - `status` (query, InterviewStatus \| null)
  - `evaluator_id` (query, string (uuid) \| null)
  - `date_from` (query, string (date-time) \| null)
  - `date_to` (query, string (date-time) \| null)
  - `page` (query, integer)
  - `size` (query, integer)
- Réponse `200` : `Page_InterviewRead_`
- Erreurs documentées : 401, 422

### `GET /api/v1/interviews/{interview_id}`

**Consulter un entretien**

- Authentification : oui (Bearer)
- Paramètres :
  - `interview_id` (path, string (uuid)) — requis
- Réponse `200` : `InterviewDetail`
- Erreurs documentées : 401, 404, 422

### `PATCH /api/v1/interviews/{interview_id}`

**Modifier ou reprogrammer un entretien (évaluateur interne)**

Une nouvelle date remet le statut à PROPOSED : le candidat doit reconfirmer.

- Authentification : oui (Bearer)
- Paramètres :
  - `interview_id` (path, string (uuid)) — requis
- Corps (`application/json`) : `InterviewUpdate`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `scheduled_at` | string (date-time) \| null | non |  |
| `location` | string \| null | non |  |
| `notes` | string \| null | non |  |

- Réponse `200` : `InterviewDetail`
- Erreurs documentées : 401, 403, 404, 409, 422

### `POST /api/v1/interviews/{interview_id}/evaluators`

**Affecter un évaluateur (évaluateur interne)**

- Authentification : oui (Bearer)
- Paramètres :
  - `interview_id` (path, string (uuid)) — requis
- Corps (`application/json`) : `EvaluatorAssign`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `evaluator_id` | string (uuid) | oui |  |

- Réponse `201` : `InterviewDetail`
- Erreurs documentées : 401, 403, 404, 409, 422

### `DELETE /api/v1/interviews/{interview_id}/evaluators/{evaluator_id}`

**Retirer un évaluateur, par exemple en cas de désistement (évaluateur interne)**

- Authentification : oui (Bearer)
- Paramètres :
  - `interview_id` (path, string (uuid)) — requis
  - `evaluator_id` (path, string (uuid)) — requis
- Réponse `200` : `InterviewDetail`
- Erreurs documentées : 401, 403, 404, 409, 422

### `POST /api/v1/interviews/{interview_id}/confirm`

**Confirmer le créneau (candidat, ou évaluateur interne pour lui)**

- Authentification : oui (Bearer)
- Paramètres :
  - `interview_id` (path, string (uuid)) — requis
- Réponse `200` : `InterviewDetail`
- Erreurs documentées : 401, 403, 404, 409, 422

### `POST /api/v1/interviews/{interview_id}/request-reschedule`

**Demander une autre date (candidat)**

- Authentification : oui (Bearer)
- Paramètres :
  - `interview_id` (path, string (uuid)) — requis
- Corps (`application/json`) : `RescheduleRequest`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `reason` | string | oui | min 3, max 5000 |
| `preferred_dates` | string \| null | non |  |

- Réponse `200` : `InterviewDetail`
- Erreurs documentées : 401, 403, 404, 409, 422

### `POST /api/v1/interviews/{interview_id}/complete`

**Marquer l'entretien comme réalisé (évaluateur interne ou évaluateur affecté)**

- Authentification : oui (Bearer)
- Paramètres :
  - `interview_id` (path, string (uuid)) — requis
- Réponse `200` : `InterviewDetail`
- Erreurs documentées : 401, 403, 404, 409, 422

### `POST /api/v1/interviews/{interview_id}/cancel`

**Annuler un entretien (évaluateur interne)**

- Authentification : oui (Bearer)
- Paramètres :
  - `interview_id` (path, string (uuid)) — requis
- Corps (`application/json`) : `CancelInput`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `reason` | string | oui | min 3, max 5000 |

- Réponse `200` : `InterviewDetail`
- Erreurs documentées : 401, 403, 404, 409, 422


---

## Module `evaluations`

### `POST /api/v1/interviews/{interview_id}/evaluations`

**Rédiger son rapport d'évaluation (évaluateur affecté)**

Entretien COMPLETED requis. Une seule évaluation par évaluateur et par entretien. Avec `submit=true`, le rapport est soumis immédiatement.

- Authentification : oui (Bearer)
- Paramètres :
  - `interview_id` (path, string (uuid)) — requis
- Corps (`application/json`) : `EvaluationCreate`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `overall_score` | number \| null | non |  |
| `recommendation` | Recommendation \| null | non |  |
| `comments` | string \| null | non |  |
| `submit` | boolean | non | défaut false |

- Réponse `201` : `EvaluationRead`
- Erreurs documentées : 401, 403, 404, 409, 422

### `GET /api/v1/interviews/{interview_id}/evaluations`

**Évaluations d'un entretien**

Un évaluateur opérationnel ne voit que la sienne.

- Authentification : oui (Bearer)
- Paramètres :
  - `interview_id` (path, string (uuid)) — requis
- Réponse `200` : `list[EvaluationRead]`
- Erreurs documentées : 401, 403, 404, 422

### `GET /api/v1/evaluations/{evaluation_id}`

**Consulter une évaluation**

- Authentification : oui (Bearer)
- Paramètres :
  - `evaluation_id` (path, string (uuid)) — requis
- Réponse `200` : `EvaluationRead`
- Erreurs documentées : 401, 404, 422

### `PATCH /api/v1/evaluations/{evaluation_id}`

**Modifier son brouillon d'évaluation**

- Authentification : oui (Bearer)
- Paramètres :
  - `evaluation_id` (path, string (uuid)) — requis
- Corps (`application/json`) : `EvaluationUpdate`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `overall_score` | number \| null | non |  |
| `recommendation` | Recommendation \| null | non |  |
| `comments` | string \| null | non |  |

- Réponse `200` : `EvaluationRead`
- Erreurs documentées : 401, 403, 404, 409, 422

### `POST /api/v1/evaluations/{evaluation_id}/submit`

**Soumettre son évaluation (définitif)**

- Authentification : oui (Bearer)
- Paramètres :
  - `evaluation_id` (path, string (uuid)) — requis
- Réponse `200` : `EvaluationRead`
- Erreurs documentées : 401, 403, 404, 409, 422

### `POST /api/v1/applications/{application_id}/criterion-scores`

**Noter des critères de 1 à 5 (évaluateur affecté ou manager demandeur)**

Le premier score verrouille les critères, les poids et les seuils de l'offre. Unique par (candidature, critère, auteur).

- Authentification : oui (Bearer)
- Paramètres :
  - `application_id` (path, string (uuid)) — requis
- Corps (`application/json`) : `CriterionScoreBatch`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `scores` | list[CriterionScoreItem] | oui |  |

- Réponse `201` : `list[CriterionScoreRead]`
- Erreurs documentées : 401, 403, 404, 409, 422

### `GET /api/v1/applications/{application_id}/criterion-scores`

**Scores par critère d'une candidature**

- Authentification : oui (Bearer)
- Paramètres :
  - `application_id` (path, string (uuid)) — requis
- Réponse `200` : `list[CriterionScoreRead]`
- Erreurs documentées : 401, 403, 404, 422

### `PATCH /api/v1/criterion-scores/{score_id}`

**Corriger son score (avant la décision finale)**

- Authentification : oui (Bearer)
- Paramètres :
  - `score_id` (path, string (uuid)) — requis
- Corps (`application/json`) : `CriterionScoreUpdate`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `score` | integer \| null | non |  |
| `comment` | string \| null | non |  |

- Réponse `200` : `CriterionScoreRead`
- Erreurs documentées : 401, 403, 404, 409, 422

### `GET /api/v1/applications/{application_id}/synthesis`

**Synthèse : scores pondérés évaluateurs et manager, points de désaccord**

Aide la DRH à comparer les avis (CDC p.8). Les critères à vérifier sont triés : obligatoires d'abord, puis par poids.

- Authentification : oui (Bearer)
- Paramètres :
  - `application_id` (path, string (uuid)) — requis
- Réponse `200` : `Synthesis`
- Erreurs documentées : 401, 403, 404, 422


---

## Module `decisions`

### `POST /api/v1/applications/{application_id}/decisions`

**Enregistrer une décision HIRE ou REJECT (DRH)**

La candidature doit être EVALUATED. La décision reste en attente jusqu'à l'approbation du manager demandeur.

- Authentification : oui (Bearer)
- Paramètres :
  - `application_id` (path, string (uuid)) — requis
- Corps (`application/json`) : `DecisionCreate`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `decision` | HIRE \| REJECT | oui |  |
| `reason` | string \| null | non |  |

- Réponse `201` : `DecisionDetail`
- Erreurs documentées : 401, 403, 404, 409, 422

### `GET /api/v1/applications/{application_id}/decisions`

**Historique des décisions d'une candidature**

- Authentification : oui (Bearer)
- Paramètres :
  - `application_id` (path, string (uuid)) — requis
- Réponse `200` : `list[DecisionDetail]`
- Erreurs documentées : 401, 403, 404, 422

### `POST /api/v1/job-postings/{posting_id}/no-hire-decisions`

**Décider de ne retenir personne sur une offre (DRH)**

Crée une décision NO_HIRE sur chaque candidature EVALUATED de l'offre. Chacune doit ensuite être approuvée par le manager.

- Authentification : oui (Bearer)
- Paramètres :
  - `posting_id` (path, string (uuid)) — requis
- Corps (`application/json`) : `NoHireDecision`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `reason` | string | oui | min 3, max 5000 |

- Réponse `201` : `list[DecisionDetail]`
- Erreurs documentées : 401, 403, 404, 409, 422

### `POST /api/v1/decisions/{decision_id}/approve`

**Approuver la décision (manager demandeur) : elle devient finale**

HIRE : la candidature passe HIRED et le profil employé est créé. Sinon : NOT_SELECTED.

- Authentification : oui (Bearer)
- Paramètres :
  - `decision_id` (path, string (uuid)) — requis
- Réponse `200` : `DecisionDetail`
- Erreurs documentées : 401, 403, 404, 409, 422

### `GET /api/v1/decisions`

**Lister les décisions (DRH, manager, recruteur)**

`pending_manager_approval=true` : décisions en attente de l'approbation du manager.

- Authentification : oui (Bearer)
- Paramètres :
  - `pending_manager_approval` (query, boolean \| null)
  - `job_posting_id` (query, string (uuid) \| null)
  - `page` (query, integer)
  - `size` (query, integer)
- Réponse `200` : `Page_DecisionRead_`
- Erreurs documentées : 401, 403, 422

### `GET /api/v1/decisions/{decision_id}`

**Consulter une décision**

- Authentification : oui (Bearer)
- Paramètres :
  - `decision_id` (path, string (uuid)) — requis
- Réponse `200` : `DecisionDetail`
- Erreurs documentées : 401, 404, 422


---

## Module `employees`

### `GET /api/v1/employees`

**Lister les employés recrutés (DRH)**

- Authentification : oui (Bearer)
- Paramètres :
  - `employment_status` (query, EmploymentStatus \| null)
  - `search` (query, string \| null)
  - `page` (query, integer)
  - `size` (query, integer)
- Réponse `200` : `Page_EmployeeRead_`
- Erreurs documentées : 401, 403, 422

### `GET /api/v1/employees/me`

**Mon profil employé**

- Authentification : oui (Bearer)
- Réponse `200` : `EmployeeRead`
- Erreurs documentées : 401, 404

### `GET /api/v1/employees/{employee_id}`

**Consulter un employé (DRH)**

- Authentification : oui (Bearer)
- Paramètres :
  - `employee_id` (path, string (uuid)) — requis
- Réponse `200` : `EmployeeRead`
- Erreurs documentées : 401, 403, 404, 422

### `PATCH /api/v1/employees/{employee_id}`

**Compléter ou modifier un profil employé (DRH)**

- Authentification : oui (Bearer)
- Paramètres :
  - `employee_id` (path, string (uuid)) — requis
- Corps (`application/json`) : `EmployeeUpdate`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `department` | string \| null | non |  |
| `job_title` | string \| null | non |  |
| `hire_date` | string (date) \| null | non |  |
| `employment_status` | EmploymentStatus \| null | non |  |

- Réponse `200` : `EmployeeRead`
- Erreurs documentées : 401, 403, 404, 422


---

## Module `audit`

### `GET /api/v1/audit-logs`

**Consulter le journal d'audit (DRH)**

Permet de reconstituer le déroulement d'un recrutement (annexe, entretien 3). Filtrer par entité, par exemple entity_type=application et entity_id=<uuid>.

- Authentification : oui (Bearer)
- Paramètres :
  - `entity_type` (query, string \| null)
  - `entity_id` (query, string (uuid) \| null)
  - `user_id` (query, string (uuid) \| null)
  - `action` (query, string \| null)
  - `date_from` (query, string (date-time) \| null)
  - `date_to` (query, string (date-time) \| null)
  - `page` (query, integer)
  - `size` (query, integer)
- Réponse `200` : `Page_AuditLogRead_`
- Erreurs documentées : 401, 403, 422


---

## Module `notifications`

Notifications in-app (canal principal du suivi, PRD FR-NOT-01). Chaque compte ne voit et ne modifie que **ses** notifications ; une notification d'un autre compte renvoie **404** (`NOT_FOUND`). Les notifications ne sont jamais supprimées.

### `GET /api/v1/notifications/me`

**Mes notifications (plus récentes d'abord)**

- Authentification : oui (Bearer), tout rôle
- Paramètres :
  - `unread_only` (query, boolean) — défaut `false`
  - `page` (query, integer)
  - `size` (query, integer)
- Réponse `200` : `Page_NotificationRead_`
- Erreurs documentées : 401, 403, 422

### `GET /api/v1/notifications/me/unread-count`

**Nombre de notifications non lues**

- Authentification : oui (Bearer), tout rôle
- Réponse `200` : `UnreadCount`
- Erreurs documentées : 401, 403

### `POST /api/v1/notifications/me/read-all`

**Tout marquer comme lu**

- Authentification : oui (Bearer), tout rôle
- Réponse `200` : `ReadAllResult` (`updated` = nombre de notifications passées à « lue »)
- Erreurs documentées : 401, 403

### `PATCH /api/v1/notifications/{notification_id}/read`

**Marquer une notification comme lue**

Idempotent : un deuxième appel ne change pas `read_at`.

- Authentification : oui (Bearer), destinataire uniquement
- Paramètres :
  - `notification_id` (path, string (uuid)) — requis
- Réponse `200` : `NotificationRead`
- Erreurs documentées : 401, 403, 404, 422

### Événements émis

| `event_type` | Destinataire | Quand |
|---|---|---|
| `recruitment_request.submitted` | DRH (tous les comptes HR actifs) | Le manager soumet une demande |
| `recruitment_request.approved` / `.rejected` / `.clarification_requested` | Manager auteur | La DRH examine la demande (une précision n'est **jamais** présentée comme un refus) |
| `job_posting.submitted` | DRH | Le recruteur soumet une offre |
| `job_posting.approved` / `.changes_requested` | Recruteur auteur de l'offre | La DRH publie l'offre ou demande des modifications |
| `application.forwarded_to_hr` | DRH | Le recruteur transmet une candidature évaluée |
| `interview.proposed` | Candidat (s'il a un compte) + évaluateurs affectés | Entretien créé, ou nouvelle date |
| `interview.confirmed` / `.cancelled` | Candidat + évaluateurs affectés | Entretien confirmé / annulé |
| `interview.evaluator_assigned` / `.evaluator_removed` | L'évaluateur concerné | Ajout / retrait d'un évaluateur |
| `interview.reschedule_requested` | Évaluateurs internes (INTERNAL_EVALUATOR) | Le candidat demande un report |
| `decision.approval_requested` | Manager demandeur | La DRH enregistre une décision (ou « ne retenir personne ») |
| `decision.finalized` | DRH auteur de la décision + recruteur | Le manager approuve la décision |

L'auteur d'une action n'est jamais notifié de sa propre action. Aucun email n'est envoyé pour ces événements.


---

## Schémas de réponse

### `AHPRead`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `criteria_ids` | list[string (uuid)] | oui |  |
| `matrix` | list[list[number]] | oui |  |
| `weights` | object | oui |  |
| `lambda_max` | number | oui |  |
| `consistency_index` | number | oui |  |
| `consistency_ratio` | number | oui |  |
| `is_consistent` | boolean | oui |  |
| `validated` | boolean | oui |  |
| `weights_validated_by` | string (uuid) \| null | non |  |
| `weights_validated_at` | string (date-time) \| null | non |  |
| `locked` | boolean | oui |  |

### `ApplicationDetail`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `id` | string (uuid) | oui |  |
| `candidate_id` | string (uuid) | oui |  |
| `job_posting_id` | string (uuid) | oui |  |
| `cv_id` | string (uuid) \| null | oui |  |
| `status` | ApplicationStatus | oui |  |
| `applied_at` | string (date-time) | oui |  |
| `created_at` | string (date-time) | oui |  |
| `updated_at` | string (date-time) | oui |  |
| `candidate` | CandidateBrief \| null | non |  |
| `job_posting_title` | string | oui |  |
| `latest_match_score` | number \| null | non |  |
| `latest_match_at` | string (date-time) \| null | non |  |

### `CandidateAccountRead`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `id` | string (uuid) | oui |  |
| `first_name` | string | oui |  |
| `last_name` | string | oui |  |
| `email` | string | oui |  |
| `phone_number` | string \| null | oui |  |
| `created_at` | string (date-time) | oui |  |
| `updated_at` | string (date-time) | oui |  |
| `user_id` | string (uuid) | oui |  |

### `CandidateRead`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `id` | string (uuid) | oui |  |
| `first_name` | string | oui |  |
| `last_name` | string | oui |  |
| `email` | string | oui |  |
| `phone_number` | string \| null | oui |  |
| `created_at` | string (date-time) | oui |  |
| `updated_at` | string (date-time) | oui |  |

### `CriterionRead`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `id` | string (uuid) | oui |  |
| `job_posting_id` | string (uuid) | oui |  |
| `requirement_id` | string (uuid) \| null | oui |  |
| `category` | string \| null | oui |  |
| `value` | string | oui |  |
| `synonyms` | list[string] \| null | oui |  |
| `is_mandatory` | boolean | oui |  |
| `weight` | number \| null | oui |  |
| `minimum_level` | string \| null | oui |  |
| `min_score` | integer \| null | oui |  |
| `created_at` | string (date-time) | oui |  |
| `updated_at` | string (date-time) | oui |  |

### `CriterionScoreRead`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `id` | string (uuid) | oui |  |
| `application_id` | string (uuid) | oui |  |
| `criterion_id` | string (uuid) | oui |  |
| `author_id` | string (uuid) | oui |  |
| `score` | integer | oui |  |
| `comment` | string \| null | oui |  |
| `created_at` | string (date-time) | oui |  |

### `DecisionDetail`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `id` | string (uuid) | oui |  |
| `application_id` | string (uuid) | oui |  |
| `decided_by` | string (uuid) | oui |  |
| `decision` | DecisionType | oui |  |
| `reason` | string \| null | oui |  |
| `decided_at` | string (date-time) | oui |  |
| `manager_approved_by` | string (uuid) \| null | oui |  |
| `manager_approved_at` | string (date-time) \| null | oui |  |
| `is_final` | boolean | oui |  |
| `is_current` | boolean | oui |  |
| `employee_id` | string (uuid) \| null | non |  |

### `DocumentRead`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `id` | string (uuid) | oui |  |
| `candidate_id` | string (uuid) | oui |  |
| `application_id` | string (uuid) \| null | oui |  |
| `document_type` | DocumentType | oui |  |
| `file_name` | string | oui |  |
| `mime_type` | string \| null | oui |  |
| `file_size` | integer \| null | oui |  |
| `created_at` | string (date-time) | oui |  |

### `EmployeeRead`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `id` | string (uuid) | oui |  |
| `candidate_id` | string (uuid) | oui |  |
| `application_id` | string (uuid) \| null | oui |  |
| `employee_number` | string | oui |  |
| `department` | string \| null | oui |  |
| `job_title` | string \| null | oui |  |
| `hire_date` | string (date) \| null | oui |  |
| `employment_status` | EmploymentStatus | oui |  |
| `created_at` | string (date-time) | oui |  |
| `updated_at` | string (date-time) | oui |  |

### `EvaluationRead`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `id` | string (uuid) | oui |  |
| `interview_id` | string (uuid) | oui |  |
| `evaluator_id` | string (uuid) | oui |  |
| `overall_score` | number \| null | oui |  |
| `recommendation` | Recommendation \| null | oui |  |
| `comments` | string \| null | oui |  |
| `submitted_at` | string (date-time) \| null | oui |  |
| `created_at` | string (date-time) | oui |  |
| `updated_at` | string (date-time) | oui |  |

### `HTTPValidationError`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `detail` | list[ValidationError] | non |  |

### `InterviewDetail`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `id` | string (uuid) | oui |  |
| `application_id` | string (uuid) | oui |  |
| `scheduled_at` | string (date-time) | oui |  |
| `location` | string \| null | oui |  |
| `status` | InterviewStatus | oui |  |
| `notes` | string \| null | oui |  |
| `created_at` | string (date-time) | oui |  |
| `updated_at` | string (date-time) | oui |  |
| `evaluators` | list[UserBrief] | oui |  |

### `MatchAssessmentRead`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `id` | string (uuid) | oui |  |
| `application_id` | string (uuid) | oui |  |
| `score` | number | oui |  |
| `scoring_version` | string | oui |  |
| `criteria_snapshot` | any \| null | oui |  |
| `explanation` | any \| null | oui |  |
| `created_at` | string (date-time) | oui |  |

### `NotificationRead`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `id` | string (uuid) | oui |  |
| `event_type` | string | oui | voir « Événements émis » |
| `title` | string | oui |  |
| `message` | string | oui |  |
| `related_entity_type` | string \| null | oui | `recruitment_request`, `job_posting`, `application`, `interview`, `decision` |
| `related_entity_id` | string (uuid) \| null | oui |  |
| `read_at` | string (date-time) \| null | oui | `null` = non lue |
| `created_at` | string (date-time) | oui |  |

### `PostingDetail`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `id` | string (uuid) | oui |  |
| `recruitment_request_id` | string (uuid) | oui |  |
| `created_by` | string (uuid) | oui |  |
| `approved_by` | string (uuid) \| null | oui |  |
| `title` | string | oui |  |
| `description` | string \| null | oui |  |
| `responsibilities` | string \| null | oui |  |
| `location` | string \| null | oui |  |
| `contract_type` | string \| null | oui |  |
| `required_documents` | list[string] \| null | oui |  |
| `distribution_channels` | list[string] \| null | oui |  |
| `closing_date` | string (date) \| null | oui |  |
| `status` | JobPostingStatus | oui |  |
| `version` | integer | oui |  |
| `weights_validated_by` | string (uuid) \| null | oui |  |
| `weights_validated_at` | string (date-time) \| null | oui |  |
| `created_at` | string (date-time) | oui |  |
| `updated_at` | string (date-time) | oui |  |
| `criteria` | list[CriterionRead] | oui |  |
| `ahp` | object \| null | non |  |
| `locked` | boolean | oui |  |

### `Ranking`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `job_posting_id` | string (uuid) | oui |  |
| `advisory_notice` | string | non | défaut "Score indicatif calculé par l'IA : il ne décide jamais d'une présélection ni d'une embauche." |
| `items` | list[RankingItem] | oui |  |

### `ReadAllResult`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `updated` | integer | oui |  |

### `RequestDetail`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `id` | string (uuid) | oui |  |
| `structure_id` | string (uuid) | oui |  |
| `manager_id` | string (uuid) | oui |  |
| `title` | string | oui |  |
| `reason` | string \| null | oui |  |
| `number_of_positions` | integer | oui |  |
| `responsibilities` | string \| null | oui |  |
| `contract_type` | string \| null | oui |  |
| `desired_start_date` | string (date) \| null | oui |  |
| `urgency` | string \| null | oui |  |
| `status` | RequestStatus | oui |  |
| `hr_comment` | string \| null | oui |  |
| `decided_by` | string (uuid) \| null | oui |  |
| `decision_date` | string (date-time) \| null | oui |  |
| `need_summary` | string \| null | oui |  |
| `missions` | list[string] \| null | oui |  |
| `experience_level` | string \| null | oui |  |
| `required_education` | string \| null | oui |  |
| `team_context` | string \| null | oui |  |
| `constraints` | string \| null | oui |  |
| `created_at` | string (date-time) | oui |  |
| `updated_at` | string (date-time) | oui |  |
| `skills` | list[SkillRead] | oui |  |

### `SkillRead`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `id` | string (uuid) | oui |  |
| `recruitment_request_id` | string (uuid) | oui |  |
| `name` | string | oui |  |
| `family` | SkillFamily | oui |  |
| `category` | SkillCategory | oui |  |
| `required_level` | string \| null | oui |  |
| `needed_day_one` | boolean | oui |  |
| `learnable_after_hiring` | boolean | oui |  |
| `learning_time` | string \| null | oui |  |
| `internal_training` | boolean | oui |  |
| `justification` | string \| null | oui |  |

### `StructureRead`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `id` | string (uuid) | oui |  |
| `name` | string | oui |  |
| `description` | string \| null | oui |  |
| `parent_structure_id` | string (uuid) \| null | oui |  |
| `created_at` | string (date-time) | oui |  |
| `updated_at` | string (date-time) | oui |  |

### `Synthesis`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `application_id` | string (uuid) | oui |  |
| `evaluator_weighted_score` | number \| null | oui |  |
| `manager_weighted_score` | number \| null | oui |  |
| `criteria` | list[CriterionSynthesisRead] | oui |  |
| `flagged_criteria` | list[CriterionSynthesisRead] | oui |  |
| `evaluations` | list[EvaluationSummary] | oui |  |
| `latest_match_score` | number \| null | non |  |
| `ai_notice` | string | non | défaut "Le score IA est indicatif : la décision appartient à la DRH et au manager." |

### `TokenResponse`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `access_token` | string | oui |  |
| `token_type` | string | non | défaut "bearer" |
| `expires_in` | integer | oui |  |
| `user` | UserRead | oui |  |

### `UnreadCount`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `count` | integer | oui |  |

### `UserRead`

| Champ | Type | Requis | Contraintes |
|---|---|---|---|
| `id` | string (uuid) | oui |  |
| `first_name` | string | oui |  |
| `last_name` | string | oui |  |
| `email` | string | oui |  |
| `role` | Role | oui |  |
| `is_active` | boolean | oui |  |
| `created_at` | string (date-time) | oui |  |
| `updated_at` | string (date-time) | oui |  |

Les réponses paginées `Page[X]` contiennent `items: list[X]`, `total`, `page`, `size`.
