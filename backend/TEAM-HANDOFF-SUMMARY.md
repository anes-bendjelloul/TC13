# DOXA — Résumé de passation

> **Public** : toute l'équipe, y compris les personnes non techniques (UI/UX, encadrants). Pas de jargon : les détails sont dans les guides indiqués en bas de page.
> **Date** : 21 décembre 2026.

## 1. Qu'est-ce qui a été fait ?

Le **serveur de l'application** (le « backend ») est construit. C'est lui qui reçoit les demandes de l'interface, vérifie qui a le droit de faire quoi, applique les règles du recrutement et enregistre les données.

Il couvre tout le parcours décrit dans le cahier des charges :

> demande du manager → validation par la DRH → offre d'emploi et critères pondérés → candidats et CV → présélection → entretiens → rapports d'évaluation → synthèse → décision de la DRH → approbation du manager → création du profil employé.

Au total : **14 grandes fonctions** et **91 actions** (endpoints) disponibles, plus un **journal** qui garde la trace de qui a fait quoi.

## 2. Qu'est-ce qui fonctionne ?

- Les 91 actions fonctionnent **sur une base de données d'essai** installée sur l'ordinateur du développeur backend.
- **108 tests automatiques** passent, et **194 scénarios** rejoués avec l'outil Bruno réussissent (dont 75 cas d'erreur volontaires, pour vérifier que l'application refuse bien ce qu'elle doit refuser).
- La sécurité de base est en place : mots de passe chiffrés, connexion par jeton, 7 rôles avec des droits différents, chaque personne ne voit que ce qui la concerne.
- Le score de l'IA est **enregistré et affiché**, toujours accompagné d'un message rappelant qu'il est indicatif.

## 3. Qu'est-ce qui attend la base de données ?

**Tout le backend attend la base de données officielle.** Elle n'a pas encore été transmise. Tant qu'elle ne l'est pas :

- on ne peut pas affirmer que le backend fonctionne avec elle ;
- certaines valeurs (par exemple les noms des statuts comme `APPROVED` ou les types de contrat comme `CDI`) ont été **proposées par le backend** et doivent être **confirmées**.

Si la base officielle diffère (noms de colonnes, valeurs, tailles de champs), il faudra adapter le backend. C'est prévu et documenté.

## 4. Que doit fournir l'équipe base de données ?

1. Le **script de création des tables** officiel.
2. Les **réponses aux 16 questions** du guide base de données (noms exacts, types, valeurs autorisées, champs obligatoires).
3. Une **base de développement** et une **base de test** séparées, avec un accès pour l'API.

## 5. Que peut commencer le frontend dès maintenant ?

**Presque tout.** Les actions existent et répondent déjà ; il suffit de lancer le backend en local.

- Commencer par : **connexion**, choix de l'espace selon le rôle, puis **demandes de recrutement**.
- Ensuite : offres et critères (dont l'écran de pondération AHP), candidatures et documents, puis entretiens, synthèse et décisions.
- À demander au backend : autoriser l'adresse du serveur de développement frontend (réglage CORS), sans quoi le navigateur bloque les appels.
- Prudence : garder les libellés des statuts dans un seul fichier, car les valeurs peuvent encore changer.

## 6. Que peut commencer l'équipe IA dès maintenant ?

- **Lire les offres, les critères, les candidatures et télécharger les CV** par l'API.
- **Construire l'extraction du texte des CV et la recherche dans leur contenu.** C'est **leur** responsabilité : le backend ne le fait pas.
- **Envoyer les scores** au backend, qui les enregistre avec leur justification.
- Deux règles absolues : **l'IA ne se connecte jamais directement à la base de données**, et **l'IA ne décide jamais** (ni présélection, ni rejet, ni embauche). Elle aide ; les humains décident.

## 7. Quelles sont les priorités ?

| Ordre | Qui | Quoi |
|---|---|---|
| 1 | Équipe BD | Transmettre le script officiel des tables et répondre aux questions |
| 2 | Backend | Comparer, adapter, relancer tous les tests sur la base officielle |
| 3 | Frontend | Connexion et demandes de recrutement, branchées sur l'API locale |
| 4 | IA | Choisir comment l'IA se connecte (au nom du recruteur ou avec un compte dédié), le format du score, puis le premier envoi de score |
| 5 | UI/UX | Écrans des 7 rôles, messages d'erreur, écran de pondération AHP, synthèse |
| 6 | Tous | Test complet du parcours de recrutement sur la base officielle (checklist en 22 étapes) |

## 8. Quels sont les risques ?

| Risque | Conséquence | Ce qui est prévu |
|---|---|---|
| La base officielle arrive tard ou diffère beaucoup | Retards, corrections dans le backend | Guide de comparaison prêt ; tests automatiques pour repérer les écarts |
| Valeurs des statuts modifiées | Écrans du frontend à corriger | Libellés regroupés dans un seul fichier côté frontend |
| Interface bloquée par le navigateur (CORS) | Rien ne s'affiche | Un réglage à faire côté backend dès que le frontend donne son adresse |
| Session limitée à 60 minutes, sans renouvellement | L'utilisateur doit se reconnecter | Choix simple pour le MVP ; à revoir si c'est gênant |
| Fonctions du cahier des charges non couvertes (créneaux multiples, compétences des évaluateurs, notifications, candidature en ligne) | Démonstration incomplète sur ces points | Listées clairement comme « hors MVP » ; ne pas les présenter comme faites |
| Deux validations exactement simultanées pourraient dépasser le nombre de postes | Embauche en trop (très rare) | Signalé ; correction possible plus tard |
| Le score IA serait pris pour une décision | Problème éthique et contraire au cahier des charges | Avertissement renvoyé par l'API et à afficher partout ; aucune action automatique |

## Pour aller plus loin

| Je suis… | Je lis… |
|---|---|
| Tout le monde | [BACKEND-OVERVIEW.md](BACKEND-OVERVIEW.md), [TEAM-INTEGRATION-CHECKLIST.md](TEAM-INTEGRATION-CHECKLIST.md) |
| Équipe base de données | [DATABASE-INTEGRATION-GUIDE.md](DATABASE-INTEGRATION-GUIDE.md) |
| Frontend, UI/UX | [FRONTEND-INTEGRATION-GUIDE.md](FRONTEND-INTEGRATION-GUIDE.md) |
| Équipe IA | [AGENTIC-AI-INTEGRATION-GUIDE.md](AGENTIC-AI-INTEGRATION-GUIDE.md) |
| Développeur qui veut lancer le projet | [README.md](README.md) |
