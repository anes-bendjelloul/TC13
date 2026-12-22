# DOXA — Rapport d'implémentation du backend

| | |
|---|---|
| Date | 21 décembre 2026 |
| Périmètre | API FastAPI complète du processus de recrutement (CDC Training Camp XIII, 9 étapes) |
| Sources | Cahier des charges TC XIII (FR), Annexe TC XIII (FR), ERD « Updated ERD (with AHP) » (17 tables) |
| Résultat | 91 endpoints · 108 tests Pytest réussis · 194 requêtes Bruno (286 tests) réussies |

**Synthèse** : toutes les fonctionnalités MVP sont implémentées et testées **contre un vrai PostgreSQL**. Mais ce PostgreSQL est une base de test dont le schéma est **dérivé de l'ERD par le backend**, pas la base du coéquipier : aucun DDL ni modèle officiel n'était disponible. L'intégration avec la base officielle reste donc **en attente** (voir C et G).

---

## A. Architecture

Monolithe modulaire. Chaque responsabilité est isolée :

| Couche | Emplacement | Responsabilité |
|---|---|---|
| HTTP | `app/modules/*/router.py` | Routes, codes HTTP, documentation OpenAPI, injection des dépendances |
| Validation | `app/modules/*/schemas.py` | Schémas Pydantic d'entrée (`extra="forbid"`) et de sortie, **séparés des modèles BD** |
| Métier | `app/modules/*/service.py` | Transitions de workflow, règles métier, transactions, audit |
| Accès BD | `app/db/models.py`, `app/db/session.py` | Mapping SQLModel des 17 tables, une session par requête |
| Sécurité | `app/core/security.py`, `deps.py`, `access.py` | JWT, Argon2, rôles, périmètre par ressource |
| Transverse | `app/core/errors.py`, `enums.py`, `pagination.py`, `config.py` | Erreurs uniformes, valeurs autorisées, pagination, configuration |

```
backend/
  app/
    main.py
    core/        access.py config.py deps.py enums.py errors.py pagination.py schemas.py security.py
    db/          models.py session.py
    api/v1/      router.py
    modules/
      auth/ users/ structures/ recruitment_requests/ candidates/ applications/ employees/ audit/
      job_postings/   (+ ahp.py : calcul AHP pur)
      documents/      (+ storage.py : stockage disque sécurisé)
      matching/ interviews/ decisions/
      evaluations/    (+ synthesis.py : désaccords et scores pondérés, fonctions pures)
  tests/       conftest.py flow.py actor.py schema_from_erd.sql unit/ integration/
  bruno/       bruno.json collection.bru environments/local.bru fixtures/ + 16 dossiers
  scripts/     seed_dev.py
  README.md API.md IMPLEMENTATION-REPORT.md PLAN-ANALYSE.md requirements.txt .env.example
```

Rôle des modules :

| Module | Étape CDC | Contenu |
|---|---|---|
| auth | — | Connexion, profil courant, changement de mot de passe |
| users | — | Comptes créés par la DRH (pas d'inscription publique), activation, réinitialisation |
| structures | — | Unités organisationnelles hiérarchiques (cycles interdits) |
| recruitment_requests | 1-2 | Demande + compétences (`job_skills`), soumission, revue DRH (approuver, refuser, demander des précisions) |
| job_postings | 3-4 | Offre, canaux de diffusion (stratégie), critères, **AHP** (poids et CR), validation DRH, publication |
| candidates | 5 | Identité des candidats, création du compte candidat |
| documents | 5 | Dépôt, recherche, téléchargement des CV et pièces, avec contrôle du périmètre |
| applications | 5-6, 8 | Candidature, choix du CV, présélection motivée, transmission à la DRH, complément, retrait |
| matching | 6 | Historique des scores IA (stockage seul) et classement indicatif |
| interviews | 7 | Planification, affectation et désistement d'évaluateurs, confirmation ou report par le candidat |
| evaluations | 7-8 | Rapports d'évaluation, scores par critère (1-5), **synthèse des désaccords** |
| decisions | 9 | Décision DRH + approbation du manager, « ne retenir personne », historique |
| employees | 9 | Profil créé automatiquement à l'embauche finalisée |
| audit | transverse | Journal consultable par la DRH (reconstituer un recrutement) |

Choix transverses :

- **Transactions** : chaque opération métier fait un seul `commit`, qui inclut la ligne d'audit. Par exemple, la finalisation d'une embauche (statut, profil employé, compte, audit) réussit entièrement ou échoue entièrement.
- **Erreurs** : format unique `{"error": {"code", "message", "details"}}` ; 409 pour une transition impossible ou un doublon, 422 pour une règle métier non respectée.
- **Périmètre** : une même fonction filtre les listes et les lectures individuelles. Une ressource hors périmètre renvoie 404, ce qui ne révèle pas son existence.

## B. Endpoints

« Rôle requis » est extrait automatiquement des dépendances FastAPI de chaque route. « Authentifié (périmètre) » signifie que tout utilisateur connecté peut appeler la route, mais que le service ne renvoie que les ressources de son périmètre, ou refuse l'action si son rôle ne convient pas (règles détaillées dans [API.md](API.md)).

**Statut** : « Implémenté et testé » signifie que chaque endpoint a été appelé par la collection Bruno contre l'API réelle (91/91, vérifié via le journal d'accès du serveur) et, pour la quasi-totalité, par Pytest.

| # | Méthode | Chemin | Description | Rôle requis | Statut |
|---|---|---|---|---|---|
| 1 | `GET` | `/health` | État de l'API et de la base de données | Public | ✅ Implémenté et testé |
| 2 | `POST` | `/api/v1/auth/login` | Se connecter | Public | ✅ Implémenté et testé |
| 3 | `GET` | `/api/v1/auth/me` | Profil de l'utilisateur connecté | Authentifié (périmètre) | ✅ Implémenté et testé |
| 4 | `POST` | `/api/v1/auth/change-password` | Changer son mot de passe | Authentifié (périmètre) | ✅ Implémenté et testé |
| 5 | `POST` | `/api/v1/users` | Créer un compte (DRH) | HR | ✅ Implémenté et testé |
| 6 | `GET` | `/api/v1/users` | Lister les utilisateurs | HR, INTERNAL_EVALUATOR, RECRUITER | ✅ Implémenté et testé |
| 7 | `GET` | `/api/v1/users/{user_id}` | Consulter un utilisateur (DRH, ou soi-même) | Authentifié (périmètre) | ✅ Implémenté et testé |
| 8 | `PATCH` | `/api/v1/users/{user_id}` | Modifier un compte : nom, rôle, activation (DRH) | HR | ✅ Implémenté et testé |
| 9 | `POST` | `/api/v1/users/{user_id}/reset-password` | Réinitialiser le mot de passe d'un compte (DRH) | HR | ✅ Implémenté et testé |
| 10 | `POST` | `/api/v1/structures` | Créer une structure (DRH) | HR | ✅ Implémenté et testé |
| 11 | `GET` | `/api/v1/structures` | Lister les structures (personnel interne) | HR, INTERNAL_EVALUATOR, MANAGER, OPERATIONAL_EVALUATOR, RECRUITER | ✅ Implémenté et testé |
| 12 | `GET` | `/api/v1/structures/{structure_id}` | Consulter une structure | HR, INTERNAL_EVALUATOR, MANAGER, OPERATIONAL_EVALUATOR, RECRUITER | ✅ Implémenté et testé |
| 13 | `PATCH` | `/api/v1/structures/{structure_id}` | Modifier une structure (DRH) | HR | ✅ Implémenté et testé |
| 14 | `POST` | `/api/v1/recruitment-requests` | Créer une demande de recrutement avec ses compétences (manager) | MANAGER | ✅ Implémenté et testé |
| 15 | `GET` | `/api/v1/recruitment-requests` | Lister les demandes visibles | Authentifié (périmètre) | ✅ Implémenté et testé |
| 16 | `GET` | `/api/v1/recruitment-requests/{request_id}` | Consulter une demande et ses compétences | Authentifié (périmètre) | ✅ Implémenté et testé |
| 17 | `PATCH` | `/api/v1/recruitment-requests/{request_id}` | Modifier sa demande (DRAFT ou NEEDS_CLARIFICATION) | MANAGER | ✅ Implémenté et testé |
| 18 | `POST` | `/api/v1/recruitment-requests/{request_id}/submit` | Soumettre la demande à la DRH | MANAGER | ✅ Implémenté et testé |
| 19 | `POST` | `/api/v1/recruitment-requests/{request_id}/cancel` | Annuler sa demande | MANAGER | ✅ Implémenté et testé |
| 20 | `POST` | `/api/v1/recruitment-requests/{request_id}/review` | Examiner une demande : approuver, refuser ou demander des précisions (DRH) | HR | ✅ Implémenté et testé |
| 21 | `GET` | `/api/v1/recruitment-requests/{request_id}/skills` | Lister les compétences d'une demande | Authentifié (périmètre) | ✅ Implémenté et testé |
| 22 | `POST` | `/api/v1/recruitment-requests/{request_id}/skills` | Ajouter une compétence (manager auteur) | MANAGER | ✅ Implémenté et testé |
| 23 | `PATCH` | `/api/v1/recruitment-requests/{request_id}/skills/{skill_id}` | Modifier une compétence | MANAGER | ✅ Implémenté et testé |
| 24 | `DELETE` | `/api/v1/recruitment-requests/{request_id}/skills/{skill_id}` | Supprimer une compétence | MANAGER | ✅ Implémenté et testé |
| 25 | `POST` | `/api/v1/job-postings` | Créer une offre depuis une demande approuvée (recruteur) | RECRUITER | ✅ Implémenté et testé |
| 26 | `GET` | `/api/v1/job-postings` | Lister les offres visibles | Authentifié (périmètre) | ✅ Implémenté et testé |
| 27 | `GET` | `/api/v1/job-postings/{posting_id}` | Consulter une offre, ses critères et l'AHP | Authentifié (périmètre) | ✅ Implémenté et testé |
| 28 | `PATCH` | `/api/v1/job-postings/{posting_id}` | Modifier une offre en brouillon (recruteur) | RECRUITER | ✅ Implémenté et testé |
| 29 | `POST` | `/api/v1/job-postings/{posting_id}/submit` | Soumettre l'offre et sa stratégie de diffusion à la DRH (recruteur) | RECRUITER | ✅ Implémenté et testé |
| 30 | `POST` | `/api/v1/job-postings/{posting_id}/review` | Valider (publier) l'offre ou demander des modifications (DRH) | HR | ✅ Implémenté et testé |
| 31 | `POST` | `/api/v1/job-postings/{posting_id}/close` | Clôturer une offre publiée | HR, RECRUITER | ✅ Implémenté et testé |
| 32 | `POST` | `/api/v1/job-postings/{posting_id}/cancel` | Annuler une offre non publiée | HR, RECRUITER | ✅ Implémenté et testé |
| 33 | `GET` | `/api/v1/job-postings/{posting_id}/criteria` | Lister les critères | Authentifié (périmètre) | ✅ Implémenté et testé |
| 34 | `POST` | `/api/v1/job-postings/{posting_id}/criteria` | Ajouter un critère (recruteur) | RECRUITER | ✅ Implémenté et testé |
| 35 | `POST` | `/api/v1/job-postings/{posting_id}/criteria/from-skills` | Générer les critères à partir des compétences de la demande (recruteur) | RECRUITER | ✅ Implémenté et testé |
| 36 | `PATCH` | `/api/v1/job-postings/{posting_id}/criteria/{criterion_id}` | Modifier un critère (recruteur) | RECRUITER | ✅ Implémenté et testé |
| 37 | `DELETE` | `/api/v1/job-postings/{posting_id}/criteria/{criterion_id}` | Supprimer un critère (recruteur) | RECRUITER | ✅ Implémenté et testé |
| 38 | `GET` | `/api/v1/job-postings/{posting_id}/ahp` | Consulter la matrice AHP, les poids et le CR | Authentifié (périmètre) | ✅ Implémenté et testé |
| 39 | `PUT` | `/api/v1/job-postings/{posting_id}/ahp` | Saisir les comparaisons par paires (manager demandeur) | MANAGER | ✅ Implémenté et testé |
| 40 | `POST` | `/api/v1/job-postings/{posting_id}/ahp/validate` | Valider les poids (DRH, seulement si CR ≤ 0,10) | HR | ✅ Implémenté et testé |
| 41 | `POST` | `/api/v1/candidates` | Enregistrer un candidat (recruteur, DRH) | HR, RECRUITER | ✅ Implémenté et testé |
| 42 | `GET` | `/api/v1/candidates` | Rechercher des candidats (recruteur, DRH) | HR, RECRUITER | ✅ Implémenté et testé |
| 43 | `GET` | `/api/v1/candidates/me` | Mon profil candidat (candidat) | CANDIDATE | ✅ Implémenté et testé |
| 44 | `GET` | `/api/v1/candidates/{candidate_id}` | Consulter un candidat (recruteur, DRH) | HR, RECRUITER | ✅ Implémenté et testé |
| 45 | `PATCH` | `/api/v1/candidates/{candidate_id}` | Modifier un candidat (recruteur, DRH) | HR, RECRUITER | ✅ Implémenté et testé |
| 46 | `POST` | `/api/v1/candidates/{candidate_id}/account` | Créer le compte de connexion du candidat (DRH) | HR | ✅ Implémenté et testé |
| 47 | `POST` | `/api/v1/documents` | Déposer un document : CV, lettre, diplôme (recruteur, DRH) | HR, RECRUITER | ✅ Implémenté et testé |
| 48 | `GET` | `/api/v1/documents` | Rechercher des documents (dans son périmètre) | Authentifié (périmètre) | ✅ Implémenté et testé |
| 49 | `GET` | `/api/v1/documents/{document_id}` | Métadonnées d'un document | Authentifié (périmètre) | ✅ Implémenté et testé |
| 50 | `GET` | `/api/v1/documents/{document_id}/download` | Télécharger le fichier | Authentifié (périmètre) | ✅ Implémenté et testé |
| 51 | `POST` | `/api/v1/applications` | Enregistrer une candidature sur une offre publiée (recruteur) | RECRUITER | ✅ Implémenté et testé |
| 52 | `GET` | `/api/v1/applications` | Lister les candidatures visibles | Authentifié (périmètre) | ✅ Implémenté et testé |
| 53 | `GET` | `/api/v1/applications/{application_id}` | Consulter une candidature | Authentifié (périmètre) | ✅ Implémenté et testé |
| 54 | `PATCH` | `/api/v1/applications/{application_id}/cv` | Sélectionner le CV (recruteur) | RECRUITER | ✅ Implémenté et testé |
| 55 | `POST` | `/api/v1/applications/{application_id}/screen` | Présélectionner ou écarter, avec motif (recruteur) | RECRUITER | ✅ Implémenté et testé |
| 56 | `POST` | `/api/v1/applications/{application_id}/forward-to-hr` | Transmettre la candidature évaluée à la DRH (recruteur) | RECRUITER | ✅ Implémenté et testé |
| 57 | `POST` | `/api/v1/applications/{application_id}/request-complement` | Demander une évaluation complémentaire (DRH, manager demandeur) | HR, MANAGER | ✅ Implémenté et testé |
| 58 | `POST` | `/api/v1/applications/{application_id}/withdraw` | Enregistrer le retrait du candidat (recruteur) | RECRUITER | ✅ Implémenté et testé |
| 59 | `POST` | `/api/v1/applications/{application_id}/match-assessments` | Enregistrer un résultat de matching IA (recruteur ou assistant IA avec son jeton) | RECRUITER | ✅ Implémenté et testé |
| 60 | `GET` | `/api/v1/applications/{application_id}/match-assessments` | Historique des scores de matching (DRH, recruteur, manager demandeur) | Authentifié (périmètre) | ✅ Implémenté et testé |
| 61 | `GET` | `/api/v1/job-postings/{posting_id}/match-ranking` | Classement indicatif des candidatures par dernier score IA | Authentifié (périmètre) | ✅ Implémenté et testé |
| 62 | `POST` | `/api/v1/interviews` | Planifier un entretien et désigner les évaluateurs (évaluateur interne) | INTERNAL_EVALUATOR | ✅ Implémenté et testé |
| 63 | `GET` | `/api/v1/interviews` | Lister les entretiens visibles (calendrier) | Authentifié (périmètre) | ✅ Implémenté et testé |
| 64 | `GET` | `/api/v1/interviews/{interview_id}` | Consulter un entretien | Authentifié (périmètre) | ✅ Implémenté et testé |
| 65 | `PATCH` | `/api/v1/interviews/{interview_id}` | Modifier ou reprogrammer un entretien (évaluateur interne) | INTERNAL_EVALUATOR | ✅ Implémenté et testé |
| 66 | `POST` | `/api/v1/interviews/{interview_id}/evaluators` | Affecter un évaluateur (évaluateur interne) | INTERNAL_EVALUATOR | ✅ Implémenté et testé |
| 67 | `DELETE` | `/api/v1/interviews/{interview_id}/evaluators/{evaluator_id}` | Retirer un évaluateur, par exemple en cas de désistement (évaluateur interne) | INTERNAL_EVALUATOR | ✅ Implémenté et testé |
| 68 | `POST` | `/api/v1/interviews/{interview_id}/confirm` | Confirmer le créneau (candidat, ou évaluateur interne pour lui) | CANDIDATE, INTERNAL_EVALUATOR | ✅ Implémenté et testé |
| 69 | `POST` | `/api/v1/interviews/{interview_id}/request-reschedule` | Demander une autre date (candidat) | CANDIDATE | ✅ Implémenté et testé |
| 70 | `POST` | `/api/v1/interviews/{interview_id}/complete` | Marquer l'entretien comme réalisé (évaluateur interne ou évaluateur affecté) | INTERNAL_EVALUATOR, OPERATIONAL_EVALUATOR | ✅ Implémenté et testé |
| 71 | `POST` | `/api/v1/interviews/{interview_id}/cancel` | Annuler un entretien (évaluateur interne) | INTERNAL_EVALUATOR | ✅ Implémenté et testé |
| 72 | `POST` | `/api/v1/interviews/{interview_id}/evaluations` | Rédiger son rapport d'évaluation (évaluateur affecté) | OPERATIONAL_EVALUATOR | ✅ Implémenté et testé |
| 73 | `GET` | `/api/v1/interviews/{interview_id}/evaluations` | Évaluations d'un entretien | Authentifié (périmètre) | ✅ Implémenté et testé |
| 74 | `GET` | `/api/v1/evaluations/{evaluation_id}` | Consulter une évaluation | Authentifié (périmètre) | ✅ Implémenté et testé |
| 75 | `PATCH` | `/api/v1/evaluations/{evaluation_id}` | Modifier son brouillon d'évaluation | OPERATIONAL_EVALUATOR | ✅ Implémenté et testé |
| 76 | `POST` | `/api/v1/evaluations/{evaluation_id}/submit` | Soumettre son évaluation (définitif) | OPERATIONAL_EVALUATOR | ✅ Implémenté et testé |
| 77 | `POST` | `/api/v1/applications/{application_id}/criterion-scores` | Noter des critères de 1 à 5 (évaluateur affecté ou manager demandeur) | MANAGER, OPERATIONAL_EVALUATOR | ✅ Implémenté et testé |
| 78 | `GET` | `/api/v1/applications/{application_id}/criterion-scores` | Scores par critère d'une candidature | Authentifié (périmètre) | ✅ Implémenté et testé |
| 79 | `PATCH` | `/api/v1/criterion-scores/{score_id}` | Corriger son score (avant la décision finale) | MANAGER, OPERATIONAL_EVALUATOR | ✅ Implémenté et testé |
| 80 | `GET` | `/api/v1/applications/{application_id}/synthesis` | Synthèse : scores pondérés évaluateurs et manager, points de désaccord | Authentifié (périmètre) | ✅ Implémenté et testé |
| 81 | `POST` | `/api/v1/applications/{application_id}/decisions` | Enregistrer une décision HIRE ou REJECT (DRH) | HR | ✅ Implémenté et testé |
| 82 | `POST` | `/api/v1/job-postings/{posting_id}/no-hire-decisions` | Décider de ne retenir personne sur une offre (DRH) | HR | ✅ Implémenté et testé |
| 83 | `POST` | `/api/v1/decisions/{decision_id}/approve` | Approuver la décision (manager demandeur) : elle devient finale | MANAGER | ✅ Implémenté et testé |
| 84 | `GET` | `/api/v1/decisions` | Lister les décisions (DRH, manager, recruteur) | Authentifié (périmètre) | ✅ Implémenté et testé |
| 85 | `GET` | `/api/v1/decisions/{decision_id}` | Consulter une décision | Authentifié (périmètre) | ✅ Implémenté et testé |
| 86 | `GET` | `/api/v1/applications/{application_id}/decisions` | Historique des décisions d'une candidature | Authentifié (périmètre) | ✅ Implémenté et testé |
| 87 | `GET` | `/api/v1/employees` | Lister les employés recrutés (DRH) | HR | ✅ Implémenté et testé |
| 88 | `GET` | `/api/v1/employees/me` | Mon profil employé | Authentifié (périmètre) | ✅ Implémenté et testé |
| 89 | `GET` | `/api/v1/employees/{employee_id}` | Consulter un employé (DRH) | HR | ✅ Implémenté et testé |
| 90 | `PATCH` | `/api/v1/employees/{employee_id}` | Compléter ou modifier un profil employé (DRH) | HR | ✅ Implémenté et testé |
| 91 | `GET` | `/api/v1/audit-logs` | Consulter le journal d'audit (DRH) | HR | ✅ Implémenté et testé |

## C. Intégration de la base de données

| Élément | État |
|---|---|
| Modèles SQLModel des 17 tables (`app/db/models.py`) | ✅ Écrits d'après l'ERD : noms de tables et de colonnes identiques, clés primaires, clés étrangères, contraintes d'unicité |
| Connexion PostgreSQL via `DATABASE_URL` (psycopg 3, `pool_pre_ping`) | ✅ Fonctionne (vérifiée par `/health`) |
| Aucune création de schéma par l'API (`create_all`, migrations) | ✅ Respecté : ni Alembic ni `create_all` |
| Tests contre un vrai PostgreSQL | ✅ Base isolée `doxa_test` (PostgreSQL 19 local) |
| **Schéma officiel du coéquipier** | ⏳ **EN ATTENTE** : aucun DDL, migration ni modèle n'a été fourni |
| Schéma de test `tests/schema_from_erd.sql` | ⚠️ Dérivé de l'ERD par le backend, **pour les tests uniquement**, à remplacer par le DDL officiel |

**Points à confirmer avec le coéquipier BD**, car l'ERD ne les précise pas :

1. **Valeurs des colonnes de statut et de type** : seuls `users.role`, `job_skills.family` et `job_skills.category` sont fixés par l'ERD. Toutes les autres valeurs sont des propositions validées par l'équipe le 21/12/2026, centralisées dans `app/core/enums.py` : `RequestStatus`, `JobPostingStatus`, `ApplicationStatus`, `InterviewStatus`, `Recommendation`, `DecisionType`, `DocumentType`, `EmploymentStatus`, `Urgency`, `ContractType`, `RequestReason`.
2. **Nullabilité et longueurs** des colonnes (ex. `job_criteria.weight` est nullable tant que l'AHP n'a pas été saisi ; `employees.application_id` est nullable).
3. **Valeurs par défaut côté BD** : le backend génère lui-même les UUID et les horodatages, ce qui fonctionne avec ou sans valeurs par défaut en base.
4. **Contraintes multi-tables** de l'ERD §5, impossibles à exprimer en `CHECK` : implémentées dans les services et testées (critère appartenant à l'offre, CV du même candidat, seuls les évaluateurs affectés et le manager notent).
5. **Somme des poids = 1 par offre** : garantie par le service AHP (arrondi qui conserve la somme), pas par la base.
6. **Écart d'effectif** : le prompt annonçait 16 tables, l'ERD fourni en contient 17. L'implémentation suit l'ERD.

## D. Sécurité

| Sujet | Mise en œuvre |
|---|---|
| Mots de passe | Argon2id (`argon2-cffi`), jamais exposés : `password_hash` absent de tous les schémas de sortie, champs inconnus refusés en entrée |
| JWT | HS256 (PyJWT), claims `sub`, `role`, `iat`, `exp` et `type=access` exigés ; secret dans `JWT_SECRET_KEY` ; `alg=none`, signature étrangère et jeton expiré rejetés (tests unitaires) |
| Utilisateur courant | Rechargé depuis la base à chaque requête : un compte désactivé est refusé immédiatement (403 `ACCOUNT_DISABLED`), même avec un jeton encore valide |
| Connexion | Même message pour un email inconnu et un mauvais mot de passe (pas d'énumération des comptes) |
| Rôles | Les 7 rôles exacts de l'ERD, un par utilisateur ; dépendance `require_roles(...)` sur chaque action |
| Périmètre (ressource) | `app/core/access.py`. Exemples : le manager ne voit que ses demandes, offres et candidatures ; l'évaluateur opérationnel ne voit que ses entretiens, **et perd l'accès quand l'offre est clôturée** (annexe, entretien 4) ; le candidat ne voit que ses dossiers |
| Documents | Liste blanche d'extensions, taille maximale, noms de fichiers nettoyés, protection contre `../`, `storage_key` jamais exposé, chaque téléchargement journalisé |
| Inscription | Aucune inscription publique : la DRH crée les comptes |
| Secrets | Aucun secret dans le code ni dans Bruno ; `.env` ignoré par git ; mots de passe Bruno = comptes de démo uniquement |
| Intégrité métier | L'IA ne décide jamais : le score n'agit sur aucun statut ; une décision n'est finale qu'avec la DRH **et** le manager demandeur |

## E. Bruno

- **Emplacement** : `bruno/`, à ouvrir directement dans Bruno via *Open Collection*. Environnement `environments/local.bru`.
- **Structure** : 16 dossiers ordonnés qui forment un parcours réaliste de bout en bout :
  `00 Health` · `01 Auth` · `02 Users` · `03 Structures` · `04 Recruitment requests` · `05 Job postings` · `06 Candidates` · `07 Documents` · `08 Applications` · `09 Matching` · `10 Interviews` · `11 Evaluations` · `12 Decisions` · `13 Employees` · `14 Audit` · `15 Parcours alternatifs`.
- **Volume** : **194 requêtes**, dont 75 cas d'erreur (préfixe `ERREUR`) et 119 cas de succès ; **286 tests** au total. Chaque requête teste au moins son code HTTP, et les cas d'erreur vérifient aussi `error.code`.
- **Couverture** : 91/91 endpoints appelés, vérifié en rapprochant le journal d'accès du serveur des routes OpenAPI.
- **Chaînage** : les scripts post-réponse capturent les jetons de chaque rôle (`hrToken`, `managerToken`, … et `accessToken`) et les identifiants (`requestId`, `postingId`, `criteriaIds`, `applicationId`, …). Des scripts pré-requête construisent les matrices AHP et les lots de scores à partir des identifiants capturés, et calculent des dates futures.
- **Cas couverts** : succès ; champs manquants ; identifiants invalides ou inconnus ; requêtes non authentifiées ; rôle interdit ; transitions de workflow invalides ; doublons (email, candidature, évaluation, score, évaluateur) ; violations de contraintes (seuil et score hors échelle, CV d'un autre candidat, critère hors offre, CR > 0,10, postes pourvus, décision remplacée).
- **Rejouable** : un `runId` unique par exécution évite les conflits d'emails.
- **Exécution réelle** : `bru run -r --env local` (Bru CLI 4.4.0), contre l'API démarrée sur `doxa_test` avec les comptes de `scripts/seed_dev.py` : **194/194 requêtes et 286/286 tests réussis**. Une version précédente de la collection (168 requêtes) a aussi été rejouée deux fois de suite sans échec.
- **Bug trouvé grâce à Bruno puis corrigé** : après l'embauche, le compte de l'ex-candidat passe au rôle `EMPLOYEE` et perdait l'accès à sa propre candidature. Le périmètre « ses dossiers » s'applique désormais aussi au rôle `EMPLOYEE`, avec un test de non-régression Pytest.

## F. Pytest

Commande : `python -m pytest -q -W error::DeprecationWarning`, sur la base isolée `doxa_test` (PostgreSQL 19, Python 3.14.3).

| Total | Réussis | Échoués | Ignorés | Avertissements |
|---|---|---|---|---|
| **108** | **108** | 0 | 0 | 0 |

| Fichier | Tests | Contenu |
|---|---|---|
| `unit/test_ahp.py` | 11 | Poids, CR, matrices cohérentes ou incohérentes, matrices invalides, arrondi qui garde la somme de 1 |
| `unit/test_synthesis.py` | 4 | Écart ≥ 2, seuil franchi, moyenne des évaluateurs, manager à part, tri obligatoires puis poids |
| `unit/test_security.py` | 6 | Argon2, aller-retour JWT, jeton expiré, mauvaise clé, `alg=none` |
| `unit/test_storage.py` | 6 | Noms de fichiers, chemins `../`, extensions, fichier vide |
| `integration/test_auth_users.py` | 18 | Connexion, jetons, compte désactivé, CRUD des comptes, structures, `/health` |
| `integration/test_recruitment_requests.py` | 10 | Visibilité, cycle de précisions, transitions, compétences |
| `integration/test_job_postings.py` | 13 | Offre, critères, AHP, validation, publication, verrouillage après le premier score |
| `integration/test_applications_documents.py` | 16 | Candidats (compte rattaché par email, email verrouillé), documents (type MIME, taille), périmètre, candidatures, présélection, matching |
| `integration/test_interviews_evaluations.py` | 10 | Entretiens, confirmation et report, désistement, évaluations, scores, synthèse |
| `integration/test_decisions_audit.py` | 12 | Double validation, remplacement, limite de postes, « ne retenir personne », complément, employés, audit, contraintes BD |
| `integration/test_workflow.py` | 2 | Parcours complet des 9 étapes, embauche avec et sans compte candidat |

Ces tests valident le comportement contre le **schéma de test** dérivé de l'ERD. Ils devront être relancés sur le DDL officiel (voir G).

## G. Travail restant, ambiguïtés et limites

**Statut des fonctionnalités**

| Statut | Fonctionnalités |
|---|---|
| ✅ Complètement implémenté | Authentification et autorisation ; les 9 étapes du CDC ; AHP (calcul, CR, validation, verrouillage) ; synthèse des désaccords ; double validation des décisions ; « ne retenir personne » ; création du profil employé ; documents ; matching historisé ; audit ; Bruno ; Pytest |
| 🟡 Partiellement implémenté | **Intégration avec la base officielle** (modèles prêts, DDL officiel absent) · **Demande d'avis du manager** pendant la présélection (CDC étape 6) : le manager peut consulter les candidatures et la synthèse, mais aucune « sollicitation » n'est tracée faute de table (et les notifications sont reportées) · **Recherche documentaire** : par métadonnées seulement (candidat, type, nom de fichier) ; la recherche dans le contenu relève du RAG de l'équipe IA |
| ⏳ Reporté (ERD §7, hors MVP) | `job_posting_versions` : seuls `job_postings.version` et l'instantané des critères dans les résultats de matching existent · tables de créneaux et disponibilités (reprogrammation automatique) · notifications · plusieurs rôles par utilisateur |

**Ambiguïtés résolues par une décision (à faire valider)**

1. **Valeurs de statut** : proposition de l'équipe (voir C.1).
2. **Stratégie de diffusion** (CDC étape 4) : pas de table dédiée. Elle est portée par `job_postings.distribution_channels`, et la validation DRH de l'offre (`approved_by`) vaut validation de la stratégie.
3. **Report d'entretien** demandé par le candidat : statut `RESCHEDULE_REQUESTED`, motif et souhait ajoutés à `interviews.notes` et à l'audit (pas de table de créneaux).
4. **Motif de présélection** : pas de colonne dans `applications`. Le motif est obligatoire et conservé dans `audit_logs.details`.
5. **Embauche** : le compte du candidat passe à `EMPLOYEE`, ou un compte `EMPLOYEE` désactivé est créé (décision de l'équipe). Département = nom de la structure ; poste = titre de l'offre ; date = date souhaitée, ou aujourd'hui.
6. **Création des comptes** : réservée à la DRH (aucun rôle administrateur dans l'ERD). Le premier compte DRH doit être inséré par l'équipe BD.
7. **Échelles numériques** : score IA entre 0 et 100, note générale d'évaluation entre 1 et 5. L'ERD ne précise pas ces échelles.
8. **Décision `NO_HIRE`** : appliquée aux candidatures `EVALUATED` de l'offre, et finale seulement après approbation du manager pour chaque candidature.
9. **Remplacement d'une décision** : sans colonne de statut, la décision « courante » est la plus récente ; seule celle-ci peut être approuvée.
10. **Limite de postes** : une embauche est refusée quand `number_of_positions` est atteint (toutes offres de la demande confondues).

**Limites connues**

- Pas de détection de chevauchement d'entretiens : l'ERD n'a pas de durée d'entretien.
- Stockage des documents sur disque local : à remplacer par un stockage objet en production.
- Pas de jeton de rafraîchissement ni de révocation fine : la désactivation du compte reste effective immédiatement.
- Pas de limitation du nombre de tentatives de connexion (à ajouter derrière un reverse proxy).
- Les tests de contraintes BD vérifient le schéma de **test**, pas encore le schéma officiel.

**Prochaines étapes**

1. Obtenir le DDL du coéquipier et remplacer `tests/schema_from_erd.sql`.
2. Aligner `app/core/enums.py` sur ses contraintes `CHECK` et ajuster la nullabilité dans `models.py`.
3. Relancer Pytest et Bruno sur la base de dev officielle.
4. Fournir au frontend et à l'équipe IA l'URL Swagger et la collection Bruno.

## H. Instructions d'exécution

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # renseigner DATABASE_URL, TEST_DATABASE_URL, JWT_SECRET_KEY

# Tests automatisés (base isolée *_test)
createdb doxa_test
python -m pytest -q

# Démarrer l'API
uvicorn app.main:app --reload --port 8000
# → http://localhost:8000/docs

# Comptes de démonstration (base dev/test uniquement), puis Bruno
python -m scripts.seed_dev
npm install -g @usebruno/cli
cd bruno && bru run -r --env local
```
