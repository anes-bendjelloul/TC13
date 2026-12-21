# TC-13 — Roadmap backend

| Élément | Valeur |
|---|---|
| Version | 3.0 (chemins alignés sur l'arborescence simplifiée) |
| Dernière mise à jour | 2026-12-21 |
| Documents liés | [PRD](../PRD.md) · [ERD](architecture/ERD.md) · [Architecture](architecture/BACKEND-ARCHITECTURE.md) · [Contrat API](API-CONTRACT.md) · [Décisions](ARCHITECTURE-DECISIONS.md) · [Modèle de récapitulatif](progress/PHASE-RECAP-TEMPLATE.md) |

Ce document est la **source de vérité** pour : l'ordre des phases, leurs critères d'acceptation et leur **statut**.

---

## Tableau de bord

Statuts : ⬜ Non commencée · 🔵 En cours · 🟠 En revue (livrée, critères à valider) · ✅ Terminée (critères validés par le binôme) · ⏸️ Bloquée.

| Phase | Sujet | Étapes PRD | Statut | Récapitulatif |
|---|---|---|---|---|
| 0 | Exigences, architecture, documentation | — | 🟠 En revue | [PHASE-0-RECAP](progress/PHASE-0-RECAP.md) |
| 1 | Environnement Python et premier serveur FastAPI | — | ⬜ | — |
| 2 | PostgreSQL, SQLModel, Alembic | — | ⬜ | — |
| 3 | Authentification et autorisation | Transverse | ⬜ | — |
| 4 | Demandes de recrutement et offres | 1–4 | ⬜ | — |
| 5 | Candidats, candidatures, documents, invitations | 5–6 | ⬜ | — |
| 6 | Planification des entretiens et notifications | 7 | ⬜ | — |
| 7 | Évaluations et décisions | 8–9 | ⬜ | — |
| 8 | Audit, communication, durcissement de la sécurité | Transverse | ⬜ | — |
| 9 | Intégration, tests et livraison | Toutes | ⬜ | — |

> Une phase n'est ✅ que si **tous** ses critères d'acceptation sont satisfaits et vérifiés par des tests réellement exécutés. Du code écrit ne suffit pas.

```mermaid
flowchart LR
    P0[Phase 0<br/>Conception] --> P1[Phase 1<br/>FastAPI]
    P1 --> P2[Phase 2<br/>PostgreSQL]
    P2 --> P3[Phase 3<br/>Auth]
    P3 --> P4[Phase 4<br/>Demandes + offres]
    P4 --> P5[Phase 5<br/>Candidats]
    P5 --> P6[Phase 6<br/>Entretiens]
    P6 --> P7[Phase 7<br/>Évaluations + décisions]
    P7 --> P8[Phase 8<br/>Audit + sécurité]
    P8 --> P9[Phase 9<br/>Livraison]
```

L'écriture de l'audit commence **dès la Phase 4** (chaque action métier doit être tracée dès sa création) ; la Phase 8 ajoute la consultation et la revue de sécurité.

---

## Déroulement de chaque phase

1. Lire l'objectif, les concepts et les critères d'acceptation.
2. Inspection du dépôt par Claude Code, **sans modification**.
3. Valider avec le Frontend et l'IA les endpoints de la phase ([contrat API](API-CONTRACT.md)).
4. Tâche limitée et explicite ; Claude Code propose un plan ; le binôme valide.
5. Relire le diff fichier par fichier.
6. Lancer les commandes et les tests localement.
7. Expliquer le travail à l'autre développeur du binôme.
8. Mettre à jour PRD / ERD / architecture / API si une décision change.
9. Rédiger `docs/progress/PHASE-X-RECAP.md` ([modèle](progress/PHASE-RECAP-TEMPLATE.md)) et mettre à jour le tableau de bord.
10. Commit **uniquement** après revue et accord explicite.

Les règles détaillées de travail avec Claude Code sont dans [CLAUDE.md](../CLAUDE.md).

---

## Phase 0 — Exigences, architecture et documentation

**Objectif.** Partager la même compréhension du besoin, du modèle de données et des contrats avant d'écrire du code.

**Concepts.** Exigence fonctionnelle / non fonctionnelle ; modèle entité-relation, cardinalités, clés ; machine à états ; contrat d'API ; ADR.

**Tâches.** Lire le cahier des charges et le PRD ; finaliser l'ERD ; confirmer rôles et permissions ; présenter le contrat API au Frontend et à l'IA ; trancher les questions bloquantes ; simplifier l'arborescence.

**Fichiers.** `CLAUDE.md`, `PRD.md`, `README.md`, tous les documents de `docs/`, squelette de dossiers `backend/`.

**Endpoints.** Aucun. **Tests.** Vérification des liens et des diagrammes.

**Livrables.** Documentation canonique cohérente ; arborescence simplifiée.

**Critères d'acceptation.**
- [ ] PRD, ERD, architecture et décisions relus et approuvés par le binôme.
- [ ] Question Q1 (gestion des comptes) tranchée.
- [ ] Contrat API présenté au Frontend et à l'IA (conventions, erreurs, authentification).
- [ ] Points 🟡 de l'ADR-017 (module `audit`, ajouts ponctuels) acceptés ou rejetés.
- [x] `.gitignore` enregistré (vérifié le 2026-12-21 : `.env`, `.venv/` et `storage/` sont bien ignorés).

**Dépendances.** Aucune.

---

## Phase 1 — Environnement Python et premier serveur FastAPI

**Objectif.** Lancer un premier serveur et comprendre le cycle requête/réponse HTTP.

**Concepts.** Environnement virtuel ; `requirements.txt` et versions épinglées ; HTTP (méthodes, codes, en-têtes, JSON) ; ASGI et Uvicorn ; routes FastAPI ; OpenAPI et `/docs` ; CORS.

**Tâches.**
- Vérifier la version de Python (3.12+ recommandée).
- Créer `backend/.venv` ; installer uniquement `fastapi`, `uvicorn[standard]`, `pytest`, `httpx`.
- Créer `backend/requirements.txt`.
- Créer `app/main.py` (`GET /`, `GET /health`, CORS) et `app/api/v1/router.py` monté sur `/api/v1`.
- Premier test ; `backend/README.md` avec les commandes de lancement.

**Fichiers.** `backend/requirements.txt`, `backend/app/main.py`, `backend/app/api/v1/router.py`, `backend/tests/conftest.py`, `backend/tests/integration/test_health.py`, `backend/README.md`.

**Endpoints.** `GET /`, `GET /health`.

**Tests.** `/health` renvoie 200 ; `/` renvoie un message ; `/openapi.json` accessible.

**Livrables.** Serveur lancé avec `uvicorn app.main:app --reload` ; tests verts ; `PHASE-1-RECAP.md`.

**Critères d'acceptation.**
- [ ] Les deux développeurs lancent le serveur sur leur machine.
- [ ] `GET /health` → 200 `{"status": "ok"}` ; `/docs` accessible.
- [ ] `pytest` passe.
- [ ] Aucun accès à la base de données.
- [ ] `.venv` non suivi par Git.

**Dépendances.** Phase 0 acceptée.

---

## Phase 2 — PostgreSQL, SQLModel et Alembic

**Objectif.** Comprendre la persistance : connexion, session, modèle, migration.

**Concepts.** Moteur et connexions ; session et transaction (`commit`, `rollback`) ; modèle de table vs schéma d'API ; `Depends(get_session)` ; migration `upgrade`/`downgrade` ; variables d'environnement.

**Tâches.**
- Créer les bases `tc13_dev` et `tc13_test`.
- Installer `sqlmodel`, le pilote PostgreSQL, `alembic`, `pydantic-settings`.
- Créer `core/config.py`, `.env.example`, `db/session.py`, `db/base.py`.
- Initialiser Alembic, le relier aux modèles et à `DATABASE_URL`.
- Un petit modèle d'exercice pour la première migration, retiré ensuite par une migration.
- `/health` vérifie la connexion à la base.

**Fichiers.** `backend/app/core/config.py`, `backend/app/db/session.py`, `backend/app/db/base.py`, `backend/.env.example`, `backend/alembic.ini`, `backend/alembic/env.py`, `backend/alembic/versions/0001_*.py`, `backend/tests/conftest.py`.

**Endpoints.** `GET /health` enrichi (état de la base).

**Tests.** Connexion ; écriture/lecture du modèle d'exercice ; `alembic upgrade head`, `downgrade -1`, `upgrade head`.

**Livrables.** Base migrée ; `.env.example` sans secret ; `PHASE-2-RECAP.md`.

**Critères d'acceptation.**
- [ ] `upgrade` et `downgrade` fonctionnent sur une base vide.
- [ ] Les tests utilisent `tc13_test`, jamais `tc13_dev`.
- [ ] Aucun secret dans Git.
- [ ] Les deux développeurs savent expliquer session, transaction et migration.

**Dépendances.** Phase 1.

---

## Phase 3 — Authentification et autorisation

**Objectif.** Identifier un utilisateur et contrôler ses droits (rôle + ressource).

**Concepts.** Hachage vs chiffrement ; Argon2 ; JWT ; dépendances FastAPI ; différence 401 / 403 / 404 ; accès à la ressource d'un autre utilisateur (IDOR) ; données initiales.

**Tâches.**
- Modèles `USERS`, `ROLES`, `USER_ROLES` + migration ; rôles insérés par une migration de données.
- `core/security.py` (hash, JWT) et `core/permissions.py` (`get_current_user`, `require_roles`).
- Format d'erreur commun (`core/exceptions.py`, 🟡 ADR-017) — [contrat API §6](API-CONTRACT.md#6-format-des-erreurs).
- Gestion des comptes selon la réponse à Q1.
- Utilisateurs de démonstration fictifs (fixtures de test ; méthode pour la démo à décider).

**Fichiers.** `backend/app/modules/users/{models,schemas,service,router}.py`, `backend/app/modules/auth/{schemas,service,router}.py`, `backend/app/core/{security,permissions,exceptions}.py`, migration `0002_users_roles.py`, `backend/tests/unit/test_security.py`, `backend/tests/integration/test_auth.py`, `backend/bruno/auth/`.

**Endpoints.** [Contrat API §5.2](API-CONTRACT.md#52-auth-et-utilisateurs--phase-3).

**Tests.** Connexion correcte / mot de passe faux / email inconnu (même message) ; compte désactivé ; token absent, invalide, expiré ; rôle interdit ; `password_hash` jamais renvoyé ; email unique sans tenir compte de la casse.

**Livrables.** Authentification fonctionnelle ; collection Bruno ; `PHASE-3-RECAP.md`.

**Critères d'acceptation.**
- [ ] Tous les tests ci-dessus passent.
- [ ] Le JWT ne contient que l'identifiant et les dates.
- [ ] Les rôles sont relus en base à chaque requête.
- [ ] Les erreurs suivent le format commun.

**Dépendances.** Phase 2.

---

## Phase 4 — Demandes de recrutement et offres (étapes 1 à 4)

**Objectif.** Flux demande → examen DRH → fiche de poste versionnée → stratégie validée.

**Concepts.** Machine à états et transitions protégées ; historique append-only ; versions immuables ; index unique partiel ; pagination et filtres ; audit dans la même transaction.

**Tâches.**
- Module `audit` minimal (si ADR-017 accepté) : `AUDIT_LOGS` + fonction d'enregistrement.
- Module `notifications` minimal : `NOTIFICATIONS` + création.
- Module `recruitment` : `RECRUITMENT_REQUESTS`, `RECRUITMENT_REQUEST_LOCATIONS`, `REQUEST_REVIEWS`, `SKILLS`, `RECRUITMENT_REQUEST_SKILLS` (total des postes calculé à partir des lieux).
- Module `job_postings` : `JOB_POSTINGS`, `JOB_POSTING_VERSIONS`, `JOB_REQUIREMENTS`, `SEARCH_STRATEGIES`, `SEARCH_STRATEGY_CHANNELS`.

**Fichiers.** `backend/app/modules/recruitment/*`, `backend/app/modules/job_postings/*`, `backend/app/modules/audit/*`, `backend/app/modules/notifications/{models,service}.py`, migrations `0003_*`, `0004_*`, `backend/tests/unit/test_request_transitions.py`, `backend/tests/integration/test_recruitment.py`, `backend/tests/integration/test_job_postings.py`, Bruno.

**Endpoints.** [Contrat API §5.3](API-CONTRACT.md#53-demandes-de-recrutement-étapes-12--phase-4) et [§5.4](API-CONTRACT.md#54-offres-profils-stratégies-étapes-34--phase-4).

**Tests.** Chaque transition autorisée et interdite ; commentaire obligatoire ; isolation des managers (AC-03) ; précision ≠ refus (AC-01, AC-02) ; plusieurs lieux et total calculé (AC-15, BR-26) ; soumission refusée sans lieu (R15) ; offre impossible sans demande approuvée (R2) ; version approuvée non modifiable ; une seule version approuvée et une seule stratégie approuvée par offre ; audit écrit pour chaque action.

**Livrables.** Étapes 1 à 4 utilisables via l'API ; `PHASE-4-RECAP.md`.

**Critères d'acceptation.**
- [ ] Une demande peut être retournée pour précision sans devenir refusée.
- [ ] Le profil est versionné et validé par la DRH ; la stratégie aussi.
- [ ] Chaque action est tracée dans `AUDIT_LOGS`.
- [ ] Endpoints validés avec le Frontend avant l'implémentation.

**Dépendances.** Phase 3.

---

## Phase 5 — Candidats, candidatures, documents et invitations (étapes 5 et 6)

**Objectif.** Dossiers préchargés, présélection justifiée, activation du compte candidat.

**Concepts.** Upload `multipart` ; stockage de fichiers hors base ; séparer une interface de son implémentation (email, stockage) ; token aléatoire et hachage ; transaction sur plusieurs tables.

**Tâches.**
- `CANDIDATES`, `CANDIDATE_INVITATIONS`, `APPLICATIONS`, `DOCUMENTS` + migrations.
- Créer `app/integrations/storage/` (stockage local) et `app/integrations/email/` (envoi console) (🟡 ADR-017).
- `EMAIL_LOGS` dans `notifications`.
- Présélection avec motif ; invitation (seul email du MVP) ; vérification et acceptation du token **dans le module `candidates`** (création du compte via le service `users`) ; espace candidat.
- Données de démonstration fictives (méthode à décider : fixtures, migration de données ou script).

**Fichiers.** `backend/app/modules/{candidates,applications,documents}/*`, `backend/app/modules/notifications/models.py`, `backend/app/integrations/{email,storage}/*`, migrations `0005_*`, `0006_*`, tests `unit/` et `integration/` associés, Bruno.

**Endpoints.** [Contrat API §5.5](API-CONTRACT.md#55-candidats-candidatures-documents-étapes-56--phase-5) et [§5.6](API-CONTRACT.md#56-invitations-et-espace-candidat--phase-5).

**Tests.** Doublon de candidature refusé ; une nouvelle version de fiche ne modifie pas la version des candidatures existantes (R14) ; motif obligatoire (AC-04) ; type et taille de fichier refusés ; téléchargement refusé à un rôle non autorisé ; invitation expirée / révoquée / déjà utilisée (AC-05, AC-06) ; compte non dupliqué ; isolation du candidat (AC-12) ; token brut jamais en base ni dans les logs.

**Livrables.** Étapes 5 et 6 ; `PHASE-5-RECAP.md`.

**Critères d'acceptation.**
- [ ] Un candidat préchargé peut être présélectionné, invité et activer son compte.
- [ ] Les documents ne sont jamais accessibles sans autorisation.
- [ ] Tous les cas d'invitation invalide sont testés.

**Dépendances.** Phase 4.

---

## Phase 6 — Planification des entretiens et notifications (étape 7)

**Objectif.** Planification hybride et centre de notifications.

**Concepts.** Intervalles de temps (intersection, soustraction) ; UTC et fuseaux ; requêtes simultanées et verrous (`SELECT … FOR UPDATE`) ; index unique partiel.

**Tâches.**
- Module `interviews` : `AVAILABILITY_SLOTS`, `INTERVIEWS`, `INTERVIEW_EVALUATORS`, `INTERVIEW_SLOTS`, `INTERVIEW_TIME_REQUESTS`, `INTERVIEW_PREFERRED_SLOTS`.
- Calcul des créneaux sous forme de **fonction pure** (sans base), très testée.
- Prise en compte des conflits du **candidat** (toutes candidatures) et de **chaque évaluateur** à la génération et à la confirmation (R5).
- Sélection transactionnelle avec l'ordre de verrouillage de l'[ERD §8.1](architecture/ERD.md#81-confirmer-un-créneau--ordre-de-verrouillage) ; demandes de report ; report par le coordinateur (selon Q10).
- Lecture des notifications ; notifications in-app des créneaux proposés, confirmations et reports (aucun email au MVP).

**Fichiers.** `backend/app/modules/interviews/{models,schemas,service,router}.py`, `backend/app/modules/notifications/{schemas,router}.py`, migration `0007_*`, `backend/tests/unit/test_slot_calculation.py`, `backend/tests/integration/test_interviews.py`, `backend/tests/integration/test_slot_selection_concurrency.py`, Bruno.

**Endpoints.** [Contrat API §5.7](API-CONTRACT.md#57-disponibilités-et-entretiens-étape-7--phase-6) et [§5.10](API-CONTRACT.md#510-notifications--phase-6).

**Tests.** Plages communes en tenant compte des entretiens du candidat (AC-07) et cas limites ; créneau expiré refusé ; sélections simultanées sur un même évaluateur (AC-08) et sur un même candidat (AC-13) ; aucun email envoyé pour les entretiens (AC-16) ; un seul créneau `selected` ; isolation du candidat ; plusieurs entretiens par candidature ; demande de report avec plages préférées.

**Livrables.** Étape 7 ; `PHASE-6-RECAP.md`.

**Critères d'acceptation.**
- [ ] Les créneaux proposés conviennent à tous les évaluateurs requis.
- [ ] Aucune double réservation, ni d'un évaluateur ni d'un candidat (tests de concurrence).
- [ ] Le candidat ne voit que ses entretiens.
- [ ] Les notifications in-app sont consultables et marquables comme lues.

**Dépendances.** Phase 5.

---

## Phase 7 — Évaluations et décisions (étapes 8 et 9)

**Objectif.** Évaluations par critère, synthèse, décision à double approbation.

**Concepts.** Règles qui touchent plusieurs tables (vérifiées par le service) ; moyennes pondérées ; workflow d'approbation à plusieurs acteurs ; mises à jour groupées dans une transaction.

**Tâches.**
- Module `evaluations` : `EVALUATION_CRITERIA` (grille préparée par le manager, R13), `EVALUATIONS`, `EVALUATION_SCORES` ; synthèse et comparaison.
- Module `decisions` : `DECISIONS`, `DECISION_SELECTIONS`, `DECISION_APPROVALS` avec tours d'approbation (`approval_round`) ; finalisation transactionnelle.

**Fichiers.** `backend/app/modules/evaluations/*`, `backend/app/modules/decisions/*`, migrations `0008_*`, `0009_*`, tests associés, Bruno.

**Endpoints.** [Contrat API §5.8](API-CONTRACT.md#58-évaluations-étape-8--phase-7) et [§5.9](API-CONTRACT.md#59-décisions-étape-9--phase-7).

**Tests.** Évaluateur non affecté refusé (AC-09, R6) ; critère d'une autre version refusé (R7) ; note supérieure au maximum refusée ; évaluation soumise non modifiable ; une seule approbation ne finalise pas (AC-10) ; aucun candidat retenu (AC-11) ; décision révisée réapprouvée par les deux (AC-14) ; trop de candidats retenus refusé (R9, AC-15) ; grille modifiable seulement par le manager auteur (R13) ; candidature d'une autre offre refusée (R8) ; manager non auteur refusé (R10) ; la finalisation met à jour candidatures et offre.

**Livrables.** Étapes 8 et 9 ; `PHASE-7-RECAP.md`.

**Critères d'acceptation.**
- [ ] Seuls les évaluateurs affectés soumettent ; notes sur les critères de la bonne version.
- [ ] Une décision n'est finalisée qu'avec les deux approbations.
- [ ] L'option « aucun candidat retenu » fonctionne.

**Dépendances.** Phase 6.

---

## Phase 8 — Audit, communication et durcissement de la sécurité

**Objectif.** Rendre la traçabilité consultable, fiabiliser les emails, revoir la sécurité.

**Concepts.** Journal append-only ; OWASP API Top 10 ; limitation des tentatives de connexion ; journaux sans données sensibles.

**Tâches.**
- Consultation de l'audit (`GET /audit-logs`) ; renseignement de `source` (web / IA).
- Nouvelle tentative pour les emails en échec ; fournisseur réel si choisi.
- Revue de sécurité : permissions de chaque endpoint, tests d'accès croisé systématiques, limitation des tentatives de connexion, revue des logs.
- Optionnel : rappels avant entretien.

**Fichiers.** `backend/app/modules/audit/{schemas,router}.py`, `backend/app/integrations/email/*`, tests de sécurité dans `backend/tests/integration/`.

**Endpoints.** [Contrat API §5.11](API-CONTRACT.md#511-audit--phase-8).

**Tests.** Audit présent pour chaque action de FR-AUD-01 ; aucune modification de l'audit possible via l'API ; un échec d'email n'annule pas l'action ; accès croisés refusés sur tous les endpoints ; aucun secret dans les logs.

**Livrables.** Rapport de revue de sécurité ; `PHASE-8-RECAP.md`.

**Critères d'acceptation.**
- [ ] Toutes les actions de FR-AUD-01 sont tracées et consultables par la DRH.
- [ ] Revue de sécurité documentée ; problèmes critiques corrigés.
- [ ] Un échec d'email est journalisé sans perte d'action métier.

**Dépendances.** Phase 7.

---

## Phase 9 — Intégration, tests et livraison

**Objectif.** Une API stable, documentée et intégrée avec le Frontend et l'IA.

**Concepts.** Tests de bout en bout ; couverture de tests ; OpenAPI comme référence finale ; reproductibilité.

**Tâches.** Scénario automatisé du besoin à la décision ; collections Bruno complètes ; alignement du contrat API avec `/openapi.json` ; données de démonstration fictives ; README de lancement complet ; sessions d'intégration avec Frontend et IA.

**Fichiers.** `backend/tests/integration/test_end_to_end.py`, `backend/bruno/`, `backend/README.md`, mise à jour de la documentation.

**Endpoints.** Aucun nouveau, sauf écarts découverts pendant l'intégration.

**Tests.** Suite complète ; scénario de bout en bout ; couverture mesurée (objectif à fixer).

**Livrables.** Version de démonstration ; `PHASE-9-RECAP.md`.

**Critères d'acceptation.**
- [ ] Scénario complet reproductible depuis une base vide en suivant le README.
- [ ] Le Frontend et l'IA utilisent l'API sans accès direct à PostgreSQL.
- [ ] Tous les critères globaux du [PRD §13](../PRD.md#13-critères-dacceptation) sont vérifiés.

**Dépendances.** Phase 8.

---

## Si le temps manque

**Indispensable :** phases 1 à 7, sécurité minimale, workflow complet, tests des cas critiques (AC-01 à AC-12).
**À simplifier :** email (console seulement), stockage (local), consultation de l'audit.
**À reporter :** calendriers externes, disponibilités récurrentes, rappels, gestion des employés après embauche.
