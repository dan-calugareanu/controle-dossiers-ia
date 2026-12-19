# Registre des usages de l'IA

Tenu à jour à chaque nouvel usage d'un modèle dans ce projet.

| Champ | UC-01 : relevé du contenu d'un dossier | UC-02 : aide au développement |
|---|---|---|
| Description | Le modèle indique, pour chaque dossier, quelles informations et quelles pièces sont présentes | Un assistant d'IA a aidé à écrire le code, les tests et la documentation |
| Outil et modèle | API Claude (`claude-sonnet-5-5` par défaut, configurable) ; variante OpenAI dans la version Python | Assistant conversationnel (Claude) |
| Données traitées | Texte pseudonymisé de dossiers fictifs | Aucune donnée personnelle : spécifications, code, données synthétiques |
| Finalité | Détecter les dossiers incomplets pour relancer les familles | Gagner du temps sur le code répétitif et la documentation |
| Décision prise par le modèle | Aucune. Il relève des faits ; la décision est prise par des règles dans le code | Aucune |
| Contrôle humain | Seuil de confiance ; les cas douteux et les erreurs vont à un agent | Relecture, exécution des tests et modification par l'auteur |
| Risques identifiés | Erreur de lecture (pièce vue à tort ou oubliée) ; fuite de données personnelles ; réponse hors format | Code erroné ou mal compris ; secrets collés par erreur dans une conversation |
| Mesures | Validation stricte de la réponse ; pseudonymisation ; mail à un agent en cas de doute ; évaluation sur `data/attendu/` | Tests unitaires et de parité ; aucun secret ni donnée réelle partagés |
| Évaluation | `python3 -m ia_dossiers.evaluer` | `python3 -m unittest discover -s tests -t .` |
| Version du prompt | `prompts/extraction_v1.txt` | sans objet |
| Statut | En test, données fictives uniquement | En usage |

## Conditions avant tout usage avec des données réelles

1. Avis du délégué à la protection des données et, si nécessaire, analyse d'impact.
2. Vérification du contrat avec le fournisseur du modèle (hébergement, conservation, absence d'entraînement).
3. Remplacement de la pseudonymisation par regex par un outil capable de traiter les noms.
4. Mesure du modèle sur un jeu de dossiers plus large que les 12 dossiers de démonstration.
