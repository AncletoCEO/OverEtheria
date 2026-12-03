#!/usr/bin/env node
// Decompilation gate: validates the module registry, the hashes and the symbols.
//
// Usage:
//   node scripts/validate-decomp.mjs            # validates whatever exists
//   node scripts/validate-decomp.mjs --strict   # requires extracted overlays and symbols
//
// Fails (exit != 0) if:
//   - modules.json does not match the schema or the totals
//   - a module has an invalid base/size/offset
//   - a hash does not match work/overlays or work/elf/OL.BIN
//   - a symbol is outside the module range, duplicated or malformed
//   - there is a game binary inside decomp/

import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';

const ROOT = process.cwd();
const REGISTRY = path.join(ROOT, 'decomp', 'modules.json');
const OVERLAYS = path.join(ROOT, 'work', 'overlays');
const OL_BIN = path.join(ROOT, 'work', 'elf', 'OL.BIN');
const SYMBOLS = path.join(ROOT, 'decomp', 'symbols');
const DECOMP = path.join(ROOT, 'decomp');

const strict = process.argv.includes('--strict');
const errors = [];
const warnings = [];

const VALID_BASES = new Set(['0x100000', '0x154000']);
const VALID_KINDS = new Set(['function', 'global', 'thunk', 'struct', 'enum']);
const VALID_SOURCES = new Set(['ghidra', 'manual', 'legacy-csv', 'recomp']);
const FORBIDDEN = /\.(bin|elf|iso|pss|irx|img|exe|dll|o|obj|p2s)$/i;
const SYMBOL_HEADER = 'module,address,size,name,kind,source';

if (!fs.existsSync(REGISTRY)) {
  console.error(`error: missing ${path.relative(ROOT, REGISTRY)}`);
  process.exit(2);
}

const registry = JSON.parse(fs.readFileSync(REGISTRY, 'utf8'));
if (registry.schema !== 1) errors.push(`unexpected schema: ${registry.schema}`);
if (!Array.isArray(registry.modules) || registry.modules.length === 0) {
  errors.push('empty modules');
}

const byName = new Map();
const seenOffsets = new Set();
for (const m of registry.modules ?? []) {
  const where = m.name ?? '(no name)';
  if (!m.name || !/^[a-z0-9_]+\.bin$/i.test(m.name)) errors.push(`${where}: invalid name`);
  if (byName.has(m.name)) errors.push(`${m.name}: duplicated module`);
  byName.set(m.name, m);

  if (!VALID_BASES.has(m.base)) errors.push(`${where}: unexpected base ${m.base}`);
  for (const field of ['text', 'data', 'bss', 'size', 'offset']) {
    if (!Number.isInteger(m[field]) || m[field] < 0) errors.push(`${where}: invalid ${field}`);
  }
  if (m.size !== 0x40 + m.text + m.data) {
    errors.push(`${where}: size ${m.size} != 0x40 + text ${m.text} + data ${m.data}`);
  }
  if (m.offset % 2048 !== 0) errors.push(`${where}: offset ${m.offset} is not 2048-aligned`);
  if (seenOffsets.has(m.offset)) errors.push(`${where}: duplicate offset ${m.offset}`);
  seenOffsets.add(m.offset);
  if (!/^[0-9a-f]{64}$/i.test(m.sha256 ?? '')) errors.push(`${where}: invalid sha256`);
}

const sums = (registry.modules ?? []).reduce(
  (acc, m) => ({ text: acc.text + m.text, data: acc.data + m.data, bss: acc.bss + m.bss }),
  { text: 0, data: 0, bss: 0 },
);
for (const key of ['text', 'data', 'bss']) {
  if (registry.totals?.[key] !== sums[key]) {
    errors.push(`totals.${key}: ${registry.totals?.[key]} != sum ${sums[key]}`);
  }
}

const programRanges = new Map();
for (const p of registry.programs ?? []) {
  const base = Number.parseInt(p.base, 16);
  if (!p.name || !Number.isInteger(base) || !Number.isInteger(p.text) || p.text <= 0) {
    errors.push(`program ${p.name ?? '?'}: invalid range`);
    continue;
  }
  programRanges.set(p.name, { base, text: p.text });
}

function hashFile(file) {
  return crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex');
}

if (fs.existsSync(OL_BIN)) {
  const digest = hashFile(OL_BIN);
  if (digest !== registry.source?.sha256) {
    errors.push(`OL.BIN: sha256 ${digest} != registry.source.sha256`);
  }
}

let checkedOverlays = 0;
for (const m of registry.modules ?? []) {
  const file = path.join(OVERLAYS, m.name);
  if (!fs.existsSync(file)) {
    if (strict) errors.push(`${m.name}: missing from work/overlays (--strict mode)`);
    else warnings.push(`${m.name}: not extracted (hash skipped)`);
    continue;
  }
  checkedOverlays++;
  if (hashFile(file) !== m.sha256) errors.push(`${m.name}: hash does not match`);
}

// --- symbols ---

const symbols = [];
if (fs.existsSync(SYMBOLS)) {
  for (const entry of fs.readdirSync(SYMBOLS).filter((f) => f.endsWith('.csv'))) {
    const file = path.join(SYMBOLS, entry);
    const lines = fs.readFileSync(file, 'utf8').split(/\r?\n/).filter((l) => l.trim() !== '');
    if (lines[0] !== SYMBOL_HEADER) {
      errors.push(`${entry}: invalid header (expected "${SYMBOL_HEADER}")`);
      continue;
    }
    const addresses = new Set();
    for (let i = 1; i < lines.length; i++) {
      const cols = lines[i].split(',');
      if (cols.length !== 6) {
        errors.push(`${entry}:${i + 1}: expected 6 columns, got ${cols.length}`);
        continue;
      }
      const [module, addressRaw, sizeRaw, name, kind, source] = cols;
      const address = Number.parseInt(addressRaw, 16);
      const size = Number.parseInt(sizeRaw, 10);
      const mod = byName.get(`${module}.bin`);
      const range = mod
        ? { base: Number.parseInt(mod.base, 16), text: mod.text }
        : programRanges.get(module);
      const where = `${entry}:${i + 1}`;
      if (!range) { errors.push(`${where}: unknown module ${module}`); continue; }
      if (!/^0x[0-9a-f]+$/i.test(addressRaw) || !Number.isInteger(address)) {
        errors.push(`${where}: invalid address ${addressRaw}`);
        continue;
      }
      if (!Number.isInteger(size) || size <= 0) errors.push(`${where}: invalid size ${sizeRaw}`);
      if (!name) errors.push(`${where}: empty name`);
      if (!VALID_KINDS.has(kind)) errors.push(`${where}: invalid kind ${kind}`);
      if (!VALID_SOURCES.has(source)) errors.push(`${where}: invalid source ${source}`);
      if (address < range.base || address >= range.base + range.text) {
        errors.push(`${where}: ${addressRaw} outside 0x${range.base.toString(16)}..0x${(range.base + range.text).toString(16)}`);
      }
      if (address + size > range.base + range.text) {
        errors.push(`${where}: the symbol exceeds the module text`);
      }
      if (addresses.has(address)) errors.push(`${where}: duplicate address ${addressRaw}`);
      addresses.add(address);
      symbols.push({ module, address, size, name, kind, source });
    }
  }
} else {
  warnings.push('decomp/symbols/ does not exist yet');
}

// --- forbidden binaries ---

function walk(dir) {
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) walk(full);
    else if (FORBIDDEN.test(entry.name)) errors.push(`forbidden binary in decomp/: ${path.relative(ROOT, full)}`);
  }
}
walk(DECOMP);

// --- report ---

console.log(`modules: ${registry.modules?.length ?? 0}`);
console.log(`hashes verified: ${checkedOverlays}/${registry.modules?.length ?? 0}`);
console.log(`symbols: ${symbols.length}`);

for (const w of warnings) console.warn(`WARN  ${w}`);
for (const e of errors) console.error(`ERROR ${e}`);

if (errors.length) {
  console.error(`\nFAILED: ${errors.length} error(s)`);
  process.exit(1);
}
console.log('\nOK: decomp gate is green');
