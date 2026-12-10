// Sanity-checks the extension: manifest parses, every referenced file exists,
// rule ids are unique, and all scripts are syntactically valid.
import { readFileSync, existsSync, readdirSync } from 'node:fs';
import { join } from 'node:path';
import vm from 'node:vm';

const dir = new URL('../extension/', import.meta.url).pathname.replace(/^\/(\w:)/, '$1');
const m = JSON.parse(readFileSync(join(dir, 'manifest.json'), 'utf8'));
const errors = [];
const need = (p) => existsSync(join(dir, p)) || errors.push(`missing file: ${p}`);

Object.values(m.icons).forEach(need);
Object.values(m.action.default_icon).forEach(need);
need(m.action.default_popup);
need(m.background.service_worker);
m.content_scripts.forEach((cs) => [...(cs.js || []), ...(cs.css || [])].forEach(need));
m.declarative_net_request.rule_resources.forEach((r) => need(r.path));

for (const r of m.declarative_net_request.rule_resources) {
  const rules = JSON.parse(readFileSync(join(dir, r.path), 'utf8'));
  const ids = rules.map((x) => x.id);
  if (new Set(ids).size !== ids.length) errors.push(`duplicate rule ids in ${r.path}`);
}

const walk = (d) => readdirSync(d, { withFileTypes: true }).flatMap((e) =>
  e.isDirectory() ? walk(join(d, e.name)) : [join(d, e.name)]);
for (const f of walk(dir).filter((f) => f.endsWith('.js'))) {
  try { new vm.Script(readFileSync(f, 'utf8'), { filename: f }); }
  catch (e) { errors.push(`${f}: ${e.message}`); }
}

if (errors.length) { console.error(errors.join('\n')); process.exit(1); }
console.log('extension valid');
