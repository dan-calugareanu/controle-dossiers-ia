// Nœud Code "Préparer la requête" (mode : exécuter une fois pour tous les éléments)
// Construit le corps de la requête pour l'API Claude. Le prompt vient de prompts/extraction_v1.txt
// (injecté par workflows/construire_workflow.py) ; les champs et pièces viennent de config/regles.json.
const MODELE = 'claude-sonnet-5-5'; // modèle moins cher : 'claude-haiku-5-5'
const PROMPT = __PROMPT__;

const regles = $('Charger les règles').first().json.regles;
const lignes = (obj) => Object.entries(obj).map(([code, desc]) => `- ${code} : ${desc}`).join('\n');
const systeme = PROMPT
  .replace('{{CHAMPS}}', () => lignes(regles.champs_obligatoires))
  .replace('{{PIECES}}', () => lignes(regles.pieces_obligatoires));

return $input.all().map((item, i) => ({
  json: {
    ...item.json,
    requete_api: {
      model: MODELE,
      max_tokens: 1000,
      system: systeme,
      messages: [{ role: 'user', content: item.json.texte_pseudonymise }],
    },
  },
  pairedItem: { item: i },
}));
