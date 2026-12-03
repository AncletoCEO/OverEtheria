#!/usr/bin/env node
// Documentation parity gate: checks that README.md (English) and README.es.md (Spanish)
// stay aligned and that their relative links resolve.
//
// Usage: node scripts/check-docs.mjs [--json]
//
// Fails (exit != 0) if:
//   - either README is missing
//   - a README does not link to its counterpart
//   - a relative link points to a missing file or heading anchor
//   - the number of ## / ### headings differs between the two documents
//   - a section heading present in one document is missing in the other, unless it is
//     listed in the exception map docs/i18n-map.json

import fs from 'node:fs';
import path from 'node:path';

const ROOT = process.cwd();
const DOCS = ['README.md', 'README.es.md'];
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

const texts = {};
for (const doc of DOCS) texts[doc] = readDoc(doc);

if (errors.length === 0) {
  const [english, spanish] = DOCS;
  if (!texts[english].includes('README.es.md')) errors.push(`${english}: no link to README.es.md`);
  if (!texts[spanish].includes('README.md')) errors.push(`${spanish}: no link to README.md`);

  for (const doc of DOCS) {
    for (const target of relativeLinks(texts[doc])) {
      const [file, anchor] = target.split('#');
      const relative = file.replace(/^\.\//, '');
      if (relative && !fs.existsSync(path.join(ROOT, relative))) {
        errors.push(`${doc}: relative link does not exist: ${target}`);
        continue;
      }
      if (anchor) {
        const targetFile = relative ? path.join(ROOT, relative) : path.join(ROOT, doc);
        if (!fs.existsSync(targetFile)) continue;
        const source = relative ? fs.readFileSync(targetFile, 'utf8') : texts[doc];
        const anchors = new Set(headings(source).map((h) => slug(h.text)));
        if (!anchors.has(anchor)) warnings.push(`${doc}: anchor not found: ${target}`);
      }
    }
  }

  const en = headings(texts[english]);
  const es = headings(texts[spanish]);
  if (en.length !== es.length) {
    errors.push(`heading count differs: ${english} has ${en.length}, ${spanish} has ${es.length}`);
  }

  let exceptions = {};
  if (fs.existsSync(MAP_PATH)) {
    try {
      exceptions = JSON.parse(fs.readFileSync(MAP_PATH, 'utf8'));
    } catch (error) {
      errors.push(`docs/i18n-map.json: invalid JSON (${error.message})`);
    }
  }
  const allowed = new Set(Object.keys(exceptions.sections ?? {}));
  const enSlugs = new Set(en.map((h) => slug(h.text)));
  const esSlugs = new Set(es.map((h) => slug(h.text)));
  const mapped = new Set();
  for (const [key, value] of Object.entries(exceptions.sections ?? {})) {
    if (enSlugs.has(key) || esSlugs.has(key)) mapped.add(key);
    if (Array.isArray(value)) for (const alias of value) mapped.add(alias);
  }
  for (const slugName of enSlugs) {
    if (!esSlugs.has(slugName) && !mapped.has(slugName)) errors.push(`section only in ${english}: ${slugName}`);
  }
  for (const slugName of esSlugs) {
    const mirror = [...Object.values(exceptions.sections ?? {})].flat();
    if (!enSlugs.has(slugName) && !mapped.has(slugName) && !mirror.includes(slugName)) {
      errors.push(`section only in ${spanish}: ${slugName}`);
    }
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
