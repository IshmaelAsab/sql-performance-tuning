r"""Parse the saved TMDL of PBIReport.SemanticModel into one JSON dictionary (tables, columns, measures,
partitions, relationships, parameters). Read from disk, never from memory or the live model.

    py -3.12 tmdl_parse.py            ->  _doc\build\data\model.json
"""
from __future__ import annotations
import json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEF = ROOT / "PBIReport.SemanticModel" / "definition"
OUT = Path(__file__).resolve().parent / "data" / "model.json"

SKIP_CHILDREN = ("annotation ", "changedProperty", "extendedProperty")


def depth(line: str) -> int:
    return len(line) - len(line.lstrip("\t"))


def unquote(name: str) -> str:
    name = name.strip()
    if name.startswith("'") and name.endswith("'"):
        return name[1:-1].replace("''", "'")
    return name


def split_header(text: str):
    """'column 'A b' = expr' -> ('column', "A b", 'expr' or None)."""
    m = re.match(r"^(\w+)\s+('(?:[^']|'')+'|[^=]+?)\s*(?:=\s*(.*))?$", text)
    if not m:
        return None, None, None
    return m.group(1), unquote(m.group(2)), m.group(3)


def clean_expr(lines):
    out = [l for l in lines if l.strip() != "```"]
    while out and not out[0].strip():
        out.pop(0)
    while out and not out[-1].strip():
        out.pop()
    if not out:
        return ""
    pad = min(depth(l) for l in out if l.strip())
    return "\n".join(l[pad:] if l.strip() else "" for l in out)


def parse_block(lines, start, d):
    """Parse properties/children of an object whose header is at depth d (lines[start] is the header).
    Returns (props, children, expr_lines, next_index)."""
    props, children, expr = {}, [], []
    i = start + 1
    cur_multi = None  # property name being read as multi-line value
    multi = {}
    while i < len(lines):
        l = lines[i]
        if not l.strip():
            i += 1; continue
        dl = depth(l)
        if dl <= d:
            break
        if dl >= d + 2:
            (multi.setdefault(cur_multi, []) if cur_multi else expr).append(l)
            i += 1; continue
        s = l.strip()
        cur_multi = None
        if s.startswith("///"):
            i += 1; continue
        if s.startswith(SKIP_CHILDREN):
            # skip annotation and its continuation lines
            i += 1
            while i < len(lines) and (not lines[i].strip() or depth(lines[i]) > dl):
                i += 1
            continue
        kv = re.match(r"^(\w+)\s*:\s*(.*)$", s)
        if kv:
            props[kv.group(1)] = kv.group(2).strip(); i += 1; continue
        km = re.match(r"^(\w+)\s*=\s*(.*)$", s)
        if km and km.group(1) in ("source", "expression", "defaultExpression"):
            cur_multi = km.group(1)
            if km.group(2).strip():
                multi.setdefault(cur_multi, []).append("\t" * (d + 2) + km.group(2).strip())
            i += 1; continue
        if re.match(r"^\w+$", s):
            props[s] = True; i += 1; continue
        children.append(i)
        i += 1
        while i < len(lines) and (not lines[i].strip() or depth(lines[i]) > dl):
            i += 1
    for k, v in multi.items():
        props[k] = clean_expr(v)
    return props, children, expr, i


def descriptions_before(lines, idx):
    out, j = [], idx - 1
    while j >= 0 and lines[j].strip().startswith("///"):
        out.insert(0, lines[j].strip()[3:].strip()); j -= 1
    return " ".join(out)


def parse_object(lines, idx):
    l = lines[idx]
    d = depth(l)
    kind, name, inline = split_header(l.strip())
    props, children, expr, nxt = parse_block(lines, idx, d)
    expression = clean_expr(([("\t" * (d + 2)) + inline] if inline and inline.strip() else []) + expr) if (inline is not None) else None
    return dict(kind=kind, name=name, description=descriptions_before(lines, idx), expression=expression, props=props,
                children=[parse_object(lines, c) for c in children])


def parse_table(path: Path):
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    hdr = next(i for i, l in enumerate(lines) if l.startswith("table "))
    t = parse_object(lines, hdr)
    table = dict(name=t["name"], description=t["description"], hidden=bool(t["props"].get("isHidden")),
                 columns=[], measures=[], partitions=[], hierarchies=[])
    for ch in t["children"]:
        p = ch["props"]
        if ch["kind"] == "column":
            table["columns"].append(dict(
                name=ch["name"], dataType=p.get("dataType", ""), kind="calculated" if ch["expression"] else "data",
                expression=ch["expression"] or "", sourceColumn=p.get("sourceColumn", ""), formatString=p.get("formatString", ""),
                hidden=bool(p.get("isHidden")), sortByColumn=unquote(p.get("sortByColumn", "")), summarizeBy=p.get("summarizeBy", ""),
                dataCategory=p.get("dataCategory", ""), isKey=bool(p.get("isKey")), description=ch["description"]))
        elif ch["kind"] == "measure":
            table["measures"].append(dict(
                name=ch["name"], expression=ch["expression"] or "", formatString=p.get("formatString", ""),
                displayFolder=p.get("displayFolder", ""), hidden=bool(p.get("isHidden")), description=ch["description"]))
        elif ch["kind"] == "partition":
            # header: partition Name = m | calculated | entity
            kind = (ch["expression"] or "").strip()
            table["partitions"].append(dict(name=ch["name"], type=kind, mode=p.get("mode", ""), source=p.get("source", "")))
        elif ch["kind"] == "hierarchy":
            table["hierarchies"].append(dict(name=ch["name"]))
    return table


def parse_relationships(path: Path):
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    rels = []
    for i, l in enumerate(lines):
        if l.startswith("relationship "):
            o = parse_object(lines, i)
            p = o["props"]
            def sp(ref):
                m = re.match(r"^('(?:[^']|'')+'|[^.]+)\.('(?:[^']|'')+'|.+)$", ref)
                return unquote(m.group(1)), unquote(m.group(2))
            ft, fc = sp(p["fromColumn"]); tt, tc = sp(p["toColumn"])
            rels.append(dict(name=o["name"], fromTable=ft, fromColumn=fc, toTable=tt, toColumn=tc,
                             active=str(p.get("isActive", "true")).lower() != "false",
                             crossFilter=p.get("crossFilteringBehavior", "oneDirection"),
                             fromCardinality=p.get("fromCardinality", "many"), toCardinality=p.get("toCardinality", "one")))
    return rels


def parse_expressions(path: Path):
    if not path.exists():
        return []
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    out = []
    for i, l in enumerate(lines):
        if l.startswith("expression "):
            o = parse_object(lines, i)
            out.append(dict(name=o["name"], expression=o["expression"] or "", description=o["description"]))
    return out


def lineage(table):
    """Plain-language source of a table from its partition."""
    if not table["partitions"]:
        return "", ""
    p = table["partitions"][0]
    src = p["source"]
    if p["type"] == "calculated":
        return "DAX calculated table", src
    m = re.search(r'Sql\.Database\("([^"]+)",\s*"([^"]+)"\)', src)
    if m:
        item = re.search(r'Item="([^"]+)"', src)
        return f"SQL Server {m.group(2)}.dbo.{item.group(1) if item else '?'} (imported; never refreshed in this solution)", src
    f = re.search(r'#"Python Outputs Folder"\s*&\s*"([^"]+)"', src)
    if f:
        return f"CSV {f.group(1)} via parameter Python Outputs Folder", src
    return f"Power Query ({p['type']})", src


def main():
    tables = [parse_table(p) for p in sorted((DEF / "tables").glob("*.tmdl"))]
    for t in tables:
        t["source"], t["sourceCode"] = lineage(t)
    rels = parse_relationships(DEF / "relationships.tmdl")
    exprs = parse_expressions(DEF / "expressions.tmdl")
    model = dict(tables=tables, relationships=rels, expressions=exprs)
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(model, indent=1), encoding="utf-8")
    n_m = sum(len(t["measures"]) for t in tables)
    n_c = sum(len(t["columns"]) for t in tables)
    n_cc = sum(1 for t in tables for c in t["columns"] if c["kind"] == "calculated")
    print(f"tables {len(tables)}; columns {n_c} (calculated {n_cc}); measures {n_m}; relationships {len(rels)}; expressions {len(exprs)}")
    for t in tables:
        print(f"  {t['name']}: {len(t['columns'])} cols, {len(t['measures'])} measures, {t['source'][:70]}")


if __name__ == "__main__":
    main()
