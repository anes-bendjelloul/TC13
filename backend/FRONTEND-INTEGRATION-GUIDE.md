# DOXA — Guide d'intégration frontend

> **Public** : les 2 développeurs frontend (et l'équipe UI/UX pour les écrans et les messages d'erreur).
> **Source de vérité** : le code de l'API (OpenAPI généré par FastAPI). Le détail champ par champ de chaque schéma est dans [API.md](API.md), et la documentation interactive dans **`/docs`** (Swagger) quand l'API tourne.
> **Statut** : les 95 endpoints fonctionnent et sont testés (121 tests pytest ; 194 requêtes Bruno, qui ne couvrent pas encore les 4 endpoints de notifications), mais **sur une base de test locale**. Le branchement sur la base officielle n'est pas encore fait (voir [DATABASE-INTEGRATION-GUIDE.md](DATABASE-INTEGRATION-GUIDE.md)). Les valeurs d'enum peuvent encore changer.

Sommaire :

- A. [Se connecter à l'API](#a-se-connecter-à-lapi)
- B. [Catalogue des endpoints](#b-catalogue-des-endpoints)
- C. [Priorités d'intégration](#c-priorités-dintégration)
- D. [Exemples réels](#d-exemples-réels)

---

## A. Se connecter à l'API

### A.1 Adresses

| Élément | Valeur |
|---|---|
| URL de base (local) | `http://localhost:8000/api/v1` |
| Santé (hors préfixe) | `GET http://localhost:8000/health` → `{"status":"ok","database":"ok"}` |
| Swagger / OpenAPI | `http://localhost:8000/docs` et `http://localhost:8000/openapi.json` |
| Format | JSON (UTF-8) partout, sauf le dépôt de document (multipart) et le téléchargement (fichier binaire) |
| Identifiants | UUID (chaînes) |
| Dates | ISO 8601 avec fuseau, par exemple `2026-12-21T15:33:33.657884+01:00`. Les champs « date seule » (`desired_start_date`, `closing_date`, `hire_date`) sont au format `AAAA-MM-JJ`. |

Lancer l'API en local : voir [README.md](README.md) (`uvicorn app.main:app --reload`).

### A.2 CORS : action requise

Le CORS **n'est activé que si la variable `CORS_ORIGINS` est définie**. Elle n'est **pas** définie dans le `.env` local actuel : un frontend servi depuis une autre origine sera donc bloqué par le navigateur.

Indiquez au backend l'adresse de votre serveur de développement (par exemple `http://localhost:5173` pour Vite, `http://localhost:3000` pour Next ou CRA). Elle sera ajoutée au `.env` :

```env
CORS_ORIGINS=http://localhost:5173,http://localhost:3000
```

Configuration appliquée : `allow_credentials=True`, toutes méthodes, tous en-têtes. Le jeton passe par l'en-tête `Authorization`, pas par un cookie.

### A.3 Authentification (JWT)

1. **Connexion** : `POST /auth/login` avec un corps **JSON** `{"email": "...", "password": "..."}`. Ce n'est **pas** un formulaire OAuth2 `x-www-form-urlencoded`.
2. **Réponse** : `access_token`, `token_type: "bearer"`, `expires_in: 3600` (en secondes) et `user` (id, prénom, nom, email, **`role`**, `is_active`).
3. **Appels suivants** : ajouter l'en-tête `Authorization: Bearer <access_token>`.
4. **Durée de vie** : **60 minutes**. Il n'existe **pas** de jeton de rafraîchissement : à l'expiration, l'API renvoie 401 et il faut renvoyer l'utilisateur vers la page de connexion.
5. **Déconnexion** : il n'y a pas d'endpoint ; il suffit de supprimer le jeton côté client.
6. **Profil courant** : `GET /auth/me`, utile au rechargement de la page.
7. **Pas d'inscription publique** : c'est la DRH qui crée les comptes (`POST /users`, et `POST /candidates/{id}/account` pour un candidat).

**Rôles** (champ `user.role`), utilisés pour choisir l'espace à afficher :

| Rôle | Espace |
|---|---|
| `MANAGER` | Manager demandeur |
| `HR` | DRH |
| `RECRUITER` | Recruteur |
| `INTERNAL_EVALUATOR` | Évaluateur interne (coordination des entretiens) |
| `OPERATIONAL_EVALUATOR` | Évaluateur opérationnel (rapports, scores) |
| `CANDIDATE` | Candidat |
| `EMPLOYEE` | Employé (candidat embauché) |

Masquer un bouton selon le rôle améliore l'ergonomie, mais **l'API revérifie toujours les droits**.

### A.4 Format des erreurs

Toutes les erreurs ont la même forme :

```json
{"error": {"code": "CODE_MACHINE", "message": "Message en français, affichable", "details": null}}
```

| HTTP | `code` (exemples réels du code) | Signification | Que faire côté UI |
|---|---|---|---|
| 400 | `BAD_REQUEST`, `UNSUPPORTED_FILE_TYPE`, `FILE_TOO_LARGE`, `EMPTY_FILE` | Requête ou fichier refusé (10 Mo max ; extensions .pdf .doc .docx .odt .txt .png .jpg .jpeg) | Afficher `message` |
| 401 | `UNAUTHORIZED` (sans jeton, ou « Jeton invalide ou expiré »), `INVALID_CREDENTIALS` | Pas de jeton, jeton expiré ou invalide, mauvais identifiants | Retour à la connexion (sauf sur le login : afficher `message`) |
| 403 | `FORBIDDEN`, `ACCOUNT_DISABLED` | Rôle non autorisé, ou compte désactivé | Afficher `message` ; ne pas réessayer |
| 404 | `NOT_FOUND` | N'existe pas **ou** hors de votre périmètre (l'API ne révèle pas l'existence d'une ressource) | Page « introuvable » |
| 409 | `INVALID_STATE`, `CONFLICT`, `DUPLICATE_APPLICATION`, `DUPLICATE_EVALUATION`, `DUPLICATE_SCORE`, `EMAIL_ALREADY_USED`, `EVALUATOR_ALREADY_ASSIGNED`, `DECISION_ALREADY_FINAL`, `CANDIDATE_ALREADY_HAS_ACCOUNT`, `CANDIDATE_HAS_ACCOUNT` (email non modifiable), `CONSTRAINT_VIOLATION` | Action impossible dans l'état actuel (workflow), ou doublon | Afficher `message`, puis recharger la ressource |
| 422 | `VALIDATION_ERROR` | Champs invalides : `details` = liste de `{loc, msg, type}` | Afficher l'erreur sous chaque champ, grâce à `loc` (par exemple `["body","title"]`) |
| 422 | `BUSINESS_RULE_VIOLATION`, `INCOMPLETE_REQUEST`, `INCOMPLETE_POSTING`, `AHP_INCONSISTENT`, `WEIGHTS_NOT_VALIDATED`, `POSITIONS_FILLED`, `CRITERIA_LOCKED`, `NOT_A_CV`, … | Règle métier non respectée | Afficher `message` |
| 500 | (pas de corps JSON standard) | Bug ou problème de base | Message générique, puis prévenir le backend |

La clé `details` n'est présente que lorsqu'elle contient quelque chose (erreurs de validation, contraintes).

Les `msg` de `VALIDATION_ERROR` viennent de Pydantic **en anglais**, par exemple `Field required`. Il vaut mieux les traduire côté UI à partir de `type` (`missing`, `enum`, `greater_than_equal`, `string_too_long`…).

### A.5 Listes paginées

Les endpoints de liste acceptent `?page=1&size=20` (`size` entre 1 et 100, 20 par défaut) et renvoient :

```json
{"items": [ ... ], "total": 42, "page": 1, "size": 20}
```

Exceptions (tableaux simples, sans pagination) : les sous-ressources d'un objet, comme `/skills`, `/criteria`, `/match-assessments`, `/criterion-scores`, `/interviews/{id}/evaluations` et `/applications/{id}/decisions`. La colonne « Réponse » du catalogue indique `list[...]` pour celles-ci et `Page_...` pour les listes paginées.

### A.6 Statuts et transitions (pour les badges et les boutons)

Une action impossible dans l'état actuel renvoie **409 `INVALID_STATE`**.

- **Demande de recrutement** :
  - `DRAFT` → `submit` → `SUBMITTED` ;
  - depuis `SUBMITTED`, la DRH fait un `review` qui mène à `APPROVED`, `REJECTED` (commentaire obligatoire) ou `NEEDS_CLARIFICATION` (commentaire obligatoire) ;
  - depuis `NEEDS_CLARIFICATION`, le manager modifie puis fait `submit` ;
  - `cancel` est possible depuis `DRAFT`, `NEEDS_CLARIFICATION` ou `SUBMITTED`, et mène à `CANCELLED`.
- **Offre** :
  - `DRAFT` → `submit` → `PENDING_APPROVAL` ;
  - depuis `PENDING_APPROVAL`, la DRH fait un `review` : `APPROVE` mène à `PUBLISHED`, `REQUEST_CHANGES` ramène à `DRAFT` ;
  - `PUBLISHED` → `close` → `CLOSED` ;
  - `cancel` est possible depuis `DRAFT` ou `PENDING_APPROVAL`, et mène à `CANCELLED`.
- **Candidature** :
  - `RECEIVED` → `screen` → `SHORTLISTED` ou `REJECTED` (motif obligatoire) ;
  - la planification du premier entretien fait passer `SHORTLISTED` à `IN_EVALUATION` ;
  - `IN_EVALUATION` → `forward-to-hr` → `EVALUATED` (au moins une évaluation soumise est nécessaire) ;
  - `request-complement` ramène `EVALUATED` à `IN_EVALUATION` ;
  - une décision HIRE approuvée par le manager mène à `HIRED` ; une décision REJECT ou NO_HIRE approuvée mène à `NOT_SELECTED` ;
  - `withdraw` mène à `WITHDRAWN`.
- **Entretien** :
  - `PROPOSED` → `confirm` → `CONFIRMED` → `complete` → `COMPLETED` ;
  - `request-reschedule` (depuis `PROPOSED` ou `CONFIRMED`) mène à `RESCHEDULE_REQUESTED` ;
  - une modification de date par l'évaluateur interne remet l'entretien en `PROPOSED` ;
  - `cancel` mène à `CANCELLED`.
- **Évaluation** : brouillon (`submitted_at = null`) → `submit` → définitive. Une évaluation définitive n'est plus modifiable.
- **Décision** : la DRH l'enregistre, puis **le manager demandeur l'approuve** ; elle devient alors finale (`manager_approved_at` renseigné).

### A.7 Valeurs d'enum (pour les listes déroulantes)

Voir le tableau complet dans [DATABASE-INTEGRATION-GUIDE.md §A.4](DATABASE-INTEGRATION-GUIDE.md#a4-valeurs-denum-proposées-par-le-backend-à-confirmer). Elles sont **en MAJUSCULES et encore à confirmer** : gardez les libellés français dans **un seul fichier de traduction** côté frontend (par exemple `CDI` → « CDI », `NEEDS_CLARIFICATION` → « Précisions demandées »).

Valeurs d'action propres à certaines routes :

- `review` d'une demande : `APPROVE`, `REJECT`, `REQUEST_CLARIFICATION` ;
- `review` d'une offre : `APPROVE`, `REQUEST_CHANGES` ;
- `screen` d'une candidature : `SHORTLIST`, `REJECT` ;
- décision : `HIRE`, `REJECT` (`NO_HIRE` passe par sa propre route).

---

## B. Catalogue des endpoints

Généré automatiquement à partir de l'OpenAPI réel de l'application. Pour les routes dont l'accès dépend du périmètre, la colonne « Rôle requis » reprend les règles lues dans le code des services. La colonne « Codes » liste les statuts HTTP documentés.

Les URL sont relatives à `http://localhost:8000`.

### 1. Authentification et comptes

| # | Méthode | URL | But | Rôle requis | Corps (requête) | Réponse | Codes | Paramètres |
|---|---|---|---|---|---|---|---|---|
| 1 | `GET` | `/health` | État de l'API et de la base de données | Public | — | 200 — | 200 | — |
| 2 | `POST` | `/api/v1/auth/login` | Se connecter | Public | LoginRequest | 200 TokenResponse | 200, 401, 403, 422 | — |
| 3 | `GET` | `/api/v1/auth/me` | Profil de l'utilisateur connecté | Tout utilisateur connecté | — | 200 UserRead | 200, 401, 403 | — |
| 4 | `POST` | `/api/v1/auth/change-password` | Changer son mot de passe | Tout utilisateur connecté | ChangePasswordRequest | 204 vide | 204, 401, 403, 422 | — |
| 5 | `POST` | `/api/v1/users` | Créer un compte (DRH) | HR | UserCreate | 201 UserRead | 201, 401, 403, 409, 422 | — |
| 6 | `GET` | `/api/v1/users` | Lister les utilisateurs | HR, INTERNAL_EVALUATOR, RECRUITER | — | 200 Page_UserRead_ | 200, 401, 403, 422 | `role` (query), `is_active` (query), `search` (query), `page` (query), `size` (query) |
| 7 | `GET` | `/api/v1/users/{user_id}` | Consulter un utilisateur (DRH, ou soi-même) | HR, ou l'utilisateur lui-même | — | 200 UserRead | 200, 401, 403, 404, 422 | `user_id`* |
| 8 | `PATCH` | `/api/v1/users/{user_id}` | Modifier un compte : nom, rôle, activation (DRH) | HR | UserUpdate | 200 UserRead | 200, 401, 403, 404, 422 | `user_id`* |
| 9 | `POST` | `/api/v1/users/{user_id}/reset-password` | Réinitialiser le mot de passe d'un compte (DRH) | HR | PasswordReset | 204 vide | 204, 401, 403, 404, 422 | `user_id`* |
| 10 | `POST` | `/api/v1/structures` | Créer une structure (DRH) | HR | StructureCreate | 201 StructureRead | 201, 401, 403, 422 | — |
| 11 | `GET` | `/api/v1/structures` | Lister les structures (personnel interne) | HR, INTERNAL_EVALUATOR, MANAGER, OPERATIONAL_EVALUATOR, RECRUITER | — | 200 Page_StructureRead_ | 200, 401, 403, 422 | `parent_id` (query), `search` (query), `page` (query), `size` (query) |
| 12 | `GET` | `/api/v1/structures/{structure_id}` | Consulter une structure | HR, INTERNAL_EVALUATOR, MANAGER, OPERATIONAL_EVALUATOR, RECRUITER | — | 200 StructureRead | 200, 401, 403, 404, 422 | `structure_id`* |
| 13 | `PATCH` | `/api/v1/structures/{structure_id}` | Modifier une structure (DRH) | HR | StructureUpdate | 200 StructureRead | 200, 401, 403, 404, 422 | `structure_id`* |

### 2. Demandes de recrutement

| # | Méthode | URL | But | Rôle requis | Corps (requête) | Réponse | Codes | Paramètres |
|---|---|---|---|---|---|---|---|---|
| 14 | `POST` | `/api/v1/recruitment-requests` | Créer une demande de recrutement avec ses compétences (manager) | MANAGER | RequestCreate | 201 RequestDetail | 201, 401, 403, 422 | — |
| 15 | `GET` | `/api/v1/recruitment-requests` | Lister les demandes visibles | MANAGER (ses demandes), HR (hors brouillons), RECRUITER (approuvées) | — | 200 Page_RequestRead_ | 200, 401, 422 | `status` (query), `structure_id` (query), `page` (query), `size` (query) |
| 16 | `GET` | `/api/v1/recruitment-requests/{request_id}` | Consulter une demande et ses compétences | MANAGER (ses demandes), HR (hors brouillons), RECRUITER (approuvées) | — | 200 RequestDetail | 200, 401, 404, 422 | `request_id`* |
| 17 | `PATCH` | `/api/v1/recruitment-requests/{request_id}` | Modifier sa demande (DRAFT ou NEEDS_CLARIFICATION) | MANAGER auteur | RequestUpdate | 200 RequestDetail | 200, 401, 403, 404, 409, 422 | `request_id`* |
| 18 | `POST` | `/api/v1/recruitment-requests/{request_id}/submit` | Soumettre la demande à la DRH | MANAGER auteur | — | 200 RequestDetail | 200, 401, 403, 404, 409, 422 | `request_id`* |
| 19 | `POST` | `/api/v1/recruitment-requests/{request_id}/cancel` | Annuler sa demande | MANAGER auteur | — | 200 RequestDetail | 200, 401, 403, 404, 409, 422 | `request_id`* |
| 20 | `POST` | `/api/v1/recruitment-requests/{request_id}/review` | Examiner une demande : approuver, refuser ou demander des précisions (DRH) | HR | ReviewAction | 200 RequestDetail | 200, 401, 403, 404, 409, 422 | `request_id`* |
| 21 | `GET` | `/api/v1/recruitment-requests/{request_id}/skills` | Lister les compétences d'une demande | MANAGER (ses demandes), HR (hors brouillons), RECRUITER (approuvées) | — | 200 list[SkillRead] | 200, 401, 404, 422 | `request_id`* |
| 22 | `POST` | `/api/v1/recruitment-requests/{request_id}/skills` | Ajouter une compétence (manager auteur) | MANAGER auteur | SkillCreate | 201 SkillRead | 201, 401, 403, 404, 409, 422 | `request_id`* |
| 23 | `PATCH` | `/api/v1/recruitment-requests/{request_id}/skills/{skill_id}` | Modifier une compétence | MANAGER auteur | SkillUpdate | 200 SkillRead | 200, 401, 403, 404, 409, 422 | `request_id`*, `skill_id`* |
| 24 | `DELETE` | `/api/v1/recruitment-requests/{request_id}/skills/{skill_id}` | Supprimer une compétence | MANAGER auteur | — | 204 vide | 204, 401, 403, 404, 409, 422 | `request_id`*, `skill_id`* |

### 3. Offres d'emploi, critères, AHP

| # | Méthode | URL | But | Rôle requis | Corps (requête) | Réponse | Codes | Paramètres |
|---|---|---|---|---|---|---|---|---|
| 25 | `POST` | `/api/v1/job-postings` | Créer une offre depuis une demande approuvée (recruteur) | RECRUITER | PostingCreate | 201 PostingDetail | 201, 401, 403, 404, 409, 422 | — |
| 26 | `GET` | `/api/v1/job-postings` | Lister les offres visibles | HR, RECRUITER, INTERNAL_EVALUATOR (toutes) ; MANAGER (ses demandes) ; OPERATIONAL_EVALUATOR (offres de ses entretiens, non clôturées) ; CANDIDATE/EMPLOYEE (offres où il a postulé) | — | 200 Page_PostingRead_ | 200, 401, 422 | `status` (query), `recruitment_request_id` (query), `search` (query), `page` (query), `size` (query) |
| 27 | `GET` | `/api/v1/job-postings/{posting_id}` | Consulter une offre, ses critères et l'AHP | Comme la liste des offres (périmètre) | — | 200 PostingDetail | 200, 401, 404, 422 | `posting_id`* |
| 28 | `PATCH` | `/api/v1/job-postings/{posting_id}` | Modifier une offre en brouillon (recruteur) | RECRUITER | PostingUpdate | 200 PostingDetail | 200, 401, 403, 404, 409, 422 | `posting_id`* |
| 29 | `POST` | `/api/v1/job-postings/{posting_id}/submit` | Soumettre l'offre et sa stratégie de diffusion à la DRH (recruteur) | RECRUITER | — | 200 PostingDetail | 200, 401, 403, 404, 409, 422 | `posting_id`* |
| 30 | `POST` | `/api/v1/job-postings/{posting_id}/review` | Valider (publier) l'offre ou demander des modifications (DRH) | HR | PostingReview | 200 PostingDetail | 200, 401, 403, 404, 409, 422 | `posting_id`* |
| 31 | `POST` | `/api/v1/job-postings/{posting_id}/close` | Clôturer une offre publiée | HR, RECRUITER | — | 200 PostingDetail | 200, 401, 403, 404, 409, 422 | `posting_id`* |
| 32 | `POST` | `/api/v1/job-postings/{posting_id}/cancel` | Annuler une offre non publiée | HR, RECRUITER | — | 200 PostingDetail | 200, 401, 403, 404, 409, 422 | `posting_id`* |
| 33 | `GET` | `/api/v1/job-postings/{posting_id}/criteria` | Lister les critères | Comme la liste des offres (périmètre) | — | 200 list[CriterionRead] | 200, 401, 404, 422 | `posting_id`* |
| 34 | `POST` | `/api/v1/job-postings/{posting_id}/criteria` | Ajouter un critère (recruteur) | RECRUITER | CriterionCreate | 201 CriterionRead | 201, 401, 403, 404, 409, 422 | `posting_id`* |
| 35 | `POST` | `/api/v1/job-postings/{posting_id}/criteria/from-skills` | Générer les critères à partir des compétences de la demande (recruteur) | RECRUITER | — | 200 list[CriterionRead] | 200, 401, 403, 404, 409, 422 | `posting_id`* |
| 36 | `PATCH` | `/api/v1/job-postings/{posting_id}/criteria/{criterion_id}` | Modifier un critère (recruteur) | RECRUITER | CriterionUpdate | 200 CriterionRead | 200, 401, 403, 404, 409, 422 | `posting_id`*, `criterion_id`* |
| 37 | `DELETE` | `/api/v1/job-postings/{posting_id}/criteria/{criterion_id}` | Supprimer un critère (recruteur) | RECRUITER | — | 204 vide | 204, 401, 403, 404, 409, 422 | `posting_id`*, `criterion_id`* |
| 38 | `GET` | `/api/v1/job-postings/{posting_id}/ahp` | Consulter la matrice AHP, les poids et le CR | Comme la liste des offres (périmètre) | — | 200 AHPRead | 200, 401, 404, 422 | `posting_id`* |
| 39 | `PUT` | `/api/v1/job-postings/{posting_id}/ahp` | Saisir les comparaisons par paires (manager demandeur) | MANAGER demandeur | AHPInput | 200 AHPRead | 200, 401, 403, 404, 409, 422 | `posting_id`* |
| 40 | `POST` | `/api/v1/job-postings/{posting_id}/ahp/validate` | Valider les poids (DRH, seulement si CR ≤ 0,10) | HR | — | 200 AHPRead | 200, 401, 403, 404, 409, 422 | `posting_id`* |

### 4. Candidats et candidatures

| # | Méthode | URL | But | Rôle requis | Corps (requête) | Réponse | Codes | Paramètres |
|---|---|---|---|---|---|---|---|---|
| 41 | `POST` | `/api/v1/candidates` | Enregistrer un candidat (recruteur, DRH) | HR, RECRUITER | CandidateCreate | 201 CandidateRead | 201, 401, 403, 422 | — |
| 42 | `GET` | `/api/v1/candidates` | Rechercher des candidats (recruteur, DRH) | HR, RECRUITER | — | 200 Page_CandidateRead_ | 200, 401, 403, 422 | `search` (query), `page` (query), `size` (query) |
| 43 | `GET` | `/api/v1/candidates/me` | Mon profil candidat (candidat) | CANDIDATE | — | 200 CandidateRead | 200, 401, 403, 404 | — |
| 44 | `GET` | `/api/v1/candidates/{candidate_id}` | Consulter un candidat (recruteur, DRH) | HR, RECRUITER | — | 200 CandidateRead | 200, 401, 403, 404, 422 | `candidate_id`* |
| 45 | `PATCH` | `/api/v1/candidates/{candidate_id}` | Modifier un candidat (recruteur, DRH) | HR, RECRUITER | CandidateUpdate | 200 CandidateRead | 200, 401, 403, 404, 409, 422 | `candidate_id`* |
| 46 | `POST` | `/api/v1/candidates/{candidate_id}/account` | Créer le compte de connexion du candidat (DRH) | HR | CandidateAccountCreate | 201 CandidateAccountRead | 201, 401, 403, 404, 409, 422 | `candidate_id`* |
| 47 | `POST` | `/api/v1/applications` | Enregistrer une candidature sur une offre publiée (recruteur) | RECRUITER | ApplicationCreate | 201 ApplicationDetail | 201, 401, 403, 404, 409, 422 | — |
| 48 | `GET` | `/api/v1/applications` | Lister les candidatures visibles | HR, RECRUITER (toutes) ; MANAGER (ses offres) ; INTERNAL_EVALUATOR (phase d'évaluation) ; OPERATIONAL_EVALUATOR (ses entretiens, offre non clôturée) ; CANDIDATE/EMPLOYEE (les siennes) | — | 200 Page_ApplicationListItem_ | 200, 401, 422 | `job_posting_id` (query), `status` (query), `candidate_id` (query), `page` (query), `size` (query) |
| 49 | `GET` | `/api/v1/applications/{application_id}` | Consulter une candidature | Comme la liste des candidatures | — | 200 ApplicationDetail | 200, 401, 404, 422 | `application_id`* |
| 50 | `PATCH` | `/api/v1/applications/{application_id}/cv` | Sélectionner le CV (recruteur) | RECRUITER | CVUpdate | 200 ApplicationDetail | 200, 401, 403, 404, 409, 422 | `application_id`* |
| 51 | `POST` | `/api/v1/applications/{application_id}/screen` | Présélectionner ou écarter, avec motif (recruteur) | RECRUITER | ScreeningDecision | 200 ApplicationDetail | 200, 401, 403, 404, 409, 422 | `application_id`* |
| 52 | `POST` | `/api/v1/applications/{application_id}/forward-to-hr` | Transmettre la candidature évaluée à la DRH (recruteur) | RECRUITER | ForwardToHR | 200 ApplicationDetail | 200, 401, 403, 404, 409, 422 | `application_id`* |
| 53 | `POST` | `/api/v1/applications/{application_id}/request-complement` | Demander une évaluation complémentaire (DRH, manager demandeur) | HR, MANAGER demandeur | ReasonInput | 200 ApplicationDetail | 200, 401, 403, 404, 409, 422 | `application_id`* |
| 54 | `POST` | `/api/v1/applications/{application_id}/withdraw` | Enregistrer le retrait du candidat (recruteur) | RECRUITER | ReasonInput | 200 ApplicationDetail | 200, 401, 403, 404, 409, 422 | `application_id`* |

### 5. Documents

| # | Méthode | URL | But | Rôle requis | Corps (requête) | Réponse | Codes | Paramètres |
|---|---|---|---|---|---|---|---|---|
| 55 | `POST` | `/api/v1/documents` | Déposer un document : CV, lettre, diplôme (recruteur, DRH) | HR, RECRUITER | formulaire multipart : candidate_id, document_type, file, application_id? | 201 DocumentRead | 201, 400, 401, 403, 404, 422 | — |
| 56 | `GET` | `/api/v1/documents` | Rechercher des documents (dans son périmètre) | HR, RECRUITER (tous) ; CANDIDATE/EMPLOYEE (les siens) ; autres : documents des candidatures de leur périmètre | — | 200 Page_DocumentRead_ | 200, 401, 422 | `candidate_id` (query), `application_id` (query), `document_type` (query), `search` (query), `page` (query), `size` (query) |
| 57 | `GET` | `/api/v1/documents/{document_id}` | Métadonnées d'un document | Comme la liste des documents | — | 200 DocumentRead | 200, 401, 404, 422 | `document_id`* |
| 58 | `GET` | `/api/v1/documents/{document_id}/download` | Télécharger le fichier | Comme la liste des documents | — | 200 fichier | 200, 401, 404, 422 | `document_id`* |

### 6. Matching IA

| # | Méthode | URL | But | Rôle requis | Corps (requête) | Réponse | Codes | Paramètres |
|---|---|---|---|---|---|---|---|---|
| 59 | `POST` | `/api/v1/applications/{application_id}/match-assessments` | Enregistrer un résultat de matching IA (recruteur ou assistant IA avec son jeton) | RECRUITER | MatchAssessmentCreate | 201 MatchAssessmentRead | 201, 401, 403, 404, 409, 422 | `application_id`* |
| 60 | `GET` | `/api/v1/applications/{application_id}/match-assessments` | Historique des scores de matching (DRH, recruteur, manager demandeur) | HR, RECRUITER, MANAGER (périmètre) | — | 200 list[MatchAssessmentRead] | 200, 401, 403, 404, 422 | `application_id`* |
| 61 | `GET` | `/api/v1/job-postings/{posting_id}/match-ranking` | Classement indicatif des candidatures par dernier score IA | HR, RECRUITER, MANAGER (périmètre) | — | 200 Ranking | 200, 401, 403, 404, 422 | `posting_id`* |

### 7. Entretiens et évaluations

| # | Méthode | URL | But | Rôle requis | Corps (requête) | Réponse | Codes | Paramètres |
|---|---|---|---|---|---|---|---|---|
| 62 | `POST` | `/api/v1/interviews` | Planifier un entretien et désigner les évaluateurs (évaluateur interne) | INTERNAL_EVALUATOR | InterviewCreate | 201 InterviewDetail | 201, 401, 403, 404, 409, 422 | — |
| 63 | `GET` | `/api/v1/interviews` | Lister les entretiens visibles (calendrier) | Périmètre des candidatures ; OPERATIONAL_EVALUATOR : ses entretiens seulement | — | 200 Page_InterviewRead_ | 200, 401, 422 | `application_id` (query), `status` (query), `evaluator_id` (query), `date_from` (query), `date_to` (query), `page` (query), `size` (query) |
| 64 | `GET` | `/api/v1/interviews/{interview_id}` | Consulter un entretien | Comme la liste des entretiens | — | 200 InterviewDetail | 200, 401, 404, 422 | `interview_id`* |
| 65 | `PATCH` | `/api/v1/interviews/{interview_id}` | Modifier ou reprogrammer un entretien (évaluateur interne) | INTERNAL_EVALUATOR | InterviewUpdate | 200 InterviewDetail | 200, 401, 403, 404, 409, 422 | `interview_id`* |
| 66 | `POST` | `/api/v1/interviews/{interview_id}/evaluators` | Affecter un évaluateur (évaluateur interne) | INTERNAL_EVALUATOR | EvaluatorAssign | 201 InterviewDetail | 201, 401, 403, 404, 409, 422 | `interview_id`* |
| 67 | `DELETE` | `/api/v1/interviews/{interview_id}/evaluators/{evaluator_id}` | Retirer un évaluateur, par exemple en cas de désistement (évaluateur interne) | INTERNAL_EVALUATOR | — | 200 InterviewDetail | 200, 401, 403, 404, 409, 422 | `interview_id`*, `evaluator_id`* |
| 68 | `POST` | `/api/v1/interviews/{interview_id}/confirm` | Confirmer le créneau (candidat, ou évaluateur interne pour lui) | CANDIDATE concerné, ou INTERNAL_EVALUATOR | — | 200 InterviewDetail | 200, 401, 403, 404, 409, 422 | `interview_id`* |
| 69 | `POST` | `/api/v1/interviews/{interview_id}/request-reschedule` | Demander une autre date (candidat) | CANDIDATE concerné | RescheduleRequest | 200 InterviewDetail | 200, 401, 403, 404, 409, 422 | `interview_id`* |
| 70 | `POST` | `/api/v1/interviews/{interview_id}/complete` | Marquer l'entretien comme réalisé (évaluateur interne ou évaluateur affecté) | INTERNAL_EVALUATOR, ou OPERATIONAL_EVALUATOR affecté | — | 200 InterviewDetail | 200, 401, 403, 404, 409, 422 | `interview_id`* |
| 71 | `POST` | `/api/v1/interviews/{interview_id}/cancel` | Annuler un entretien (évaluateur interne) | INTERNAL_EVALUATOR | CancelInput | 200 InterviewDetail | 200, 401, 403, 404, 409, 422 | `interview_id`* |
| 72 | `POST` | `/api/v1/interviews/{interview_id}/evaluations` | Rédiger son rapport d'évaluation (évaluateur affecté) | OPERATIONAL_EVALUATOR affecté | EvaluationCreate | 201 EvaluationRead | 201, 401, 403, 404, 409, 422 | `interview_id`* |
| 73 | `GET` | `/api/v1/interviews/{interview_id}/evaluations` | Évaluations d'un entretien | HR, RECRUITER, MANAGER, INTERNAL_EVALUATOR (toutes) ; OPERATIONAL_EVALUATOR (la sienne) ; pas CANDIDATE | — | 200 list[EvaluationRead] | 200, 401, 403, 404, 422 | `interview_id`* |
| 74 | `GET` | `/api/v1/evaluations/{evaluation_id}` | Consulter une évaluation | Auteur, ou HR, RECRUITER, MANAGER, INTERNAL_EVALUATOR (périmètre) | — | 200 EvaluationRead | 200, 401, 404, 422 | `evaluation_id`* |
| 75 | `PATCH` | `/api/v1/evaluations/{evaluation_id}` | Modifier son brouillon d'évaluation | OPERATIONAL_EVALUATOR auteur | EvaluationUpdate | 200 EvaluationRead | 200, 401, 403, 404, 409, 422 | `evaluation_id`* |
| 76 | `POST` | `/api/v1/evaluations/{evaluation_id}/submit` | Soumettre son évaluation (définitif) | OPERATIONAL_EVALUATOR auteur | — | 200 EvaluationRead | 200, 401, 403, 404, 409, 422 | `evaluation_id`* |
| 77 | `POST` | `/api/v1/applications/{application_id}/criterion-scores` | Noter des critères de 1 à 5 (évaluateur affecté ou manager demandeur) | OPERATIONAL_EVALUATOR affecté, MANAGER demandeur | CriterionScoreBatch | 201 list[CriterionScoreRead] | 201, 401, 403, 404, 409, 422 | `application_id`* |
| 78 | `GET` | `/api/v1/applications/{application_id}/criterion-scores` | Scores par critère d'une candidature | HR, RECRUITER, MANAGER, INTERNAL_EVALUATOR (tous) ; OPERATIONAL_EVALUATOR (les siens) ; pas CANDIDATE | — | 200 list[CriterionScoreRead] | 200, 401, 403, 404, 422 | `application_id`* |
| 79 | `PATCH` | `/api/v1/criterion-scores/{score_id}` | Corriger son score (avant la décision finale) | Auteur du score (OPERATIONAL_EVALUATOR ou MANAGER) | CriterionScoreUpdate | 200 CriterionScoreRead | 200, 401, 403, 404, 409, 422 | `score_id`* |
| 80 | `GET` | `/api/v1/applications/{application_id}/synthesis` | Synthèse : scores pondérés évaluateurs et manager, points de désaccord | HR, RECRUITER, MANAGER (périmètre) | — | 200 Synthesis | 200, 401, 403, 404, 422 | `application_id`* |

### 8. Décisions, employés, audit

| # | Méthode | URL | But | Rôle requis | Corps (requête) | Réponse | Codes | Paramètres |
|---|---|---|---|---|---|---|---|---|
| 81 | `POST` | `/api/v1/applications/{application_id}/decisions` | Enregistrer une décision HIRE ou REJECT (DRH) | HR | DecisionCreate | 201 DecisionDetail | 201, 401, 403, 404, 409, 422 | `application_id`* |
| 82 | `GET` | `/api/v1/applications/{application_id}/decisions` | Historique des décisions d'une candidature | HR, RECRUITER, MANAGER (périmètre) | — | 200 list[DecisionDetail] | 200, 401, 403, 404, 422 | `application_id`* |
| 83 | `POST` | `/api/v1/job-postings/{posting_id}/no-hire-decisions` | Décider de ne retenir personne sur une offre (DRH) | HR | NoHireDecision | 201 list[DecisionDetail] | 201, 401, 403, 404, 409, 422 | `posting_id`* |
| 84 | `POST` | `/api/v1/decisions/{decision_id}/approve` | Approuver la décision (manager demandeur) : elle devient finale | MANAGER demandeur | — | 200 DecisionDetail | 200, 401, 403, 404, 409, 422 | `decision_id`* |
| 85 | `GET` | `/api/v1/decisions` | Lister les décisions (DRH, manager, recruteur) | HR, RECRUITER, MANAGER (périmètre) | — | 200 Page_DecisionRead_ | 200, 401, 403, 422 | `pending_manager_approval` (query), `job_posting_id` (query), `page` (query), `size` (query) |
| 86 | `GET` | `/api/v1/decisions/{decision_id}` | Consulter une décision | HR, RECRUITER, MANAGER (périmètre) | — | 200 DecisionDetail | 200, 401, 404, 422 | `decision_id`* |
| 87 | `GET` | `/api/v1/employees` | Lister les employés recrutés (DRH) | HR | — | 200 Page_EmployeeRead_ | 200, 401, 403, 422 | `employment_status` (query), `search` (query), `page` (query), `size` (query) |
| 88 | `GET` | `/api/v1/employees/me` | Mon profil employé | Tout compte ayant un profil employé | — | 200 EmployeeRead | 200, 401, 404 | — |
| 89 | `GET` | `/api/v1/employees/{employee_id}` | Consulter un employé (DRH) | HR | — | 200 EmployeeRead | 200, 401, 403, 404, 422 | `employee_id`* |
| 90 | `PATCH` | `/api/v1/employees/{employee_id}` | Compléter ou modifier un profil employé (DRH) | HR | EmployeeUpdate | 200 EmployeeRead | 200, 401, 403, 404, 422 | `employee_id`* |
| 91 | `GET` | `/api/v1/audit-logs` | Consulter le journal d'audit (DRH) | HR | — | 200 Page_AuditLogRead_ | 200, 401, 403, 422 | `entity_type` (query), `entity_id` (query), `user_id` (query), `action` (query), `date_from` (query), `date_to` (query), `page` (query), `size` (query) |

### 9. Notifications in-app

Chaque utilisateur ne voit et ne modifie que **ses** notifications. Une notification d'un autre utilisateur renvoie **404**.

| # | Méthode | URL | But | Rôle requis | Corps (requête) | Réponse | Codes | Paramètres |
|---|---|---|---|---|---|---|---|---|
| 92 | `GET` | `/api/v1/notifications/me` | Mes notifications (plus récentes d'abord) | Tout compte connecté | — | 200 Page_NotificationRead_ | 200, 401, 403, 422 | `unread_only` (query, défaut `false`), `page` (query), `size` (query) |
| 93 | `GET` | `/api/v1/notifications/me/unread-count` | Nombre de notifications non lues | Tout compte connecté | — | 200 UnreadCount | 200, 401, 403 | — |
| 94 | `POST` | `/api/v1/notifications/me/read-all` | Tout marquer comme lu | Tout compte connecté | — | 200 ReadAllResult | 200, 401, 403 | — |
| 95 | `PATCH` | `/api/v1/notifications/{notification_id}/read` | Marquer une notification comme lue (idempotent) | Destinataire uniquement | — | 200 NotificationRead | 200, 401, 403, 404, 422 | `notification_id`* |

Événements qui créent une notification (champ `event_type`) :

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

Pour ouvrir l'écran concerné au clic, utiliser `related_entity_type` (`recruitment_request`, `job_posting`, `application`, `interview`, `decision`) et `related_entity_id`.

**95 endpoints.** `*` = paramètre obligatoire. Les champs détaillés de chaque schéma sont dans [API.md](API.md).

---

## C. Priorités d'intégration

L'ordre suit le cycle de recrutement : chaque groupe a besoin des données créées par le précédent. Les comptes de démo (`python scripts/seed_dev.py`, mot de passe `DevPassword123!`) sont : `drh@`, `manager@`, `manager2@`, `recruiter@`, `internal@`, `evaluator@` et `evaluator2@dev.doxa.dz`.

| Priorité | Groupe | Endpoints (n° du catalogue) | Écrans | Remarques |
|---|---|---|---|---|
| **P1** | 1. Authentification et comptes | 2–4, puis 5–13 | Connexion, choix de l'espace selon le rôle, profil, administration des comptes et des structures (DRH) | Bloquant pour tout le reste. Prévoir la gestion globale du 401. |
| **P1** | 2. Demandes de recrutement | 14–24 | Formulaire de demande avec compétences (manager), liste et détail, examen par la DRH | Premier parcours métier complet ; le plus simple à démontrer. |
| **P2** | 3. Offres, critères, AHP | 25–40 | Création de l'offre (recruteur), génération des critères, matrice de comparaisons par paires (manager), validation des poids (DRH) | La matrice AHP est l'écran le plus délicat : afficher le CR et le blocage au-delà de 0,10. |
| **P2** | 4. Candidats et candidatures | 41–54 | Fiche candidat, liste des candidatures par offre, présélection avec motif | — |
| **P2** | 5. Documents | 55–58 | Dépôt (multipart), liste, téléchargement | Téléchargement : faire un `fetch` avec l'en-tête `Authorization`, puis créer un blob. Un simple lien `<a href>` ne transmet pas le jeton. |
| **P3** | 7. Entretiens et évaluations | 62–80 | Calendrier, planification, confirmation par le candidat, rapport d'évaluation, notes par critère, **synthèse** | La synthèse (n° 80) est l'écran clé de la DRH et du manager. |
| **P3** | 8. Décisions, employés, audit | 81–91 | Décision (DRH), approbation (manager), espace employé, journal d'audit | — |
| **P2** | 9. Notifications | 92–95 | Cloche avec compteur dans l'en-tête (tous les rôles), liste des notifications, « tout marquer comme lu » | Interroger `unread-count` à intervalle régulier (par exemple toutes les 30 s) : il n'y a pas de temps réel (WebSocket) au MVP. |
| **P3** | 6. Matching IA | 60–61 (lecture) | Score indicatif et classement sur la liste des candidatures | Toujours afficher le texte `advisory_notice` / `ai_notice` renvoyé par l'API. **Aucun bouton ne doit présélectionner ou rejeter automatiquement à partir du score.** Le POST (n° 59) concerne l'équipe IA. |
| — | Santé | 1 | Indicateur « API disponible » | Facultatif. |

**Espaces candidat et employé** : peu d'écrans. Ils utilisent `GET /candidates/me`, `GET /applications` (ses candidatures), `GET /interviews`, `POST /interviews/{id}/confirm` et `request-reschedule`, `GET /documents`, puis `GET /employees/me` après l'embauche. Ils reçoivent aussi des notifications (`GET /notifications/me`) quand un entretien est proposé, confirmé ou annulé.

**Hors MVP** (aucun endpoint, ne pas les maquetter comme fonctionnels) :

- candidature en ligne par le candidat lui-même : c'est le recruteur qui l'enregistre ;
- notifications et emails ;
- jeton de rafraîchissement ;
- créneaux multiples d'entretien ;
- compétences et disponibilités des évaluateurs.

---

## D. Exemples réels

Ces réponses ont été **capturées sur l'API en fonctionnement** (base de test, transaction annulée ensuite). Les UUID et les dates varient d'un appel à l'autre.

### D.1 Connexion

```http
POST /api/v1/auth/login
Content-Type: application/json

{"email": "drh@doxa.dz", "password": "••••••••"}
```

Réponse `200` :

```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.…",
  "token_type": "bearer",
  "expires_in": 3600,
  "user": {
    "id": "0041d688-a73c-4666-8573-9c6d1eb288bc",
    "first_name": "Samira", "last_name": "Exemple1",
    "email": "drh@doxa.dz", "role": "HR", "is_active": true,
    "created_at": "2026-12-21T15:33:33.567206+01:00",
    "updated_at": "2026-12-21T15:33:33.567214+01:00"
  }
}
```

Mauvais identifiants, réponse `401` :

```json
{"error": {"code": "INVALID_CREDENTIALS", "message": "Email ou mot de passe incorrect"}}
```

### D.2 Envoyer le jeton (exemple `fetch`)

```js
const API = "http://localhost:8000/api/v1";

async function api(path, { method = "GET", body, token } = {}) {
  const res = await fetch(API + path, {
    method,
    headers: {
      ...(body ? { "Content-Type": "application/json" } : {}),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (res.status === 401) { /* supprimer le jeton, rediriger vers /login */ }
  const data = res.status === 204 ? null : await res.json();
  if (!res.ok) throw data.error;      // { code, message, details? }
  return data;
}
```

### D.3 Lister les demandes de recrutement

```http
GET /api/v1/recruitment-requests?page=1&size=20
Authorization: Bearer <jeton du manager>
```

Réponse `200` :

```json
{
  "items": [{
    "id": "9fa0ec45-5fdf-4789-be56-3bdabd12b3b2",
    "structure_id": "b0532362-08ed-4bbd-bb70-08a9a633de5f",
    "manager_id": "d48d4508-add4-4ad5-ada6-31ecd3d080b4",
    "title": "Chargé de clientèle", "reason": "ACTIVITY_INCREASE",
    "number_of_positions": 1, "contract_type": "CDI", "urgency": "HIGH",
    "status": "DRAFT",
    "missions": ["Suivre le portefeuille clients", "Prospecter dans l'Ouest"],
    "responsibilities": null, "desired_start_date": null, "hr_comment": null,
    "decided_by": null, "decision_date": null, "need_summary": null,
    "experience_level": null, "required_education": null,
    "team_context": null, "constraints": null,
    "created_at": "2026-12-21T15:33:33.657884+01:00",
    "updated_at": "2026-12-21T15:33:33.657889+01:00"
  }],
  "total": 1, "page": 1, "size": 20
}
```

Le détail (`GET /recruitment-requests/{id}`) renvoie les mêmes champs, plus `skills[]`.

### D.4 Créer une demande de recrutement (manager)

```http
POST /api/v1/recruitment-requests
Authorization: Bearer <jeton du manager>
Content-Type: application/json

{
  "structure_id": "b0532362-08ed-4bbd-bb70-08a9a633de5f",
  "title": "Chargé de clientèle",
  "reason": "ACTIVITY_INCREASE",
  "number_of_positions": 1,
  "contract_type": "CDI",
  "urgency": "HIGH",
  "missions": ["Suivre le portefeuille clients", "Prospecter dans l'Ouest"],
  "skills": [
    {"name": "CRM", "family": "TECHNICAL", "category": "NICE_TO_HAVE",
     "learnable_after_hiring": true, "learning_time": "3 semaines"},
    {"name": "Anglais", "family": "TECHNICAL", "category": "MUST_HAVE", "needed_day_one": true}
  ]
}
```

Réponse `201` : l'objet complet, avec `"status": "DRAFT"` et `skills[]`. Chaque compétence contient `id`, `recruitment_request_id`, `name`, `family`, `category`, `required_level`, `needed_day_one`, `learnable_after_hiring`, `learning_time`, `internal_training` et `justification`.

Étape suivante : `POST /recruitment-requests/{id}/submit`. Il faut au moins une compétence et des missions ou des responsabilités, sinon l'API renvoie 422 `INCOMPLETE_REQUEST`.

Corps refusés : tout champ inconnu provoque une erreur 422, car l'API refuse les champs en trop. N'envoyez donc pas `status`, `manager_id` ou `id`.

### D.5 Erreur de validation (422)

Corps envoyé : `{"structure_id": "…", "number_of_positions": 0, "urgency": "ASAP"}`

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Données invalides",
    "details": [
      {"loc": ["body", "urgency"], "msg": "Input should be 'LOW', 'NORMAL', 'HIGH' or 'CRITICAL'", "type": "enum"},
      {"loc": ["body", "title"], "msg": "Field required", "type": "missing"},
      {"loc": ["body", "number_of_positions"], "msg": "Input should be greater than or equal to 1", "type": "greater_than_equal"}
    ]
  }
}
```

### D.6 Erreurs d'accès

Sans jeton, réponse `401` :

```json
{"error": {"code": "UNAUTHORIZED", "message": "Authentification requise"}}
```

Rôle non autorisé (un recruteur crée une demande), réponse `403` :

```json
{"error": {"code": "FORBIDDEN", "message": "Action réservée aux rôles : MANAGER"}}
```

Hors périmètre (la DRH examine un brouillon qu'elle ne voit pas), réponse `404` :

```json
{"error": {"code": "NOT_FOUND", "message": "Demande de recrutement introuvable"}}
```

### D.7 Classement IA d'une offre (lecture seule)

`GET /api/v1/job-postings/{id}/match-ranking`, réponse `200` :

```json
{
  "job_posting_id": "cafb1bb2-6216-4ccb-85ed-082f49f36f8d",
  "advisory_notice": "Score indicatif calculé par l'IA : il ne décide jamais d'une présélection ni d'une embauche.",
  "items": [{
    "application_id": "28254a1e-b920-484b-a8bb-9f3e18e8edfe",
    "candidate_id": "e6ebef9d-cccb-4e45-96f6-5a8842ac46ef",
    "candidate_name": "Sarah B", "status": "RECEIVED",
    "score": 82.5, "scoring_version": "rag-v1",
    "assessed_at": "2026-12-21T15:33:33.781915+01:00"
  }]
}
```

Les autres réponses (synthèse, offre détaillée avec AHP, décisions…) sont dans Swagger (`/docs`) et dans [API.md](API.md). La collection Bruno ([bruno/](bruno/)) contient aussi un exemple exécutable pour chacun des 91 premiers endpoints (pas encore pour les notifications, n° 92–95).

### D.8 Notifications : compteur et liste

```http
GET /api/v1/notifications/me/unread-count
Authorization: Bearer <jeton>
```

```json
{"count": 1}
```

```http
GET /api/v1/notifications/me?unread_only=true
Authorization: Bearer <jeton du manager>
```

```json
{
  "items": [
    {
      "id": "6f1c2d9e-0b7a-4c1e-9a52-3e8f1d2c4b70",
      "event_type": "recruitment_request.clarification_requested",
      "title": "Précision demandée",
      "message": "La DRH demande une précision sur « Chargé de clientèle ». Complétez puis resoumettez.",
      "related_entity_type": "recruitment_request",
      "related_entity_id": "0d4e8a1b-5c3f-4e2a-8b6d-9f7a1c2e3d45",
      "read_at": null,
      "created_at": "2026-12-22T10:15:00.000000+01:00"
    }
  ],
  "total": 1,
  "page": 1,
  "size": 20
}
```

Au clic : `PATCH /api/v1/notifications/{id}/read` (renvoie la notification avec `read_at` rempli), puis ouvrir `/recruitment-requests/{related_entity_id}`. Bouton « tout marquer comme lu » : `POST /api/v1/notifications/me/read-all` → `{"updated": 3}`. Exemple illustratif (identifiants fictifs), au format exact renvoyé par l'API.
