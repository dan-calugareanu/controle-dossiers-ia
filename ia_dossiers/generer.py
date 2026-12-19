"""Génère des dossiers 100 % fictifs (et la réponse attendue pour chacun).

    python -m ia_dossiers.generer

Noms tirés au hasard dans des listes, adresses e-mail en example.org, numéros de téléphone
dans la plage 06 39 98 xx xx réservée à la fiction par l'ARCEP, IBAN d'exemple. Aucune donnée réelle.
Les dossiers sont écrits sous deux formes : un formulaire structuré et un courriel rédigé librement.
"""
import argparse
import json
import os
import random
import unicodedata

DOM, ASS, VAC, QF = "justificatif_domicile", "attestation_assurance", "carnet_vaccination", "avis_quotient_familial"
TOUTES = [DOM, ASS, VAC, QF]
ORDRE_CHAMPS = ["nom_enfant", "prenom_enfant", "date_naissance", "nom_responsable", "adresse",
                "email_responsable", "telephone_responsable"]

# (style, pièces fournies, options)
SCENARIOS = [
    ("formulaire", TOUTES, {}),
    ("courriel", TOUTES, {}),
    ("formulaire", TOUTES, {"iban": True}),
    ("formulaire", [DOM, VAC, QF], {"assurance_plus_tard": True}),
    ("courriel", [DOM, ASS], {"mentionner_manques": True}),
    ("formulaire", TOUTES, {"champs_absents": ["adresse"]}),
    ("formulaire", TOUTES, {"champs_illisibles": ["date_naissance"]}),
    ("formulaire", TOUTES, {"domicile_ancien": True}),
    ("courriel", [ASS], {"champs_absents": ["telephone_responsable"]}),
    ("formulaire", TOUTES, {"naissance_future": True}),
    ("courriel", TOUTES, {}),
    ("formulaire", TOUTES, {"champs_absents": ["telephone_responsable"]}),
]

ENFANTS = [("Léo", "m"), ("Inès", "f"), ("Hugo", "m"), ("Jade", "f"), ("Noé", "m"), ("Zoé", "f"),
           ("Lucas", "m"), ("Manon", "f"), ("Tom", "m"), ("Lina", "f"), ("Adam", "m"), ("Rose", "f")]
NOMS = ["Martin", "Bernard", "Dubois", "Moreau", "Laurent", "Simon", "Michel", "Lefèvre",
        "Garnier", "Faure", "Rousseau", "Blanc"]
RESPONSABLES = ["Camille", "Sophie", "Thomas", "Julie", "Nicolas", "Claire", "Antoine", "Émilie",
                "Pierre", "Marion", "Julien", "Sarah"]
RUES = ["rue des Lilas", "avenue du Parc", "rue Victor Hugo", "chemin des Écoliers", "place de la Mairie", "rue Pasteur"]
VILLES = [("91000", "Évry"), ("77000", "Melun"), ("78000", "Versailles"), ("94000", "Créteil")]

LIGNES_FORMULAIRE = {
    DOM: "Facture d'électricité d'octobre 2026",
    ASS: "Attestation d'assurance extrascolaire (MAIF), valable jusqu'en 2027",
    VAC: "Copie du carnet de vaccination (pages vaccins)",
    QF: "Attestation CAF avec quotient familial 2026",
}
PHRASES_COURRIEL = {
    DOM: ["la facture EDF d'octobre", "ma quittance de loyer d'octobre 2026", "une facture d'eau de novembre"],
    ASS: ["l'attestation d'assurance de la MAIF", "notre attestation d'assurance scolaire et extrascolaire"],
    VAC: ["les pages vaccins du carnet de santé", "la copie du carnet de vaccination"],
    QF: ["l'attestation de la CAF avec le quotient familial", "notre attestation CAF"],
}


def _ascii(s):
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower().replace(" ", "")


def _liste(elements):
    if len(elements) <= 1:
        return "".join(elements)
    return ", ".join(elements[:-1]) + " et " + elements[-1]


def _attendu(pieces, options):
    champs = [c for c in ORDRE_CHAMPS if c in options.get("champs_absents", []) + options.get("champs_illisibles", [])]
    manquantes = [p for p in TOUTES if p not in pieces]
    invalides = [DOM] if options.get("domicile_ancien") else []
    if options.get("naissance_future"):
        decision = "a_verifier"
    elif champs or manquantes or invalides:
        decision = "incomplet"
    else:
        decision = "complet"
    return {"decision": decision, "champs_manquants": champs, "pieces_manquantes": manquantes,
            "pieces_invalides": invalides}


def _formulaire(d, pieces, options):
    v = {
        "nom_enfant": d["nom"], "prenom_enfant": d["prenom"], "date_naissance": d["naissance"],
        "nom_responsable": f"{d['resp']} {d['nom']}", "adresse": d["adresse"],
        "email_responsable": d["email"], "telephone_responsable": d["tel"],
    }
    for c in options.get("champs_absents", []):
        v[c] = ""
    for c in options.get("champs_illisibles", []):
        v[c] = "(écriture illisible sur le scan)"
    lignes = ["DOSSIER D'INSCRIPTION - ACCUEIL DE LOISIRS", f"Date de dépôt : {d['depot']}", "",
              f"Nom de l'enfant : {v['nom_enfant']}", f"Prénom de l'enfant : {v['prenom_enfant']}",
              f"Date de naissance : {v['date_naissance']}", f"Nom du responsable : {v['nom_responsable']}",
              f"Adresse : {v['adresse']}", f"E-mail : {v['email_responsable']}",
              f"Téléphone : {v['telephone_responsable']}"]
    if options.get("iban"):
        lignes.append("RIB pour le prélèvement : FR76 3000 6000 0112 3456 7890 189")
    lignes += ["", "Pièces jointes :"]
    for p in pieces:
        if p == DOM and options.get("domicile_ancien"):
            lignes.append("- Quittance de loyer de mars 2025")
        else:
            lignes.append("- " + LIGNES_FORMULAIRE[p])
    if options.get("assurance_plus_tard"):
        lignes += ["", "Pièces à fournir ultérieurement : attestation d'assurance (souscription en cours)"]
    return "\n".join(lignes) + "\n"


def _courriel(d, pieces, options, rng):
    absents = options.get("champs_absents", [])
    lien = "mon fils" if d["genre"] == "m" else "ma fille"
    ne = "né" if d["genre"] == "m" else "née"
    phrase1 = f"Je souhaite inscrire {lien} {d['prenom']} {d['nom']}, {ne} le {d['naissance']}, à l'accueil de loisirs."
    if "adresse" not in absents:
        phrase1 += f" Nous habitons {d['adresse']}."
    if "telephone_responsable" in absents:
        phrase1 += f" Vous pouvez me joindre à {d['email']}."
    else:
        phrase1 += f" Vous pouvez me joindre au {d['tel']} ou à {d['email']}."
    fournies = []
    for p in pieces:
        if p == DOM and options.get("domicile_ancien"):
            fournies.append("ma quittance de loyer de mars 2025")
        else:
            fournies.append(rng.choice(PHRASES_COURRIEL[p]))
    corps = [f"Objet : Inscription à l'accueil de loisirs - {d['prenom']} {d['nom']}",
             f"Date de dépôt : {d['depot']}", "", "Bonjour,", "", phrase1, "",
             f"Vous trouverez en pièces jointes {_liste(fournies)}."]
    if options.get("mentionner_manques"):
        manquantes = [PHRASES_COURRIEL[p][0] for p in TOUTES if p not in pieces]
        corps.append(f"Je n'ai pas encore reçu {_liste(manquantes)}, je vous les envoie dès que possible.")
    corps += ["", "Cordialement,", f"{d['resp']} {d['nom']}"]
    return "\n".join(corps) + "\n"


def generer(dossier_entrees, dossier_attendu, graine=2026):
    rng = random.Random(graine)
    n = len(SCENARIOS)
    enfants = rng.sample(ENFANTS, n)
    noms = rng.sample(NOMS, n)
    resps = rng.sample(RESPONSABLES, n)
    os.makedirs(dossier_entrees, exist_ok=True)
    os.makedirs(dossier_attendu, exist_ok=True)
    for i, (style, pieces, options) in enumerate(SCENARIOS, start=1):
        prenom, genre = enfants[i - 1]
        cp, ville = rng.choice(VILLES)
        annee = 2031 if options.get("naissance_future") else rng.randint(2014, 2020)
        d = {
            "prenom": prenom, "genre": genre, "nom": noms[i - 1], "resp": resps[i - 1],
            "naissance": f"{rng.randint(1, 28):02d}/{rng.randint(1, 12):02d}/{annee}",
            "adresse": f"{rng.randint(2, 60)} {rng.choice(RUES)}, {cp} {ville}",
            "email": f"{_ascii(resps[i - 1])}.{_ascii(noms[i - 1])}@example.org",
            "tel": f"06 39 98 {rng.randint(0, 99):02d} {rng.randint(0, 99):02d}",
            "depot": f"{9 + i:02d}/11/2026",
        }
        texte = _formulaire(d, pieces, options) if style == "formulaire" else _courriel(d, pieces, options, rng)
        nom = f"dossier_{i:03d}"
        with open(os.path.join(dossier_entrees, nom + ".txt"), "w", encoding="utf-8") as f:
            f.write(texte)
        with open(os.path.join(dossier_attendu, nom + ".json"), "w", encoding="utf-8") as f:
            json.dump(_attendu(pieces, options), f, ensure_ascii=False, indent=2)


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--entrees", default="data/entrees")
    p.add_argument("--attendu", default="data/attendu")
    p.add_argument("--graine", type=int, default=2026)
    a = p.parse_args(argv)
    generer(a.entrees, a.attendu, a.graine)
    print(f"{len(SCENARIOS)} dossiers écrits dans {a.entrees}")


if __name__ == "__main__":
    main()
