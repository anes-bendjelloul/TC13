# DOXA — Vue d'ensemble du backend

> **Public** : toute l'équipe technique (backend, BD, frontend, IA). L'équipe UI/UX peut se limiter à la section 3.
> **Source de vérité** : le code dans [app/](app/). Rapport d'implémentation détaillé : [IMPLEMENTATION-REPORT.md](IMPLEMENTATION-REPORT.md). Référence des endpoints : [API.md](API.md).
> **État au 21/12/2026** : 14 modules, **91 endpoints**. 108 tests pytest réussis (27 unitaires, 81 d'intégration) ; 194 requêtes et 286 assertions Bruno réussies. **Tout est vérifié sur une base de test locale. L'intégration avec la base officielle n'est pas faite** (DDL non reçu).

---

## 1. Architecture

**Monolithe modulaire** FastAPI. Un module par domaine métier, chacun découpé en trois couches.

```mermaid
flowchart TB
    subgraph Clients
        FE[Frontend]
        IA[Service IA agentique]
        BR[Bruno / tests]
    end
    subgraph API["FastAPI — app/main.py"]
        MW["CORS (si CORS_ORIGINS) + gestionnaires d'erreurs"]
        R["app/api/v1/router.py<br/>préfixe /api/v1"]
        subgraph Module["Chaque module (app/modules/<nom>/)"]
            RT["router.py<br/>HTTP, rôles"] --> SV["service.py<br/>règles métier, 1 commit"]
            RT --> SC["schemas.py<br/>Pydantic : entrées et sorties"]
        end
        subgraph Core["app/core/"]
            DEPS["deps.py<br/>JWT → utilisateur, require_roles"]
            ACC["access.py<br/>périmètres de visibilité"]
            EN["enums.py<br/>valeurs à confirmer"]
            SEC["security.py<br/>Argon2id, JWT HS256"]
            ERR["errors.py<br/>format d'erreur unique"]
        end
        AUD["audit/service.record()<br/>même transaction"]
        MD["app/db/models.py<br/>17 tables SQLModel"]
    end
    DB[(PostgreSQL<br/>schéma géré par l'équipe BD)]
    FS[(Dossier STORAGE_DIR<br/>fichiers des candidats)]

    FE & IA & BR -->|"HTTP + Bearer JWT"| MW --> R --> RT
    RT --> DEPS
    SV --> ACC
    SV --> AUD
    SV --> MD --> DB
    SV -->|documents| FS
```

Principes :

- **Les modèles de base** (`app/db/models.py`) sont **séparés des schémas d'API** (`schemas.py`) : aucun champ sensible n'est exposé (`password_hash`, `storage_key`).
- **Une opération = une transaction.** L'écriture dans `audit_logs` se fait dans le même commit que l'action.
- **Aucune création de table par le code** : pas de `create_all()`, pas d'Alembic. Le schéma appartient à l'équipe BD.
- **Permissions sur deux niveaux** : le rôle, vérifié par `require_roles` (sinon 403), et le **périmètre**, vérifié par `access.py`. Une ressource hors périmètre renvoie 404, ce qui évite de révéler son existence.
- **Erreurs** : `{"error":{"code","message","details"}}`. Une transition impossible ou un doublon renvoie 409, une règle métier non respectée 422.
- **Configuration** : uniquement par variables d'environnement (`.env`, voir `.env.example`). Aucun secret dans le code.

Pile technique : Python 3.14, FastAPI, SQLModel/SQLAlchemy 2, psycopg 3, Pydantic 2, PyJWT, argon2-cffi, pytest, Bruno CLI. Les versions sont figées dans [requirements.txt](requirements.txt).

---

## 2. Les 14 modules

Légende des statuts :

- ✅ **Complet** : implémenté et testé (pytest et Bruno) sur la base de test ;
- 🟡 **Partiel** : implémenté, mais une partie du besoin du CDC n'est pas couverte ;
- ⏳ **Attend la BD** : fonctionne, mais dépend de valeurs ou de colonnes à confirmer ;
- ⛔ **Hors MVP** : non implémenté.

**Tous les modules sont à la fois ✅ et ⏳** : ils fonctionnent sur la base de test, mais aucun n'a encore tourné sur la base officielle.

| # | Module | Responsabilité | Fonctionnalités principales | Fichiers | Tables | Interactions | Statut |
|---|---|---|---|---|---|---|---|
| 1 | `auth` | Connexion et session | Login JSON, JWT de 60 min, `GET /auth/me`, changement de mot de passe | `auth/router.py`, `schemas.py`, `service.py`, `core/security.py`, `core/deps.py` | `users` | Utilisé par tous les modules (dépendance `CurrentUser`) | ✅ ⏳ (pas de jeton de rafraîchissement, choix assumé) |
| 2 | `users` | Comptes du personnel | Création par la DRH, liste filtrable, modification du rôle et de l'activation, réinitialisation du mot de passe | `users/*` | `users` | `audit` | ✅ ⏳ (valeurs de `role` à confirmer) |
| 3 | `structures` | Organigramme | CRUD des structures (sans suppression), structure parente | `structures/*` | `structures` | `recruitment_requests` | ✅ ⏳ |
| 4 | `recruitment_requests` | Expression du besoin par le manager | Demande avec compétences, brouillon puis soumission, examen par la DRH (approuver, refuser, demander des précisions), annulation, CRUD des compétences | `recruitment_requests/*` | `recruitment_requests`, `job_skills` | `structures`, `job_postings`, `audit` | ✅ ⏳ |
| 5 | `job_postings` | Offre et grille d'évaluation | Offre créée depuis une demande approuvée, stratégie de diffusion, validation par la DRH, clôture ; critères (manuels ou générés depuis les compétences) ; **AHP** : comparaisons par paires (manager), poids, CR ≤ 0,10, validation (DRH), verrouillage après le premier score | `job_postings/*`, `job_postings/ahp.py` | `job_postings`, `job_criteria` | `recruitment_requests`, `evaluations`, `matching` | 🟡 ⏳ (diffusion stockée en JSON, sans publication réelle vers des sites d'emploi) |
| 6 | `candidates` | Fiches candidats | Création et recherche (recruteur, DRH), création du compte candidat (DRH), compte rattaché à la fiche **par l'email** (pas de clé dans l'ERD), `GET /candidates/me` | `candidates/*` | `candidates`, `users` | `applications`, `documents` | ✅ ⏳ |
| 7 | `documents` | Fichiers des candidats | Dépôt multipart (extensions et 10 Mo contrôlés, noms nettoyés), liste, métadonnées, téléchargement | `documents/*`, `documents/storage.py` | `documents` | `applications` (CV), `matching` (lecture par l'IA) | 🟡 ⏳ (recherche par nom de fichier seulement ; **recherche dans le contenu déléguée à l'IA**) |
| 8 | `applications` | Candidatures | Enregistrement sur une offre publiée, choix du CV, présélection avec motif, transmission à la DRH, demande de complément, retrait | `applications/*` | `applications` | `interviews`, `evaluations`, `decisions`, `matching` | 🟡 ⏳ (candidature en ligne par le candidat : hors MVP ; motif stocké dans l'audit) |
| 9 | `matching` | Résultats de l'IA | **Stockage seul** : enregistrement d'un score (recruteur ou IA avec son jeton), critères figés, historique, classement indicatif avec avertissement | `matching/*` | `application_match_assessments` | `job_postings` (critères), `applications`, `evaluations` (synthèse) | ✅ ⏳ (le calcul est fait par l'équipe IA) |
| 10 | `interviews` | Entretiens | Planification et désignation des évaluateurs (évaluateur interne), confirmation ou demande de report par le candidat, réalisation, annulation, affectation et retrait d'évaluateurs | `interviews/*` | `interviews`, `interview_evaluators` | `applications` (passage en `IN_EVALUATION`), `evaluations` | 🟡 ⏳ (un seul créneau par entretien ; ni compétences ni disponibilités des évaluateurs) |
| 11 | `evaluations` | Rapports et notes | Rapport d'évaluation (brouillon puis soumission définitive), notes de 1 à 5 par critère (évaluateurs et manager), **synthèse** : scores pondérés par l'AHP et points de désaccord (`SCORE_GAP`, `THRESHOLD_SPLIT`) | `evaluations/*`, `evaluations/synthesis.py` | `evaluations`, `criterion_scores` | `job_postings` (poids), `interviews`, `decisions` | ✅ ⏳ |
| 12 | `decisions` | Décision finale | La DRH enregistre HIRE ou REJECT ; NO_HIRE sur toute une offre ; le manager approuve ; limite de postes ; une embauche finalisée crée le profil employé et fait passer le compte en EMPLOYEE | `decisions/*` | `decisions`, `employees`, `users`, `applications` | `employees`, `audit` | ✅ ⏳ (pas de verrou contre deux approbations simultanées) |
| 13 | `employees` | Profils des recrutés | Liste et consultation (DRH), complément d'informations, `GET /employees/me` | `employees/*` | `employees` | `decisions` | ✅ ⏳ |
| 14 | `audit` | Traçabilité | Écriture automatique par chaque service ; consultation filtrable (DRH) | `audit/*` | `audit_logs` | Tous les modules | ✅ ⏳ |

### Fonctionnalités hors MVP (aucun endpoint)

- Candidature en ligne par le candidat lui-même : c'est le recruteur qui l'enregistre.
- Notifications et emails.
- Publication automatique sur des sites d'emploi.
- Créneaux multiples et disponibilités pour les entretiens.
- Compétences des évaluateurs et affectation automatique.
- Calcul du score IA : fait par l'équipe IA.
- Extraction et recherche dans le contenu des CV : faites par l'équipe IA.
- Jeton de rafraîchissement.
- Webhooks.

---

## 3. Le parcours de recrutement en une image

```mermaid
flowchart LR
    A["Manager<br/>demande + compétences"] -->|soumet| B["DRH<br/>approuve"]
    B --> C["Recruteur<br/>offre + critères"]
    C --> D["Manager<br/>poids AHP"]
    D --> E["DRH<br/>valide l'offre et les poids"]
    E --> F["Recruteur<br/>candidats, CV, candidatures"]
    F -.->|"score indicatif"| IA["IA<br/>matching"]
    F --> G["Recruteur<br/>présélection (humaine)"]
    G --> H["Évaluateur interne<br/>entretiens"]
    H --> I["Évaluateurs opérationnels + manager<br/>rapports, notes 1–5"]
    I --> J["Recruteur<br/>transmet à la DRH"]
    J --> K["DRH<br/>décision (synthèse)"]
    K --> L["Manager<br/>approuve"]
    L --> M["Employé créé"]
```

---

## 4. Arborescence

```text
app/
  main.py                 application, CORS, /health
  api/v1/router.py        agrège les 14 routeurs
  core/                   config, enums, errors, security, deps, access, pagination, schemas
  db/models.py            17 tables (noms de l'ERD)
  db/session.py           engine + session
  modules/<14 modules>/   router.py, schemas.py, service.py (+ ahp.py, storage.py, synthesis.py)
tests/
  schema_from_erd.sql     schéma de TEST dérivé de l'ERD (pas le schéma officiel)
  conftest.py             garde-fou : base dont le nom finit par _test, transaction annulée par test
  unit/ (27 tests)        AHP, synthèse, sécurité, stockage
  integration/ (81 tests) parcours complets, permissions, erreurs
bruno/                    16 dossiers, 194 requêtes, environnement local
scripts/seed_dev.py       7 comptes de démo (bases dev ou test seulement)
scripts/run_bruno.sh      lance l'API et la collection Bruno, rapports dans reports/
```

---

## 5. Documents liés

| Document | Pour qui |
|---|---|
| [README.md](README.md) | Installer, lancer, tester |
| [API.md](API.md) | Référence complète des 91 endpoints et matrice des permissions |
| [IMPLEMENTATION-REPORT.md](IMPLEMENTATION-REPORT.md) | Choix techniques, hypothèses, tests (sections A à H) |
| [PLAN-ANALYSE.md](PLAN-ANALYSE.md) | Analyse initiale et décisions prises |
| [DATABASE-INTEGRATION-GUIDE.md](DATABASE-INTEGRATION-GUIDE.md) | Coéquipier BD |
| [FRONTEND-INTEGRATION-GUIDE.md](FRONTEND-INTEGRATION-GUIDE.md) | Frontend et UI/UX |
| [AGENTIC-AI-INTEGRATION-GUIDE.md](AGENTIC-AI-INTEGRATION-GUIDE.md) | Équipe IA |
| [TEAM-INTEGRATION-CHECKLIST.md](TEAM-INTEGRATION-CHECKLIST.md) | Toute l'équipe |
| [TEAM-HANDOFF-SUMMARY.md](TEAM-HANDOFF-SUMMARY.md) | Toute l'équipe, sans jargon |
