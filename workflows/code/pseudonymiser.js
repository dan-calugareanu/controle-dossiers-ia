// Nœud Code "Pseudonymiser" (mode : exécuter une fois pour tous les éléments)
// Lit chaque dossier, masque e-mails / IBAN / n° de sécu / téléphones avant tout appel à l'API.
// Mêmes motifs que ia_dossiers/anonymiser.py. Les noms écrits en texte libre ne sont PAS masqués
// (voir docs/rgpd.md).
const MOTIFS = [
  ['EMAIL', /[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/g],
  ['IBAN', /\b[A-Z]{2}[0-9]{2}(?: ?[A-Z0-9]{4}){3,7}(?: ?[A-Z0-9]{1,3})?\b/g],
  ['NIR', /(?<![0-9])[12] ?[0-9]{2} ?[0-9]{2} ?[0-9]{2} ?[0-9]{3} ?[0-9]{3}(?: ?[0-9]{2})?(?![0-9])/g],
  ['TEL', /(?<![0-9])(?:(?:\+33|0033)[ .-]?[1-9]|0[1-9])(?:[ .-]?[0-9]{2}){4}(?![0-9])/g],
];

function pseudonymiser(texte) {
  const correspondances = {};
  let resultat = texte;
  for (const [type, motif] of MOTIFS) {
    const deja = {};
    let n = 0;
    resultat = resultat.replace(motif, (valeur) => {
      if (!(valeur in deja)) {
        n += 1;
        deja[valeur] = `[${type}_${n}]`;
        correspondances[deja[valeur]] = valeur;
      }
      return deja[valeur];
    });
  }
  return { texte: resultat, correspondances };
}

const items = $input.all();
const sorties = [];
for (let i = 0; i < items.length; i++) {
  const buffer = await this.helpers.getBinaryDataBuffer(i, 'data');
  const { texte, correspondances } = pseudonymiser(buffer.toString('utf8'));
  const jetonEmail = Object.keys(correspondances).find((t) => t.startsWith('[EMAIL_'));
  sorties.push({
    json: {
      dossier: items[i].binary.data.fileName.replace(/\.[^.]+$/, ''),
      texte_pseudonymise: texte,
      // L'adresse e-mail reste dans n8n : elle sert à envoyer la relance, elle ne part pas vers l'API.
      contact_email: jetonEmail ? correspondances[jetonEmail] : null,
    },
    pairedItem: { item: i },
  });
}
return sorties;
