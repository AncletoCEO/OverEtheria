#!/usr/bin/env node
// Dashboard i18n gate: every fixed label in site/index.html and every key used from
// site/assets/app.js must exist in both catalogs of site/assets/i18n.js, and both
// catalogs must have the same keys. Fails (exit != 0) otherwise.
//
// Usage: node scripts/check-site-i18n.mjs [--json]

import fs from 'node:fs';

const errors = [];
const files = {
  html: 'site/index.html',
  app: 'site/assets/app.js',
  i18n: 'site/assets/i18n.js',
};

const text = {};
for (const [name, file] of Object.entries(files)) {
  if (!fs.existsSync(file)) {
    errors.push(`${file}: missing`);
  } else {
    text[name] = fs.readFileSync(file, 'utf8');
  }
}

function catalogKeys(source, startMarker, endMarker) {
  const start = source.indexOf(startMarker);
  const end = source.indexOf(endMarker);
  if (start < 0 || end < 0 || end <= start) return [];
  const block = source.slice(start, end);
  return [...block.matchAll(/^\s+"([^"]+)":/gm)].map((match) => match[1]);
}

if (errors.length === 0) {
  const htmlKeys = new Set(
    [...text.html.matchAll(/data-i18n(?:-aria|-title|-alt|-caption)?="([^"]+)"/g)].map((m) => m[1])
  );
  const appKeys = new Set([...text.app.matchAll(/\bt\("([^"]+)"/g)].map((m) => m[1]));
  const en = new Set(catalogKeys(text.i18n, 'en: {', 'es: {'));
  const es = new Set(catalogKeys(text.i18n, 'es: {', 'let current'));

  if (en.size === 0) errors.push(`${files.i18n}: English catalog not found`);
  if (es.size === 0) errors.push(`${files.i18n}: Spanish catalog not found`);

  for (const key of new Set([...htmlKeys, ...appKeys])) {
    if (!en.has(key)) errors.push(`${files.html}/${files.app}: key missing in English catalog: ${key}`);
    if (!es.has(key)) errors.push(`${files.html}/${files.app}: key missing in Spanish catalog: ${key}`);
  }
  for (const key of en) {
    if (!es.has(key)) errors.push(`${files.i18n}: key missing in Spanish catalog: ${key}`);
  }
  for (const key of es) {
    if (!en.has(key)) errors.push(`${files.i18n}: key missing in English catalog: ${key}`);
  }
}

if (process.argv.includes('--json')) {
  console.log(JSON.stringify({ ok: errors.length === 0, errors }, null, 2));
} else {
  for (const error of errors) console.error(`ERROR ${error}`);
  if (errors.length === 0) console.log('OK: dashboard i18n is complete');
}

process.exit(errors.length === 0 ? 0 : 1);
