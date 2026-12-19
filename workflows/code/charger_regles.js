// Nœud Code "Charger les règles" (mode : exécuter une fois pour tous les éléments)
// Lit le fichier config/regles.json récupéré par le nœud précédent (binaire "data").
const buffer = await this.helpers.getBinaryDataBuffer(0, 'data');
const regles = JSON.parse(buffer.toString('utf8'));
return [{ json: { regles } }];
