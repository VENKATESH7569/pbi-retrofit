"""Check layout files and recipes against the JSON Schemas shipped in ``pbi_retrofit/schemas``.

jsonschema is optional: without it only a minimal check runs.
"""
from __future__ import annotations

import json
from importlib import resources


def schema(name: str) -> dict:
    return json.loads(resources.files("pbi_retrofit").joinpath("schemas", f"{name}.schema.json").read_text(encoding="utf-8"))


def check(data, name: str) -> list[str]:
    """Return a list of readable errors (empty when the document is valid)."""
    try:
        import jsonschema
    except ImportError:
        return _minimal(data, name)
    validator = jsonschema.Draft7Validator(schema(name))
    errors = []
    for e in sorted(validator.iter_errors(data), key=lambda e: list(e.absolute_path)):
        where = "/".join(str(p) for p in e.absolute_path) or "(root)"
        errors.append(f"{where}: {e.message}")
    return errors


def _minimal(data, name: str) -> list[str]:
    if not isinstance(data, dict):
        return ["(root): must be a mapping"]
    if name == "layout":
        if not isinstance(data.get("pages"), list):
            return ["pages: required list"]
        return [f"pages/{i}: 'source' is required" for i, p in enumerate(data["pages"])
                if not isinstance(p, dict) or "source" not in p]
    if name == "recipe":
        return [f"{k}: required" for k in ("report", "out", "steps") if k not in data]
    return []
