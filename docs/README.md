# Documentation TC-13 — DOXA

Chaque sujet a **un seul document de référence**. Les autres documents y renvoient par un lien au lieu de recopier son contenu.

| Document | Source de vérité pour | Lecteurs | Statut |
|---|---|---|---|
| [PRD](../PRD.md) | Besoins, rôles, neuf étapes, exigences (FR/NFR), règles métier (BR), critères d'acceptation (AC) | Toutes les équipes | 1.3-draft, à valider |
| [ERD](architecture/ERD.md) | Tables, relations, contraintes, **statuts**, règles d'intégrité (R), questions métier (Q) | Backend, IA | Proposé |
| [Architecture backend](architecture/BACKEND-ARCHITECTURE.md) | Dossiers, couches, modules, sécurité, intégrations | Backend | Référence |
| [Contrat API](API-CONTRACT.md) | Endpoints, exemples, permissions, format des erreurs | Backend, Frontend, IA | Proposé |
| [Décisions d'architecture](ARCHITECTURE-DECISIONS.md) | Pourquoi nos choix techniques (ADR) | Backend | Acceptées / proposées |
| [Roadmap](ROADMAP.md) | Phases 0 à 9, critères d'acceptation, **statut** des phases | Backend | Vivant |
| [Modèle de récapitulatif](progress/PHASE-RECAP-TEMPLATE.md) | Structure d'un récapitulatif de phase | Backend | Référence |
| [Récapitulatif Phase 0](progress/PHASE-0-RECAP.md) | Travail de conception et de nettoyage | Backend | En revue |
| [CLAUDE.md](../CLAUDE.md) | Façon de travailler avec Claude Code, règles Git | Backend | Référence |

**Par où commencer ?**
- Nouveau dans le projet : PRD §1 à §6, puis le schéma de l'ERD §2.
- Développeur Frontend ou IA : Contrat API §1 à §4, puis les sections §5 qui vous concernent.
- Développeur Backend : CLAUDE.md, puis l'architecture et la phase en cours dans la roadmap.

Légende commune : ✅ confirmé · 🟡 proposé · ❓ question ouverte.
