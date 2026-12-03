#!/usr/bin/env python3
"""Cheap, deterministic first pass over a Vue 3 codebase.

Finds the mechanical signals (oversized files, index keys, duplicated helpers,
duplicated CSS blocks, static route imports, debug logging) so the analysis can
spend its effort on judgment instead of grepping. It never modifies files.
Findings are leads to verify by reading the code, not verdicts.

Usage (run from the repo root): python3 scan.py [path ...] [--json]    (default: client/src)
Each path may be a directory or a single file. Scope the scan to what the user asked about,
for example: scan.py client/src/views/Reports.vue client/src/views/Orders.vue
"""
import hashlib
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

LARGE_COMPONENT_LINES = 400
# Names that legitimately repeat in every component and say nothing about reuse.
COMMON_NAMES = {
    "setup", "close", "data", "props", "emit", "emits", "methods", "computed",
    "watch", "mounted", "loadData", "handleClose", "onMounted", "template",
}


def read(path):
    return path.read_text(encoding="utf-8", errors="replace")


def sections(text):
    """Return {'template': (text, first_line), 'script': ..., 'style': ...}."""
    out = {}
    for name in ("template", "script", "style"):
        m = re.search(rf"<{name}\b[^>]*>(.*)</{name}>", text, re.S)
        if m:
            out[name] = (m.group(1), text[: m.start(1)].count("\n") + 1)
    return out


def line_of(text, offset, base=1):
    return text.count("\n", 0, offset) + base


def scan(paths):
    files = sorted({
        f for p in paths
        for f in ([p] if p.is_file() else p.rglob("*"))
        if f.suffix in {".vue", ".js"} and "node_modules" not in f.parts
    })
    findings = defaultdict(list)
    funcs = defaultdict(list)       # name -> [(file, line, body_hash)]
    css = defaultdict(set)          # (selector, block) -> {files}
    css_variants = defaultdict(lambda: defaultdict(set))  # selector -> block -> {files}
    file_findings = defaultdict(int)  # file -> number of findings, for the hotspot ranking

    for f in files:
        rel = str(f.relative_to(Path.cwd())) if Path.cwd() in f.parents else str(f)
        text = read(f)
        lines = text.count("\n") + 1
        secs = sections(text) if f.suffix == ".vue" else {}

        if f.suffix == ".vue" and lines > LARGE_COMPONENT_LINES:
            parts = ", ".join(f"{k} {s[0].count(chr(10))}" for k, s in secs.items())
            style_pct = round(100 * secs["style"][0].count("\n") / lines) if "style" in secs else 0
            findings["large_components"].append(f"{rel}: {lines} lines ({parts}); style is {style_pct}% (a big style share is often duplicated CSS, not logic)")

        if "template" in secs:
            tpl, base = secs["template"]
            for m in re.finditer(r"<[^>]*\bv-for=[^>]*>", tpl, re.S):
                tag, ln = m.group(0), line_of(tpl, m.start(), base)
                key = re.search(r":key=\"([^\"]*)\"", tag)
                if not key:
                    findings["v_for_without_key"].append(f"{rel}:{ln}")
                elif re.fullmatch(r"\s*(i|idx|index|\$index)\s*", key.group(1)):
                    findings["v_for_index_key"].append(f"{rel}:{ln}")
                if re.search(r"\bv-if=", tag):
                    findings["v_if_with_v_for"].append(f"{rel}:{ln}")

        for m in re.finditer(r"console\.(log|debug)\(", text):
            findings["console_logging"].append(f"{rel}:{line_of(text, m.start())}")

        for m in re.finditer(r"deep:\s*true|\bwatchEffect\(", text):
            findings["deep_watch_or_watchEffect"].append(f"{rel}:{line_of(text, m.start())}")

        for m in re.finditer(r"\b(?:const|function)\s+([A-Za-z_]\w*)\s*(?:=\s*(?:async\s*)?(?:\([^)]*\)|\w+)\s*=>|\()", text):
            name = m.group(1)
            if name in COMMON_NAMES or len(name) < 5:
                continue
            body = "\n".join(text[m.start():].splitlines()[:12])
            norm = re.sub(r"\s+", " ", body)
            funcs[name].append((rel, line_of(text, m.start()), hashlib.md5(norm.encode()).hexdigest()[:8], body))

        if "style" in secs:
            for sel, block in re.findall(r"([^{}@/]+)\{([^{}]*)\}", secs["style"][0]):
                sel = " ".join(sel.split())
                block = " ".join(block.split())
                if sel and len(block) > 30:
                    css[(sel, block)].add(rel)
                    css_variants[sel][block].add(rel)

        # Endpoints belong in api.js; a view that talks to axios or a hardcoded host splits that in two.
        if f.name != "api.js":
            for m in re.finditer(r"from\s+['\"]axios['\"]|https?://localhost:\d+", text):
                findings["bypasses_api_js"].append(f"{rel}:{line_of(text, m.start())} {m.group(0)}")

        # Composables are meant to run once in setup; inside a helper they re-run per call (per row if called from a v-for).
        for m in re.finditer(r"^( {6,}|\t{3,}).*\buse[A-Z]\w*\(\)", text, re.M):
            findings["composable_in_nested_function"].append(f"{rel}:{line_of(text, m.start())} {m.group(0).strip()[:70]}")

        # Methods and functions called from the template run on every render of that component, once per call site
        # (and once per row inside a v-for). Many call sites of a helper is where logging or O(n) work becomes expensive.
        if "template" in secs:
            counts = defaultdict(int)
            for m in re.finditer(r"(?<![\w.$])([a-z]\w*)\(", secs["template"][0]):
                counts[m.group(1)] += 1
            for name, n in counts.items():
                if n >= 5 and name not in {"t", "if", "for"}:
                    findings["template_calls_many_sites"].append(f"{rel}: {name}() has {n} call sites in the template; check its cost and whether a computed would do")

        # Serial awaits: two independent requests awaited back to back add their latencies together.
        for m in re.finditer(r"await\s+[\w.]+\([^\n]*\)\s*;?\s*\n\s*(?:\w+(?:\.\w+)*\s*=\s*)?await\s+[\w.]+\(", text):
            findings["serial_awaits"].append(f"{rel}:{line_of(text, m.start())} two awaits in a row; independent? use Promise.all")

        # The router is wherever createRouter is called (main.js in this app), not necessarily a router/ folder.
        if "createRouter" in text:
            for m in re.finditer(r"^import\s+(\w+)\s+from\s+['\"]([^'\"]*views[^'\"]*)['\"]", text, re.M):
                findings["static_route_imports"].append(f"{rel}:{line_of(text, m.start())} {m.group(1)}")

    for name, locs in funcs.items():
        if len({l[0] for l in locs}) < 2:
            continue
        variants = defaultdict(list)
        for f, ln, h, body in locs:
            variants[h].append(f"{f}:{ln}")
        if len(variants) == 1:
            findings["duplicated_helpers"].append(f"{name}: identical start in all {len(locs)} copies: {', '.join(next(iter(variants.values())))}")
        else:
            groups = " | ".join(f"variant {i + 1}: {', '.join(v)}" for i, v in enumerate(variants.values()))
            findings["duplicated_helpers"].append(f"{name}: {len(variants)} DRIFTED variants across {len(locs)} copies (compare them; the difference may be a bug): {groups}")

    per_file_blocks = defaultdict(int)
    for (sel, _), where in css.items():
        if len(where) >= 3:
            findings["duplicated_css"].append(f"`{sel}` identical in {len(where)} files: {', '.join(sorted(where))}")
            for w in where:
                per_file_blocks[w] += 1
    for sel, blocks in css_variants.items():
        files = set().union(*blocks.values())
        if len(files) >= 3 and len(blocks) > 1:
            findings["css_drift"].append(f"`{sel}` in {len(files)} files with {len(blocks)} different declaration sets (shared style would need a prop or token for the difference): " + " | ".join(f"{', '.join(sorted(f))}" for f in blocks.values()))
    for f, n in sorted(per_file_blocks.items(), key=lambda x: -x[1]):
        findings["css_duplication_by_file"].append(f"{f}: {n} blocks identical to blocks in 2+ other files")

    # Hotspot ranking: where to read first. Only counts findings that carry a file:line or file prefix.
    for kind, items in findings.items():
        if kind in {"duplicated_helpers", "duplicated_css", "css_drift", "css_duplication_by_file"}:
            continue
        for item in items:
            m = re.match(r"([\w./@-]+\.(?:vue|js))", item)
            if m:
                file_findings[m.group(1)] += 1
    for f, n in sorted(file_findings.items(), key=lambda x: -x[1])[:8]:
        findings["hotspots_read_these_first"].append(f"{f}: {n} findings (excluding duplication)")
    return findings


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    paths = [Path(a).resolve() for a in (args or ["client/src"])]
    for p in paths:
        if not p.exists():
            sys.exit(f"not found: {p}")
    findings = scan(paths)
    if "--json" in sys.argv:
        print(json.dumps(findings, indent=2))
        return
    if not findings:
        print("No mechanical findings.")
    for kind, items in sorted(findings.items()):
        print(f"\n## {kind} ({len(items)})")
        for item in items[:25]:
            print(f"- {item}")
        if len(items) > 25:
            print(f"- ... {len(items) - 25} more (use --json for all)")


if __name__ == "__main__":
    main()
