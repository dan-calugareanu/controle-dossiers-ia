"""Pseudonymisation par expressions régulières, avant tout envoi à une API.

Ce qui est masqué : e-mails, IBAN, numéros de sécurité sociale, téléphones français.
Ce qui ne l'est PAS : les noms et prénoms écrits dans un texte libre. Une regex ne sait pas
les repérer de façon fiable ; pour de vraies données il faudrait un outil de reconnaissance
d'entités (type Presidio) ou un modèle hébergé en local. Voir docs/rgpd.md.

Les mêmes motifs sont repris dans workflows/code/pseudonymiser.js : si on modifie l'un,
modifier l'autre (tests/test_parite_js.py vérifie qu'ils donnent le même résultat).
"""
import re

MOTIFS = [
    ("EMAIL", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", re.ASCII)),
    ("IBAN", re.compile(r"\b[A-Z]{2}[0-9]{2}(?: ?[A-Z0-9]{4}){3,7}(?: ?[A-Z0-9]{1,3})?\b", re.ASCII)),
    ("NIR", re.compile(r"(?<![0-9])[12] ?[0-9]{2} ?[0-9]{2} ?[0-9]{2} ?[0-9]{3} ?[0-9]{3}(?: ?[0-9]{2})?(?![0-9])", re.ASCII)),
    ("TEL", re.compile(r"(?<![0-9])(?:(?:\+33|0033)[ .-]?[1-9]|0[1-9])(?:[ .-]?[0-9]{2}){4}(?![0-9])", re.ASCII)),
]


def pseudonymiser(texte):
    """Retourne (texte_pseudonymisé, correspondances) avec correspondances = {jeton: valeur}."""
    correspondances = {}
    for type_, motif in MOTIFS:
        deja = {}

        def remplacer(m, type_=type_, deja=deja):
            valeur = m.group(0)
            if valeur not in deja:
                deja[valeur] = f"[{type_}_{len(deja) + 1}]"
                correspondances[deja[valeur]] = valeur
            return deja[valeur]

        texte = motif.sub(remplacer, texte)
    return texte, correspondances


def premier_email(correspondances):
    for jeton, valeur in correspondances.items():
        if jeton.startswith("[EMAIL_"):
            return valeur
    return None
