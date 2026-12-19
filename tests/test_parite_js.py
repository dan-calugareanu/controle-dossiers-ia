"""Vérifie que le code des nœuds n8n (JavaScript) donne exactement les mêmes résultats que la version Python.
Ignoré si node n'est pas installé."""
import glob
import json
import os
import shutil
import subprocess
import unittest

from ia_dossiers.anonymiser import premier_email, pseudonymiser
from ia_dossiers.extraction import charger_prompt, extraire_mock
from ia_dossiers.verification import extraire_json, verifier

with open("config/regles.json", encoding="utf-8") as f:
    REGLES = json.load(f)
HARNAIS = os.path.join(os.path.dirname(__file__), "harnais_n8n.mjs")


def node(spec):
    sortie = subprocess.run(["node", HARNAIS], input=json.dumps(spec), capture_output=True, text=True, check=True)
    return json.loads(sortie.stdout)


@unittest.skipUnless(shutil.which("node"), "node absent")
class TestParite(unittest.TestCase):
    def dossiers(self):
        for chemin in sorted(glob.glob("data/entrees/*.txt")):
            with open(chemin, encoding="utf-8") as f:
                yield os.path.basename(chemin), f.read()

    def test_pseudonymisation(self):
        dossiers = list(self.dossiers())
        sortie = node({"noeud": "pseudonymiser",
                       "items": [{"fileName": n, "texte": t} for n, t in dossiers]})
        for (nom, texte), s in zip(dossiers, sortie):
            pseudo, corr = pseudonymiser(texte)
            self.assertEqual(s["json"]["texte_pseudonymise"], pseudo, nom)
            self.assertEqual(s["json"]["contact_email"], premier_email(corr), nom)
            self.assertEqual(s["json"]["dossier"], nom[:-4])

    def test_texte_edge_cases(self):
        texte = ("a@example.org, b@example.org, a@example.org. 0639981234 / +33 6 39 98 12 34. "
                 "FR76 3000 6000 0112 3456 7890 189 et 2 84 12 75 123 456 78. Né le 15/03/2016.")
        sortie = node({"noeud": "pseudonymiser", "items": [{"fileName": "x.txt", "texte": texte}]})
        self.assertEqual(sortie[0]["json"]["texte_pseudonymise"], pseudonymiser(texte)[0])

    def test_prompt_identique(self):
        sortie = node({"noeud": "preparer_requete",
                       "items": [{"json": {"dossier": "d", "texte_pseudonymise": "bonjour"}}],
                       "noeuds": {"Charger les règles": [{"json": {"regles": REGLES}}]}})
        requete = sortie[0]["json"]["requete_api"]
        self.assertEqual(requete["system"], charger_prompt("prompts/extraction_v1.txt", REGLES))
        self.assertEqual(requete["messages"][0]["content"], "bonjour")
        self.assertNotIn("{{", requete["system"])

    def cas_analyse(self):
        """Réponses de modèle variées, y compris cassées."""
        tous = {c: "present" for c in REGLES["champs_obligatoires"]}
        pieces = list(REGLES["pieces_obligatoires"])
        base = {"champs": tous, "pieces_fournies": pieces, "anomalies": [], "confiance": 0.92}
        yield "complet", json.dumps(base), "a@example.org"
        yield "avec fences", "Voici :\n```json\n" + json.dumps(base) + "\n```", "a@example.org"
        yield "manque", json.dumps({**base, "pieces_fournies": pieces[:1],
                                    "champs": {**tous, "adresse": "absent", "date_naissance": "illisible"}}), "a@example.org"
        yield "expiree", json.dumps({**base, "anomalies": [{"piece": "justificatif_domicile", "type": "expiree", "detail": "ancien"}]}), "a@example.org"
        yield "incoherence", json.dumps({**base, "anomalies": [{"piece": None, "type": "incoherence", "detail": "date impossible"}]}), "a@example.org"
        yield "type inconnu", json.dumps({**base, "anomalies": [{"piece": None, "type": "zzz", "detail": "x"}]}), "a@example.org"
        yield "confiance faible", json.dumps({**base, "confiance": 0.55}), "a@example.org"
        yield "sans mail", json.dumps({**base, "pieces_fournies": []}), None
        yield "json casse", "{pas du json}", "a@example.org"
        yield "sans json", "Désolé, je ne peux pas.", "a@example.org"
        yield "statut invalide", json.dumps({**base, "champs": {**tous, "adresse": "peut-etre"}}), "a@example.org"
        for nom, texte in self.dossiers():
            yield "mock " + nom, extraire_mock(pseudonymiser(texte)[0], REGLES), premier_email(pseudonymiser(texte)[1])

    def test_decisions_identiques(self):
        for nom, reponse, email in self.cas_analyse():
            sortie = node({
                "noeud": "analyser",
                "items": [{"json": {"content": [{"type": "text", "text": reponse}]}}],
                "noeuds": {
                    "Charger les règles": [{"json": {"regles": REGLES}}],
                    "Préparer la requête": [{"json": {"dossier": "d1", "contact_email": email,
                                                      "requete_api": {"model": "test"}}}],
                },
            })[0]["json"]
            try:
                attendu = verifier(extraire_json(reponse), REGLES, "d1", email)
            except ValueError:
                self.assertEqual(sortie["decision"], "erreur", nom)
                continue
            sortie.pop("modele"), sortie.pop("date")
            self.assertEqual(sortie, attendu, nom)


if __name__ == "__main__":
    unittest.main()
