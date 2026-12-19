# Architecture et choix

## Le chemin d'un dossier

| Étape | Nœud n8n | Ce qui s'y passe |
|---|---|---|
| 1 | Lire les règles, Charger les règles | `config/regles.json` devient une donnée du workflow |
| 2 | Lire les dossiers | un élément par fichier `data/entrees/*.txt` |
| 3 | Pseudonymiser | masque e-mails, téléphones, IBAN, n° de sécu ; garde l'adresse e-mail à part |
| 4 | Préparer la requête | assemble le prompt (champs et pièces viennent des règles) |
| 5 | Appel API Claude | POST sur `/v1/messages`, 3 essais, sortie d'erreur séparée |
| 6 | Analyser la réponse | extrait le JSON, le valide, applique les règles de décision |
| 7 | Aiguillage | `incomplet`, `a_verifier`, `erreur` ; un dossier `complet` ne déclenche aucun mail |
| 8 | Relance / Signaler à un agent / Alerte erreur API | trois mails différents |
| 9 | Préparer le rapport, Écrire le rapport | un JSON par dossier dans `data/sorties/` |

## Pourquoi ces choix

**Les règles sont dans un fichier, pas dans le prompt ni dans les nœuds.** Ajouter une pièce obligatoire se fait dans `config/regles.json` : le prompt, la validation et le texte de la relance suivent. La version Python lit le même fichier.

**Le modèle reçoit un contrat étroit.** Pour chaque champ : `present`, `absent` ou `illisible`. Pour les pièces : une liste de codes. Pas de texte libre, pas de valeurs recopiées (le nom de l'enfant ne revient pas dans la réponse). Moins le modèle écrit, moins il peut se tromper ou divulguer.

**Une réponse invalide n'est pas une réponse.** `Analyser la réponse` vérifie la forme (statuts autorisés, confiance entre 0 et 1, anomalies bien typées). Un type d'anomalie inconnu devient `autre`, donc passe par un humain. Une réponse inexploitable donne `erreur`, jamais une décision inventée.

**En cas de doute, une personne.** Confiance sous le seuil (0,70 par défaut), incohérence, anomalie inclassable, ou adresse e-mail introuvable : décision `a_verifier`, pas de relance automatique.

**Pourquoi le code des nœuds est dans des fichiers.** Un nœud Code n8n est difficile à relire et à tester dans l'interface. Les fichiers de `workflows/code/` sont exécutables avec node via `tests/harnais_n8n.mjs`, et `construire_workflow.py` en fait le JSON à importer. Le prompt est injecté de la même façon : une seule source.

**Pourquoi une version Python en plus.** Elle permet de tester la chaîne sans n8n ni clé, de mesurer le modèle sur un jeu de dossiers (`evaluer`), et sert de référence : les tests de parité vérifient que le JavaScript fait la même chose. Le prix à payer est la duplication des motifs de pseudonymisation et de la logique de décision ; les tests de parité sont là pour détecter une divergence.

## Gestion des erreurs

| Situation | Comportement |
|---|---|
| Erreur réseau ou 5xx de l'API | 3 essais espacés de 2 s, puis sortie d'erreur du nœud HTTP et mail « Alerte erreur API » |
| Réponse qui n'est pas du JSON valide | décision `erreur`, mail à l'agent, les autres dossiers continuent |
| JSON valide mais statut inconnu ou confiance hors bornes | idem |
| Confiance faible, incohérence | décision `a_verifier`, mail à l'agent |
| Aucune adresse e-mail dans le dossier | `a_verifier` (impossible d'envoyer la relance) |
