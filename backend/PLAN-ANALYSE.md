# DOXA Backend — Analyse des sources et plan d'implémentation

> Milestones 1 à 3 : analyse, règles métier, plan, questions ouvertes.
> Les questions bloquantes du §5 ont été tranchées le 2026-12-21 (voir §6). L'implémentation est décrite dans IMPLEMENTATION-REPORT.md.

## 1. Sources lues

| Source | Contenu utile |
|---|---|
| Cahier des charges TC XIII (12 p.) | 9 étapes du processus, 6 acteurs, attentes Backend (p.10) |
| Annexe TC XIII (7 p.) | 5 témoignages : problèmes à résoudre |
| ERD « Updated (with AHP) » | 17 tables, contraintes, règles AHP, workflow |
| `~/Desktop/TC 13/TC 13/docs/architecture/ERD.md` | Ancienne proposition (Phase 0) : **non utilisée comme source de vérité** |

État constaté :
- Le dossier `backend/` était vide.
- PostgreSQL local actif, mais il ne contient que la base `postgres` : **aucune base DOXA, aucun DDL, aucune migration, aucun modèle SQLModel du coéquipier**.

## 2. Conflits entre documents

| # | Conflit | Conséquence | Résolution proposée |
|---|---|---|---|
| C1 | Le prompt annonce 16 tables, l'ERD en contient 17 (`criterion_scores` ajoutée) | Une table de plus à mapper | Suivre l'ERD à 17 tables (le document le plus récent) |
| C2 | Le CDC prévoit 6 espaces (manager, DRH, recruteur, évaluateur interne, évaluateur opérationnel, candidat) ; l'ERD ajoute le rôle `EMPLOYEE` | Rôle sans espace dédié | `EMPLOYEE` = rôle attribué à l'embauche ; aucun droit métier dans le recrutement |
| C3 | CDC étape 4 : « la DRH valide la stratégie de recherche ». L'ERD n'a pas de table de stratégie, seulement `job_postings.distribution_channels` et `approved_by` | Pas de validation séparée profil / stratégie | La validation de l'offre par la DRH (`approved_by`) couvre l'offre et ses canaux |
| C4 | CDC étape 7 : « le candidat confirme le créneau ou demande une autre date ». L'ERD reporte les tables de créneaux | Pas de stockage des créneaux alternatifs | Gérer la confirmation via `interviews.status` ; la date souhaitée va dans `notes` |
| C5 | CDC : « Les CV sont déjà disponibles » et la collecte est hors périmètre, mais l'ERD a des comptes candidats | Faut-il un endpoint de candidature côté candidat ? | Candidat = lecture seule (ses candidatures, ses entretiens, confirmation de créneau). Les candidatures sont saisies par le recruteur |
| C6 | `job_postings.version` sans table d'historique (reportée) | Pas d'historique complet de la fiche de poste | `version` est incrémentée à chaque modification. Critères, poids et seuils sont verrouillés après le premier score (règle ERD §4) |
| C7 | `employees.user_id` est obligatoire et unique, mais un candidat n'a pas toujours de compte | Comment créer l'employé ? | Voir question Q3 |

## 3. Règles métier extraites (implémentées dans les services)

**Demandes (étapes 1-2)**
- R1. Seul un `MANAGER` crée et modifie ses demandes, avec leurs `job_skills`.
- R2. Seule la DRH (`HR`) approuve, refuse ou demande des précisions. `decided_by` et `decision_date` sont enregistrés. Un commentaire (`hr_comment`) est obligatoire pour un refus ou une demande de précisions.
- R3. « Demander des précisions » n'est pas un refus. Le manager complète sa demande et la resoumet.

**Offres et critères (étapes 3-4)**
- R4. Une offre n'est créée (par `RECRUITER`) que depuis une demande approuvée.
- R5. Le recruteur transforme les `job_skills` en `job_criteria` (`requirement_id`).
- R6. Le manager demandeur saisit la matrice AHP. Le système calcule les poids (vecteur propre principal) et le CR. Les poids sont écrits dans `job_criteria.weight` (somme = 1).
- R7. La DRH valide les poids uniquement si CR ≤ 0,10 (`weights_validated_by`, `weights_validated_at`).
- R8. Critères, poids et seuils sont verrouillés dès le premier `criterion_score`.
- R9. `min_score` est compris entre 1 et 5 ; poids entre 0 et 1.

**Candidatures et matching (étapes 5-6)**
- R10. Contrainte unique `(candidate_id, job_posting_id)`. `cv_id` doit être un document de type CV appartenant au même candidat.
- R11. Les résultats de matching sont historisés (jamais écrasés). Le score n'a **aucun effet** sur un statut ou une décision.
- R12. Le recruteur présélectionne la candidature ou l'écarte. Le motif est obligatoire (CDC étape 6) et tracé dans l'audit, car `applications` n'a pas de colonne motif.

**Entretiens et évaluations (étapes 7-8)**
- R13. `INTERNAL_EVALUATOR` planifie les entretiens et affecte les évaluateurs opérationnels (`interview_evaluators`).
- R14. Seuls les évaluateurs affectés et le manager demandeur notent les critères (score de 1 à 5). Contrainte unique `(application, criterion, author)`. Le critère doit appartenir à l'offre de la candidature.
- R15. Un évaluateur ne soumet qu'une seule évaluation par entretien, et seulement pour un entretien auquel il est affecté.
- R16. Synthèse calculée : score pondéré évaluateurs (moyenne par critère) et score pondéré manager, affichés séparément. Un critère est à vérifier si l'écart est ≥ 2 ou si les scores tombent de part et d'autre de `min_score`. Tri : critères obligatoires d'abord, puis par poids décroissant.

**Décision (étape 9)**
- R17. La DRH enregistre la décision (`decided_by`). Le manager demandeur l'approuve (`manager_approved_by`). Elle n'est finale qu'avec les deux.
- R18. La décision « ne retenir personne » est enregistrée sur chaque candidature.
- R19. L'embauche finalisée crée le profil `employees` dans la même transaction.
- R20. Toutes les actions importantes écrivent une ligne `audit_logs` dans la même transaction.

**Sécurité (annexe, entretien 4)**
- R21. Accès aux CV et documents limité au périmètre : un évaluateur ne voit que les candidatures de ses entretiens, un manager celles de ses demandes, un candidat les siennes.

## 4. Architecture et plan

```
backend/app/
  core/       config, security (JWT, Argon2), deps (current_user, require_roles), errors, enums
  db/         session, models.py (17 tables SQLModel, mapping de l'ERD, sans create_all)
  api/v1/     router.py (agrège les modules)
  modules/<module>/  router.py · schemas.py · service.py
tests/ unit/ integration/     bruno/     README.md  API.md  IMPLEMENTATION-REPORT.md
```

Stack : FastAPI, SQLModel (SQLAlchemy 2), psycopg 3, PyJWT, argon2-cffi, pytest, httpx.
Le prompt demande Python : la machine a Python 3.14. Je fixerai des versions compatibles.

Étapes : core et modèles → auth/users/structures → demandes/skills → offres/critères/AHP → candidats/candidatures/documents/matching → entretiens/évaluations/scores/synthèse → décisions/employés → audit → Bruno → tests → rapport.

## 5. Questions ouvertes

Les questions bloquantes Q1 à Q4 sont posées à l'utilisateur. Les autres ont une valeur par défaut, documentée ci-dessous.

- **Q1 (bloquante)** — Base de données : aucun DDL du coéquipier n'est disponible. Comment tester l'intégration ?
- **Q2 (bloquante)** — Valeurs des enums : l'ERD ne fixe que `role`, `family` et `category`. Toutes les autres colonnes `status`, `decision`, `recommendation`, `urgency`, `contract_type`, `document_type`, `employment_status`, etc. sont inconnues.
- **Q3 (bloquante)** — Embauche : comment obtenir le `users.id` exigé par `employees.user_id` ?
- **Q4** — Matching IA : le backend calcule-t-il un score, ou se contente-t-il de stocker ceux de l'équipe IA ?
- Q5 (défaut) — Stockage des documents : système de fichiers local (`STORAGE_DIR`), `storage_key` = chemin relatif.
- Q6 (défaut) — Format de `ahp_matrix` : `{"criteria_ids": [...], "matrix": [[...]]}` (matrice réciproque n×n, échelle de Saaty 1/9 à 9).
- Q7 (défaut) — Création de comptes : la DRH crée les comptes (`POST /users`). Pas d'inscription publique.

## 6. Décisions prises (2026-12-21)

| Question | Décision |
|---|---|
| Q1 Base de test | Base locale isolée `doxa_test`, schéma `tests/schema_from_erd.sql` dérivé de l'ERD, **réservé aux tests** et à remplacer par le DDL officiel |
| Q2 Enums | Proposition du backend en MAJUSCULES, centralisée dans `app/core/enums.py`, **à confirmer** avec le coéquipier BD |
| Q3 Embauche | Le compte du candidat passe de CANDIDATE à EMPLOYEE ; sans compte, création d'un compte EMPLOYEE désactivé, que la DRH activera |
| Q4 Matching | Stockage seul : l'équipe IA envoie ses scores (POST), le backend les historise et les restitue sans rien calculer |
| Q5-Q7 | Valeurs par défaut retenues telles que décrites au §5 |
| ERD du 21/12 (lien compte ↔ candidat) | Le nouvel ERD supprime `candidates.user_id` et remplace `employees.user_id` par `employees.candidate_id`. Un compte CANDIDATE ou EMPLOYEE est rattaché aux fiches candidat **de même email** (insensible à la casse) ; l'email d'une fiche ayant un compte devient non modifiable (409 `CANDIDATE_HAS_ACCOUNT`) |
| ERD du 21/12 (documents) | Nouvelles colonnes `storage_provider` (`local`), `storage_bucket` (NULL en local), `mime_type` (déduit de l'extension côté serveur), `file_size` (octets) |
