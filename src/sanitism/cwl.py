"""What sanitism reads from a CWL workflow, without a CWL library.

A workflow file is YAML. Three things are read from it: the containers it and
its tools pull, which job values are files, and the step graph.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

FILE_CLASSES = ("File", "Directory")


def load(path: Path) -> Any:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


# ── containers ───────────────────────────────────────────────────────────────

def containers(workflow: Path) -> list[str]:
    """Every `dockerPull` of the workflow and of the tools its steps run, sorted, each once."""
    found: set[str] = set()
    seen: set[Path] = set()

    def walk(value: Any, base: Path) -> None:
        if isinstance(value, dict):
            pull = value.get("dockerPull")
            if isinstance(pull, str):
                found.add(pull)
            run = value.get("run")
            if isinstance(run, str) and "#" not in run and "://" not in run:
                visit(base / run)
            for item in value.values():
                walk(item, base)
        elif isinstance(value, list):
            for item in value:
                walk(item, base)

    def visit(path: Path) -> None:
        path = path.resolve()
        if path in seen or not path.is_file():
            return
        seen.add(path)
        try:
            walk(load(path), path.parent)
        except yaml.YAMLError:
            pass

    visit(workflow)
    return sorted(found)


# ── job values ───────────────────────────────────────────────────────────────

def is_file_value(value: Any) -> bool:
    if isinstance(value, dict):
        return value.get("class") in FILE_CLASSES
    if isinstance(value, list) and value:
        return all(is_file_value(v) for v in value)
    return False


def file_values(value: Any) -> list[dict]:
    return [value] if isinstance(value, dict) else list(value)


# ── the step graph ───────────────────────────────────────────────────────────

def _name(raw: Any) -> str:
    """`#main/measurements` or `measurements` → `measurements`."""
    return str(raw).lstrip("#").rsplit("/", 1)[-1]


def _entries(section: Any, key: str = "id") -> list[tuple[str, Any]]:
    """(name, body) of a CWL map-or-list section, in file order."""
    if isinstance(section, dict):
        return [(str(k), v) for k, v in section.items()]
    if isinstance(section, list):
        out = []
        for item in section:
            if isinstance(item, dict) and item.get(key) is not None:
                out.append((_name(item[key]), item))
            elif isinstance(item, str):
                out.append((_name(item), None))
        return out
    return []


def type_text(t: Any) -> str:
    """A CWL type as written: `File`, `float`, `File[]`, `File?`."""
    if isinstance(t, str):
        return t
    if isinstance(t, dict):
        if t.get("type") == "array":
            return f"{type_text(t.get('items'))}[]"
        if "type" in t:
            return type_text(t["type"])
        return "record"
    if isinstance(t, list):
        rest = [x for x in t if x != "null"]
        if len(rest) == 1 and len(t) == 2:
            return f"{type_text(rest[0])}?"
        return " | ".join(type_text(x) for x in t)
    return str(t)


def _sources(value: Any) -> list[str]:
    """The sources of a step input or a workflow output, as written."""
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        return [s for v in value for s in _sources(v)]
    if isinstance(value, dict):
        for key in ("source", "outputSource"):
            if key in value:
                return _sources(value[key])
    return []


def _source_node(source: str, steps: set[str]) -> str:
    """`label/labelled` → `step:label`; `measurements` → `in:measurements`."""
    parts = source.lstrip("#").split("/")
    if len(parts) >= 2 and parts[-2] in steps:
        return f"step:{parts[-2]}"
    return f"in:{parts[-1]}"


def graph(document: Any) -> dict | None:
    """`{nodes, edges}` of a CWL Workflow; None for anything else."""
    if not isinstance(document, dict) or document.get("class") != "Workflow":
        return None
    steps = {name for name, _ in _entries(document.get("steps"))}
    nodes: list[dict] = []
    edges: set[tuple[str, str]] = set()
    for section in document:
        if section == "inputs":
            for name, body in _entries(document["inputs"]):
                t = body.get("type") if isinstance(body, dict) else body
                node = {"id": f"in:{name}", "kind": "input", "label": name}
                if t is not None:
                    node["type"] = type_text(t)
                nodes.append(node)
        elif section == "outputs":
            for name, body in _entries(document["outputs"]):
                nodes.append({"id": f"out:{name}", "kind": "output", "label": name})
                if isinstance(body, dict):
                    for source in _sources(body.get("outputSource")):
                        edges.add((_source_node(source, steps), f"out:{name}"))
        elif section == "steps":
            for name, body in _entries(document["steps"]):
                body = body if isinstance(body, dict) else {}
                node = {"id": f"step:{name}", "kind": "step", "label": name}
                run = body.get("run")
                if isinstance(run, str):
                    node["run"] = run
                elif isinstance(run, dict):
                    node["run"] = str(run.get("id") or run.get("class") or "inline")
                if body.get("scatter"):
                    node["scatter"] = True
                nodes.append(node)
                for _, port in _entries(body.get("in")):
                    for source in _sources(port):
                        edges.add((_source_node(source, steps), f"step:{name}"))
    return {"nodes": nodes, "edges": [list(e) for e in sorted(edges)]}
