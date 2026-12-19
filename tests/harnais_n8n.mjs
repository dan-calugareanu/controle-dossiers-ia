// Exécute un nœud Code de workflows/code/ hors de n8n, avec un faux environnement ($input, $, this.helpers).
// Entrée : JSON sur stdin  { noeud, items:[{json, fileName, texte}], noeuds:{ "Nom du nœud": [{json}] } }
// Sortie : le JSON retourné par le nœud, sur stdout.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const racine = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const AsyncFunction = Object.getPrototypeOf(async function () {}).constructor;
const spec = JSON.parse(fs.readFileSync(0, 'utf8'));

let code = fs.readFileSync(path.join(racine, 'workflows/code', spec.noeud + '.js'), 'utf8');
const prompt = fs.readFileSync(path.join(racine, 'prompts/extraction_v1.txt'), 'utf8');
code = code.replace('__PROMPT__', JSON.stringify(prompt));

const items = (spec.items || []).map((it) => ({
  json: it.json || {},
  binary: it.fileName ? { data: { fileName: it.fileName } } : undefined,
}));
const noeuds = spec.noeuds || {};
const $ = (nom) => ({
  first: () => noeuds[nom][0],
  all: () => noeuds[nom],
  itemMatching: (i) => noeuds[nom][i],
});
const contexte = {
  helpers: {
    getBinaryDataBuffer: async (i) => Buffer.from(spec.items[i].texte ?? JSON.stringify(spec.items[i].contenu), 'utf8'),
  },
};
const fonction = new AsyncFunction('$input', '$', code);
const resultat = await fonction.call(contexte, { all: () => items }, $);
process.stdout.write(JSON.stringify(resultat));
