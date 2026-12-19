"""Appel au modèle (Claude ou OpenAI) et extracteur "mock" pour tourner hors ligne.

Les appels réseau n'utilisent que la bibliothèque standard.
"""
import json
import re
import urllib.request


def charger_prompt(chemin, regles):
    with open(chemin, encoding="utf-8") as f:
        prompt = f.read()
    champs = "\n".join(f"- {c} : {d}" for c, d in regles["champs_obligatoires"].items())
    pieces = "\n".join(f"- {c} : {d}" for c, d in regles["pieces_obligatoires"].items())
    return prompt.replace("{{CHAMPS}}", champs).replace("{{PIECES}}", pieces)


def _post(url, entetes, corps, timeout):
    req = urllib.request.Request(url, data=json.dumps(corps).encode("utf-8"), headers=entetes, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as reponse:
        return json.load(reponse)


def appeler_claude(systeme, texte, modele, cle, timeout=60):
    data = _post(
        "https://api.anthropic.com/v1/messages",
        {"content-type": "application/json", "x-api-key": cle, "anthropic-version": "2023-06-01"},
        {"model": modele, "max_tokens": 1000, "system": systeme,
         "messages": [{"role": "user", "content": texte}]},
        timeout,
    )
    return "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")


def appeler_openai(systeme, texte, modele, cle, timeout=60):
    data = _post(
        "https://api.openai.com/v1/chat/completions",
        {"content-type": "application/json", "authorization": f"Bearer {cle}"},
        {"model": modele,
         "messages": [{"role": "system", "content": systeme}, {"role": "user", "content": texte}],
         "response_format": {"type": "json_object"}},
        timeout,
    )
    return data["choices"][0]["message"]["content"]


# ---------------------------------------------------------------------------
# Extracteur "mock" : des règles de mots-clés, PAS de l'IA.
# Il sert à tester toute la chaîne sans clé d'API et de point de comparaison
# (voir README, section Évaluation). Il lit bien les formulaires structurés
# et se trompe volontairement sur les courriels rédigés librement.
# ---------------------------------------------------------------------------
_LIBELLES = {
    "nom_enfant": "nom de l'enfant",
    "prenom_enfant": "prénom de l'enfant",
    "date_naissance": "date de naissance",
    "nom_responsable": "nom du responsable",
    "adresse": "adresse",
    "email_responsable": "e-mail",
    "telephone_responsable": "téléphone",
}
_MOTS_PIECES = {
    "justificatif_domicile": ("facture", "quittance", "justificatif de domicile"),
    "attestation_assurance": ("assurance", "maif"),
    "carnet_vaccination": ("vaccin", "carnet"),
    "avis_quotient_familial": ("quotient", "caf"),
}
_NEGATIONS = ("manque", "pas de", "pas pu", "pas encore", "n'ai pas", "à venir", "ultérieurement")


def extraire_mock(texte, regles):
    minuscule = texte.lower()
    champs = {}
    nb_lignes = 0
    for code in regles["champs_obligatoires"]:
        libelle = _LIBELLES.get(code, code)
        m = re.search(rf"^{re.escape(libelle)}\s*:(.*)$", minuscule, re.MULTILINE)
        if m:
            nb_lignes += 1
            valeur = m.group(1).strip()
            champs[code] = "absent" if not valeur else ("illisible" if "illisible" in valeur else "present")
        elif code == "email_responsable" and "[email_" in minuscule:
            champs[code] = "present"
        elif code == "telephone_responsable" and "[tel_" in minuscule:
            champs[code] = "present"
        else:
            champs[code] = "absent"

    fournies, anomalies = [], []
    phrases = re.split(r"[.\n]", minuscule)
    for code in regles["pieces_obligatoires"]:
        for phrase in phrases:
            if any(n in phrase for n in _NEGATIONS):
                continue
            if any(mot in phrase for mot in _MOTS_PIECES.get(code, ())):
                if code not in fournies:
                    fournies.append(code)
                if "expir" in phrase:
                    anomalies.append({"piece": code, "type": "expiree", "detail": "pièce signalée comme expirée"})
    return json.dumps({
        "champs": champs,
        "pieces_fournies": fournies,
        "anomalies": anomalies,
        "confiance": 0.9 if nb_lignes >= 5 else 0.6,
    })
