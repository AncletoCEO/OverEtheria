# AI Agents Context

> Context for AI agents in this repository. Read before acting.

## Context hierarchy

1. `AGENTS.md` (this file): common frame and guardrails.
2. `PRODUCT.md`: what the project is, its structure and commands.
3. `docs/analysis/`: measured analysis of the disc, the ELF and the previous attempt.
4. `docs/roadmap.md`: current phase and next milestones.

On conflict, the more specific document wins and, above all,
**reproducible measurement**.

## Guardrails

- **Never track game content**: ISO, ELF, `.BIN`, `.PSS`, `.IRX`,
  captures, generated C++ or **decompiled C** (`decomp/src`, derivative work).
  `.gitignore` already excludes them; check `git status` before every commit.
- **Never run `git add .`** without first checking that the ISO (4.4 GB) is
  ignored. If it shows up in `git status`, stop and fix `.gitignore`.
- **No claim without measurement**: every technical conclusion must rest on an
  artifact (log, RAM/VRAM dump, savestate, ELF byte) and be recorded with its
  reproduction command.
- **Do not repeat dead ends**: `docs/analysis/03-intento-anterior.md`
  §"Descartado" holds hypotheses already refuted with evidence.
- **Overlays**: no analysis of the full game is valid if it ignores the 25
  `MWo` modules in `OL.BIN` (see `docs/analysis/02-ejecutable-y-overlays.md`).
- **Licenses**: the runtime (PS2Recomp fork) is GPLv3; do not copy code from PCSX2
  (GPLv3) or from proprietary binaries into this repo's MIT code.

## Persistent memory

<!-- LOCKED: memory-boundary -->
### Frontera: memoria del repo vs memoria del agente

Hay **dos memorias distintas** y no se mezclan:

| Memoria | Qué guarda | Dónde vive | Herramientas |
|---|---|---|---|
| **Del repositorio** | Reglas y decisiones **del proyecto**: convenciones, contratos, por qué se eligió algo | `.ancleto/memory.db` (local; se versiona cuando el equipo lo decida) | `searchMemory`, `recordRule`, `recordDecision` |
| **Del agente** | Notas **de sesión**: observaciones transitorias, contexto entre compactaciones | Servicio externo del agente | Las de ese servicio |

Regla: **una entrada vive en una sola memoria, nunca en ambas.**
<!-- /LOCKED: memory-boundary -->

## Spec-driven flow (aspec)

- Changes with uncertain scope or architecture: artifacts in `aspec/changes/<name>/`.
- Minor fixes and documentation: direct commit.
- Close-out: archive the change.

<!-- LOCKED: artifacts-language -->
- **Idioma de los artifacts**: el contenido de `proposal.md`, `design.md`, `tasks.md` y `specs/`
  se escribe en el idioma de la conversación con el usuario (o en el `language` configurado en `.ancletorc`).
  Los keywords (`Requirement`, `Scenario`, `SHALL`, `WHEN`/`THEN`/`AND`, `ADDED/MODIFIED/REMOVED/RENAMED
  Requirements`) y los nombres de archivos y directorios son literales en inglés y **no se traducen**.
<!-- /LOCKED: artifacts-language -->

## Language policy

- **Code, comments, log messages, script output, commit messages and product docs are
  written in English.**
- **Spanish is a first-class option**, not a second-class translation: the launcher UI can
  switch between English and Spanish at runtime, and `README.es.md` is a full replica of
  `README.md`.
- **Frozen evidence stays in Spanish**: `docs/analysis/` is dated measurement with
  reproduction commands; translating it would break references, so it is preserved as-is
  and `docs/README.md` states this explicitly.
- The aspec artifacts follow `LOCKED: artifacts-language` above: they are written in the
  language of the conversation, not in the product language.
