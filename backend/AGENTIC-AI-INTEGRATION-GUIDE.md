# DOXA — Guide d'intégration de l'IA agentique

> **Public** : les 2 développeurs de l'équipe IA agentique (matching, RAG, assistant).
> **Statut** : les endpoints décrits ici existent et sont testés (pytest et Bruno), **sur une base de test locale**. Le branchement sur la base officielle reste à faire.
> **Principe non négociable** : le score IA est **indicatif**. Il ne présélectionne, ne rejette et n'embauche **jamais** personne. Ces actions restent humaines et passent par des endpoints distincts, réservés au recruteur, à la DRH et au manager.

Sommaire :

- A. [Architecture](#a-architecture)
- B. [Workflow de matching](#b-workflow-de-matching)
- C. [Contrats d'API](#c-contrats-dapi)
- D. [Frontières de responsabilité](#d-frontières-de-responsabilité)

---

## A. Architecture

```mermaid
flowchart LR
    subgraph Frontend
        UI[Interface recruteur / DRH / manager]
    end
    subgraph IA["Service IA (équipe IA)"]
        AG[Agent / orchestrateur]
        RAG[Extraction du texte des CV + index vectoriel]
        SC[Calcul du score]
    end
    subgraph Backend["API FastAPI (équipe backend)"]
        API["/api/v1"]
        FS[(Stockage des fichiers)]
    end
    DB[(PostgreSQL<br/>équipe BD)]

    UI -- JWT --> API
    UI -- "déclenche l'analyse (JWT de l'utilisateur)" --> AG
    AG -- "GET offres, critères, candidatures, documents (JWT)" --> API
    AG -- "GET /documents/{id}/download" --> API
    AG --> RAG --> SC
    SC -- "POST /applications/{id}/match-assessments" --> API
    API --> DB
    API --> FS
    AG -. "jamais d'accès direct" .-x DB
```

- Le **backend ne calcule aucun score**. Il **stocke** les résultats envoyés par l'IA, les **horodate**, **fige les critères** utilisés au moment du calcul, les **trace dans l'audit** (`match_assessment.created`) et les **restitue** (historique, classement, dernier score dans la candidature et dans la synthèse).
- L'IA est un **client de l'API** comme le frontend. Elle passe par HTTP et un JWT, jamais par PostgreSQL.
- Il n'y a **ni webhook ni file de messages** : l'IA interroge l'API (*polling*), ou bien elle est appelée par le frontend.

### A.1 Authentification de l'IA

L'API ne prévoit **aucun rôle « service » ou « IA »**. Les 7 rôles sont ceux de l'ERD, et aucun n'a été inventé. Deux options sont possibles :

| Option | Fonctionnement | Avantages et inconvénients |
|---|---|---|
| **1. Jeton de l'utilisateur (recommandé)** | Le frontend transmet à l'IA le JWT du recruteur connecté ; l'IA appelle l'API avec ce jeton. | Conforme au CDC (l'assistant agit **pour** un utilisateur) ; audit au nom de la personne ; périmètre respecté. Inconvénient : le jeton expire au bout de 60 minutes, ce qui empêche les traitements longs en arrière-plan. |
| 2. Compte RECRUITER dédié | La DRH crée un compte `RECRUITER` (par exemple `assistant-ia@…`) ; l'IA se connecte avec ses identifiants, stockés dans une variable d'environnement. | Permet les traitements en arrière-plan. Inconvénient : l'audit attribue les scores à ce compte, et ce compte voit toutes les candidatures. **À valider avec la DRH et l'équipe.** |

Seul le rôle **`RECRUITER`** peut **enregistrer** un score. **Lire** l'historique et le classement est ouvert à `HR`, `RECRUITER` et `MANAGER` (dans son périmètre).

---

## B. Workflow de matching

```mermaid
sequenceDiagram
    autonumber
    participant R as Recruteur (UI)
    participant IA as Service IA
    participant API as API DOXA
    R->>IA: « Analyser les candidatures de l'offre X » (+ JWT)
    IA->>API: GET /job-postings/{X}  (critères, poids AHP, locked)
    IA->>API: GET /applications?job_posting_id={X}&status=RECEIVED
    loop pour chaque candidature
        IA->>API: GET /documents?application_id={id}&document_type=CV
        IA->>API: GET /documents/{doc}/download
        IA->>IA: extraction du texte, RAG, score 0–100 + justification
        IA->>API: POST /applications/{id}/match-assessments
        API-->>IA: 201 (critères figés, horodatage)
    end
    R->>API: GET /job-postings/{X}/match-ranking
    API-->>R: classement + advisory_notice
    R->>API: POST /applications/{id}/screen (décision HUMAINE, motif obligatoire)
```

Étapes et règles :

1. **Lire l'offre** (`GET /job-postings/{id}`) : `criteria[]` (valeur, synonymes, obligatoire ou non, `weight`, `minimum_level`, `min_score`), `ahp` (matrice, CR) et `locked`. Une offre ne peut être publiée (et donc recevoir des candidatures) qu'**après la validation des poids par la DRH** (`weights_validated_at` non nul) : les poids lus par l'IA sont donc toujours validés.
2. **Lister les candidatures** (`GET /applications?job_posting_id=…`). Le filtre `status=RECEIVED` donne les candidatures à présélectionner. `cv_id` indique le CV choisi par le recruteur.
3. **Récupérer les documents** : `GET /documents?application_id=…` ou `?candidate_id=…`, puis `GET /documents/{id}/download` pour le fichier binaire (PDF, DOC, DOCX, ODT, TXT, PNG ou JPG, 10 Mo maximum).
4. **Calculer** (côté IA, voir D) : extraction du texte, OCR si nécessaire, découpage, index, correspondance avec les critères.
5. **Enregistrer** (`POST /applications/{id}/match-assessments`). Chaque appel crée une **nouvelle ligne** : l'historique est conservé et rien n'est écrasé. Le « dernier score » est celui dont le `created_at` est le plus récent.
6. **Restituer** : le classement (`/match-ranking`) prend le **dernier score de chaque candidature**. `GET /applications/{id}` expose `latest_match_score` et `latest_match_at`, et la synthèse (`/synthesis`) expose `latest_match_score` avec un `ai_notice`.
7. **Décider** : uniquement par des humains, via `/screen` (recruteur), `/decisions` (DRH) et `/approve` (manager). **Aucun de ces endpoints ne lit le score IA.**

Refus possibles :

- candidature dans un statut final (`HIRED`, `NOT_SELECTED`, `REJECTED`, `WITHDRAWN`) : **409 `INVALID_STATE`** ;
- candidature hors du périmètre de l'utilisateur : **404**.

---

## C. Contrats d'API

URL de base : `http://localhost:8000/api/v1`. En-tête obligatoire : `Authorization: Bearer <JWT>`. Le format des erreurs est décrit dans [FRONTEND-INTEGRATION-GUIDE.md §A.4](FRONTEND-INTEGRATION-GUIDE.md#a4-format-des-erreurs).

### C.1 Ce que l'IA lit

| Méthode et URL | Rôle(s) | Utilité pour l'IA |
|---|---|---|
| `POST /auth/login` | — | Obtenir un JWT (option 2 seulement) |
| `GET /job-postings?status=PUBLISHED` | HR, RECRUITER, INTERNAL_EVALUATOR | Offres à traiter |
| `GET /job-postings/{id}` | idem (périmètre) | Offre, `criteria[]`, `ahp`, `locked` |
| `GET /job-postings/{id}/criteria` | idem | Critères seuls |
| `GET /recruitment-requests/{id}` | MANAGER, HR, RECRUITER (demande approuvée) | Contexte : missions, compétences (`skills[]` avec `needed_day_one`, `learnable_after_hiring`…) |
| `GET /applications?job_posting_id=&status=` | HR, RECRUITER (toutes) | Candidatures d'une offre |
| `GET /applications/{id}` | idem | `cv_id`, statut, `latest_match_score` |
| `GET /candidates/{id}` | HR, RECRUITER | Identité du candidat (prénom, nom, email, téléphone) |
| `GET /documents?application_id=&candidate_id=&document_type=` | HR, RECRUITER (tous) | Liste des documents. Le paramètre `search` filtre **le nom du fichier seulement**, pas son contenu. |
| `GET /documents/{id}/download` | idem | Fichier binaire (en-tête `Content-Disposition` avec le nom d'origine) |

### C.2 Ce que l'IA écrit : un résultat de matching

`POST /applications/{application_id}/match-assessments`. **Rôle : RECRUITER.**

Corps de la requête (les champs en trop sont refusés avec une erreur 422) :

| Champ | Type | Obligatoire | Règle |
|---|---|---|---|
| `score` | nombre | oui | Entre 0 et 100, décimales acceptées. **L'échelle est à confirmer avec l'équipe IA.** |
| `scoring_version` | texte (≤ 255) | oui | Version du modèle ou de l'algorithme, par exemple `"rag-v1"`. Indispensable pour comparer les scores dans le temps. |
| `explanation` | objet **ou** liste | non | Structure libre : c'est **l'équipe IA qui choisit le format**. Proposition ci-dessous. |
| `criteria_snapshot` | liste d'objets | non | **Si absent**, le backend fige lui-même les critères actuels de l'offre (recommandé). |

Exemple réel (capturé sur l'API) :

```json
{
  "score": 82.5,
  "scoring_version": "rag-v1",
  "explanation": {
    "summary": "3 ans de relation client, anglais courant",
    "criteria": [
      {"criterion_id": "bffc7e85-b93d-4f09-a46d-14b4bffb10f6", "matched": true,
       "evidence": "« Chargée de clientèle bilingue chez ... »"}
    ]
  }
}
```

Réponse `201` (extrait) :

```json
{
  "id": "58f46310-53bd-4781-b454-1d78f13d0506",
  "application_id": "28254a1e-b920-484b-a8bb-9f3e18e8edfe",
  "score": 82.5,
  "scoring_version": "rag-v1",
  "criteria_snapshot": [
    {"criterion_id": "bffc7e85-b93d-4f09-a46d-14b4bffb10f6", "value": "Anglais", "category": "TECHNICAL",
     "synonyms": [], "is_mandatory": true, "weight": 0.333334, "minimum_level": null, "min_score": 3},
    {"criterion_id": "74ad28da-8692-4ede-8707-efccd48a2bac", "value": "Relation client", "category": "BEHAVIORAL",
     "synonyms": [], "is_mandatory": true, "weight": 0.333333, "minimum_level": null, "min_score": null}
  ],
  "explanation": { "summary": "3 ans de relation client, anglais courant", "criteria": [ … ] },
  "created_at": "2026-12-21T15:33:33.781915+01:00"
}
```

Erreurs réelles :

- `422` : `{"error":{"code":"VALIDATION_ERROR","message":"Données invalides","details":[{"loc":["body","score"],"msg":"Input should be less than or equal to 100",…},{"loc":["body","scoring_version"],"msg":"Field required",…}]}}` ;
- `403` (appel avec un jeton DRH) : `{"error":{"code":"FORBIDDEN","message":"Action réservée aux rôles : RECRUITER"}}` ;
- `409` : candidature dans un statut final ;
- `404` : candidature inconnue ou hors périmètre.

**Format d'`explanation` proposé** (à valider par l'équipe IA ; le backend ne l'impose pas) :

```json
{
  "summary": "texte court lisible par un humain",
  "criteria": [
    {"criterion_id": "<uuid>", "matched": true, "confidence": 0.8,
     "evidence": "passage cité du CV", "document_id": "<uuid>"}
  ],
  "warnings": ["CV scanné : texte extrait par OCR"]
}
```

Le frontend affichera `summary`, et `evidence` pour chaque critère. Utiliser les `criterion_id` de l'offre permet de relier la justification aux critères figés.

### C.3 Ce que l'IA (ou l'UI) peut relire

| Méthode et URL | Rôle(s) | Réponse |
|---|---|---|
| `GET /applications/{id}/match-assessments` | HR, RECRUITER, MANAGER (périmètre) | Liste de tous les scores, du plus récent au plus ancien |
| `GET /job-postings/{id}/match-ranking` | HR, RECRUITER, MANAGER (périmètre) | `{job_posting_id, advisory_notice, items:[{application_id, candidate_id, candidate_name, status, score, scoring_version, assessed_at}]}` : toutes les candidatures de l'offre avec leur dernier score, triées par score décroissant ; celles sans score ont `score: null` et apparaissent en dernier |

---

## D. Frontières de responsabilité

### D.1 Qui fait quoi

| Sujet | Backend (API) | IA agentique |
|---|---|---|
| Accès à PostgreSQL | ✔ Exclusif | ✘ **Jamais d'accès direct** : uniquement via l'API |
| Stockage des fichiers (CV, lettres) | ✔ Dépôt, contrôle d'extension et de taille, téléchargement sécurisé | Lecture via `/download` seulement |
| **Extraction du texte des CV, OCR** | ✘ Non implémentée | ✔ **Responsabilité de l'IA** |
| **Recherche dans le contenu des documents** (sémantique, plein texte, RAG) | ✘ **Non implémentée** : `GET /documents?search=` ne filtre que le **nom du fichier** | ✔ **Déléguée à l'équipe IA** (index vectoriel, embeddings) |
| Calcul du score de matching | ✘ | ✔ |
| Stockage et historique des scores, critères figés, audit | ✔ | — |
| Critères et poids (AHP) | ✔ Saisis par des humains, calcul AHP et CR par le backend | Lecture seule |
| Présélection, rejet, décision, embauche | ✔ Endpoints **humains** uniquement | ✘ **Jamais**, même sur un score très haut ou très bas |
| Message d'avertissement | ✔ `advisory_notice` et `ai_notice` renvoyés par l'API | À afficher tel quel dans toute interface IA |

### D.2 Règles impératives pour l'équipe IA

1. **Jamais** de connexion à PostgreSQL, même en lecture : le schéma n'est pas encore stable (voir [DATABASE-INTEGRATION-GUIDE.md](DATABASE-INTEGRATION-GUIDE.md)) et les règles de périmètre vivent dans l'API.
2. **Jamais** d'appel automatique à `/screen`, `/decisions`, `/no-hire-decisions` ou `/approve`. Un agent peut **proposer** une action à l'utilisateur, mais c'est l'humain qui clique.
3. Toujours renseigner `scoring_version`, et une `explanation` compréhensible par un humain.
4. Ne pas stocker de copie durable des CV hors de l'infrastructure prévue (données personnelles), et ne mettre aucun jeton ni identifiant dans le code : variables d'environnement uniquement.
5. En cas de 401 (jeton expiré au bout de 60 minutes), arrêter le traitement et redemander un jeton ; ne pas réessayer en boucle.

### D.3 Ce qui n'est pas couvert (à savoir avant de concevoir l'agent)

| Besoin (exemple d'orchestration du CDC) | État |
|---|---|
| Choisir des évaluateurs selon leurs **compétences** | ✘ Aucune table de compétences des évaluateurs dans l'ERD |
| Proposer des créneaux selon les **disponibilités** | ✘ Pas de table de disponibilités ni de créneaux ; un seul `scheduled_at` par entretien |
| Être **notifié** d'une nouvelle candidature | ✘ Pas de webhook : il faut interroger `GET /applications?status=RECEIVED` |
| Compte de service « IA » | ✘ Pas de rôle dédié (voir A.1) |
| Lister les évaluateurs opérationnels | ✔ `GET /users?role=OPERATIONAL_EVALUATOR` (rôles HR, RECRUITER, INTERNAL_EVALUATOR) |

### D.4 Questions à trancher avec l'équipe IA

1. Quelle échelle pour le score : 0–100 (actuel) ou 0–1 ?
2. Quel format définitif pour `explanation` ?
3. Option 1 (jeton de l'utilisateur) ou option 2 (compte RECRUITER dédié) ?
4. Calcul à la demande (déclenché par un bouton) ou par lots (*polling*) ?
5. L'IA doit-elle utiliser les poids AHP dans son score, ou seulement les critères (le backend pondère déjà les notes humaines dans la synthèse) ?
