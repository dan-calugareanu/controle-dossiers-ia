import unittest

from ia_dossiers.anonymiser import premier_email, pseudonymiser


class TestPseudonymisation(unittest.TestCase):
    def test_masque_les_quatre_types(self):
        texte = ("Contact : jean.dupont@example.org ou 06 39 98 12 34. "
                 "RIB FR76 3000 6000 0112 3456 7890 189. NIR 2 84 12 75 123 456 78.")
        sortie, corr = pseudonymiser(texte)
        for valeur in corr.values():
            self.assertNotIn(valeur, sortie)
        for jeton in ("[EMAIL_1]", "[TEL_1]", "[IBAN_1]", "[NIR_1]"):
            self.assertIn(jeton, sortie)

    def test_meme_valeur_meme_jeton(self):
        sortie, corr = pseudonymiser("a@example.org puis b@example.org puis a@example.org")
        self.assertEqual(sortie, "[EMAIL_1] puis [EMAIL_2] puis [EMAIL_1]")
        self.assertEqual(corr["[EMAIL_2]"], "b@example.org")

    def test_formats_de_telephone(self):
        for tel in ("0639981234", "06.39.98.12.34", "+33 6 39 98 12 34", "06-39-98-12-34"):
            sortie, _ = pseudonymiser(f"Tel {tel} fin")
            self.assertEqual(sortie, "Tel [TEL_1] fin", tel)

    def test_ne_touche_pas_aux_dates_ni_aux_annees(self):
        texte = "Né le 15/03/2016, dépôt le 10/11/2026, facture de mars 2025."
        self.assertEqual(pseudonymiser(texte)[0], texte)

    def test_premier_email(self):
        _, corr = pseudonymiser("x@example.org et y@example.org")
        self.assertEqual(premier_email(corr), "x@example.org")
        self.assertIsNone(premier_email({}))


if __name__ == "__main__":
    unittest.main()
