#!/usr/bin/env python3
"""Generador y verificador del estado del port (solo stdlib).

Fuente de verdad: docs/status/port_status.json, docs/status/milestones.json y la
metadata de decomp (decomp/modules.json + decomp/symbols/*.csv).

Artefactos generados (deterministas, byte a byte):
  docs/status/modules_tree.json
  docs/status/port_status.svg
  docs/status/modules_status.svg

Uso:
  python scripts/generate-status.py            # regenera
  python scripts/generate-status.py --check    # exit 1 si algo esta desactualizado
  python scripts/generate-status.py --top 300  # funciones por modulo en el drill-down
"""

import argparse
import csv
import json
import sys
from pathlib import Path

STATUS_COLORS = {
    "working": "#2f9e5b",
    "partial": "#d9a521",
    "pending": "#30363d",
}
STATUS_LABEL = {
    "working": "funciona",
    "partial": "parcial",
    "pending": "pendiente",
}
VALID_STATUS = tuple(STATUS_COLORS)
SVG_BG = "#0d1117"
SVG_FG = "#e6edf3"
SVG_MUTED = "#8b949e"
FONT = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"


class StatusError(Exception):
    pass


# ---------------------------------------------------------------- carga


def load_json(path):
    try:
        with path.open(encoding="utf-8") as fh:
            return json.load(fh)
    except FileNotFoundError:
        raise StatusError(f"falta {path}")
    except json.JSONDecodeError as exc:
        raise StatusError(f"{path}: JSON invalido ({exc})")


def load_symbols(root):
    """Devuelve {modulo: [{'name','address','size'}...]} desde decomp/symbols."""
    out = {}
    for path in sorted((root / "decomp" / "symbols").glob("*.csv")):
        rows = []
        with path.open(encoding="utf-8", newline="") as fh:
            for row in csv.DictReader(fh):
                try:
                    size = int(row.get("size", 0))
                except (TypeError, ValueError):
                    size = 0
                rows.append(
                    {
                        "name": row.get("name", ""),
                        "address": row.get("address", ""),
                        "size": size,
                    }
                )
        out[path.stem] = rows
    return out


# ---------------------------------------------------------------- validacion


def validate_port_status(data, modules):
    if data.get("schema") != 1:
        raise StatusError("port_status.json: schema debe ser 1")
    maps = data.get("maps")
    if not isinstance(maps, dict) or "runtime" not in maps:
        raise StatusError("port_status.json: falta maps.runtime")

    total_items = 0
    for map_name in ("runtime", "game"):
        area_map = maps.get(map_name)
        if not isinstance(area_map, dict):
            raise StatusError(f"port_status.json: falta maps.{map_name}")
        areas = area_map.get("areas")
        if not isinstance(areas, list) or not areas:
            raise StatusError(f"port_status.json: maps.{map_name}.areas vacio")
        for area in areas:
            aname = area.get("name", "<sin nombre>")
            items = area.get("items")
            if not isinstance(items, list) or not items:
                raise StatusError(f"port_status.json: area vacia '{aname}'")
            seen = set()
            for item in items:
                iname = item.get("name")
                if not iname:
                    raise StatusError(f"port_status.json: item sin name en '{aname}'")
                if iname in seen:
                    raise StatusError(
                        f"port_status.json: item duplicado '{iname}' en '{aname}'"
                    )
                seen.add(iname)
                status = item.get("status")
                if status not in VALID_STATUS:
                    raise StatusError(
                        f"port_status.json: '{iname}' tiene status invalido '{status}'"
                    )
                if not item.get("evidence"):
                    raise StatusError(f"port_status.json: '{iname}' sin evidence")
                if status in ("working", "partial") and not item.get("measured"):
                    raise StatusError(f"port_status.json: '{iname}' es {status} sin measured")
                total_items += 1

    for platform in data.get("platforms", []):
        if not platform.get("name") or not platform.get("evidence"):
            raise StatusError("port_status.json: platform sin name o evidence")

    module_names = {m["name"].removesuffix(".bin") for m in modules}
    exceptions = {"mission13", "mission14", "mission23"}
    missions = data.get("missions")
    if not isinstance(missions, list) or len(missions) != 25:
        raise StatusError("port_status.json: se esperan 25 misiones")
    seen = set()
    for mission in missions:
        name = mission.get("name")
        if name in seen:
            raise StatusError(f"port_status.json: mision duplicada '{name}'")
        seen.add(name)
        if not mission.get("evidence"):
            raise StatusError(f"port_status.json: mision '{name}' sin evidence")
        if not name.startswith("mission"):
            raise StatusError(f"port_status.json: mision invalida '{name}'")
        if name not in module_names and name not in exceptions:
            raise StatusError(
                f"port_status.json: '{name}' no existe en decomp/modules.json "
                "(las misiones 13, 14 y 23 no existen en OL.BIN)"
            )
    return total_items


def validate_milestones(data):
    if data.get("schema") != 1:
        raise StatusError("milestones.json: schema debe ser 1")
    entries = data.get("milestones")
    if not isinstance(entries, list) or not entries:
        raise StatusError("milestones.json: lista vacia")
    previous = ""
    for entry in entries:
        date = entry.get("date", "")
        if len(date) != 10 or date[4] != "-" or date[7] != "-":
            raise StatusError(f"milestones.json: fecha no ISO '{date}'")
        if date < previous:
            raise StatusError("milestones.json: las entradas no estan ordenadas por fecha")
        previous = date
        commit = entry.get("commit", "")
        if not (7 <= len(commit) <= 40) or any(c not in "0123456789abcdef" for c in commit):
            raise StatusError(f"milestones.json: commit invalido '{commit}'")
        for field in ("title", "metric", "repro"):
            if not entry.get(field):
                raise StatusError(f"milestones.json: entrada {commit} sin {field}")


# ---------------------------------------------------------------- agregacion


def aggregate_modules(root, modules_doc, symbols):
    """Totales de main + 25 overlays a partir de modules.json y los CSV."""
    rows = []
    for module in modules_doc["modules"]:
        name = module["name"].removesuffix(".bin")
        syms = symbols.get(name, [])
        functions = len(syms)
        bytes_covered = sum(s["size"] for s in syms)
        code = module["text"] - module.get("prefix", 0)
        pct = (bytes_covered / code * 100.0) if code > 0 else 0.0
        empty = functions == 0
        if empty:
            status = "pending"
        elif pct >= 99.5:
            status = "working"
        else:
            status = "partial"
        rows.append(
            {
                "name": name,
                "kind": "overlay",
                "base": module["base"],
                "text": module["text"],
                "code": code,
                "functions": functions,
                "bytes": bytes_covered,
                "coverage": round(pct, 2),
                "status": status,
                "empty": empty,
                "_symbols": syms,
            }
        )

    for program in modules_doc.get("programs", []):
        name = program["name"]
        syms = symbols.get(name, [])
        functions = len(syms)
        bytes_covered = sum(s["size"] for s in syms)
        code = program["text"] - program.get("prefix", 0)
        pct = (bytes_covered / code * 100.0) if code > 0 else 0.0
        rows.append(
            {
                "name": name,
                "kind": "program",
                "base": program["base"],
                "text": program["text"],
                "code": code,
                "functions": functions,
                "bytes": bytes_covered,
                "coverage": round(pct, 2),
                "status": "partial" if pct < 99.5 else "working",
                "empty": functions == 0,
                "_symbols": syms,
            }
        )
    rows.sort(key=lambda r: (-r["text"], r["name"]))
    return rows


def build_tree(rows, top):
    modules = []
    for row in rows:
        syms = sorted(row["_symbols"], key=lambda s: (-s["size"], s["name"]))
        truncated = len(syms) > top
        modules.append(
            {
                "name": row["name"],
                "kind": row["kind"],
                "base": row["base"],
                "text": row["text"],
                "code": row["code"],
                "functions": row["functions"],
                "bytes": row["bytes"],
                "coverage": row["coverage"],
                "status": row["status"],
                "truncated": truncated,
                "topFunctions": syms[:top],
            }
        )
    overlays = [m for m in modules if m["kind"] == "overlay"]
    programs = [m for m in modules if m["kind"] == "program"]
    totals = {
        "modules": len(overlays),
        "modulesWithCode": sum(1 for m in overlays if m["functions"] > 0),
        "text": sum(m["text"] for m in modules),
        "code": sum(m["code"] for m in modules),
        "functions": sum(m["functions"] for m in modules),
        "bytes": sum(m["bytes"] for m in modules),
        "topPerModule": top,
    }
    return {
        "schema": 1,
        "source": {
            "modules": "decomp/modules.json",
            "symbols": "decomp/symbols",
        },
        "totals": totals,
        "modules": programs + overlays,
    }


# ---------------------------------------------------------------- squarify
# Port del algoritmo squarified treemap (Bruls, Huizing, van Wijk).


def _layoutrow(sizes, x, y, dx, dy):
    covered = sum(sizes)
    width = covered / dy
    out = []
    for size in sizes:
        out.append({"x": x, "y": y, "dx": width, "dy": size / width})
        y += size / width
    return out


def _layoutcol(sizes, x, y, dx, dy):
    covered = sum(sizes)
    height = covered / dx
    out = []
    for size in sizes:
        out.append({"x": x, "y": y, "dx": size / height, "dy": height})
        x += size / height
    return out


def _layout(sizes, x, y, dx, dy):
    return (_layoutrow if dx >= dy else _layoutcol)(sizes, x, y, dx, dy)


def _leftover(sizes, x, y, dx, dy):
    covered = sum(sizes)
    if dx >= dy:
        width = covered / dy
        return {"x": x + width, "y": y, "dx": dx - width, "dy": dy}
    height = covered / dx
    return {"x": x, "y": y + height, "dx": dx, "dy": dy - height}


def _worst_ratio(sizes, x, y, dx, dy):
    rects = _layout(sizes, x, y, dx, dy)
    return max(max(r["dx"] / r["dy"], r["dy"] / r["dx"]) for r in rects)


def squarify(sizes, x, y, dx, dy):
    sizes = [float(s) for s in sizes]
    if not sizes:
        return []
    if len(sizes) == 1:
        return _layout(sizes, x, y, dx, dy)
    i = 1
    while i < len(sizes) and _worst_ratio(
        sizes[:i], x, y, dx, dy
    ) >= _worst_ratio(sizes[: i + 1], x, y, dx, dy):
        i += 1
    current, remaining = sizes[:i], sizes[i:]
    leftover = _leftover(current, x, y, dx, dy)
    return _layout(current, x, y, dx, dy) + squarify(
        remaining, leftover["x"], leftover["y"], leftover["dx"], leftover["dy"]
    )


def normalize(sizes, dx, dy):
    total = sum(sizes)
    if total <= 0:
        return []
    scale = dx * dy / total
    return [s * scale for s in sizes]


# ---------------------------------------------------------------- SVG


def esc(text):
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&apos;")
    )


def elide(text, rect_width, font_size=11.0):
    max_chars = int(max(0.0, (rect_width - 8.0) / (font_size * 0.62)))
    text = str(text)
    if max_chars < 3:
        return ""
    if len(text) <= max_chars:
        return text
    return text[: max_chars - 1] + "\u2026"


def emit_svg(title, subtitle, cells, width=960, height=460):
    """Emite un SVG con treemap de `cells` [(label,status,tooltip,size)]."""
    top = 58
    legend_h = 30
    map_w = width - 32
    map_h = height - top - legend_h - 14
    ordered = sorted(cells, key=lambda c: (-c[3], c[0]))
    rects = squarify(normalize([c[3] for c in ordered], map_w, map_h), 16, top, map_w, map_h)
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="{width}" height="{height}" role="img" aria-label="{esc(title)}">',
        "<style>"
        f"text{{font-family:{FONT};fill:{SVG_FG}}}"
        f".t{{font-size:16px;font-weight:700}}"
        f".s{{font-size:11px;fill:{SVG_MUTED}}}"
        f".c{{font-size:12px;font-weight:600}}"
        ".cell:hover{opacity:.82}"
        "</style>",
        f'<rect width="{width}" height="{height}" fill="{SVG_BG}"/>',
        f'<text class="t" x="16" y="26">{esc(title)}</text>',
        f'<text class="s" x="16" y="44">{esc(subtitle)}</text>',
    ]
    for cell, rect in zip(ordered, rects):
        label, status, tooltip, _size = cell
        rx = round(rect["x"], 2)
        ry = round(rect["y"], 2)
        rw = round(rect["dx"], 2)
        rh = round(rect["dy"], 2)
        fill = STATUS_COLORS[status]
        parts.append(
            f'<g class="cell"><rect x="{rx}" y="{ry}" width="{rw}" height="{rh}" '
            f'fill="{fill}" stroke="{SVG_BG}" stroke-width="1.5" rx="2"/>'
            f"<title>{esc(tooltip)}</title>"
        )
        text = elide(label, rw)
        if text and rw >= 62 and rh >= 20:
            parts.append(
                f'<text class="c" x="{round(rx + 5, 2)}" y="{round(ry + 15, 2)}">{esc(text)}</text>'
            )
            if rh >= 34:
                slug = f"{STATUS_LABEL[status]} \u00b7 {int(_size)}" if _size >= 1 else STATUS_LABEL[status]
                parts.append(
                    f'<text class="s" x="{round(rx + 5, 2)}" y="{round(ry + 29, 2)}">{esc(slug)}</text>'
                )
        parts.append("</g>")
    ly = height - legend_h + 4
    lx = 16
    for status in ("working", "partial", "pending"):
        parts.append(f'<rect x="{lx}" y="{ly}" width="12" height="12" fill="{STATUS_COLORS[status]}" rx="2"/>')
        parts.append(f'<text class="s" x="{lx + 18}" y="{ly + 10}">{esc(STATUS_LABEL[status])}</text>')
        lx += 96
    parts.append(f'<text class="s" x="{width - 16}" y="{ly + 10}" text-anchor="end">{esc(subtitle)}</text>')
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def aggregate_status(items):
    statuses = {i["status"] for i in items}
    if "pending" in statuses:
        return "pending"
    if "partial" in statuses:
        return "partial"
    return "working"


def emit_port_svg(port, top_items):
    maps = port["maps"]
    cells = []
    for map_name in ("runtime", "game"):
        for area in maps[map_name]["areas"]:
            status = aggregate_status(area["items"])
            counts = {s: sum(1 for i in area["items"] if i["status"] == s) for s in VALID_STATUS}
            detail = "; ".join(
                f'{i["name"]}: {i["status"]} ({i["evidence"]})' for i in area["items"]
            )
            tooltip = (
                f'{area["name"]} \u2014 {status} \u00b7 '
                f'{counts["working"]}\u2713 {counts["partial"]}\u25b2 {counts["pending"]}\u25cb \u00b7 {detail}'
            )
            cells.append(
                (area["name"], status, tooltip, float(max(1, len(area["items"]))))
            )
    return emit_svg(
        "Runtime y subsistemas PS2",
        "Sword of Etheria \u2014 overlays MWo, boot, video, audio, input, persistencia, idiomas",
        cells,
    )


def emit_modules_svg(rows):
    cells = []
    for row in rows:
        tooltip = (
            f'{row["name"]} \u2014 {row["status"]} \u00b7 {row["functions"]} funciones \u00b7 '
            f'{row["bytes"]}/{row["code"]} B ({row["coverage"]:.1f} %) \u00b7 base {row["base"]}'
        )
        size = float(max(1, row["text"]))
        cells.append((row["name"], row["status"], tooltip, size))
    return emit_svg(
        "Cobertura de decomp por modulo",
        "main + 25 overlays MWo (tamano = .text declarado)",
        cells,
    )


# ---------------------------------------------------------------- write / check


def serialize(obj):
    return json.dumps(obj, ensure_ascii=False, indent=2) + "\n"


def main(argv):
    parser = argparse.ArgumentParser(description="Genera el estado del port")
    parser.add_argument("--check", action="store_true", help="verifica sin escribir")
    parser.add_argument("--top", type=int, default=200, help="funciones por modulo")
    parser.add_argument("--root", default=".", help="raiz del repo")
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    status_dir = root / "docs" / "status"

    try:
        modules_doc = load_json(root / "decomp" / "modules.json")
        port = load_json(status_dir / "port_status.json")
        milestones = load_json(status_dir / "milestones.json")
        symbols = load_symbols(root)

        validate_port_status(port, modules_doc["modules"])
        validate_milestones(milestones)

        rows = aggregate_modules(root, modules_doc, symbols)
        tree = build_tree(rows, max(1, args.top))

        outputs = {
            status_dir / "modules_tree.json": serialize(tree),
            status_dir / "port_status.svg": emit_port_svg(port, args.top),
            status_dir / "modules_status.svg": emit_modules_svg(rows),
        }
    except StatusError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.check:
        stale = []
        for path, content in outputs.items():
            on_disk = path.read_text(encoding="utf-8") if path.exists() else None
            if on_disk != content:
                stale.append(str(path.relative_to(root)))
        if stale:
            print("artefactos desactualizados:", file=sys.stderr)
            for path in stale:
                print(f"  {path}", file=sys.stderr)
            return 1
        print("artefactos sincronizados")
        return 0

    for path, content in outputs.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8", newline="\n")
        print(f"escrito {path.relative_to(root)}")

    totals = tree["totals"]
    print(
        f'{totals["modules"]} modulos, {totals["functions"]} funciones, {totals["text"]} B de .text'
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
