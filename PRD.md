# PRD — DOXA Recruitment Management Platform (TC-13)

| Élément | Valeur |
|---|---|
| Version | **1.4-draft** (aucune exigence de la v1.0 retirée — voir [§16](#16-historique-des-versions)) |
| Statut | Document produit de référence — **à valider par l'équipe complète** (Backend, Frontend, Agentic AI, UI/UX) |
| Source principale | Cahier des charges Training Camp XIII et son annexe de témoignages (document non présent dans le dépôt) |
| Projet | Plateforme interne de gestion du processus de recrutement de DOXA |
| Documents liés | [ERD](docs/architecture/ERD.md) · [Architecture backend](docs/architecture/BACKEND-ARCHITECTURE.md) · [Contrat API](docs/API-CONTRACT.md) · [Décisions](docs/ARCHITECTURE-DECISIONS.md) · [Roadmap](docs/ROADMAP.md) · [CLAUDE.md](CLAUDE.md) |

**Légende** : ✅ confirmé · 🟡 proposé, à valider · ❓ question ouverte · **[CDC]** exigence issue du cahier des charges · **[ÉQUIPE]** ajout décidé par l'équipe.

---

## 1. Vision du produit

DOXA veut digitaliser et fiabiliser son processus de recrutement, depuis l'expression d'un besoin par un manager jusqu'à la décision finale de la DRH et du manager.

La plateforme centralise les informations, clarifie les responsabilités de chacun, sécurise les dossiers des candidats, facilite la coordination des entretiens et conserve l'historique des actions et des décisions.

Le Backend est la **source de vérité** : il applique les règles métier, contrôle les permissions, enregistre les données et expose les API consommées par le Frontend et l'assistant IA.

## 2. Problèmes à résoudre

- Les demandes, CV, annonces, évaluations et décisions sont dispersés dans différents fichiers et outils.
- Les managers ne savent pas toujours si leur demande est en attente, retournée pour précision ou refusée.
- Les recruteurs ont du mal à suivre plusieurs recrutements et à justifier la présélection.
- Les critères et les observations des évaluateurs ne sont pas toujours comparables.
- Les entretiens sont perturbés par les indisponibilités ou les changements de créneaux.
- Les candidats manquent de visibilité sur leurs candidatures et les détails des entretiens.
- Les accès aux informations confidentielles des candidats doivent être contrôlés.
- L'entreprise doit pouvoir reconstituer le déroulement d'un recrutement plusieurs mois après.

## 3. Objectifs

1. Couvrir les **neuf étapes** du processus de recrutement.
2. Fournir un espace et des actions adaptés à chaque rôle.
3. Centraliser demandes, offres, candidatures, documents, entretiens, évaluations et décisions.
4. Enregistrer l'auteur, la date et le motif des actions métier importantes.
5. Protéger les comptes et les documents par authentification et autorisation.
6. Simplifier la planification des entretiens à partir des disponibilités des évaluateurs.
7. Donner au candidat un espace de suivi après invitation et activation de son compte.
8. Fournir des API stables au Frontend et à l'assistant IA.

### Indicateurs de réussite (🟡 proposés)

| Indicateur | Cible MVP |
|---|---|
| Scénario complet (besoin → décision) réalisable dans la plateforme sans outil externe | 100 % |
| Double réservation d'un évaluateur ou d'un candidat | 0 (testé) |
| Accès d'un utilisateur à une ressource non autorisée | 0 (tests négatifs) |
| Actions métier clés tracées dans l'audit | 100 % de la liste FR-AUD-01 |

## 4. Parties prenantes

| Partie prenante | Intérêt | Implication |
|---|---|---|
| DOXA — Direction des Ressources Humaines | Processus maîtrisé, décisions traçables | Valide les règles métier |
| DOXA — Managers / responsables de structure | Obtenir rapidement les bons profils | Utilisateurs principaux (étapes 1, 9) |
| Recruteurs internes | Outil de suivi et de présélection | Utilisateurs quotidiens |
| Coordinateurs et évaluateurs | Organisation simple des entretiens | Utilisateurs (étapes 7–8) |
| Candidats | Visibilité et simplicité | Utilisateurs externes invités |
| Organisateurs / jury du Training Camp XIII | Respect du cahier des charges, qualité | Évaluent la livraison |
| Équipe Backend (2 développeurs) | API, données, sécurité | Rédige ce document |
| Équipe Frontend | Contrats API, écrans | Consomme l'API |
| Équipe Agentic AI | Endpoints, documents, permissions | Consomme l'API |
| Équipe UI/UX | Parcours utilisateurs | Conçoit les écrans |

## 5. Rôles utilisateurs

| Rôle (code) | Libellé | Responsabilités principales |
|---|---|---|
| `MANAGER` | Manager / responsable de structure | Créer les demandes, répondre aux demandes de précision, **préparer la grille d'évaluation**, consulter les candidats de ses demandes (étendue : ❓ Q16), approuver la décision finale |
| `HR` | DRH | Examiner les demandes, demander des précisions, autoriser/refuser, valider profil et stratégie, approuver la décision finale |
| `RECRUITER` | Recruteur interne | Préparer la fiche de poste et la stratégie, gérer les dossiers, présélectionner, inviter, produire la synthèse et proposer la décision |
| `EVALUATION_COORDINATOR` | Évaluateur interne / coordinateur | Organiser les évaluations, créer les entretiens, affecter les évaluateurs, traiter les demandes de report |
| `EVALUATOR` | Évaluateur opérationnel | Déclarer ses disponibilités, conduire les entretiens, remplir les grilles d'évaluation |
| `CANDIDATE` | Candidat | Après invitation : activer son compte, consulter ses candidatures, choisir un créneau, demander un report |

- Les rôles sont attribués via RBAC. ✅ **Un utilisateur a exactement un rôle** (décision du binôme Backend du 2026-12-22, [ADR-018](docs/ARCHITECTURE-DECISIONS.md#adr-018--un-seul-rôle-par-utilisateur)) ; une personne qui exerce deux fonctions dispose de deux comptes.
- Les permissions sont vérifiées **sur chaque ressource**, pas seulement sur le nom du rôle (ex. un manager ne voit que ses demandes).
- ❓ Q1 : qui crée les comptes internes (rôle `ADMIN` technique ou DRH) ?

Matrice détaillée : [Contrat API §4](docs/API-CONTRACT.md#4-rôles-et-permissions).

## 6. Les neuf étapes du processus

```mermaid
flowchart TD
    E1["1. Expression du besoin<br/>Manager"] --> E2{"2. Examen DRH"}
    E2 -- précisions --> E1
    E2 -- refus --> X1([Fin : demande refusée])
    E2 -- approbation --> E3["3. Définition du profil<br/>Recruteur, validation DRH"]
    E3 --> E4["4. Stratégie de recherche<br/>Recruteur, validation DRH"]
    E4 --> E5["5. Réception des candidatures<br/>CV préchargés associés à l'offre"]
    E5 --> E6["6. Présélection justifiée<br/>Recruteur + invitation candidat"]
    E6 --> E7["7. Organisation des entretiens<br/>Coordinateur, évaluateurs, candidat"]
    E7 --> E8["8. Évaluations structurées<br/>Grille du manager, évaluateurs"]
    E8 --> E9{"9. Synthèse et décision finale<br/>Recruteur, approbation DRH + Manager"}
    E9 -- candidats retenus --> X2([Fin : recrutement conclu])
    E9 -- aucun candidat retenu --> X3([Fin : aucun candidat retenu])
```

| # | Étape | Acteur principal | Résultat | Exigences |
|---|---|---|---|---|
| 1 | Expression du besoin | Manager | Demande soumise | FR-REQ |
| 2 | Examen et autorisation | DRH | Demande approuvée, refusée ou retournée pour précision | FR-REV |
| 3 | Définition du profil | Recruteur → DRH | Fiche de poste versionnée et validée | FR-JOB |
| 4 | Stratégie de recherche | Recruteur → DRH | Stratégie et canaux validés | FR-STR |
| 5 | Réception des candidatures | Recruteur | Candidatures préchargées associées à l'offre | FR-APP, FR-DOC |
| 6 | Présélection | Recruteur | Candidatures présélectionnées ou écartées avec motif ; invitations | FR-SCR, FR-INV |
| 7 | Organisation des entretiens | Coordinateur, évaluateurs, candidat | Entretiens planifiés sans conflit | FR-AVL, FR-ITV |
| 8 | Évaluation | Manager (grille), évaluateurs | Grille préparée ; évaluations remplies par critère | FR-EVA |
| 9 | Synthèse et décision | Recruteur → DRH + Manager | Décision finalisée (candidats retenus ou aucun) | FR-DEC |

## 7. Exigences fonctionnelles

Chaque exigence a un identifiant stable, utilisé par la roadmap et les tests. **Priorité** : M = Must (MVP), S = Should, C = Could.

### 7.1 Authentification et comptes (transverse)

| ID | Exigence | Prio | Origine |
|---|---|---|---|
| FR-AUTH-01 | Un utilisateur interne se connecte par email et mot de passe et obtient un jeton d'accès | M | [CDC] |
| FR-AUTH-02 | Un utilisateur consulte son profil et ses rôles (`/auth/me`) | M | [ÉQUIPE] |
| FR-AUTH-03 | Un compte désactivé ne peut plus se connecter | M | [ÉQUIPE] |
| FR-AUTH-04 | Les comptes internes et leurs rôles sont gérés par un acteur autorisé (❓ Q1) | M | [ÉQUIPE] |

### 7.2 Étape 1 — Demande de recrutement

| ID | Exigence | Prio | Origine |
|---|---|---|---|
| FR-REQ-01 | Le manager crée une demande : titre, département, un ou plusieurs lieux avec le nombre de postes par lieu (ex. Oran : 2, Tlemcen : 1), motif, missions, compétences attendues | M | [CDC] |
| FR-REQ-02 | La demande peut être enregistrée en brouillon, modifiée, puis soumise à la DRH | M | [CDC] |
| FR-REQ-03 | Chaque compétence attendue est qualifiée (indispensable, acquérable après recrutement, souhaitable) | M | [CDC] |
| FR-REQ-04 | Le manager suit l'état de ses demandes | M | [CDC] |
| FR-REQ-05 | Le manager peut annuler une demande en brouillon ou en attente de précision | S | [ÉQUIPE] |

### 7.3 Étape 2 — Examen DRH

| ID | Exigence | Prio | Origine |
|---|---|---|---|
| FR-REV-01 | La DRH consulte les demandes soumises | M | [CDC] |
| FR-REV-02 | La DRH peut demander des précisions (commentaire obligatoire) ; `needs_clarification` est distinct de `rejected` | M | [CDC] |
| FR-REV-03 | Le manager répond et resoumet ; l'échange est conservé | M | [CDC] |
| FR-REV-04 | La DRH approuve ou refuse (motif obligatoire pour un refus) | M | [CDC] |
| FR-REV-05 | L'historique des revues est consultable | M | [ÉQUIPE] |

### 7.4 Étape 3 — Profil et fiche de poste

| ID | Exigence | Prio | Origine |
|---|---|---|---|
| FR-JOB-01 | Après approbation, le recruteur crée l'offre et rédige la fiche de poste | M | [CDC] |
| FR-JOB-02 | Le profil distingue compétences indispensables, acquérables après recrutement et souhaitables | M | [CDC] |
| FR-JOB-03 | La DRH valide la fiche de poste ou demande des modifications | M | [CDC] |
| FR-JOB-04 | Les versions de la fiche sont conservées ; une version validée n'est plus modifiable ; chaque candidature et évaluation référence une version précise | M | [ÉQUIPE] |

### 7.5 Étape 4 — Stratégie de recherche

| ID | Exigence | Prio | Origine |
|---|---|---|---|
| FR-STR-01 | Le recruteur propose une stratégie de recherche et ses canaux | M | [CDC] |
| FR-STR-02 | La DRH valide, demande une révision ou refuse la stratégie | M | [CDC] |
| FR-STR-03 | Une seule stratégie approuvée est active par offre ; les précédentes restent historisées | S | [ÉQUIPE] |

### 7.6 Étape 5 — Candidatures et documents

| ID | Exigence | Prio | Origine |
|---|---|---|---|
| FR-APP-01 | Les candidatures et CV **déjà disponibles** sont associés aux offres (saisie recruteur ou script d'import) | M | [CDC] |
| FR-APP-02 | Un candidat est enregistré une seule fois, même s'il postule à plusieurs offres | M | [ÉQUIPE] |
| FR-APP-03 | Le recruteur consulte, recherche, filtre et trie les candidatures | M | [CDC] |
| FR-DOC-01 | Les documents sont stockés dans un stockage privé ; PostgreSQL ne conserve que les métadonnées | M | [ÉQUIPE] |
| FR-DOC-02 | Les documents ne sont téléchargeables que par les rôles autorisés | M | [CDC] |

### 7.7 Étape 6 — Présélection et invitation

| ID | Exigence | Prio | Origine |
|---|---|---|---|
| FR-SCR-01 | Le recruteur présélectionne ou écarte chaque candidature | M | [CDC] |
| FR-SCR-02 | Toute candidature écartée a un motif obligatoire | M | [CDC] |
| FR-INV-01 | Un candidat présélectionné sans compte peut être invité par email | M | [ÉQUIPE] |
| FR-INV-02 | Le lien utilise un token aléatoire, temporaire, à usage unique et révocable ; seule son empreinte est stockée | M | [ÉQUIPE] |
| FR-INV-03 | L'activation crée un compte `CANDIDATE` lié au profil candidat existant | M | [ÉQUIPE] |
| FR-INV-04 | Le candidat voit uniquement ses candidatures et entretiens | M | [ÉQUIPE] |

> L'invitation **ne constitue pas** un portail public de candidature : les candidatures restent préchargées.

### 7.8 Étape 7 — Planification des entretiens

| ID | Exigence | Prio | Origine |
|---|---|---|---|
| FR-AVL-01 | Les évaluateurs déclarent et annulent des plages de disponibilité ponctuelles | M | [ÉQUIPE] |
| FR-ITV-01 | Une candidature peut comporter plusieurs entretiens (RH, technique, complémentaire) | M | [CDC] |
| FR-ITV-02 | Le coordinateur crée un entretien : type, durée, mode, évaluateurs, période recherchée | M | [CDC] |
| FR-ITV-03 | Le backend calcule les créneaux compatibles avec les disponibilités de tous les évaluateurs affectés, en excluant tout chevauchement avec un entretien confirmé **du candidat** ou **d'un évaluateur affecté** | M | [ÉQUIPE] |
| FR-ITV-04 | Le candidat consulte les créneaux proposés et en sélectionne un ; la confirmation revérifie les conflits du candidat et des évaluateurs, est transactionnelle et empêche les doubles réservations | M | [ÉQUIPE] |
| FR-ITV-05 | Si aucune proposition ne convient, le candidat demande un report avec une ou plusieurs plages préférées | M | [ÉQUIPE] |
| FR-ITV-06 | Le coordinateur traite les demandes et propose de nouveaux créneaux | M | [ÉQUIPE] |
| FR-ITV-07 | Le coordinateur peut reporter ou annuler un entretien (ex. désistement d'évaluateur) | S | [CDC] |
| FR-ITV-08 | Rappels automatiques avant entretien | C | [ÉQUIPE] — reporté |

### 7.9 Étape 8 — Évaluations

| ID | Exigence | Prio | Origine |
|---|---|---|---|
| FR-EVA-01 | Le **manager** auteur de la demande prépare la grille d'évaluation (critères pondérés) pour la version de fiche de poste ; rôle éventuel de la DRH ou du recruteur : ❓ Q26 | M | [CDC] |
| FR-EVA-02 | Chaque évaluateur affecté remplit une évaluation : note par critère, commentaires, recommandation | M | [CDC] |
| FR-EVA-03 | L'évaluation peut être enregistrée en brouillon puis soumise ; elle n'est plus modifiable après soumission | S | [ÉQUIPE] |
| FR-EVA-04 | Un évaluateur ne peut ni consulter ni modifier les évaluations d'entretiens auxquels il n'est pas affecté | M | [CDC] |
| FR-EVA-05 | Les évaluations d'une candidature et d'une offre sont comparables (synthèse par critère) | M | [CDC] |

### 7.10 Étape 9 — Synthèse et décision finale

| ID | Exigence | Prio | Origine |
|---|---|---|---|
| FR-DEC-01 | Le recruteur rédige une synthèse et propose une décision pour l'offre | M | [CDC] |
| FR-DEC-02 | La décision retient un ou plusieurs candidats (dans la limite du nombre total de postes, tous lieux confondus) ou aucun ; pas de suppléants au MVP (❓ Q13) | M | [CDC] / [ÉQUIPE] pour le multi-candidats |
| FR-DEC-03 | La décision requiert l'approbation de la DRH **et** du manager ; une seule approbation ne suffit pas | M | [CDC] |
| FR-DEC-04 | Un approbateur peut refuser ou demander une révision, avec commentaire ; une décision révisée repasse par les **deux** approbations | M | [ÉQUIPE] |
| FR-DEC-05 | Les décisions antérieures et leurs motifs restent historisés | M | [CDC] |

### 7.11 Notifications et emails

| ID | Exigence | Prio | Origine |
|---|---|---|---|
| FR-NOT-01 | Les notifications in-app sont le canal principal du suivi quotidien | M | [ÉQUIPE] |
| FR-NOT-02 | Au MVP, **un seul email** est envoyé : l'invitation initiale du candidat. Les propositions de créneaux, confirmations et reports d'entretien passent principalement par les notifications in-app. Les rappels automatiques sont reportés (FR-ITV-08) | M | [ÉQUIPE] |
| FR-NOT-03 | Chaque tentative d'envoi d'email est journalisée (statut, erreur) | S | [ÉQUIPE] |

### 7.12 Audit et traçabilité

| ID | Exigence | Prio | Origine |
|---|---|---|---|
| FR-AUD-01 | Les actions métier importantes sont inscrites dans un journal append-only : soumission, retour pour précision, approbation, refus, validation de profil/stratégie, présélection, invitation, affectation d'évaluateurs, sélection de créneau, soumission d'évaluation, approbation et finalisation de décision | M | [CDC] |
| FR-AUD-02 | L'acteur est déterminé par le backend à partir de l'identité authentifiée | M | [ÉQUIPE] |
| FR-AUD-03 | La DRH peut consulter l'historique d'une entité | S | [CDC] |

### 7.13 Intégration IA agentique

| ID | Exigence | Prio | Origine |
|---|---|---|---|
| FR-AI-01 | L'assistant IA utilise uniquement l'API backend, avec les permissions de l'utilisateur | M | [CDC] |
| FR-AI-02 | Toute action modifiant des données requiert une confirmation explicite de l'utilisateur | M | [ÉQUIPE] |
| FR-AI-03 | Les réponses RAG respectent les droits d'accès aux documents et citent leurs sources | M | [ÉQUIPE] |

## 8. Exigences non fonctionnelles

### 8.1 Sécurité

| ID | Exigence |
|---|---|
| NFR-SEC-01 | Mots de passe hachés avec Argon2id |
| NFR-SEC-02 | Authentification par JWT avec expiration ; stratégie de renouvellement définie ([ADR-005](docs/ARCHITECTURE-DECISIONS.md#adr-005--jwt-rbac-et-contrôle-par-ressource)) |
| NFR-SEC-03 | RBAC **et** vérification de propriété/affectation pour chaque ressource |
| NFR-SEC-04 | Invitations à usage unique, expirables, stockées sous forme de hash |
| NFR-SEC-05 | Secrets uniquement dans `.env`, jamais dans Git |
| NFR-SEC-06 | CORS limité aux origines Frontend attendues ; HTTPS hors développement |
| NFR-SEC-07 | Documents accessibles uniquement via un endpoint autorisé ou une URL temporaire ; jamais de stockage public |
| NFR-SEC-08 | Mots de passe, tokens bruts, secrets et contenus de CV jamais présents dans les logs |

### 8.2 Fiabilité et intégrité

| ID | Exigence |
|---|---|
| NFR-REL-01 | PostgreSQL est la base relationnelle principale |
| NFR-REL-02 | Tout changement de schéma passe par une migration Alembic relue |
| NFR-REL-03 | Décisions, évaluations et journaux ne sont jamais supprimés en cascade |
| NFR-REL-04 | La sélection d'un créneau est transactionnelle et protège contre les doubles réservations |
| NFR-REL-05 | Un échec d'envoi d'email n'annule pas l'action métier |

### 8.3 Performance et usage

| ID | Exigence |
|---|---|
| NFR-PERF-01 | Pagination, filtres, tri et recherche sur les listes |
| NFR-PERF-02 | Index sur les clés étrangères et champs filtrés |
| NFR-PERF-03 | Temps de réponse acceptable pour les lectures courantes sur données de démonstration (objectif chiffré : ❓ Q24) |
| NFR-USE-01 | API versionnée sous `/api/v1` ; documentation OpenAPI via FastAPI |
| NFR-USE-02 | Messages d'erreur en français, codes d'erreur stables |

### 8.4 Maintenabilité et qualité

| ID | Exigence |
|---|---|
| NFR-MNT-01 | Monolithe modulaire avec séparation Router / Schema / Service / Model |
| NFR-MNT-02 | Tests automatisés Pytest + HTTPX, incluant les cas d'accès refusé |
| NFR-MNT-03 | Collections Bruno pour les scénarios API manuels |
| NFR-MNT-04 | Contrats API documentés pour le Frontend et l'IA |
| NFR-MNT-05 | Récapitulatif documenté à la fin de chaque phase |

### 8.5 Données personnelles

| ID | Exigence |
|---|---|
| NFR-PRIV-01 | Collecte limitée aux données nécessaires au recrutement |
| NFR-PRIV-02 | Durée de conservation et procédure d'anonymisation à définir (❓ Q15 ; loi algérienne 18-07) |
| NFR-PRIV-03 | Données de démonstration **fictives** uniquement |

## 9. Règles métier

| ID | Règle |
|---|---|
| BR-01 | Seul un manager crée une demande ; il ne voit et ne modifie que les siennes |
| BR-02 | Une demande n'est modifiable qu'en `draft` ou `needs_clarification` |
| BR-03 | `needs_clarification` n'est jamais présenté comme un refus |
| BR-04 | Un refus, une demande de précision ou de révision exige un commentaire |
| BR-05 | Une offre ne peut être créée qu'à partir d'une demande approuvée |
| BR-06 | Une version de fiche de poste validée est immuable ; toute modification crée une nouvelle version |
| BR-07 | Une candidature référence la version validée de la fiche de poste en vigueur lors de son association |
| BR-08 | Un candidat n'a qu'une seule candidature par offre (❓ Q4) |
| BR-09 | Écarter une candidature exige un motif |
| BR-10 | Une seule invitation active par candidat ; une nouvelle invitation révoque la précédente |
| BR-11 | Un compte candidat est lié à un seul profil candidat, et inversement |
| BR-12 | Tous les évaluateurs affectés sont requis pour calculer les créneaux (❓ Q9) |
| BR-13 | Un entretien a au plus un créneau confirmé |
| BR-14 | Un entretien ne peut pas chevaucher un autre entretien confirmé **du même candidat** (toutes candidatures confondues) **ni d'un évaluateur affecté** |
| BR-15 | Un créneau expiré ou devenu conflictuel ne peut pas être sélectionné |
| BR-16 | Une seule demande de report en attente par entretien |
| BR-17 | Seul un évaluateur affecté évalue un entretien ; une évaluation par évaluateur et par entretien |
| BR-18 | Les critères notés appartiennent à la version de fiche de poste de la candidature |
| BR-19 | Une évaluation soumise n'est plus modifiable |
| BR-20 | Une décision « candidats retenus » contient au moins un candidat et au plus le nombre total de postes de la demande |
| BR-21 | Une décision « aucun candidat retenu » ne contient aucune sélection et exige une justification |
| BR-22 | Une décision n'est finalisée qu'avec exactement une approbation DRH et une approbation du manager auteur de la demande, pour le tour d'approbation en cours ; une décision révisée repasse par les deux approbations |
| BR-23 | Une seule décision active (brouillon, en approbation ou finalisée) par offre |
| BR-24 | La finalisation met à jour les candidatures (`selected` / `not_selected`) et clôture l'offre |
| BR-25 | Aucune suppression physique de l'historique métier ; on annule ou on désactive |
| BR-26 | Le nombre total de postes d'une demande est la somme des postes de ses lieux ; une demande a au moins un lieu |
| BR-27 | Une offre a au plus une version de fiche de poste validée à la fois ; une nouvelle version ne modifie jamais la version référencée par les candidatures existantes |
| BR-28 | La grille d'évaluation est préparée par le manager auteur de la demande et n'est plus modifiable dès qu'une évaluation l'utilisant est soumise |

Les statuts et transitions sont définis dans l'[ERD §6](docs/architecture/ERD.md#6-statuts-et-transitions).

## 10. Périmètre

### 10.1 Dans le périmètre (MVP)

Les neuf étapes ci-dessus ; authentification et RBAC ; espace candidat sur invitation ; planification hybride ; notifications in-app ; email d'invitation ; audit ; API documentée pour Frontend et IA ; données de démonstration fictives.

### 10.2 Hors périmètre MVP

- Publication automatique des offres sur des plateformes externes.
- Collecte publique de nouvelles candidatures (les dossiers sont préchargés).
- Paie, contrats, congés, administration RH après embauche (pas de table `EMPLOYEES`).
- Application mobile native.
- Synchronisation Google Calendar / Outlook ; disponibilités récurrentes.
- Microservices, MongoDB, Redis/Celery, infrastructure distribuée.
- Rappels automatisés avant que le parcours d'entretien principal soit validé.
- Analyse automatique des CV par le backend (relève éventuellement de l'équipe IA).

## 11. Exigences d'origine et ajouts de l'équipe

> ⚠️ Le cahier des charges n'est pas présent dans le dépôt. Cette classification reprend celle de la v1.0 du PRD et doit être **vérifiée contre le cahier des charges** (❓ Q19).

| Fonctionnalité | Origine | Justification de l'ajout |
|---|---|---|
| Neuf étapes, rôles, demande → décision | [CDC] | — |
| Distinction précision / refus | [CDC] (témoignages) | — |
| Compétences indispensables / acquérables / souhaitables | [CDC] | — |
| Double approbation DRH + manager, option « aucun candidat » | [CDC] | — |
| Assistant IA (RAG, actions) | [CDC] (équipe dédiée) | — |
| Versionnement des fiches de poste | [ÉQUIPE] | Savoir sur quelle version une candidature est évaluée |
| Invitation et espace candidat | [ÉQUIPE] | Permettre au candidat de choisir son créneau sans portail public |
| Planification hybride par disponibilités | [ÉQUIPE] | Réduire les allers-retours et les conflits |
| Demandes de report avec plages préférées | [ÉQUIPE] | Gérer les indisponibilités sans échanges informels |
| Décisions multi-candidats et suppléants | [ÉQUIPE] | Demandes portant sur plusieurs postes |
| Notifications in-app, journal des emails | [ÉQUIPE] | Suivi sans surcharge d'emails |
| Journal d'audit append-only | [CDC] (traçabilité) / [ÉQUIPE] (format) | — |

## 12. Intégration IA agentique

Le binôme IA construit un assistant avec RAG, actions assistées et orchestration. Le Backend fournit les API et reste l'autorité sur les données et les permissions.

- L'IA ne se connecte pas directement à PostgreSQL ni au stockage.
- Les actions IA passent par les mêmes API et contrôles de permission que le Frontend.
- Toute action modifiant des données requiert une confirmation explicite de l'utilisateur.
- Les réponses RAG respectent les droits d'accès aux documents et citent leurs sources.

## 13. Critères d'acceptation

### 13.1 Critères globaux

- [ ] Un manager peut soumettre une demande et suivre son état.
- [ ] Une demande retournée pour précision n'est pas affichée comme refusée.
- [ ] La DRH peut approuver ou refuser et son action est historisée.
- [ ] Le recruteur peut créer une fiche de poste versionnée, la faire valider, et proposer une stratégie validée par la DRH.
- [ ] Les candidatures et documents ne sont consultables que par les rôles autorisés.
- [ ] La présélection est justifiée et permet d'inviter un candidat sans compte.
- [ ] Un candidat invité peut créer son compte et n'accède qu'à ses dossiers.
- [ ] Le coordinateur peut créer plusieurs entretiens pour une candidature et affecter des évaluateurs.
- [ ] Le système propose des créneaux compatibles et empêche les doubles réservations, pour le candidat comme pour les évaluateurs.
- [ ] Le candidat peut choisir un créneau ou demander un report avec des plages alternatives.
- [ ] Les évaluateurs peuvent remettre des évaluations structurées par critère.
- [ ] La décision finale nécessite les approbations DRH et manager ; « aucun candidat retenu » est possible.
- [ ] Les événements métier importants sont retraçables.
- [ ] Le Frontend et l'IA consomment les API documentées sans accès direct à la base.

### 13.2 Scénarios détaillés (format Étant donné / Quand / Alors)

**AC-01 — Demande de précision**
Étant donné une demande `submitted`, quand la DRH demande une précision avec un commentaire, alors la demande passe à `needs_clarification`, le manager reçoit une notification, et l'échange apparaît dans l'historique.

**AC-02 — Précision sans commentaire**
Étant donné une demande `submitted`, quand la DRH demande une précision sans commentaire, alors l'API renvoie 422 `COMMENT_REQUIRED` et le statut ne change pas.

**AC-03 — Isolation des managers**
Étant donné deux managers A et B, quand A consulte une demande de B, alors l'API renvoie 404.

**AC-04 — Motif de rejet**
Quand le recruteur écarte une candidature sans motif, alors l'API renvoie 422 `SCREENING_REASON_REQUIRED`.

**AC-05 — Invitation à usage unique**
Étant donné une invitation déjà utilisée, quand le lien est réutilisé, alors l'activation est refusée (`INVITATION_ALREADY_USED`) et aucun compte n'est créé.

**AC-06 — Invitation expirée**
Étant donné une invitation dont `expires_at` est dépassé, quand le candidat l'accepte, alors l'activation est refusée (`INVITATION_EXPIRED`).

**AC-07 — Créneaux compatibles**
Étant donné deux évaluateurs disponibles respectivement 9 h–12 h et 10 h–14 h, un entretien d'une heure, et un autre entretien déjà confirmé du **même candidat** de 10 h à 11 h, quand le coordinateur génère les créneaux, alors seul le créneau 11 h–12 h est proposé.

**AC-08 — Double réservation d'un évaluateur**
Étant donné deux entretiens de deux candidats différents partageant un évaluateur et deux créneaux qui se chevauchent, quand les deux candidats sélectionnent simultanément, alors un seul réussit et l'autre reçoit 409 `SLOT_NO_LONGER_AVAILABLE` (raison `evaluator_conflict`).

**AC-09 — Évaluateur non affecté**
Quand un évaluateur non affecté tente d'évaluer un entretien, alors l'API refuse (403 `EVALUATOR_NOT_ASSIGNED` ou 404).

**AC-10 — Double approbation**
Étant donné une décision `pending_approvals`, quand seule la DRH approuve, alors la décision reste `pending_approvals` ; quand le manager approuve à son tour, alors elle passe à `finalized`.

**AC-11 — Aucun candidat retenu**
Quand le recruteur propose `no_candidate_selected` avec une justification, alors la décision peut être approuvée et finalisée sans sélection.

**AC-12 — Isolation du candidat**
Étant donné deux candidats, quand l'un demande les entretiens de l'autre, alors l'API renvoie 404.

**AC-13 — Double réservation d'un candidat**
Étant donné un candidat ayant deux candidatures, avec un entretien pour chacune et des créneaux proposés qui se chevauchent, quand il sélectionne le second créneau après avoir confirmé le premier (ou simultanément), alors une seule confirmation réussit et l'autre reçoit 409 `SLOT_NO_LONGER_AVAILABLE` (raison `candidate_conflict`).

**AC-14 — Décision révisée**
Étant donné une décision dont la DRH a approuvé le tour 1 et dont le manager a demandé une révision, quand le recruteur la resoumet, alors un tour 2 commence avec deux approbations `pending` et la décision n'est finalisée qu'après l'approbation de la DRH **et** du manager pour ce tour.

**AC-15 — Plusieurs lieux**
Étant donné une demande avec Oran (2 postes) et Tlemcen (1 poste), quand elle est consultée, alors le nombre total de postes est 3 ; et une décision retenant 4 candidats est refusée (`TOO_MANY_SELECTIONS`).

**AC-16 — Email limité à l'invitation**
Étant donné un candidat activé, quand des créneaux lui sont proposés puis qu'il en confirme un, alors il reçoit des notifications in-app et aucun email n'est envoyé ; seul l'envoi de l'invitation produit une ligne dans `EMAIL_LOGS`.

## 14. Hypothèses et questions ouvertes

Hypothèses de conception (reprises de la v1.0, à valider) :

1. Un utilisateur possède **un seul rôle** ([ADR-018](docs/ARCHITECTURE-DECISIONS.md#adr-018--un-seul-rôle-par-utilisateur)) ; le compte candidat est lié au profil candidat par `Candidate.user_id` nullable et unique.
2. Une invitation crée ou active le compte candidat ; elle ne crée pas de nouvelle candidature.
3. Un créneau proposé est temporaire et expire ; un seul créneau peut être confirmé par entretien.
4. Une candidature peut avoir plusieurs entretiens successifs.
5. Les disponibilités du MVP sont des plages ponctuelles ; les calendriers récurrents sont reportés.
6. Le coordinateur peut proposer de nouveaux créneaux après un désistement d'évaluateur.
7. Les échelles de notation et les statuts exacts sont confirmés avant les migrations.
8. Le fournisseur d'email et le stockage de fichiers sont choisis après le premier serveur et la validation des besoins.

La liste des questions métier sur les données (Q1 à Q18, Q22, Q23, Q25 à Q28) est tenue dans l'[ERD §9](docs/architecture/ERD.md#9-questions-métier-ouvertes). Questions propres au produit :

| # | Question |
|---|---|
| Q19 | La classification [CDC] / [ÉQUIPE] du §11 est-elle conforme au cahier des charges ? |
| Q20 | ✅ **Tranchée le 2026-12-21** : au MVP, seul l'email d'invitation est envoyé (FR-NOT-02). Reste ouvert : faut-il des emails complémentaires après le MVP ? |
| Q21 | Le candidat est-il informé du résultat final dans la plateforme ? Par quel message ? |
| Q24 | Quel objectif de temps de réponse fixer pour la démonstration ? |

## 15. Glossaire

| Terme | Définition |
|---|---|
| Demande de recrutement | Besoin exprimé par un manager (`RECRUITMENT_REQUESTS`) |
| Offre / Job posting | Recrutement en cours issu d'une demande approuvée (`JOB_POSTINGS`) |
| Version de fiche de poste | Contenu versionné et validé du profil (`JOB_POSTING_VERSIONS`) |
| Candidature | Lien entre un candidat et une offre (`APPLICATIONS`) |
| Disponibilité | Plage déclarée par un évaluateur (`AVAILABILITY_SLOTS`) |
| Créneau proposé | Horaire calculé et proposé au candidat (`INTERVIEW_SLOTS`) |
| Demande de report | Demande du candidat avec plages préférées (`INTERVIEW_TIME_REQUESTS`) |
| Lieu de la demande | Ville/site et nombre de postes pour ce site (`RECRUITMENT_REQUEST_LOCATIONS`) |
| Tour d'approbation | Une soumission de décision et ses deux approbations (`approval_round`) |
| RBAC | *Role-Based Access Control* : contrôle d'accès par rôle |
| JWT | *JSON Web Token* : jeton signé prouvant l'identité |
| RAG | *Retrieval-Augmented Generation* : génération appuyée sur des documents retrouvés |

## 16. Historique des versions

| Version | Date | Changements |
|---|---|---|
| 1.0-draft | — | Version initiale du pack (vision, problèmes, rôles, périmètre, processus, NFR, hors périmètre, IA, critères, hypothèses) |
| 1.1-draft | 2026-12-21 | Ajout : parties prenantes, diagramme et tableau des neuf étapes, exigences identifiées (FR-/NFR-), règles métier (BR-), origine CDC/équipe, scénarios d'acceptation, glossaire. Alignement des noms avec l'ERD V6 (décisions multi-candidats, demandes de report, versions validées par la DRH). Aucun contenu de la v1.0 retiré |
| 1.2-draft | 2026-12-21 | Nettoyage documentaire : liens vers les documents déplacés (`docs/API-CONTRACT.md`, `docs/ROADMAP.md`, `docs/ARCHITECTURE-DECISIONS.md`) ; objectif de performance non validé remplacé par la question Q24. Aucune exigence modifiée |
| 1.3-draft | 2026-12-21 | Revue finale de la Phase 0 : email limité à l'invitation au MVP (Q20 tranchée) ; grille d'évaluation préparée par le manager ; FR-REQ-03 passée en Must [CDC] ; plusieurs lieux par demande ; conflits d'entretien vérifiés pour le candidat et les évaluateurs ; décision révisée réapprouvée par les deux ; pas de suppléants au MVP ; BR-26 à BR-28 ; AC-07, AC-08 précisés et AC-13 à AC-16 ajoutés |
| 1.4-draft | 2026-12-22 | Un seul rôle par utilisateur (§4 et hypothèse 1, ADR-018). Aucune autre exigence modifiée |
