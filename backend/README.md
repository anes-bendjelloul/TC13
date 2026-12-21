# DOXA — API backend (Training Camp XIII)

API FastAPI du système de recrutement DOXA, de la demande du manager jusqu'à la décision finale de la DRH.

- **Stack** : Python 3.14, FastAPI, SQLModel (SQLAlchemy 2.1), PostgreSQL (psycopg 3), JWT (PyJWT), Argon2, Pytest, Bruno.
- **Architecture** : monolithe modulaire. Chaque module de `app/modules/` contient `router.py` (HTTP), `schemas.py` (Pydantic) et `service.py` (règles métier).
- **Documents** : [API.md](API.md) (référence des endpoints), [IMPLEMENTATION-REPORT.md](IMPLEMENTATION-REPORT.md) (rapport), [PLAN-ANALYSE.md](PLAN-ANALYSE.md) (analyse des sources).

> ⚠️ **Base de données** : le schéma officiel appartient au coéquipier BD. Le backend **ne crée ni ne modifie aucune table** : pas de `create_all`, pas de migration. Les modèles de [app/db/models.py](app/db/models.py) reprennent l'ERD à 17 tables. Les tests utilisent une base isolée `*_test` construite depuis [tests/schema_from_erd.sql](tests/schema_from_erd.sql), une copie de travail dérivée de l'ERD **à remplacer par le DDL officiel**.

## 1. Installation

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate          # Windows : .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # puis éditer .env
```

## 2. Configuration (`.env`)

| Variable | Rôle |
|---|---|
| `DATABASE_URL` | Base PostgreSQL fournie par le coéquipier, ex. `postgresql+psycopg://user:pwd@localhost:5432/doxa` |
| `TEST_DATABASE_URL` | Base de test **isolée**, dont le nom doit finir par `_test` |
| `JWT_SECRET_KEY` | Clé secrète longue : `python -c "import secrets; print(secrets.token_urlsafe(48))"` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Durée de vie des jetons (défaut 60) |
| `STORAGE_DIR` / `MAX_UPLOAD_MB` | Dossier de stockage des documents et taille maximale |
| `CORS_ORIGINS` | Origines du frontend, séparées par des virgules |

## 3. Démarrage

```bash
uvicorn app.main:app --reload --port 8000
```

- Swagger : http://localhost:8000/docs · ReDoc : http://localhost:8000/redoc
- Santé : `curl http://localhost:8000/health` → `{"status":"ok","database":"ok"}`

**Premier compte** : il n'y a pas d'inscription publique et la DRH crée les comptes (`POST /api/v1/users`). Pour un environnement de **développement**, `python -m scripts.seed_dev` crée un compte par rôle (mot de passe `DevPassword123!`). Le script refuse de tourner si le nom de la base ne contient pas `dev` ou `test`. En production, le premier compte DRH doit être inséré par l'équipe BD.

### 3.1 Avec Docker (base + API)

```bash
docker compose up -d --build        # PostgreSQL (port DB_PORT, 5434 ici) + API (port API_PORT, 8001 ici)
```

La base démarre **vide** : aucune migration automatique. Schéma à appliquer une seule fois (en attendant le DDL officiel) :

```bash
docker compose exec -T db psql -U doxa -d doxa_dev -v ON_ERROR_STOP=1 --single-transaction < tests/schema_from_erd.sql
docker compose exec -T api python scripts/seed_dev.py           # 7 comptes du personnel
```

### 3.2 Données de démonstration

```bash
python -m scripts.seed_demo_data     # ≈ 200 appels à l'API : organigramme, demandes, offres, candidats, entretiens, décisions
python -m scripts.check_demo_data    # 70 vérifications de bout en bout (périmètres, règles, calculs, audit)
```

Le seed passe **uniquement par l'API** (mêmes contrôles qu'en usage réel) et refuse de tourner deux fois. Comptes candidats : `amine.benali`, `sara.haddad`, `lydia.cherif`, `farid.bouzid` `@example.com`, mot de passe `CandidatePass123!` (Amine est devenu EMPLOYEE). Option `--base-url` pour viser une autre API (par défaut `http://localhost:8001`).

## 4. Tests automatisés (Pytest)

```bash
createdb doxa_test                 # une seule fois (PostgreSQL local)
# dans .env : TEST_DATABASE_URL=postgresql+psycopg://USER@/doxa_test?host=/tmp  (adapter)
python -m pytest -q                # 108 tests : 27 unitaires + 81 d'intégration
```

Stratégie : au début de la session, le schéma `public` **de la base de test uniquement** est recréé depuis `tests/schema_from_erd.sql`. Un garde-fou refuse toute base dont le nom ne finit pas par `_test`. Chaque test s'exécute ensuite dans une transaction annulée à la fin. Les tests d'intégration passent par l'API HTTP (TestClient) et utilisent un vrai PostgreSQL, sans données factices en mémoire.

## 5. Tests manuels et de workflow (Bruno)

**En une commande** (vérifications, comptes de démo, démarrage de l'API, collection complète, rapports HTML/JSON dans `reports/`, arrêt de l'API) :

```bash
./scripts/run_bruno.sh                # options : --bail, --keep-server ; PORT=8001 pour un autre port
```

Pas à pas dans l'application Bruno :

1. Démarrer l'API sur une base de dev ou de test et lancer `python -m scripts.seed_dev`.
2. Bruno → *Open Collection* → dossier `bruno/` → environnement **local**.
3. Lancer la collection entière (*Run*) : les 16 dossiers enchaînent tout le workflow et capturent automatiquement les jetons et les identifiants.

En ligne de commande :

```bash
npm install -g @usebruno/cli
cd bruno && bru run -r --env local
```

La collection est rejouable : un `runId` unique par exécution évite les doublons.

## 6. Structure

```
backend/
  app/
    main.py              application FastAPI, CORS, gestion des erreurs, /health
    core/                config, security (JWT, Argon2), deps (utilisateur courant, rôles),
                         access (périmètre par ressource), errors, enums, pagination, schemas
    db/                  session.py (moteur), models.py (17 tables de l'ERD)
    api/v1/router.py     agrège les routeurs des modules sous /api/v1
    modules/<module>/    router.py · schemas.py · service.py (+ ahp.py, synthesis.py, storage.py)
  tests/                 unit/, integration/, conftest.py, flow.py, schema_from_erd.sql
  bruno/                 collection Bruno (194 requêtes), environments/local.bru, fixtures/
  scripts/seed_dev.py    comptes de démonstration (dev uniquement)
```

## 7. Intégrer le schéma officiel du coéquipier

1. Comparer son DDL avec [tests/schema_from_erd.sql](tests/schema_from_erd.sql) et [app/db/models.py](app/db/models.py) : noms, types, nullabilité.
2. Remplacer `tests/schema_from_erd.sql` par son DDL.
3. Aligner les valeurs de statut de [app/core/enums.py](app/core/enums.py) sur ses contraintes `CHECK`.
4. Relancer `python -m pytest` et la collection Bruno.
