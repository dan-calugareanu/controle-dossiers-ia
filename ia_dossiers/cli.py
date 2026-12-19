"""Version Python de la chaîne complète : lecture, pseudonymisation, modèle, décision, e-mails.

    python -m ia_dossiers --mode mock                       # hors ligne, sans clé
    ANTHROPIC_API_KEY=... python -m ia_dossiers --mode claude
    python -m ia_dossiers --mode mock --envoyer-mails       # relances vers Mailpit
"""
import argparse
import csv
import glob
import json
import os
import sys

from .anonymiser import pseudonymiser, premier_email
from .extraction import appeler_claude, appeler_openai, charger_prompt, extraire_mock
from .notifications import envoyer
from .verification import extraire_json, resultat_erreur, verifier


def traiter(chemin, regles, systeme, mode, modele, cle):
    dossier = os.path.splitext(os.path.basename(chemin))[0]
    with open(chemin, encoding="utf-8") as f:
        texte = f.read()
    pseudo, correspondances = pseudonymiser(texte)
    contact = premier_email(correspondances)
    try:
        if mode == "mock":
            reponse = extraire_mock(pseudo, regles)
        elif mode == "claude":
            reponse = appeler_claude(systeme, pseudo, modele, cle)
        else:
            reponse = appeler_openai(systeme, pseudo, modele, cle)
        resultat = verifier(extraire_json(reponse), regles, dossier, contact)
    except Exception as e:  # réponse inexploitable ou erreur réseau : on le signale, on ne plante pas
        resultat = resultat_erreur(dossier, e)
    resultat["modele"] = "mock" if mode == "mock" else modele
    return resultat, contact


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--mode", choices=["mock", "claude", "openai"], default="mock")
    p.add_argument("--entrees", default="data/entrees")
    p.add_argument("--sorties", default="data/sorties")
    p.add_argument("--regles", default="config/regles.json")
    p.add_argument("--prompt", default="prompts/extraction_v1.txt")
    p.add_argument("--modele", default=None)
    p.add_argument("--envoyer-mails", action="store_true")
    args = p.parse_args(argv)

    with open(args.regles, encoding="utf-8") as f:
        regles = json.load(f)
    systeme = charger_prompt(args.prompt, regles)

    cle, modele = None, args.modele
    if args.mode == "claude":
        cle = os.environ.get("ANTHROPIC_API_KEY")
        modele = modele or os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-5-5")
    elif args.mode == "openai":
        cle = os.environ.get("OPENAI_API_KEY")
        modele = modele or os.environ.get("OPENAI_MODEL")
        if not modele:
            sys.exit("Précisez le modèle avec --modele ou OPENAI_MODEL.")
    if args.mode != "mock" and not cle:
        sys.exit("Clé d'API absente (voir .env.example).")

    os.makedirs(args.sorties, exist_ok=True)
    lignes = []
    for chemin in sorted(glob.glob(os.path.join(args.entrees, "*.txt"))):
        resultat, contact = traiter(chemin, regles, systeme, args.mode, modele, cle)
        with open(os.path.join(args.sorties, resultat["dossier"] + ".json"), "w", encoding="utf-8") as f:
            json.dump(resultat, f, ensure_ascii=False, indent=2)
        print(f"{resultat['dossier']:<14} {resultat['decision']}")
        lignes.append([resultat["dossier"], resultat["decision"]])
        if args.envoyer_mails:
            if resultat["decision"] == "incomplet":
                envoyer(contact, "Votre dossier d'inscription est incomplet", resultat["message_relance"])
            elif resultat["decision"] in ("a_verifier", "erreur"):
                envoyer(os.environ.get("AGENT_EMAIL", "agent@example.org"),
                        f"Dossier {resultat['dossier']} : vérification nécessaire", resultat["message_agent"])

    with open(os.path.join(args.sorties, "resume.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["dossier", "decision"])
        w.writerows(lignes)


if __name__ == "__main__":
    main()
