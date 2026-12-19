"""Assemble workflows/controle_dossiers.json à partir de workflows/code/*.js et du prompt.

    python workflows/construire_workflow.py

Pourquoi un script : le code des nœuds reste lisible (fichiers .js testables avec node),
et le JSON importé dans n8n est toujours généré à partir de ces mêmes fichiers.
"""
import json
import os
import uuid

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def lire(chemin):
    with open(os.path.join(RACINE, chemin), encoding="utf-8") as f:
        return f.read()


def code(nom):
    texte = lire(f"workflows/code/{nom}.js")
    if "__PROMPT__" in texte:
        texte = texte.replace("__PROMPT__", json.dumps(lire("prompts/extraction_v1.txt"), ensure_ascii=False))
    return texte


def id_stable(nom):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "controle-dossiers-ia/" + nom))


def noeud(nom, type_, version, position, parametres, **extra):
    n = {"parameters": parametres, "id": id_stable(nom), "name": nom, "type": type_,
         "typeVersion": version, "position": position}
    n.update(extra)
    return n


def condition(valeur):
    return {
        "conditions": {
            "options": {"caseSensitive": True, "leftValue": "", "typeValidation": "strict", "version": 2},
            "conditions": [{
                "id": id_stable("cond-" + valeur),
                "leftValue": "={{ $json.decision }}",
                "rightValue": valeur,
                "operator": {"type": "string", "operation": "equals"},
            }],
            "combinator": "and",
        },
        "renameOutput": True,
        "outputKey": valeur,
    }


SMTP = {"smtp": {"id": "A_REMPLACER", "name": "SMTP Mailpit"}}
NOTE_1 = (
    "## Contrôle de dossiers par IA\n"
    "1. Créer le credential **Header Auth** « Anthropic API key » (Name : x-api-key, Value : votre clé)\n"
    "2. Créer le credential **SMTP** « SMTP Mailpit » (host : mailpit, port : 1025, SSL désactivé)\n"
    "3. Ouvrir chaque nœud signalé en rouge et choisir le credential\n"
    "4. Exécuter : les rapports arrivent dans data/sorties/, les mails dans http://localhost:8025"
)
NOTE_2 = (
    "**Le modèle ne décide pas.** Il relève ce qui est présent dans le dossier ; la décision "
    "(complet / incomplet / à vérifier) est prise dans « Analyser la réponse » par des règles lisibles.\n\n"
    "Les e-mails, téléphones, IBAN et n° de sécu sont masqués avant l'appel à l'API."
)


def construire():
    noeuds = [
        noeud("Lancer le contrôle", "n8n-nodes-base.manualTrigger", 1, [0, 300], {}),
        noeud("Lire les règles", "n8n-nodes-base.readWriteFile", 1, [220, 300],
              {"fileSelector": "/files/config/regles.json", "options": {}}),
        noeud("Charger les règles", "n8n-nodes-base.code", 2, [440, 300], {"jsCode": code("charger_regles")}),
        noeud("Lire les dossiers", "n8n-nodes-base.readWriteFile", 1, [660, 300],
              {"fileSelector": "/files/data/entrees/*.txt", "options": {}}),
        noeud("Pseudonymiser", "n8n-nodes-base.code", 2, [880, 300], {"jsCode": code("pseudonymiser")}),
        noeud("Préparer la requête", "n8n-nodes-base.code", 2, [1100, 300], {"jsCode": code("preparer_requete")}),
        noeud("Appel API Claude", "n8n-nodes-base.httpRequest", 4.2, [1320, 300], {
            "method": "POST",
            "url": "https://api.anthropic.com/v1/messages",
            "authentication": "genericCredentialType",
            "genericAuthType": "httpHeaderAuth",
            "sendHeaders": True,
            "headerParameters": {"parameters": [{"name": "anthropic-version", "value": "2023-06-01"}]},
            "sendBody": True,
            "specifyBody": "json",
            "jsonBody": "={{ JSON.stringify($json.requete_api) }}",
            "options": {"timeout": 60000},
        },
            credentials={"httpHeaderAuth": {"id": "A_REMPLACER", "name": "Anthropic API key"}},
            onError="continueErrorOutput", retryOnFail=True, maxTries=3, waitBetweenTries=2000),
        noeud("Analyser la réponse", "n8n-nodes-base.code", 2, [1540, 200], {"jsCode": code("analyser")}),
        noeud("Aiguillage", "n8n-nodes-base.switch", 3.2, [1760, 100], {
            "rules": {"values": [condition("incomplet"), condition("a_verifier"), condition("erreur")]},
            "options": {},
        }),
        noeud("Relance au responsable", "n8n-nodes-base.emailSend", 2.1, [1980, 0], {
            "fromEmail": "dossiers@example.org",
            "toEmail": "={{ $('Pseudonymiser').item.json.contact_email }}",
            "subject": "Votre dossier d'inscription est incomplet",
            "emailFormat": "text",
            "text": "={{ $json.message_relance }}",
            "options": {},
        }, credentials=SMTP),
        noeud("Signaler à un agent", "n8n-nodes-base.emailSend", 2.1, [1980, 200], {
            "fromEmail": "dossiers@example.org",
            "toEmail": "agent@example.org",
            "subject": "={{ 'Dossier ' + $json.dossier + ' : vérification nécessaire' }}",
            "emailFormat": "text",
            "text": "={{ $json.message_agent }}",
            "options": {},
        }, credentials=SMTP),
        noeud("Alerte erreur API", "n8n-nodes-base.emailSend", 2.1, [1540, 480], {
            "fromEmail": "dossiers@example.org",
            "toEmail": "agent@example.org",
            "subject": "Contrôle de dossiers : erreur lors de l'appel à l'API",
            "emailFormat": "text",
            "text": "={{ 'Le dossier ' + ($('Pseudonymiser').item.json.dossier || 'inconnu') + ' n a pas pu être analysé : ' + JSON.stringify($json.error || $json) }}",
            "options": {},
        }, credentials=SMTP),
        noeud("Préparer le rapport", "n8n-nodes-base.convertToFile", 1.1, [1760, 400], {
            "operation": "toJson",
            "mode": "each",
            "options": {"fileName": "={{ $json.dossier }}.json", "format": True},
        }),
        noeud("Écrire le rapport", "n8n-nodes-base.readWriteFile", 1, [1980, 400], {
            "operation": "write",
            "fileName": "=/files/data/sorties/{{ $binary.data.fileName }}",
            "dataPropertyName": "data",
            "options": {},
        }),
        noeud("Note : mise en route", "n8n-nodes-base.stickyNote", 1, [0, 0],
              {"content": NOTE_1, "height": 260, "width": 560}),
        noeud("Note : principe", "n8n-nodes-base.stickyNote", 1, [880, 520],
              {"content": NOTE_2, "height": 180, "width": 420}),
    ]
    liaison = lambda cible: {"node": cible, "type": "main", "index": 0}
    connexions = {
        "Lancer le contrôle": {"main": [[liaison("Lire les règles")]]},
        "Lire les règles": {"main": [[liaison("Charger les règles")]]},
        "Charger les règles": {"main": [[liaison("Lire les dossiers")]]},
        "Lire les dossiers": {"main": [[liaison("Pseudonymiser")]]},
        "Pseudonymiser": {"main": [[liaison("Préparer la requête")]]},
        "Préparer la requête": {"main": [[liaison("Appel API Claude")]]},
        "Appel API Claude": {"main": [[liaison("Analyser la réponse")], [liaison("Alerte erreur API")]]},
        "Analyser la réponse": {"main": [[liaison("Aiguillage"), liaison("Préparer le rapport")]]},
        "Aiguillage": {"main": [[liaison("Relance au responsable")],
                                [liaison("Signaler à un agent")],
                                [liaison("Signaler à un agent")]]},
        "Préparer le rapport": {"main": [[liaison("Écrire le rapport")]]},
    }
    return {
        "name": "Contrôle de dossiers par IA",
        "nodes": noeuds,
        "connections": connexions,
        "active": False,
        "settings": {"executionOrder": "v1"},
        "pinData": {},
    }


if __name__ == "__main__":
    chemin = os.path.join(RACINE, "workflows", "controle_dossiers.json")
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(construire(), f, ensure_ascii=False, indent=2)
        f.write("\n")
    print("écrit :", os.path.relpath(chemin, RACINE))
