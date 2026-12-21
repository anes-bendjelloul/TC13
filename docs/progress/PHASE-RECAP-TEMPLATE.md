# Phase [N] — [Nom de la phase]

> Modèle à copier en `docs/progress/PHASE-N-RECAP.md`. Remplir **uniquement avec des faits réels** : pas de résultat de test inventé, pas de fonctionnalité annoncée si elle n'est pas implémentée et vérifiée.

| Élément | Valeur |
|---|---|
| Date de début | YYYY-MM-DD |
| Date de fin | YYYY-MM-DD |
| Statut | ⬜ Non commencée · 🔵 En cours · 🟠 En revue · ✅ Terminée · ⏸️ Bloquée |
| Responsables | [Prénoms du binôme] |
| Roadmap | [Phase N](../ROADMAP.md) |
| Règles de rédaction | [CLAUDE.md §7](../../CLAUDE.md#7-documentation-à-la-fin-de-chaque-phase) |

## 1. Objectif de la phase

Quel problème cette phase résout-elle ? (reprendre et préciser l'objectif de la roadmap)

## 2. Concepts appris

| Concept | Explication en nos mots | Exemple appliqué à DOXA |
|---|---|---|
| | | |

## 3. Explications techniques

Comment fonctionne ce qui a été construit : flux d'une requête, transaction, algorithme, choix de conception. Diagramme Mermaid si utile.

## 4. Commandes exécutées

```bash
# Commandes réellement lancées, dans l'ordre, avec leur rôle en commentaire
```

## 5. Fichiers créés ou modifiés

| Fichier | Action (créé / modifié / supprimé) | Raison |
|---|---|---|
| | | |

Sortie de `git status --short` en fin de phase :

```text
```

## 6. Endpoints implémentés

| Méthode | Chemin | Rôle(s) | Statut (implémenté / partiel) | Écart avec le contrat API |
|---|---|---|---|---|
| | | | | |

## 7. Tests et résultats

Commande :

```bash
pytest -v
```

Résultat réel (résumé copié de la sortie) :

```text
```

| Test / scénario | Résultat attendu | Résultat obtenu |
|---|---|---|
| | | |

Tests manuels Bruno : collection, requêtes jouées, résultat.

## 8. Erreurs rencontrées et solutions

| Erreur (message exact) | Cause | Solution |
|---|---|---|
| | | |

## 9. Décisions d'architecture

| Décision | Raison | Impact | ADR |
|---|---|---|---|
| | | | |

## 10. Problèmes restants

- Bugs connus, limites, dettes techniques.
- Questions ouvertes (métier, Frontend, IA).

## 11. Vérification des critères d'acceptation

| Critère (copié de la roadmap) | Statut (satisfait / non satisfait / non vérifiable) | Preuve |
|---|---|---|
| | | |

## 12. Phase suivante

La plus petite tâche validée pour démarrer la phase suivante, et ses prérequis.

## 13. Validation

- [ ] Tests pertinents exécutés et passés
- [ ] Diff relu par le binôme
- [ ] Documentation mise à jour (API, ERD, roadmap)
- [ ] Fonctionnalité comprise par les deux développeurs
- [ ] Tableau de bord de la roadmap mis à jour
- [ ] Commit autorisé par l'équipe
