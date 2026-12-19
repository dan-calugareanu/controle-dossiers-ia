import json
import unittest

from ia_dossiers.verification import extraire_json, valider, verifier

with open("config/regles.json", encoding="utf-8") as f:
    REGLES = json.load(f)

TOUS_PRESENTS = {c: "present" for c in REGLES["champs_obligatoires"]}
TOUTES_PIECES = list(REGLES["pieces_obligatoires"])


def ext(champs=None, pieces=None, anomalies=None, confiance=0.9):
    return {"champs": {**TOUS_PRESENTS, **(champs or {})},
            "pieces_fournies": TOUTES_PIECES if pieces is None else pieces,
            "anomalies": anomalies or [], "confiance": confiance}


class TestDecision(unittest.TestCase):
    def test_complet(self):
        r = verifier(ext(), REGLES, "d1", "a@example.org")
        self.assertEqual(r["decision"], "complet")
        self.assertIsNone(r["message_relance"])

    def test_piece_manquante_donne_une_relance(self):
        r = verifier(ext(pieces=["justificatif_domicile"]), REGLES, "d1", "a@example.org")
        self.assertEqual(r["decision"], "incomplet")
        self.assertEqual(r["pieces_manquantes"], ["attestation_assurance", "carnet_vaccination", "avis_quotient_familial"])
        self.assertIn("Pièce manquante", r["message_relance"])

    def test_champ_illisible_compte_comme_manquant(self):
        r = verifier(ext(champs={"date_naissance": "illisible"}), REGLES, "d1", "a@example.org")
        self.assertEqual(r["champs_manquants"], ["date_naissance"])
        self.assertEqual(r["decision"], "incomplet")

    def test_piece_expiree_est_invalide_pas_manquante(self):
        a = [{"piece": "justificatif_domicile", "type": "expiree", "detail": "trop ancien"}]
        r = verifier(ext(anomalies=a), REGLES, "d1", "a@example.org")
        self.assertEqual(r["pieces_invalides"], ["justificatif_domicile"])
        self.assertEqual(r["pieces_manquantes"], [])
        self.assertEqual(r["decision"], "incomplet")
        self.assertIn("à remplacer", r["message_relance"])

    def test_confiance_faible_passe_la_main_a_un_humain(self):
        r = verifier(ext(pieces=[], confiance=0.5), REGLES, "d1", "a@example.org")
        self.assertEqual(r["decision"], "a_verifier")
        self.assertIsNone(r["message_relance"])  # pas de relance automatique si on n'est pas sûr
        self.assertIn("confiance faible", r["raisons"][0])

    def test_incoherence_passe_la_main_a_un_humain(self):
        a = [{"piece": None, "type": "incoherence", "detail": "date impossible"}]
        self.assertEqual(verifier(ext(anomalies=a), REGLES, "d1", "a@example.org")["decision"], "a_verifier")

    def test_sans_adresse_mail_pas_de_relance(self):
        r = verifier(ext(pieces=[]), REGLES, "d1", None)
        self.assertEqual(r["decision"], "a_verifier")
        self.assertIn("adresse e-mail", r["raisons"][0])

    def test_type_d_anomalie_inconnu_devient_autre(self):
        a = [{"piece": None, "type": "bizarre", "detail": "?"}]
        self.assertEqual(valider(ext(anomalies=a), REGLES)["anomalies"][0]["type"], "autre")


class TestValidation(unittest.TestCase):
    def test_reponses_mal_formees(self):
        mauvaises = [
            [],
            {"champs": {}},
            {**ext(), "confiance": 1.5},
            {**ext(), "confiance": True},
            {**ext(), "champs": {**TOUS_PRESENTS, "adresse": "peut-etre"}},
            {**ext(), "pieces_fournies": "tout"},
        ]
        for m in mauvaises:
            with self.assertRaises(ValueError, msg=str(m)):
                valider(m, REGLES)

    def test_extraire_json_tolere_le_texte_autour(self):
        self.assertEqual(extraire_json('Voici :\n```json\n{"a": 1}\n```'), {"a": 1})
        with self.assertRaises(ValueError):
            extraire_json("pas de json ici")
        with self.assertRaises(ValueError):
            extraire_json("{pas: valide}")


if __name__ == "__main__":
    unittest.main()
