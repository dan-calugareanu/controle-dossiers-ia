"""Validation de la réponse du modèle et décision de complétude.

Le modèle ne décide rien : il relève ce qui est présent. La décision (complet / incomplet /
à vérifier) est prise ici, par des règles lisibles et testables.
Même logique dans workflows/code/analyser.js.
"""
import json

STATUTS = ("present", "absent", "illisible")
TYPES_ANOMALIE = ("expiree", "illisible", "incoherence", "autre")


def extraire_json(texte):
    t = texte.strip()
    debut, fin = t.find("{"), t.rfind("}")
    if debut == -1 or fin <= debut:
        raise ValueError("aucun objet JSON dans la réponse")
    try:
        return json.loads(t[debut:fin + 1])
    except json.JSONDecodeError as e:
        raise ValueError(f"JSON invalide : {e.msg}")


def valider(ext, regles):
    """Contrôle la forme de la réponse et renvoie une version normalisée."""
    if not isinstance(ext, dict):
        raise ValueError("la réponse n'est pas un objet JSON")
    champs = ext.get("champs")
    if not isinstance(champs, dict):
        raise ValueError("clé 'champs' absente")
    for code in regles["champs_obligatoires"]:
        if champs.get(code) not in STATUTS:
            raise ValueError(f"statut invalide pour '{code}'")
    pieces = ext.get("pieces_fournies")
    if not isinstance(pieces, list):
        raise ValueError("clé 'pieces_fournies' absente")
    conf = ext.get("confiance")
    if isinstance(conf, bool) or not isinstance(conf, (int, float)) or not 0 <= conf <= 1:
        raise ValueError("'confiance' doit être un nombre entre 0 et 1")
    anomalies = ext.get("anomalies", [])
    if not isinstance(anomalies, list):
        raise ValueError("'anomalies' doit être une liste")
    propres = []
    for a in anomalies:
        if not isinstance(a, dict):
            continue
        piece = a.get("piece")
        type_ = a.get("type")
        propres.append({
            "piece": piece if isinstance(piece, str) else None,
            "type": type_ if type_ in TYPES_ANOMALIE else "autre",
            "detail": str(a.get("detail", ""))[:200],
        })
    return {
        "champs": champs,
        "pieces_fournies": [p for p in pieces if isinstance(p, str)],
        "anomalies": propres,
        "confiance": conf,
    }


def message_relance(champs_m, pieces_m, pieces_i, regles):
    lignes = []
    for c in champs_m:
        lignes.append(f"- Information manquante ou illisible : {regles['champs_obligatoires'][c]}")
    for p in pieces_m:
        lignes.append(f"- Pièce manquante : {regles['pieces_obligatoires'][p]}")
    for p in pieces_i:
        lignes.append(f"- Pièce à remplacer (expirée ou illisible) : {regles['pieces_obligatoires'][p]}")
    return (
        "Bonjour,\n\n"
        "Nous avons examiné votre dossier d'inscription à l'accueil de loisirs. "
        "Pour pouvoir le traiter, il nous faut encore :\n\n"
        + "\n".join(lignes)
        + "\n\nMerci de nous répondre en joignant ces éléments.\n\n"
        "Cordialement,\nLe service Enfance\n\n"
        "Ce message a été préparé automatiquement. Votre dossier sera examiné par un agent."
    )


def verifier(extraction, regles, dossier, contact_email=None):
    ext = valider(extraction, regles)
    champs_manquants = [c for c in regles["champs_obligatoires"] if ext["champs"][c] != "present"]
    fournies = set(ext["pieces_fournies"])
    pieces_manquantes = [p for p in regles["pieces_obligatoires"] if p not in fournies]
    invalides = {a["piece"] for a in ext["anomalies"] if a["type"] in ("expiree", "illisible") and a["piece"]}
    pieces_invalides = [p for p in regles["pieces_obligatoires"] if p in fournies and p in invalides]

    raisons = []
    if ext["confiance"] < regles["seuil_confiance"]:
        raisons.append(f"confiance faible ({ext['confiance']:.2f})")
    for a in ext["anomalies"]:
        if a["type"] in ("incoherence", "autre"):
            raisons.append(f"anomalie ({a['type']}) : {a['detail']}" if a["detail"] else f"anomalie ({a['type']})")

    manque = bool(champs_manquants or pieces_manquantes or pieces_invalides)
    if raisons:
        decision = "a_verifier"
    elif manque:
        if contact_email:
            decision = "incomplet"
        else:
            decision = "a_verifier"
            raisons.append("aucune adresse e-mail trouvée pour envoyer la relance")
    else:
        decision = "complet"

    return {
        "dossier": dossier,
        "decision": decision,
        "champs_manquants": champs_manquants,
        "pieces_manquantes": pieces_manquantes,
        "pieces_invalides": pieces_invalides,
        "anomalies": ext["anomalies"],
        "confiance": ext["confiance"],
        "raisons": raisons,
        "message_relance": message_relance(champs_manquants, pieces_manquantes, pieces_invalides, regles)
        if decision == "incomplet" else None,
        "message_agent": (
            f"Dossier {dossier} : vérification humaine nécessaire.\nRaisons :\n"
            + "\n".join(f"- {r}" for r in raisons)
        ) if decision == "a_verifier" else None,
    }


def resultat_erreur(dossier, erreur):
    return {
        "dossier": dossier,
        "decision": "erreur",
        "erreur": str(erreur),
        "message_agent": f"Dossier {dossier} : la réponse du modèle n'a pas pu être exploitée ({erreur}).",
    }
