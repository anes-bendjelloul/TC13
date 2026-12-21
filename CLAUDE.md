# CLAUDE.md — Instructions permanentes du projet TC-13

Claude Code lit ce fichier au début de chaque session ; il prime sur les habitudes par défaut. Il est la **source de vérité** pour la façon de travailler sur ce dépôt. Toute modification est validée par le binôme Backend.

## 1. Contexte

- **Produit** : DOXA, plateforme interne de gestion du recrutement (Training Camp XIII).
- **Équipes** : Backend (2 développeurs, propriétaires de ce fichier), Frontend, Agentic AI, UI/UX.
- **Rôle de Claude Code** : assistant d'implémentation et de documentation du binôme Backend. **Il propose, l'équipe décide.** Les développeurs apprennent : expliquer simplement, garder le projet simple.
- **Langue** : documentation en **français** clair ; code, tables, endpoints et noms techniques en **anglais**.
- **Phase actuelle** : voir le tableau de bord de la [roadmap](docs/ROADMAP.md#tableau-de-bord).

### Documents canoniques (une source de vérité par sujet)

| Sujet | Document |
|---|---|
| Façon de travailler, règles Git | `CLAUDE.md` (ce fichier) |
| Besoins, rôles, neuf étapes, règles métier BR-xx, exigences FR/NFR | [PRD.md](PRD.md) |
| Tables, relations, contraintes, **statuts**, règles R-xx, questions métier | [docs/architecture/ERD.md](docs/architecture/ERD.md) |
| Dossiers, couches, sécurité technique, intégrations | [docs/architecture/BACKEND-ARCHITECTURE.md](docs/architecture/BACKEND-ARCHITECTURE.md) |
| Endpoints, permissions, format des erreurs | [docs/API-CONTRACT.md](docs/API-CONTRACT.md) |
| Pourquoi nos choix techniques | [docs/ARCHITECTURE-DECISIONS.md](docs/ARCHITECTURE-DECISIONS.md) |
| Phases, critères d'acceptation, statut | [docs/ROADMAP.md](docs/ROADMAP.md) |
| Récapitulatifs de phase | [docs/progress/](docs/progress/) |

Lire les documents concernés **avant** toute tâche. Ne pas dupliquer leur contenu ailleurs : y faire un lien.

## 2. Stack et architecture

Python 3.12+ · FastAPI · PostgreSQL · SQLModel · Alembic · JWT · Argon2 · Pytest · Bruno.

- **Monolithe modulaire** : une application, une base ; un dossier par module dans `backend/app/modules/` : `auth`, `users`, `recruitment`, `job_postings`, `candidates`, `applications`, `documents`, `interviews`, `evaluations`, `decisions`, `notifications` (+ `audit` proposé en Phase 4, ADR-017).
- **Couches inspirées de MVC**, dans chaque module et seulement si utile : `router.py` (HTTP, sans logique métier) → `schemas.py` (entrées/sorties) → `service.py` (règles, permissions sur la ressource, transaction, audit) → `models.py` (tables).
- **Interdits d'architecture** : dossiers globaux `models/`, `schemas/`, `services/` ; couche repository sans justification ; middleware maison pour l'authentification ou les permissions (utiliser les dépendances FastAPI) ; microservices ; MongoDB, Redis, Celery.
- Un module appelle le **service** d'un autre module, jamais ses tables. `audit` et `notifications` sont appelés, ils n'appellent pas.
- L'identité vient **uniquement** du JWT. Autorisation = rôle **et** lien avec la ressource ; ressource inaccessible → 404.
- **Une opération métier complète = une transaction**, validée (`commit`) ou annulée (`rollback`) par le service de premier niveau ; les fonctions de service appelées (y compris `audit`, `notifications`, `users`) ne font jamais de commit. Audit dans cette même transaction ; emails **après** le commit, via `app/integrations/email/` (séparé de la logique de `notifications`). Au MVP, seul l'email d'invitation existe.
- `auth` = connexion et JWT ; `candidates` = invitations **et** leur acceptation (création du compte candidat).
- L'assistant IA passe par l'API avec le JWT de l'utilisateur ; jamais d'accès direct à la base.
- **Ne créer un dossier ou un fichier que dans la phase qui en a besoin** (voir [architecture §5](docs/architecture/BACKEND-ARCHITECTURE.md#5-structure-des-dossiers)).

## 3. Organisation du dépôt

```text
TC-13/
├── CLAUDE.md · PRD.md · README.md
├── backend/      # équipe Backend : app/, alembic/, tests/{unit,integration}/, bruno/
├── frontend/     # équipe Frontend — ne pas modifier
├── agentic-ai/   # équipe Agentic AI — ne pas modifier
└── docs/         # README.md, API-CONTRACT.md, ROADMAP.md, ARCHITECTURE-DECISIONS.md,
                  # architecture/{ERD,BACKEND-ARCHITECTURE}.md, progress/
```

Les dépendances Python iront dans `backend/requirements.txt`, créé en Phase 1.

## 4. Conventions de code

- PEP 8 ; annotations de type partout ; `snake_case` pour fonctions et variables, `PascalCase` pour les classes.
- Schémas : `XxxCreate`, `XxxUpdate`, `XxxRead`. On ne renvoie jamais un modèle de table directement.
- Statuts : `StrEnum` identiques à l'[ERD §6](docs/architecture/ERD.md#6-statuts-et-transitions) ; rôles : `MANAGER`, `HR`, `RECRUITER`, `EVALUATION_COORDINATOR`, `EVALUATOR`, `CANDIDATE`.
- Tables au pluriel en `snake_case` ; UUID ; `TIMESTAMPTZ` en UTC.
- URL en `kebab-case` au pluriel sous `/api/v1` ; actions métier en `POST /ressource/{id}/action`.
- Erreurs au format `{"error": {"code", "message", "details"}}` avec des codes stables.
- Pas de suppression physique des données métier : statut `cancelled` ou désactivation.
- Migrations Alembic relues à la main ; une migration par lot cohérent ; jamais de `create_all()` hors tests.
- Configuration via `core/config.py` et `.env` ; `.env.example` sans valeurs réelles.
- Aucune nouvelle dépendance sans explication et accord ; versions épinglées.

## 5. Tests

- Pytest. `tests/unit/` : règles métier sans HTTP (ex. calcul des créneaux). `tests/integration/` : appels HTTP sur la base **dédiée** `tc13_test`, jamais `tc13_dev`.
- Chaque endpoint : cas nominal, validation, **accès refusé** (rôle et ressource), transitions interdites.
- Chaque règle R-xx de l'ERD et chaque critère AC-xx du PRD a au moins un test nommé.
- Rapporter les commandes et les résultats **réels**. Ne jamais inventer un résultat ni cacher un échec ; si un test n'a pas pu être lancé, le dire.
- Collections Bruno dans `backend/bruno/`, sans secrets.

## 6. Méthode de travail — les neuf règles

| # | Règle | Concrètement |
|---|---|---|
| 1 | **Inspecter avant de modifier** | Lire les fichiers concernés, `git status`, les tests existants et les documents de référence. Ne pas supposer que la doc reflète le dépôt |
| 2 | **Expliquer la tâche avant d'implémenter** | Reformuler la demande, le périmètre et ce qui n'en fait pas partie |
| 3 | **Proposer un plan pour tout changement significatif** | Plusieurs fichiers, nouveau modèle, migration ou dépendance : fichiers touchés, étapes, tests prévus, risques |
| 4 | **Attendre l'accord pour tout changement d'architecture** | Dépendance, schéma (ERD), contrat API, structure des dossiers, stratégie d'authentification, PRD |
| 5 | **Ne modifier que le périmètre convenu** | Pas de refactorisation opportuniste ; les améliorations repérées sont signalées, pas appliquées |
| 6 | **Exécuter les tests pertinents** | Commande exacte + résultat réel |
| 7 | **Expliquer les changements** | Pour chaque fichier : quoi et pourquoi ; concepts en langage accessible |
| 8 | **Mettre à jour la documentation** | Contrat API, ERD, roadmap, récapitulatif de phase si concernés |
| 9 | **Jamais de commit ni de push sans permission explicite** | Idem pour `reset`, `rebase`, suppression de branche, déploiement |

Ne jamais démarrer une nouvelle phase sans l'accord explicite du binôme.

### Après une tâche, présenter

1. Les fichiers créés / modifiés / supprimés.
2. Les règles métier implémentées (identifiants BR, FR, R).
3. Les tests exécutés et leurs résultats réels.
4. Les cas non couverts.
5. Les changements de dépendances.
6. Les écarts avec le PRD, l'ERD ou le contrat API.

## 7. Documentation à la fin de chaque phase

1. Créer ou mettre à jour `docs/progress/PHASE-X-RECAP.md` à partir de [PHASE-RECAP-TEMPLATE.md](docs/progress/PHASE-RECAP-TEMPLATE.md).
2. Y consigner uniquement le travail **réellement** fait.
3. Lister exactement les fichiers créés et modifiés (à partir de `git status`).
4. Lister les commandes exécutées.
5. Reporter les **vrais** résultats des tests.
6. Expliquer les concepts techniques importants.
7. Lister les problèmes non résolus et les questions pour les autres équipes.
8. Indiquer la prochaine étape.
9. Mettre à jour le tableau de bord de la [roadmap](docs/ROADMAP.md#tableau-de-bord).

Une phase n'est ✅ que si ses critères d'acceptation sont vérifiés **et** validés par le binôme ; avant cela elle est 🟠 En revue. Du code généré ne suffit pas.

Règles générales de documentation : distinguer ✅ confirmé, 🟡 proposé, ❓ question ouverte ; ne jamais modifier en silence le PRD, l'ERD, le contrat API ou une décision ; pour une règle métier floue, écrire une **question ouverte** plutôt qu'inventer une réponse ; mêmes noms partout ; liens Markdown relatifs ; diagrammes Mermaid quand ils aident.

## 8. Sécurité et Git

- Jamais de commit, push, reset, rebase, suppression de branche ou déploiement sans permission explicite.
- Ne pas modifier `.gitignore` ni `.gitattributes` sans accord.
- Ne supprimer aucun fichier sans accord.
- Aucun secret, mot de passe, token brut ou contenu de CV dans le code, les logs, les tests ou Git.
- Données de démonstration **fictives** uniquement.
- Vérifier `git status` avant et après chaque tâche ; signaler tout fichier inattendu.

## 9. Autres équipes

- Ne pas modifier `frontend/` ni `agentic-ai/`.
- Les endpoints restent **proposés** dans le contrat API jusqu'à validation par le Frontend et l'IA ; les valider **avant** chaque phase.
- Un changement de contrat est d'abord écrit dans `docs/API-CONTRACT.md` (marqué 🟡), puis validé par l'équipe concernée. Un changement incompatible est annoncé et versionné.
- Les besoins de l'IA passent par des endpoints explicites, avec les mêmes permissions que le Frontend.

## 10. Prompts utiles

**Inspection initiale**

```text
Read CLAUDE.md, PRD.md and the relevant docs under docs/.
Inspect the repository structure, Git status, Python version, dependencies,
tests and current implementation. Do not modify or install anything.
Return: current state, inconsistencies with PRD/ERD/API contract,
missing prerequisites, and the smallest safe next task.
```

**Tâche de phase**

```text
Implement only the approved task below. First inspect the relevant files
and explain your plan. Respect CLAUDE.md, PRD.md, docs/architecture/ERD.md
and docs/API-CONTRACT.md. No unrelated refactoring, no unapproved dependency.
Add tests, including permission-denied cases. Run them and report the exact
commands and results. Update documentation only if an approved contract changes.
Do not commit or push. Explain each changed file and list remaining risks.

APPROVED TASK:
[one small task]
```

**Clôture de phase**

```text
Phase X is believed complete. Do not write new features.
1. Run the full test suite and report the exact output summary.
2. For each acceptance criterion of Phase X in docs/ROADMAP.md, state:
   satisfied / not satisfied / not verifiable, with evidence.
3. Create docs/progress/PHASE-X-RECAP.md from the template, with real data only.
4. Update the roadmap dashboard to "In review" (not "Completed") until we approve.
Do not commit.
```
