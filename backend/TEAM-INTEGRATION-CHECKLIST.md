# DOXA — Checklist d'intégration de l'équipe

> **Public** : toute l'équipe (2 backend — dont le responsable PostgreSQL —, 2 frontend, 2 IA agentique, 2 UI/UX), en réunion ou en suivi.
> Les cases cochées ont été **vérifiées** le 21/12/2026. Les autres restent à faire.
> Détails : [DATABASE-INTEGRATION-GUIDE.md](DATABASE-INTEGRATION-GUIDE.md), [FRONTEND-INTEGRATION-GUIDE.md](FRONTEND-INTEGRATION-GUIDE.md) et [AGENTIC-AI-INTEGRATION-GUIDE.md](AGENTIC-AI-INTEGRATION-GUIDE.md).

## Backend (API)

- [x] 14 modules et 91 endpoints implémentés
- [x] 108 tests pytest réussis (sur la base de test locale)
- [x] Collection Bruno : 194 requêtes et 286 assertions réussies, les 91 endpoints appelés
- [x] Script `scripts/run_bruno.sh` (vérifications, démarrage de l'API, rapports)
- [x] Documentation : README, API.md, IMPLEMENTATION-REPORT, guides d'intégration
- [ ] Recevoir le DDL officiel et comparer avec `app/db/models.py` (guide BD §D)
- [ ] Aligner `models.py` et `enums.py` sur le DDL officiel ; noter chaque écart dans PLAN-ANALYSE.md
- [ ] Remplacer `tests/schema_from_erd.sql` par le DDL officiel et relancer `pytest`
- [ ] Ajouter l'origine du frontend dans `CORS_ORIGINS` (`.env`)
- [ ] Mettre à disposition une API de dev accessible à l'équipe (machine partagée ou déploiement)
- [ ] Décider avec l'équipe IA du mode d'authentification (jeton de l'utilisateur ou compte RECRUITER dédié)
- [ ] (Plus tard) Verrou contre deux approbations simultanées qui dépasseraient la limite de postes

## Base de données

- [ ] Transmettre le DDL officiel (script SQL ou `pg_dump --schema-only`)
- [ ] Confirmer les noms des 17 tables et de leurs colonnes (guide BD §A.2)
- [ ] Confirmer : clés `uuid`, dates `timestamptz`, colonnes `jsonb`, `numeric` pour les poids et les scores
- [ ] Confirmer ou corriger les valeurs d'enum (guide BD §A.4)
- [ ] Vérifier les longueurs `VARCHAR` minimales (guide BD §A.3)
- [ ] Confirmer la nullabilité (guide BD §B.3)
- [ ] Créer les contraintes UNIQUE composites de l'ERD §5, avec des noms explicites
- [ ] Créer la FK circulaire `documents` ↔ `applications` (`ALTER TABLE`)
- [ ] Autoriser DELETE sur `job_skills`, `job_criteria` et `interview_evaluators`
- [ ] Fournir une base `doxa_dev` et une base `doxa_test` distinctes, avec un utilisateur sans droits DDL pour l'API
- [ ] Répondre aux 16 questions du guide BD §C

## Frontend

- [ ] Communiquer l'URL du serveur de dev au backend (pour le CORS)
- [ ] Client HTTP commun : URL de base, en-tête `Authorization`, gestion globale du 401, lecture de `error.code` et `error.message`
- [ ] P1 : connexion, choix de l'espace selon le rôle, `GET /auth/me`, administration des comptes et des structures
- [ ] P1 : demandes de recrutement (formulaire avec compétences, liste, examen par la DRH)
- [ ] P2 : offres, critères, **écran AHP** (CR affiché, blocage au-delà de 0,10), validation par la DRH
- [ ] P2 : candidats, candidatures, présélection avec motif, documents (dépôt multipart, téléchargement par blob)
- [ ] P3 : entretiens (calendrier), évaluations, notes par critère, **synthèse**
- [ ] P3 : décisions, approbation par le manager, espace employé, journal d'audit
- [ ] Matching : affichage en **lecture seule** du score et de l'`advisory_notice` ; aucune action automatique
- [ ] Un seul fichier de traduction pour les enums (valeurs encore susceptibles de changer)

## IA agentique

- [ ] Lire le guide IA et valider les frontières : **pas d'accès à PostgreSQL**, **aucune décision**
- [ ] Choisir le mode d'authentification (guide IA §A.1)
- [ ] Fixer l'échelle du score (0–100 actuellement) et le format d'`explanation`
- [ ] Extraction du texte des CV et OCR, à partir de `GET /documents/{id}/download`
- [ ] Recherche dans le contenu des documents (RAG) : **responsabilité de l'équipe IA**
- [ ] Envoi des résultats : `POST /applications/{id}/match-assessments`, avec `scoring_version`
- [ ] Tester avec Bruno, dossier « Matching », puis avec un vrai CV
- [ ] Signaler les besoins non couverts (compétences et disponibilités des évaluateurs, webhooks) avant de les concevoir

## UI/UX

- [ ] Maquettes des 7 espaces : MANAGER, HR, RECRUITER, INTERNAL_EVALUATOR, OPERATIONAL_EVALUATOR, CANDIDATE et EMPLOYEE
- [ ] Badges de statut et boutons disponibles pour chaque état (guide frontend §A.6)
- [ ] États d'erreur : 401 (session expirée), 403 (accès refusé), 404 (introuvable), 409 (action impossible : recharger), 422 (erreurs sous les champs)
- [ ] Écran AHP compréhensible par un manager (comparaisons de 1 à 9, message clair si le CR dépasse 0,10)
- [ ] Synthèse : mise en évidence des critères signalés (`SCORE_GAP`, `THRESHOLD_SPLIT`) et des critères obligatoires
- [ ] Score IA présenté comme **indicatif** (texte d'avertissement toujours visible)
- [ ] Ne pas maquetter comme fonctionnels les éléments hors MVP (candidature en ligne, notifications, créneaux multiples)

## Test de bout en bout du cycle de recrutement

À faire **une fois la base officielle branchée** (aujourd'hui, ce cycle est validé seulement sur la base de test, par pytest `test_workflow.py` et par Bruno).

| # | Étape | Qui | Endpoint | Résultat attendu | ✔ |
|---|---|---|---|---|---|
| 1 | Connexion | Tous | `POST /auth/login` | 200, jeton reçu | [ ] |
| 2 | Créer une structure | DRH | `POST /structures` | 201 | [ ] |
| 3 | Créer une demande avec compétences | Manager | `POST /recruitment-requests` | 201, `DRAFT` | [ ] |
| 4 | Soumettre | Manager | `POST …/submit` | `SUBMITTED` | [ ] |
| 5 | Approuver | DRH | `POST …/review` `APPROVE` | `APPROVED` | [ ] |
| 6 | Créer l'offre et générer les critères | Recruteur | `POST /job-postings`, `POST …/criteria/from-skills` | 201 | [ ] |
| 7 | Saisir la matrice AHP | Manager | `PUT …/ahp` | Poids calculés, CR ≤ 0,10 | [ ] |
| 8 | Valider les poids | DRH | `POST …/ahp/validate` | `weights_validated_at` renseigné | [ ] |
| 9 | Soumettre puis publier l'offre | Recruteur, puis DRH | `POST …/submit`, `POST …/review` `APPROVE` | `PUBLISHED` | [ ] |
| 10 | Créer le candidat et déposer son CV | Recruteur | `POST /candidates`, `POST /documents` | 201 | [ ] |
| 11 | Enregistrer la candidature | Recruteur | `POST /applications` | `RECEIVED` | [ ] |
| 12 | Enregistrer un score IA | IA (jeton recruteur) | `POST …/match-assessments` | 201, critères figés | [ ] |
| 13 | Consulter le classement | Recruteur | `GET …/match-ranking` | Classement + avertissement | [ ] |
| 14 | Présélectionner (humain) | Recruteur | `POST …/screen` `SHORTLIST` | `SHORTLISTED` | [ ] |
| 15 | Planifier l'entretien | Évaluateur interne | `POST /interviews` | `PROPOSED` ; candidature en `IN_EVALUATION` | [ ] |
| 16 | Confirmer, puis réaliser | Candidat ou évaluateur interne | `POST …/confirm`, `POST …/complete` | `CONFIRMED`, puis `COMPLETED` | [ ] |
| 17 | Rapport et notes | Évaluateur opérationnel, manager | `POST …/evaluations`, `POST …/submit`, `POST …/criterion-scores` | Évaluation soumise | [ ] |
| 18 | Transmettre à la DRH | Recruteur | `POST …/forward-to-hr` | `EVALUATED` | [ ] |
| 19 | Lire la synthèse | DRH | `GET …/synthesis` | Scores pondérés, désaccords | [ ] |
| 20 | Décider | DRH | `POST …/decisions` `HIRE` | Décision en attente du manager | [ ] |
| 21 | Approuver | Manager | `POST /decisions/{id}/approve` | `HIRED` ; employé créé | [ ] |
| 22 | Vérifier l'employé et l'audit | DRH | `GET /employees`, `GET /audit-logs` | Profil présent, actions tracées | [ ] |

Commande pour rejouer ce cycle automatiquement : `./scripts/run_bruno.sh` (une fois `DATABASE_URL` pointé sur la base de dev officielle et les comptes de démo créés).
