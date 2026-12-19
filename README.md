# Contrôle de dossiers par IA

Un workflow n8n qui lit des dossiers d'inscription, demande à un modèle (Claude ou OpenAI) de relever ce qu'ils contiennent, vérifie avec des règles simples que rien ne manque, puis envoie une relance par e-mail quand il manque quelque chose. Les cas douteux sont renvoyés à une personne.

Le cas d'usage est l'inscription à un accueil de loisirs communal : quatre pièces à fournir, sept informations obligatoires, des dossiers qui arrivent tantôt en formulaire propre, tantôt en courriel écrit à la main. Toutes les données du dépôt sont fictives.

Projet personnel, 2026. Auteur : Dan Calugareanu.

## Ce que ça fait

```
 dossiers .txt ──► pseudonymisation ──► modèle (API) ──► règles de décision ──┬─► complet      : rapport JSON
 (data/entrees)    e-mails, tél.,       relève ce qui     (code, pas l'IA)    ├─► incomplet    : relance au responsable
                   IBAN, n° de sécu     est présent                           ├─► à vérifier   : mail à un agent
                                                                              └─► erreur       : mail à un agent
```

Trois choix de conception qui expliquent le reste du dépôt :

- **Le modèle ne décide pas.** Il répond seulement « cette pièce est présente, ce champ est illisible ». La décision (complet, incomplet, à vérifier) est prise par du code lisible, testable et identique à chaque exécution. Quand la confiance est faible ou qu'une incohérence apparaît, aucune relance automatique ne part : un agent regarde.
- **Les données personnelles directes ne partent pas vers l'API.** E-mails, téléphones, IBAN et numéros de sécurité sociale sont remplacés par des jetons avant l'appel. L'adresse e-mail du responsable reste dans n8n pour envoyer la relance. Limite connue : les noms écrits en texte libre ne sont pas masqués (voir `docs/rgpd.md`).
- **Les pannes sont prévues.** Une erreur réseau est retentée trois fois, puis signalée par mail. Une réponse du modèle qui n'est pas du JSON valide donne une décision « erreur » et un mail à un agent, sans interrompre les autres dossiers.

## Structure

```
config/regles.json            champs et pièces obligatoires, seuil de confiance
prompts/extraction_v1.txt     le prompt, versionné comme du code
workflows/
  controle_dossiers.json      le workflow à importer dans n8n
  code/*.js                   le code des nœuds Code, testable avec node
  construire_workflow.py      assemble le JSON à partir des .js et du prompt
ia_dossiers/                  la même chaîne en Python, sans dépendance
data/entrees/                 12 dossiers fictifs (formulaires et courriels)
data/attendu/                 la réponse attendue pour chacun
tests/                        tests unitaires + parité JavaScript / Python
docs/                         architecture, RGPD, registre des usages IA
docker-compose.yml            n8n + Mailpit (boîte mail de test)
```

## Lancer la version Python (hors ligne, sans clé)

Python 3.10 ou plus, aucune dépendance.

```bash
python3 -m ia_dossiers --mode mock          # écrit data/sorties/*.json et resume.csv
python3 -m ia_dossiers.evaluer              # compare aux réponses attendues
python3 -m unittest discover -s tests -t .  # 23 tests
```

Avec un vrai modèle :

```bash
export ANTHROPIC_API_KEY=...
python3 -m ia_dossiers --mode claude        # modèle par défaut : claude-sonnet-5-5
# ou : OPENAI_API_KEY=... OPENAI_MODEL=... python3 -m ia_dossiers --mode openai
```

Le mode `mock` n'est pas de l'IA : ce sont des mots-clés. Il sert à tester toute la chaîne sans clé, et de point de comparaison.

## Lancer le workflow n8n

```bash
docker compose up -d
```

1. Ouvrir http://localhost:5678, créer le compte local.
2. Importer `workflows/controle_dossiers.json` (menu ⋯ puis Import from file).
3. Créer deux credentials :
   - **Header Auth**, nommé « Anthropic API key » : Name `x-api-key`, Value votre clé.
   - **SMTP**, nommé « SMTP Mailpit » : host `mailpit`, port `1025`, SSL désactivé.
4. Ouvrir les nœuds signalés en rouge et leur associer ces credentials.
5. Cliquer sur « Execute workflow ».

Les rapports arrivent dans `data/sorties/`, les mails dans Mailpit (http://localhost:8025). Rien ne sort vers une vraie boîte mail.

Pour passer à OpenAI : remplacer l'URL, l'en-tête d'authentification et la lecture de la réponse (`choices[0].message.content`) dans « Appel API Claude » et « Analyser la réponse ». La version Python montre le format attendu dans `ia_dossiers/extraction.py`.

## Évaluation

Les 12 dossiers couvrent : dossier complet, pièce manquante, champ absent, champ illisible, justificatif trop ancien, incohérence (date de naissance dans le futur), le tout en formulaire ou en courriel. `data/attendu/` contient la bonne réponse de chacun.

Point de comparaison avec l'extracteur à mots-clés :

| Extracteur | Décision correcte | Listes de manques exactes |
|---|---|---|
| mots-clés (`--mode mock`) | 6 / 12 | 7 / 12 |

Il lit bien les formulaires et se trompe sur tous les courriels rédigés librement, sur le justificatif trop ancien et sur la date de naissance impossible. C'est précisément ce qu'on attend d'un modèle de langage ici. La même commande mesure le modèle réel :

```bash
python3 -m ia_dossiers --mode claude && python3 -m ia_dossiers.evaluer
```

Douze dossiers, c'est un banc d'essai de démonstration, pas une mesure statistique.

## Tests

- Pseudonymisation : formats de téléphone, jetons stables, dates non touchées.
- Décision : chaque cas (complet, manque, expiré, illisible, confiance faible, incohérence, pas d'adresse e-mail).
- Réponses de modèle mal formées : JSON cassé, statut inconnu, texte autour du JSON.
- Chaîne complète en mode mock, et vérification qu'aucun rapport ne contient d'adresse e-mail.
- Parité : le code JavaScript des nœuds n8n est exécuté avec node et doit donner exactement les mêmes résultats que la version Python, sur les 12 dossiers et sur des réponses de modèle variées.

Non couvert par les tests automatiques : les appels réels aux API Claude et OpenAI, et l'exécution du workflow dans n8n lui-même.

## Limites

- Les dossiers sont du texte. Pour des PDF ou des scans, il faudrait un nœud d'extraction de texte (ou l'envoi du document au modèle), avec les questions de confidentialité que cela ajoute.
- Les noms écrits dans un texte libre passent à l'API. La pseudonymisation par expressions régulières ne les voit pas.
- Pas d'historique : chaque exécution réécrit les rapports.
- Une adresse e-mail est prise dans le texte (la première trouvée). Avec plusieurs adresses dans un même dossier, ce n'est pas forcément la bonne.

## Documentation

- [Architecture et choix](docs/architecture.md)
- [Protection des données (RGPD)](docs/rgpd.md)
- [Registre des usages de l'IA](docs/registre_usages_ia.md)
