// Nœud Code "Analyser la réponse" (mode : exécuter une fois pour tous les éléments)
// Le modèle relève ce qui est présent ; la décision est prise ici, par des règles lisibles.
// Même logique que ia_dossiers/verification.py.
const regles = $('Charger les règles').first().json.regles;
const STATUTS = ['present', 'absent', 'illisible'];
const TYPES_ANOMALIE = ['expiree', 'illisible', 'incoherence', 'autre'];

function extraireJson(texte) {
  const t = texte.trim();
  const debut = t.indexOf('{');
  const fin = t.lastIndexOf('}');
  if (debut === -1 || fin <= debut) throw new Error('aucun objet JSON dans la réponse');
  try {
    return JSON.parse(t.slice(debut, fin + 1));
  } catch (e) {
    throw new Error('JSON invalide : ' + e.message);
  }
}

function valider(ext) {
  if (ext === null || typeof ext !== 'object' || Array.isArray(ext)) throw new Error("la réponse n'est pas un objet JSON");
  const champs = ext.champs;
  if (champs === null || typeof champs !== 'object' || Array.isArray(champs)) throw new Error("clé 'champs' absente");
  for (const code of Object.keys(regles.champs_obligatoires)) {
    if (!STATUTS.includes(champs[code])) throw new Error(`statut invalide pour '${code}'`);
  }
  if (!Array.isArray(ext.pieces_fournies)) throw new Error("clé 'pieces_fournies' absente");
  const conf = ext.confiance;
  if (typeof conf !== 'number' || !(conf >= 0 && conf <= 1)) throw new Error("'confiance' doit être un nombre entre 0 et 1");
  const anomalies = ext.anomalies === undefined ? [] : ext.anomalies;
  if (!Array.isArray(anomalies)) throw new Error("'anomalies' doit être une liste");
  return {
    champs,
    pieces_fournies: ext.pieces_fournies.filter((p) => typeof p === 'string'),
    anomalies: anomalies
      .filter((a) => a !== null && typeof a === 'object' && !Array.isArray(a))
      .map((a) => ({
        piece: typeof a.piece === 'string' ? a.piece : null,
        type: TYPES_ANOMALIE.includes(a.type) ? a.type : 'autre',
        detail: String(a.detail === undefined ? '' : a.detail).slice(0, 200),
      })),
    confiance: conf,
  };
}

function messageRelance(champsM, piecesM, piecesI) {
  const lignes = [
    ...champsM.map((c) => `- Information manquante ou illisible : ${regles.champs_obligatoires[c]}`),
    ...piecesM.map((p) => `- Pièce manquante : ${regles.pieces_obligatoires[p]}`),
    ...piecesI.map((p) => `- Pièce à remplacer (expirée ou illisible) : ${regles.pieces_obligatoires[p]}`),
  ];
  return (
    "Bonjour,\n\nNous avons examiné votre dossier d'inscription à l'accueil de loisirs. " +
    'Pour pouvoir le traiter, il nous faut encore :\n\n' +
    lignes.join('\n') +
    '\n\nMerci de nous répondre en joignant ces éléments.\n\n' +
    'Cordialement,\nLe service Enfance\n\n' +
    'Ce message a été préparé automatiquement. Votre dossier sera examiné par un agent.'
  );
}

function verifier(extraction, dossier, contactEmail) {
  const ext = valider(extraction);
  const champsManquants = Object.keys(regles.champs_obligatoires).filter((c) => ext.champs[c] !== 'present');
  const piecesObl = Object.keys(regles.pieces_obligatoires);
  const piecesManquantes = piecesObl.filter((p) => !ext.pieces_fournies.includes(p));
  const invalides = new Set(
    ext.anomalies.filter((a) => ['expiree', 'illisible'].includes(a.type) && a.piece).map((a) => a.piece)
  );
  const piecesInvalides = piecesObl.filter((p) => ext.pieces_fournies.includes(p) && invalides.has(p));

  const raisons = [];
  if (ext.confiance < regles.seuil_confiance) raisons.push(`confiance faible (${ext.confiance.toFixed(2)})`);
  for (const a of ext.anomalies) {
    if (['incoherence', 'autre'].includes(a.type)) {
      raisons.push(a.detail ? `anomalie (${a.type}) : ${a.detail}` : `anomalie (${a.type})`);
    }
  }

  const manque = champsManquants.length > 0 || piecesManquantes.length > 0 || piecesInvalides.length > 0;
  let decision;
  if (raisons.length > 0) {
    decision = 'a_verifier';
  } else if (manque) {
    if (contactEmail) {
      decision = 'incomplet';
    } else {
      decision = 'a_verifier';
      raisons.push("aucune adresse e-mail trouvée pour envoyer la relance");
    }
  } else {
    decision = 'complet';
  }

  return {
    dossier,
    decision,
    champs_manquants: champsManquants,
    pieces_manquantes: piecesManquantes,
    pieces_invalides: piecesInvalides,
    anomalies: ext.anomalies,
    confiance: ext.confiance,
    raisons,
    message_relance: decision === 'incomplet' ? messageRelance(champsManquants, piecesManquantes, piecesInvalides) : null,
    message_agent:
      decision === 'a_verifier'
        ? `Dossier ${dossier} : vérification humaine nécessaire.\nRaisons :\n` + raisons.map((r) => `- ${r}`).join('\n')
        : null,
  };
}

const items = $input.all();
const sorties = [];
for (let i = 0; i < items.length; i++) {
  const contexte = $('Préparer la requête').itemMatching(i).json;
  const base = { modele: contexte.requete_api.model, date: new Date().toISOString() };
  let resultat;
  try {
    const texte = (items[i].json.content || []).filter((b) => b.type === 'text').map((b) => b.text).join('');
    resultat = verifier(extraireJson(texte), contexte.dossier, contexte.contact_email);
  } catch (e) {
    resultat = {
      dossier: contexte.dossier,
      decision: 'erreur',
      erreur: String(e.message),
      message_agent: `Dossier ${contexte.dossier} : la réponse du modèle n'a pas pu être exploitée (${e.message}).`,
    };
  }
  sorties.push({ json: { ...resultat, ...base }, pairedItem: { item: i } });
}
return sorties;
