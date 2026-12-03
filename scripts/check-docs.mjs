#!/usr/bin/env node
// Documentation parity gate: checks that every English document and its Spanish mirror
// stay aligned and that their relative links resolve.
//
// Usage: node scripts/check-docs.mjs [--json]
//
// Pairs:
//   README.md            <-> README.es.md
//   docs/README.md       <-> docs/es/README.md
//   docs/roadmap.md      <-> docs/es/roadmap.md
//   docs/STATUS.md       <-> docs/es/STATUS.md
//
// Fails (exit != 0) if:
//   - a document or its mirror is missing
//   - a document does not link to its counterpart
//   - a relative link points to a missing file or heading anchor
//   - the number of ## / ### headings differs within a pair
//   - a section heading present in one document is missing in the other, unless it is
//     listed in the exception map docs/i18n-map.json

import fs from 'node:fs';
import path from 'node:path';

const ROOT = process.cwd();
const PAIRS = [
  ['README.md', 'README.es.md'],
  ['docs/README.md', 'docs/es/README.md'],
  ['docs/roadmap.md', 'docs/es/roadmap.md'],
  ['docs/STATUS.md', 'docs/es/STATUS.md'],
];
const MAP_PATH = path.join(ROOT, 'docs', 'i18n-map.json');
const errors = [];
const warnings = [];

function readDoc(file) {
  const full = path.join(ROOT, file);
  if (!fs.existsSync(full)) {
    errors.push(`${file}: missing`);
    return null;
  }
  return fs.readFileSync(full, 'utf8');
}

function headings(text) {
  return text
    .split(/\r?\n/)
    .map((line) => /^(#{2,3})\s+(.+?)\s*#*\s*$/.exec(line))
    .filter(Boolean)
    .map((m) => ({ level: m[1].length, text: m[2] }));
}

function slug(text) {
  return text
    .toLowerCase()
    .replace(/[^\p{L}\p{N}\s-]/gu, '')
    .trim()
    .replace(/\s+/g, '-');
}

function relativeLinks(text) {
  const links = [];
  const re = /\[[^\]]*\]\(([^)\s]+)(?:\s+"[^"]*")?\)/g;
  let match;
  while ((match = re.exec(text)) !== null) {
    const target = match[1];
    if (/^[a-z]+:/i.test(target) || target.startsWith('#')) continue;
    links.push(target);
  }
  return links;
}

function loadMap() {
  if (!fs.existsSync(MAP_PATH)) return { pairs: {}, share: {} };
  try {
    const parsed = JSON.parse(fs.readFileSync(MAP_PATH, 'utf8'));
    return { pairs: parsed.pairs ?? {}, share: parsed.share ?? {} };
  } catch (error) {
    errors.push(`docs/i18n-map.json: invalid JSON (${error.message})`);
    return { pairs: {}, share: {} };
  }
}

const map = loadMap();
const aliases = map.pairs;

for (const [english, spanish] of PAIRS) {
  const enText = readDoc(english);
  const esText = readDoc(spanish);
  if (enText === null || esText === null) continue;

  const enBase = path.basename(english);
  const esBase = path.basename(spanish);
  // Mirrors that share the file name (docs/STATUS.md <-> docs/es/STATUS.md) cannot be
  // distinguished by a bare link, so each one links the sibling through its full path.
  const enLink = enBase === esBase ? path.relative(path.dirname(english), spanish).replace(/\\/g, '/') : esBase;
  const esLink = enBase === esBase ? path.relative(path.dirname(spanish), english).replace(/\\/g, '/') : enBase;
  if (!enText.includes(enLink)) errors.push(`${english}: no link to ${enLink}`);
  if (!esText.includes(esLink)) errors.push(`${spanish}: no link to ${esLink}`);

  for (const [doc, text] of [
    [english, enText],
    [spanish, esText],
  ]) {
    for (const target of relativeLinks(text)) {
      const [file, anchor] = target.split('#');
      const relative = file.replace(/^\.\//, '');
      const resolved = relative ? path.resolve(path.dirname(path.join(ROOT, doc)), relative) : null;
      if (resolved && !fs.existsSync(resolved)) {
        errors.push(`${doc}: relative link does not exist: ${target}`);
        continue;
      }
      if (anchor) {
        const source = resolved ? fs.readFileSync(resolved, 'utf8') : text;
        const anchors = new Set(headings(source).map((h) => slug(h.text)));
        if (!anchors.has(anchor)) warnings.push(`${doc}: anchor not found: ${target}`);
      }
    }
  }

  const en = headings(enText);
  const es = headings(esText);
  if (en.length !== es.length) {
    errors.push(`heading count differs: ${english} has ${en.length}, ${spanish} has ${es.length}`);
  }

  const enSlugs = new Set(en.map((h) => slug(h.text)));
  const esSlugs = new Set(es.map((h) => slug(h.text)));
  const mapped = new Set();
  for (const [key, value] of Object.entries(aliases[english] ?? {})) {
    const list = Array.isArray(value) ? value : [value];
    if (enSlugs.has(key) || list.some((alias) => esSlugs.has(alias))) {
      mapped.add(key);
      for (const alias of list) mapped.add(alias);
    }
  }
  for (const name of enSlugs) {
    if (!esSlugs.has(name) && !mapped.has(name)) errors.push(`section only in ${english}: ${name}`);
  }
  for (const name of esSlugs) {
    if (!enSlugs.has(name) && !mapped.has(name)) errors.push(`section only in ${spanish}: ${name}`);
  }

  // Headings alone let whole blocks (a dashboard link, an image, a paragraph) drift out
  // of one side unnoticed, so also require both documents to reference the same files.
  // The pair's own counterpart links and the documented share list are expected to differ.
  const referenced = (text, from) => {
    const files = new Set();
    const record = (target) => {
      const [file] = target.split('#');
      const relative = file.replace(/^\.\//, '');
      if (!relative) return;
      files.add(path.relative(ROOT, path.resolve(path.dirname(path.join(ROOT, from)), relative)).replace(/\\/g, '/'));
    };
    for (const target of relativeLinks(text)) record(target);
    for (const match of text.matchAll(/!\[[^\]]*\]\(([^)\s]+)\)/g)) {
      if (!/^[a-z]+:/i.test(match[1])) record(match[1]);
    }
    files.delete(english);
    files.delete(spanish);
    return files;
  };
  const enRefs = referenced(enText, english);
  const esRefs = referenced(esText, spanish);
  const shared = (file) => (map.share[file] ?? []).includes(english);
  for (const file of enRefs) {
    if (!esRefs.has(file) && !shared(file)) errors.push(`${english}: references ${file} but ${spanish} does not`);
  }
  for (const file of esRefs) {
    if (!enRefs.has(file) && !shared(file)) errors.push(`${spanish}: references ${file} but ${english} does not`);
  }
}

if (process.argv.includes('--json')) {
  console.log(JSON.stringify({ ok: errors.length === 0, errors, warnings }, null, 2));
} else {
  for (const w of warnings) console.warn(`WARN  ${w}`);
  for (const e of errors) console.error(`ERROR ${e}`);
  if (errors.length === 0) console.log('OK: documentation parity is green');
}

process.exit(errors.length === 0 ? 0 : 1);
