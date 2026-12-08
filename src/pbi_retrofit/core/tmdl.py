"""Minimal TMDL reader: table, column, measure and hierarchy names. Expressions are never evaluated."""
from __future__ import annotations

import re
from pathlib import Path

_TABLE = re.compile(r"^table\s+(.+?)\s*$")
_DTYPE = re.compile(r"^\t\tdataType:\s*(\w+)")
_MEMBER = re.compile(r"^\t(column|measure|hierarchy|calculationGroup)\s+('(?:[^']|'')+'|[^\s=]+)")


def _unquote(name: str) -> str:
    name = name.strip()
    if name.startswith("'") and name.endswith("'"):
        return name[1:-1].replace("''", "'")
    return name


def read_model(model_dir: Path) -> dict[str, dict[str, set[str]]]:
    """Return {table: {"column": {...}, "measure": {...}, "hierarchy": {...}}} from definition/tables/*.tmdl."""
    tables: dict[str, dict[str, set[str]]] = {}
    tdir = Path(model_dir) / "definition" / "tables"
    if not tdir.is_dir():
        return tables
    for f in sorted(tdir.glob("*.tmdl")):
        current = None
        for line in f.read_text(encoding="utf-8").splitlines():
            m = _TABLE.match(line)
            if m:
                current = _unquote(m.group(1))
                tables[current] = {"column": set(), "measure": set(), "hierarchy": set(), "types": {}}
                member = None
                continue
            m = _MEMBER.match(line)
            if m and current:
                kind = m.group(1) if m.group(1) in ("column", "measure", "hierarchy") else "column"
                member = _unquote(m.group(2))
                tables[current][kind].add(member)
                continue
            m = _DTYPE.match(line)
            if m and current and member:
                tables[current]["types"][member] = m.group(1)
    return tables


def name_clashes(model: dict) -> list[tuple[str, str, str]]:
    """Names the Analysis Services engine refuses, as (table, name, reason): a measure named like a column of
    its own table, or two measures with the same name anywhere in the model. Desktop will not open such a model."""
    out, seen = [], {}
    for table, t in model.items():
        for name in sorted(t["measure"] & t["column"]):
            out.append((table, name, "column"))
        for name in sorted(t["measure"]):
            key = name.casefold()
            if key in seen and seen[key] != table:
                out.append((table, name, seen[key]))
            seen.setdefault(key, table)
    return out


def data_type(model: dict, table: str, name: str) -> str | None:
    return model.get(table, {}).get("types", {}).get(name)


def has_field(model: dict, table: str, name: str) -> bool:
    t = model.get(table)
    if t is None:
        return False
    return name in t["column"] or name in t["measure"] or name in t["hierarchy"]
