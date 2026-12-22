# TC-13 — Décisions d'architecture (ADR)

Ce document explique **pourquoi** nous avons fait nos choix techniques. Il est la **source de vérité** des justifications ; le détail technique est dans l'[architecture](architecture/BACKEND-ARCHITECTURE.md) et l'[ERD](architecture/ERD.md).

Format de chaque décision : **Contexte** (le problème) · **Décision** · **Raisons** · **Conséquences** · **Statut** (✅ Acceptée · 🟡 Proposée · ⛔ Remplacée).

Une décision acceptée n'est pas modifiée en silence : on ajoute une nouvelle décision qui la remplace.

Documents liés : [PRD](../PRD.md) · [ERD](architecture/ERD.md) · [Architecture](architecture/BACKEND-ARCHITECTURE.md) · [Contrat API](API-CONTRACT.md) · [Roadmap](ROADMAP.md)

| ADR | Sujet | Statut |
|---|---|---|
| [001](#adr-001--fastapi-comme-framework-backend) | FastAPI | ✅ |
| [002](#adr-002--postgresql-comme-base-de-données) | PostgreSQL | ✅ |
| [003](#adr-003--sqlmodel-et-alembic) | SQLModel + Alembic | ✅ |
| [004](#adr-004--monolithe-modulaire-plutôt-que-microservices) | Monolithe modulaire | ✅ |
| [005](#adr-005--jwt-rbac-et-contrôle-par-ressource) | JWT, RBAC, contrôle par ressource | ✅ (durée ❓) |
| [006](#adr-006--argon2-pour-les-mots-de-passe) | Argon2 | ✅ |
| [007](#adr-007--invitation-des-candidats) | Invitation des candidats | ✅ |
| [008](#adr-008--planification-hybride-des-entretiens) | Planification hybride | ✅ |
| [009](#adr-009--notifications-in-app-emails-limités) | Notifications in-app, emails limités | ✅ |
| [010](#adr-010--stockage-des-documents-hors-postgresql) | Documents hors PostgreSQL | ✅ |
| [011](#adr-011--nom-de-module-job_postings) | Nom de module `job_postings` | ✅ |
| [012](#adr-012--couches-inspirées-de-mvc) | Couches inspirées de MVC | ✅ |
| [013](#adr-013--lassistant-ia-passe-par-lapi-backend) | L'IA passe par l'API | ✅ |
| [014](#adr-014--format-derreur-et-pagination) | Format d'erreur et pagination | 🟡 |
| [015](#adr-015--décisions-avec-plusieurs-candidats-retenus) | Plusieurs candidats retenus | 🟡 |
| [016](#adr-016--pytest-et-bruno) | Pytest + Bruno | ✅ |
| [017](#adr-017--arborescence-backend-simplifiée) | Arborescence backend simplifiée | ✅ (2 points 🟡) |
| [018](#adr-018--un-seul-rôle-par-utilisateur) | Un seul rôle par utilisateur | ✅ |

---

## ADR-001 — FastAPI comme framework backend

**Contexte.** Il faut une API REST pour le Frontend et l'IA, développée vite par deux développeurs qui apprennent, avec une documentation lisible par les autres équipes.

**Décision.** Python + FastAPI.

**Raisons.**

| Critère | FastAPI | Express (Node.js) | Go Fiber |
|---|---|---|---|
| Validation des données | Intégrée (Pydantic) | Bibliothèque à ajouter | Manuelle ou bibliothèque |
| Documentation OpenAPI | Automatique (`/docs`) | À configurer | À configurer |
| Même langage que l'équipe IA | Oui | Non | Non |
| Prise en main | Simple | Simple | Plus exigeante |
| Performance | Suffisante pour un outil interne | Suffisante | Très élevée (inutile ici) |

**Conséquences.** Rigueur sur les annotations de type. Routes synchrones au départ : plus simples, suffisantes pour notre charge.

**Statut.** ✅

---

## ADR-002 — PostgreSQL comme base de données

**Contexte.** Les données sont très liées entre elles (demande → offre → candidature → entretien → évaluation → décision) avec des règles strictes (un seul créneau confirmé, deux approbations).

**Décision.** PostgreSQL plutôt que MongoDB.

**Raisons.** Clés étrangères, contraintes `UNIQUE`/`CHECK` et index partiels : la base protège elle-même l'intégrité. Transactions et verrous indispensables à la réservation de créneaux. Jointures naturelles pour les tableaux de bord. `JSONB` suffit pour les rares données souples (détails d'audit). MongoDB obligerait à recoder toutes ces garanties.

**Conséquences.** Le schéma est conçu à l'avance (ERD) et évolue par migrations.

**Statut.** ✅

---

## ADR-003 — SQLModel et Alembic

**Décision.** SQLModel pour les modèles ; Alembic pour les migrations.

**Raisons.** SQLModel combine SQLAlchemy (robuste) et Pydantic (déjà utilisé par FastAPI). Alembic versionne chaque changement de schéma dans Git, avec retour arrière possible.

**Conséquences.** Modèles de table et schémas d'API restent séparés (pas de fuite de `password_hash`). Les migrations générées automatiquement sont relues à la main.

**Statut.** ✅

---

## ADR-004 — Monolithe modulaire plutôt que microservices

**Contexte.** Deux développeurs backend, un temps limité, un domaine cohérent.

**Décision.** Une seule application FastAPI et une seule base, avec le code rangé par module métier dans `backend/app/modules/`.

**Raisons.** Les microservices ajoutent réseau, déploiements multiples et cohérence distribuée : coût disproportionné. Les transactions qui touchent plusieurs domaines (créneau + notification + audit) restent simples. Le découpage en modules permettrait une extraction future si nécessaire.

**Conséquences.** Respecter les règles de dépendance entre modules ([architecture §4](architecture/BACKEND-ARCHITECTURE.md#4-règles-de-dépendance-entre-modules)).

**Statut.** ✅

---

## ADR-005 — JWT, RBAC et contrôle par ressource

**Décision.**
- **Authentification** : jeton d'accès JWT signé, envoyé dans `Authorization: Bearer <token>`. Contenu minimal : identifiant de l'utilisateur et dates d'émission/expiration.
- **Autorisation à deux niveaux** : le **rôle** autorise un type d'action ; le **lien avec la ressource** est ensuite vérifié (un évaluateur ne voit que ses entretiens).
- Implémentation par **dépendances FastAPI**, pas par middleware.
- Les rôles sont relus en base à chaque requête.

**Raisons.** JWT convient à une API utilisée par plusieurs clients. Vérifier seulement le rôle est la cause la plus fréquente de fuite de données (accès à la ressource d'un autre en changeant un identifiant).

**Points ouverts.** Durée du jeton et besoin d'un refresh token : à décider avec le Frontend (❓ A3 du [contrat API](API-CONTRACT.md#8-points-à-valider-avec-le-frontend-et-lia)).

**Statut.** ✅ (durée ❓)

---

## ADR-006 — Argon2 pour les mots de passe

**Décision.** Argon2id.

**Raisons.** Recommandé par l'OWASP ; résistant aux attaques par carte graphique ; le sel est inclus dans le hash.

**Statut.** ✅

---

## ADR-007 — Invitation des candidats

**Contexte.** Les CV sont **préchargés** : pas de portail public de candidature. Le candidat doit pourtant choisir un créneau et suivre ses candidatures.

**Décision.**
1. Le profil `CANDIDATES` existe sans compte (`user_id` vide).
2. À la présélection, le recruteur invite le candidat : token aléatoire, **seule son empreinte (hash) est stockée**, expiration, usage unique, révocable.
3. Le lien est envoyé par email.
4. L'acceptation crée le compte `CANDIDATE` et le relie au profil, dans **une seule transaction**. Ce workflow appartient au module **`candidates`** ; le module `auth` ne gère que la connexion et les JWT.
5. Un candidat qui postule à plusieurs offres garde un seul profil et un seul compte.

**Raisons.** Pas de compte inutile pour les candidats non retenus ; pas de mot de passe envoyé par email ; un token volé dans la base est inutilisable.

**Conséquences.** Ajout décidé par l'équipe, non exigé explicitement par le cahier des charges (à vérifier, Q19).

**Statut.** ✅

---

## ADR-008 — Planification hybride des entretiens

**Décision.**
1. Les évaluateurs déclarent leurs disponibilités.
2. Le coordinateur crée l'entretien (type, durée, évaluateurs, période recherchée).
3. Le backend calcule les plages communes à tous les évaluateurs, retire tout chevauchement avec un entretien déjà confirmé **d'un évaluateur ou du candidat**, et propose des créneaux qui expirent.
4. Le candidat choisit ; le backend verrouille les participants dans un ordre fixe (candidat, puis évaluateurs par `id` croissant), **revérifie** et confirme dans une transaction ([ERD §8.1](architecture/ERD.md#81-confirmer-un-créneau--ordre-de-verrouillage)).
5. Si rien ne convient, le candidat envoie une demande avec ses plages préférées ; le coordinateur propose de nouveaux créneaux.

**Raisons.** Moins d'allers-retours, pas de double réservation, le coordinateur garde la main sur les cas difficiles.

**Conséquences.** Le calcul des plages communes est une fonction pure, testée en détail (bords, absence d'intersection). Pas de synchronisation Google/Outlook ni de disponibilités récurrentes au MVP.

**Statut.** ✅

---

## ADR-009 — Notifications in-app, emails limités

**Décision.**
- Notifications **in-app** pour le suivi quotidien de tous les utilisateurs qui ont un compte.
- Emails au MVP : **uniquement l'invitation initiale du candidat** (décidé le 2026-12-21). Propositions de créneaux, confirmations et reports d'entretien : notifications in-app.
- Le module `notifications` décide quoi envoyer ; `app/integrations/email/` (créé en Phase 5) sait comment l'envoyer. Implémentation console en développement ; fournisseur réel choisi plus tard.
- Envoi après commit ; chaque tentative dans `EMAIL_LOGS` ; un échec n'annule pas l'action métier.

**Raisons.** Moins d'emails ignorés ; logique métier séparée du fournisseur ; testable sans envoyer de vrais emails.

**Conséquences.** Pas de Celery/Redis : `BackgroundTasks` de FastAPI suffit au MVP. Rappels automatiques reportés.

**Statut.** ✅

---

## ADR-010 — Stockage des documents hors PostgreSQL

**Décision.** Les fichiers sont dans un stockage privé ; PostgreSQL garde les métadonnées et une `storage_key` générée par le backend. Stockage local (dossier `storage/`, ignoré par Git) au départ, stockage objet plus tard (🟡).

**Règles.** Jamais de stockage public ; téléchargement uniquement via l'API après contrôle d'accès ; types et taille contrôlés (❓ Q23) ; le nom de fichier n'est jamais utilisé comme chemin.

**Raisons.** Base plus légère, fichiers servis en flux, confidentialité.

**Statut.** ✅

---

## ADR-011 — Nom de module `job_postings`

**Contexte.** Le dossier s'appelait `job_offers` alors que l'ERD et l'API parlent de `JOB_POSTINGS` / `/job-postings`.

**Décision.** Dossier renommé `backend/app/modules/job_postings/` (dossier vide, coût nul). De même, `recruitment_requests/` est devenu `recruitment/`.

**Raisons.** Un seul nom par concept dans le code, la base, l'API et la documentation.

**Statut.** ✅ (renommage effectué le 2026-12-21)

---

## ADR-012 — Couches inspirées de MVC

**Décision.** Dans chaque module, selon les besoins : `router.py`, `schemas.py`, `service.py`, `models.py`. Pas de dossiers globaux `models/`, `schemas/`, `services/`. Pas de `repository.py` sauf besoin démontré.

**Raisons.** Chaque chose a une place évidente ; les règles métier sont testables sans HTTP ; les schémas contrôlent ce qui est exposé.

**Statut.** ✅

---

## ADR-013 — L'assistant IA passe par l'API backend

**Décision.** L'IA n'accède jamais directement à PostgreSQL ni au stockage. Elle appelle l'API avec le JWT de l'utilisateur pour qui elle agit et a donc exactement ses droits. Toute action qui modifie des données est confirmée par l'utilisateur côté IA. L'audit enregistre `source = 'ai_assistant'` (en-tête proposé, ❓ A8).

**Raisons.** Une seule source de vérité pour les règles et les droits.

**Statut.** ✅

---

## ADR-014 — Format d'erreur et pagination

**Décision proposée.** Toutes les erreurs ont la forme `{"error": {"code", "message", "details"}}`. Pagination par `page`/`page_size` avec la réponse `{items, total, page, page_size}`. Détail : [contrat API §3 et §6](API-CONTRACT.md#6-format-des-erreurs).

**Raisons.** Le Frontend et l'IA traitent toutes les erreurs de la même façon ; les codes stables permettent des messages adaptés côté client.

**Statut.** 🟡 à valider avec Frontend et IA (A1, A2).

---

## ADR-015 — Décisions avec plusieurs candidats retenus

**Contexte.** Une demande peut porter sur plusieurs postes ; l'ancien modèle ne permettait de retenir qu'un candidat.

**Décision proposée.** Table `DECISION_SELECTIONS` entre une décision et les candidatures retenues ; chaque ligne = un candidat retenu. Pas de suppléants au MVP (pas de colonne `selection_type`). « Aucun candidat retenu » = aucune sélection. Le service vérifie que chaque candidature appartient à l'offre de la décision et que le nombre de sélections ne dépasse pas le nombre total de postes (somme des lieux de la demande).

Approbations : exactement une DRH et une du manager auteur de la demande **par tour** (`approval_round`) ; une décision révisée repasse par les deux approbations.

**Statut.** 🟡 (suppléants après le MVP : ❓ Q13)

---

## ADR-016 — Pytest et Bruno

**Décision.** Pytest pour les tests automatisés : `tests/unit/` (règles métier sans HTTP) et `tests/integration/` (appels HTTP sur une base de test dédiée). Bruno pour les requêtes manuelles, dans `backend/bruno/`, sans secrets.

**Raisons.** Pytest est le standard Python. Bruno stocke ses collections en fichiers texte versionnables.

**Statut.** ✅

---

## ADR-017 — Arborescence backend simplifiée

**Contexte.** Le dépôt contenait des dossiers vides créés « au cas où » (`middleware/`, `integrations/`, `scripts/`, `tests/api/`, `tests/services/`) et des noms incohérents avec l'ERD.

**Décision (✅).**
- Arborescence de référence : `app/{main.py, api/v1/router.py, core/, db/, modules/}`, `alembic/versions/`, `tests/{unit,integration}/`, `bruno/` ([architecture §5](architecture/BACKEND-ARCHITECTURE.md#5-structure-des-dossiers)).
- Modules : `auth`, `users`, `recruitment`, `job_postings`, `candidates`, `applications`, `documents`, `interviews`, `evaluations`, `decisions`, `notifications`.
- Dossiers vides inutiles supprimés ; un dossier ou un fichier n'est créé que dans la phase qui en a besoin.
- Pas de middleware maison pour l'authentification ou les permissions (dépendances FastAPI).
- Dépendances dans `backend/requirements.txt`, créé en Phase 1.

**Points proposés (🟡), à valider par le binôme.**
1. **Module `audit`** (`AUDIT_LOGS`), absent de la liste de référence : le créer en Phase 4 avec seulement `models.py` et `service.py`. Alternative : placer le modèle d'audit dans un module existant, au prix d'une responsabilité moins claire.
2. **Ajouts ponctuels** à la liste de référence, chacun à sa phase : `core/exceptions.py` (Phase 3, format d'erreur) et `app/integrations/email/` + `app/integrations/storage/` (Phase 5, séparation email/notifications demandée).

**Raisons.** Une structure simple et prévisible pour des développeurs qui apprennent et pour les autres équipes.

**Statut.** ✅ (points 1 et 2 🟡)

## ADR-018 — Un seul rôle par utilisateur

**Contexte.** Le PRD (v1.3) et l'ERD prévoyaient qu'un utilisateur puisse cumuler plusieurs rôles (`ROLES`, `USER_ROLES`). Le code implémenté stocke un seul rôle dans `users.role`, et le JWT porte ce rôle.

**Décision (✅, binôme Backend, 2026-12-22).** Chaque utilisateur a **exactement un rôle**, stocké dans `users.role` avec une contrainte `CHECK`. Pas de tables `ROLES` ni `USER_ROLES`. Une personne qui exerce deux fonctions dispose de deux comptes.

**Raisons.** Contrôle d'accès plus simple à lire et à tester (`require_roles`), un JWT sans ambiguïté, et le code existant est déjà construit ainsi.

**Conséquences.** PRD §4 et hypothèse 1 mis à jour (v1.4) ; ERD : `USER_ROLES` marquée comme remplacée. Les **noms** des rôles ne changent pas avec cette décision : l'écart entre le PRD (`EVALUATION_COORDINATOR`, `EVALUATOR`) et le code (`INTERNAL_EVALUATOR`, `OPERATIONAL_EVALUATOR`, plus `EMPLOYEE`) reste ❓ ouvert.

**Statut.** ✅ Acceptée.
