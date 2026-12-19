import glob
import json
import os
import re
import tempfile
import unittest

from ia_dossiers import cli, evaluer, generer


class TestGenerationEtPipeline(unittest.TestCase):
    def test_generation_deterministe(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            for dossier in (a, b):
                generer.generer(os.path.join(dossier, "e"), os.path.join(dossier, "t"), graine=7)
            for chemin in glob.glob(os.path.join(a, "e", "*.txt")):
                with open(chemin, encoding="utf-8") as f1, \
                        open(os.path.join(b, "e", os.path.basename(chemin)), encoding="utf-8") as f2:
                    self.assertEqual(f1.read(), f2.read())

    def test_donnees_du_depot_sont_fictives(self):
        for chemin in glob.glob("data/entrees/*.txt"):
            with open(chemin, encoding="utf-8") as f:
                texte = f.read()
            self.assertIn("@example.org", texte)
            for tel in re.findall(r"06 [0-9]{2} [0-9]{2} [0-9]{2} [0-9]{2}", texte):
                self.assertTrue(tel.startswith("06 39 98"), tel)  # plage réservée à la fiction

    def test_chaine_complete_en_mock_et_evaluation(self):
        with tempfile.TemporaryDirectory() as sorties:
            cli.main(["--mode", "mock", "--sorties", sorties])
            self.assertEqual(len(glob.glob(os.path.join(sorties, "dossier_*.json"))), 12)
            self.assertTrue(os.path.exists(os.path.join(sorties, "resume.csv")))
            # aucune adresse e-mail dans les rapports : ils ne contiennent pas de donnée personnelle directe
            for chemin in glob.glob(os.path.join(sorties, "dossier_*.json")):
                with open(chemin, encoding="utf-8") as f:
                    self.assertNotIn("@", f.read())
            r = evaluer.evaluer(sorties, "data/attendu")
            self.assertEqual(r["total"], 12)
            # les formulaires structurés doivent être bien lus même par l'extracteur de mots-clés
            for nom in ("dossier_001", "dossier_004", "dossier_006", "dossier_007", "dossier_012"):
                with open(os.path.join(sorties, nom + ".json"), encoding="utf-8") as f:
                    obtenu = json.load(f)
                with open(os.path.join("data/attendu", nom + ".json"), encoding="utf-8") as f:
                    self.assertEqual(obtenu["decision"], json.load(f)["decision"], nom)

    def test_erreur_du_modele_ne_fait_pas_planter(self):
        from ia_dossiers.verification import resultat_erreur
        r = resultat_erreur("d1", "JSON invalide")
        self.assertEqual(r["decision"], "erreur")
        self.assertIn("d1", r["message_agent"])


if __name__ == "__main__":
    unittest.main()
