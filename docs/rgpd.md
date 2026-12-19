# Protection des données

Ce document décrit les choix faits dans ce projet. Ce n'est pas un avis juridique : un déploiement réel avec de vraies données demanderait l'avis du délégué à la protection des données de la structure.

## Données du dépôt

Toutes fictives : noms tirés dans des listes, adresses en `example.org`, téléphones dans la plage `06 39 98 xx xx` réservée à la fiction, IBAN d'exemple. Aucun dossier réel n'a été utilisé. Un test (`test_donnees_du_depot_sont_fictives`) vérifie les adresses et les numéros.

## Données qu'un déploiement réel traiterait

Des données sur des enfants (identité, date de naissance, vaccinations) et sur leurs responsables (adresse, contact, quotient familial). Ce sont des données qui méritent une vigilance particulière.

## Mesures prévues dans le projet

| Principe | Mise en œuvre |
|---|---|
| Minimisation en entrée | e-mails, téléphones, IBAN, numéros de sécurité sociale remplacés par des jetons avant l'appel à l'API |
| Minimisation en sortie | le modèle ne renvoie que des statuts et des codes de pièces, pas de valeurs recopiées ; la consigne interdit les données personnelles dans les commentaires d'anomalie |
| Pas de donnée dans les rapports | les rapports JSON ne contiennent ni nom ni adresse e-mail (test automatique) |
| Pas de décision automatisée sur la personne | le système vérifie la complétude et envoie un rappel ; il n'accepte ni ne refuse aucune inscription. Les cas incertains vont à un agent |
| Contrôle humain | seuil de confiance, mail à un agent pour tout `a_verifier` et `erreur` |
| Traçabilité | prompt versionné (`prompts/extraction_v1.txt`), modèle et date inscrits dans chaque rapport, registre des usages de l'IA |
| Test sans risque | Mailpit capture tous les mails en local |

## Limites connues, à traiter avant un usage réel

- **Les noms en texte libre ne sont pas masqués.** Une expression régulière ne les repère pas. Pistes : reconnaissance d'entités nommées en local (Presidio, spaCy), ou modèle hébergé dans l'UE ou en local.
- **Transfert hors UE.** Les API de Claude et d'OpenAI sont opérées par des sociétés américaines. Il faudrait vérifier les conditions du contrat (traitement pour le compte du client, absence d'entraînement sur les données, localisation, clauses contractuelles types) avant d'y envoyer des données de mineurs.
- **Analyse d'impact.** Des données de mineurs traitées avec un outil d'IA appellent probablement une analyse d'impact (AIPD).
- **Durée de conservation.** Le projet ne purge rien : `data/sorties/` est écrasé à chaque exécution, mais aucune règle de suppression n'est implémentée.
- **Sécurité du poste et du conteneur.** n8n tourne en local sans authentification forte ; l'exposer sur un réseau demanderait de la durcir.
