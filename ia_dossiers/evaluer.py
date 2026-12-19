"""Compare les sorties aux réponses attendues (data/attendu/) et affiche des scores simples.

    python -m ia_dossiers.evaluer
"""
import argparse
import glob
import json
import os


def evaluer(dossier_sorties, dossier_attendu):
    total = bonne_decision = listes_exactes = 0
    erreurs = []
    for chemin in sorted(glob.glob(os.path.join(dossier_attendu, "*.json"))):
        nom = os.path.basename(chemin)
        sortie_chemin = os.path.join(dossier_sorties, nom)
        if not os.path.exists(sortie_chemin):
            continue
        with open(chemin, encoding="utf-8") as f:
            attendu = json.load(f)
        with open(sortie_chemin, encoding="utf-8") as f:
            obtenu = json.load(f)
        total += 1
        if obtenu["decision"] == attendu["decision"]:
            bonne_decision += 1
        else:
            erreurs.append((nom[:-5], attendu["decision"], obtenu["decision"]))
        cles = ("champs_manquants", "pieces_manquantes", "pieces_invalides")
        if all(sorted(obtenu.get(k, [])) == sorted(attendu[k]) for k in cles):
            listes_exactes += 1
    return {"total": total, "bonne_decision": bonne_decision, "listes_exactes": listes_exactes, "erreurs": erreurs}


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--sorties", default="data/sorties")
    p.add_argument("--attendu", default="data/attendu")
    args = p.parse_args(argv)
    r = evaluer(args.sorties, args.attendu)
    if not r["total"]:
        print("Aucune sortie à comparer : lancez d'abord python -m ia_dossiers.")
        return
    print(f"Dossiers évalués        : {r['total']}")
    print(f"Décision correcte       : {r['bonne_decision']}/{r['total']}")
    print(f"Listes de manques exactes : {r['listes_exactes']}/{r['total']}")
    for nom, attendu, obtenu in r["erreurs"]:
        print(f"  écart sur {nom} : attendu {attendu}, obtenu {obtenu}")


if __name__ == "__main__":
    main()
