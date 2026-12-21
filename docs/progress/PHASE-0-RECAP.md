# Phase 0 — Exigences, architecture et documentation

| Élément | Valeur |
|---|---|
| Date de début | Antérieure au 2026-12-21 (pack initial : PRD v1.0, ERD V5) |
| Date de fin | — (en attente de validation) |
| Statut | 🟠 **En revue** — livrables produits, critères d'acceptation à valider par le binôme |
| Responsables | Binôme Backend (rédaction assistée par Claude Code) |
| Roadmap | [Phase 0](../ROADMAP.md#phase-0--exigences-architecture-et-documentation) |

## 1. Objectif de la phase

Établir une compréhension commune du besoin, un modèle de données relu, une architecture simple et des contrats d'API proposés, **avant** toute implémentation.

## 2. Concepts appris

| Concept | Explication | Exemple DOXA |
|---|---|---|
| PRD | Décrit **quoi** construire et **pourquoi**, sans dire comment | Les neuf étapes, les règles BR-01 à BR-25 |
| ERD | Schéma des tables, colonnes et relations | `APPLICATIONS` relie `CANDIDATES` et `JOB_POSTINGS` |
| Cardinalité | Combien d'éléments de chaque côté d'une relation | Une candidature a un ou plusieurs entretiens |
| Table d'association | Table qui représente une relation plusieurs-à-plusieurs | `INTERVIEW_EVALUATORS` |
| Machine à états | Liste des statuts et des passages autorisés | `submitted → needs_clarification → submitted` |
| Index unique partiel | Unicité limitée aux lignes qui remplissent une condition | Un seul créneau `selected` par entretien |
| Règle de service | Règle qui touche plusieurs tables, vérifiée par le code et testée | R8 : une candidature retenue appartient à l'offre de la décision |
| Monolithe modulaire | Une seule application, code rangé par domaine | `backend/app/modules/recruitment/` |
| Contrat d'API | Accord entre équipes sur routes, données et erreurs | `POST /interviews/{id}/select-slot` |
| ADR | Trace écrite d'une décision et de ses raisons | ADR-017 Arborescence simplifiée |
| Source de vérité unique | Chaque information n'est écrite qu'à un endroit ; ailleurs on fait un lien | Les statuts ne sont définis que dans l'ERD §6 |

## 3. Explications techniques

Quatre étapes de travail :

1. **Pack initial** (avant le 2026-12-21) : PRD v1.0, ERD V5, architecture, contrat API v0.1, roadmap, workflow Claude Code, modèle de récapitulatif.
2. **Session 1 (2026-12-21)** : revue complète ; ERD V6 (décisions avec plusieurs candidats retenus, compétences dès la demande, demandes de report unifiées, validation DRH des versions de fiche) ; création de `CLAUDE.md` et des ADR ; enrichissement des autres documents.
3. **Session 2 (2026-12-21) — nettoyage et simplification** :
   - Arborescence backend alignée sur la référence de l'équipe : modules renommés (`recruitment_requests` → `recruitment`, `job_offers` → `job_postings`), dossiers vides supprimés (`middleware/`, `integrations/`, `scripts/`), tests réorganisés en `unit/` et `integration/`.
   - Documentation consolidée : une source de vérité par sujet ; documents de premier niveau déplacés à la racine de `docs/` ; règles du workflow Claude Code fusionnées dans `CLAUDE.md`.
   - ERD V6.1 : complexité technique retirée sans perte de fonctionnalité (FK composites remplacées par des règles de service testées, colonnes inutiles retirées, verrouillage simplifié) ; valeurs non validées transformées en questions ouvertes. Détail : [ERD §1.2](../architecture/ERD.md#12-v6--v61--simplifications-2026-12-21).
4. **Session 3 (2026-12-21) — revue finale de la Phase 0** : améliorations validées par le binôme, appliquées sans nouvelle version du modèle ([ERD §1.3](../architecture/ERD.md#13-revue-finale-de-la-phase-0-2026-12-21)) :
   - plusieurs lieux par demande (`RECRUITMENT_REQUEST_LOCATIONS`), total des postes calculé ;
   - une seule version de fiche approuvée par offre ; les candidatures gardent leur version ;
   - conflits d'entretien vérifiés pour le candidat **et** les évaluateurs, avec un ordre de verrouillage fixe ;
   - tours d'approbation des décisions (une DRH + un manager auteur par tour ; une décision révisée est réapprouvée par les deux) ; pas de suppléants au MVP ;
   - grille d'évaluation préparée par le manager ; FR-REQ-03 en Must ;
   - un seul email au MVP (invitation) ; acceptation d'invitation dans `candidates`, `auth` limité à la connexion et aux JWT ;
   - frontière de transaction précisée (le service de premier niveau fait le commit).

## 4. Commandes exécutées

Aucune installation, aucune migration, aucun code applicatif.

```bash
# Inspection
git status --short -uall          # tout est non suivi, sauf README.md (seul fichier commité avec .gitattributes)
git log --oneline                 # un seul commit : "Initial commit"
find . -path ./.git -prune -o -print | sort    # inventaire
find . -path ./.git -prune -o -type f -size 0 -print   # fichiers vides : __init__.py, .gitkeep... et .gitignore
wc -c .gitignore .gitattributes   # .gitignore = 0 octet sur le disque

# Réorganisation (session 2)
mv docs/api/API-CONTRACT.md docs/API-CONTRACT.md
mv docs/roadmap/BACKEND-ROADMAP.md docs/ROADMAP.md
mv docs/decisions/ARCHITECTURE-DECISIONS.md docs/ARCHITECTURE-DECISIONS.md
mv backend/app/modules/recruitment_requests backend/app/modules/recruitment
mv backend/app/modules/job_offers backend/app/modules/job_postings
# + suppression des dossiers vides et des fichiers obsolètes (voir §5)

# Vérification des liens : script Python temporaire, hors dépôt
```

## 5. Fichiers créés, modifiés, déplacés ou supprimés

### Session 1

| Fichier | Action |
|---|---|
| `CLAUDE.md`, `docs/architecture/ERD.md`, `docs/decisions/ARCHITECTURE-DECISIONS.md`, `docs/progress/PHASE-0-RECAP.md`, `docs/README.md` | Créés |
| `PRD.md`, `README.md`, `docs/architecture/BACKEND-ARCHITECTURE.md`, `docs/api/API-CONTRACT.md`, `docs/roadmap/BACKEND-ROADMAP.md`, `docs/development/CLAUDE-CODE-WORKFLOW.md`, `docs/progress/PHASE-RECAP-TEMPLATE.md`, `docs/architecture/ERD-V5.md` | Modifiés |

### Session 2

| Fichier / dossier | Action | Raison |
|---|---|---|
| `docs/api/API-CONTRACT.md` → `docs/API-CONTRACT.md` | Déplacé + modifié | Emplacement canonique ; liens, modules, format d'erreur simplifié |
| `docs/roadmap/BACKEND-ROADMAP.md` → `docs/ROADMAP.md` | Déplacé + réécrit | Emplacement canonique ; chemins alignés sur la nouvelle arborescence |
| `docs/decisions/ARCHITECTURE-DECISIONS.md` → `docs/ARCHITECTURE-DECISIONS.md` | Déplacé + réécrit | Emplacement canonique ; ADR-011 acceptée, ADR-017 ajoutée |
| `backend/app/modules/recruitment_requests/` → `recruitment/` | Renommé | Nom de référence |
| `backend/app/modules/job_offers/` → `job_postings/` | Renommé | Cohérence avec l'ERD |
| `backend/tests/unit/.gitkeep` | Créé | Nouveau dossier de tests de référence |
| `CLAUDE.md` | Réécrit | Fusion des règles du workflow ; une source de vérité par sujet |
| `PRD.md` | Modifié (v1.2) | Liens ; objectif de performance non validé → Q24 |
| `docs/architecture/ERD.md` | Réécrit (V6.1) | Simplifications, historique V5 conservé |
| `docs/architecture/BACKEND-ARCHITECTURE.md` | Réécrit (v3.0) | Arborescence de référence, pas de middleware maison |
| `docs/README.md`, `README.md`, `docs/progress/PHASE-RECAP-TEMPLATE.md`, `docs/progress/PHASE-0-RECAP.md` | Modifiés | Liens et index |
| `docs/architecture/ERD-V5.md` | **Supprimé** | Remplacé par la V6 ; ses différences sont conservées dans l'ERD §1.1 |
| `docs/development/CLAUDE-CODE-WORKFLOW.md` | **Supprimé** | Règles fusionnées dans `CLAUDE.md` §6, §7, §9, §10 |
| `PACK-INSTRUCTIONS.md` | **Supprimé** | Instructions d'installation du pack, déjà exécutées |
| `requirements.txt` (racine) | **Supprimé** | Contenait une arborescence, pas des dépendances ; les dépendances iront dans `backend/requirements.txt` (Phase 1) |
| `docs/.gitkeep` | **Supprimé** | Placeholder inutile, `docs/` contient des fichiers |
| `backend/app/middleware/`, `backend/app/integrations/`, `backend/scripts/`, `backend/tests/api/`, `backend/tests/services/` | **Supprimés** | Dossiers vides (seulement `__init__.py` ou `.gitkeep` vides), hors arborescence de référence |
| `docs/api/`, `docs/roadmap/`, `docs/decisions/`, `docs/development/` | **Supprimés** | Dossiers vidés par les déplacements |

### Session 3

| Fichier | Action | Contenu |
|---|---|---|
| `PRD.md` | Modifié (v1.3) | Email limité à l'invitation (Q20 tranchée) ; grille par le manager ; FR-REQ-03 Must [CDC] ; plusieurs lieux ; conflits candidat + évaluateurs (BR-14) ; BR-26 à BR-28 ; AC-07, AC-08 précisés ; AC-13 à AC-16 |
| `docs/architecture/ERD.md` | Modifié | §1.3 ; `RECRUITMENT_REQUEST_LOCATIONS` ; politique des versions ; R5, R9, R10 précisées ; R13 à R15 ; `approval_round` ; §8.1 ordre de verrouillage ; Q13 mise à jour ; Q25 à Q28 |
| `docs/architecture/BACKEND-ARCHITECTURE.md` | Modifié | §3.1 `auth` / `candidates` ; §6.1 frontière de transaction ; email au MVP |
| `docs/API-CONTRACT.md` | Modifié (v0.4) | `locations` dans les demandes ; grille par le manager ; acceptation dans `candidates` ; raisons de conflit ; tours d'approbation ; exemples sans suppléants |
| `docs/ARCHITECTURE-DECISIONS.md` | Modifié | ADR-007, 008, 009, 015 |
| `docs/ROADMAP.md` | Modifié | Tâches et tests des phases 4 à 7 ; critère `.gitignore` coché |
| `CLAUDE.md` | Modifié | Règles de transaction ; rôles `auth` / `candidates` |
| `docs/README.md` | Modifié | Version du PRD |
| `docs/progress/PHASE-0-RECAP.md` | Modifié | Ce document |

Non modifiés : `.gitignore`, `.gitattributes`, `frontend/`, `agentic-ai/`.

## 6. Endpoints implémentés

Aucun. Endpoints **proposés** : [contrat API](../API-CONTRACT.md).

## 7. Tests et résultats

Pas de tests automatisés (aucun code). Vérifications documentaires :

| Vérification | Méthode | Résultat |
|---|---|---|
| Documents canoniques présents | `ls`, `find` | Les 11 documents canoniques demandés sont présents, et aucun autre fichier Markdown |
| Liens et ancres Markdown internes | Script Python temporaire (règles d'ancres de GitHub) | Après la session 3 : 134 liens internes, `errors: 0` |
| Références obsolètes (anciens chemins, `job_offers`, `request_id`…) | `grep` | Seules restent des mentions historiques volontaires (ERD §1, ADR-011/017, ce récapitulatif) |
| Syntaxe Mermaid (11 diagrammes : PRD 1, ERD 4, architecture 5, roadmap 1) | Relecture manuelle ; Mermaid CLI non installé (installation hors périmètre) | Aucune erreur repérée à la relecture ; non validée par un outil — à vérifier dans l'aperçu GitHub/VS Code |

## 8. Problèmes rencontrés

| Constat | Cause | Solution |
|---|---|---|
| `.gitignore` vide sur le disque (0 octet) en session 2 | Contenu non enregistré dans l'éditeur | Enregistré par l'utilisateur avant la session 3 ; `git check-ignore` confirme que `.env`, `.venv/` et `storage/` sont ignorés |
| Noms de tables V5 ≠ liste validée | Évolution des discussions | ERD V6 |
| Dossiers `job_offers` et `recruitment_requests` incohérents | Nommage initial | Renommés |
| `requirements.txt` racine contenant une arborescence | Placeholder | Supprimé |
| Complexité technique (FK composites, verrous consultatifs, colonnes inutiles) | Session 1 trop ambitieuse pour des développeurs qui apprennent | Simplifiée en V6.1, sans perte de fonctionnalité |
| Valeurs non validées présentées comme des règles (durées, échelle de notation…) | Session 1 | Transformées en questions ouvertes |
| Cahier des charges absent du dépôt | — | Classification CDC/équipe à vérifier (Q19) |

## 9. Décisions d'architecture

[ADR](../ARCHITECTURE-DECISIONS.md) : 001 à 013 et 016 acceptées ; 011 (renommage) effectuée ; 017 (arborescence) acceptée sauf deux points proposés ; 014 et 015 proposées.

## 10. Problèmes restants

- Questions métier : [ERD §9](../architecture/ERD.md#9-questions-métier-ouvertes) (Q1–Q18, Q22, Q23, Q25–Q28) et [PRD §14](../../PRD.md#14-hypothèses-et-questions-ouvertes) (Q19–Q21, Q24).
- Points Frontend/IA : [contrat API §8](../API-CONTRACT.md#8-points-à-valider-avec-le-frontend-et-lia) (A1–A10).
- Points 🟡 de l'ADR-017 : module `audit`, `core/exceptions.py`, `app/integrations/`.

## 11. Vérification des critères d'acceptation

| Critère | Statut | Preuve |
|---|---|---|
| PRD, ERD, architecture et décisions approuvés par le binôme | Non vérifiable par Claude Code | En attente de revue |
| Q1 tranchée | Non satisfait | Ouverte |
| Contrat API présenté au Frontend et à l'IA | Non satisfait | À planifier |
| Points 🟡 de l'ADR-017 tranchés | Non satisfait | Proposés |
| `.gitignore` enregistré | Satisfait | `git check-ignore -v backend/.env backend/.venv/x storage/x` : les trois chemins sont ignorés |

## 12. Phase suivante

Après validation : **Phase 1** — environnement virtuel, `backend/requirements.txt`, `GET /health`. Prérequis : Python 3.12+ chez les deux développeurs.

## 13. Validation

- [ ] Documents relus par le binôme
- [ ] Questions bloquantes tranchées
- [ ] Contrat API présenté au Frontend et à l'IA
- [ ] Tableau de bord de la roadmap mis à jour (✅ après validation)
- [ ] Commit autorisé par l'équipe
