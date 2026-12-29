import ast
from dataclasses import dataclass, asdict
from pathlib import PurePosixPath


@dataclass
class Symbol:
    name: str
    kind: str
    line: int
    end_line: int


@dataclass
class FileNode:
    path: str
    purpose: str
    symbols: list[Symbol]
    imports: list[str]
    imported_by: list[str]


def build_python_map(source_text: dict[str, str]) -> dict:
    paths = set(source_text)
    modules = {_module_name(p): p for p in paths if p.endswith(".py")}
    nodes: dict[str, FileNode] = {}
    edges: list[dict[str, str]] = []
    for path, text in source_text.items():
        if not path.endswith(".py"):
            continue
        imports: set[str] = set()
        symbols: list[Symbol] = []
        try:
            tree = ast.parse(text, filename=path)
        except SyntaxError:
            nodes[path] = FileNode(path, "Python file with syntax that could not be parsed", [], [], [])
            continue
        for item in ast.walk(tree):
            if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                symbols.append(Symbol(item.name, "class" if isinstance(item, ast.ClassDef) else "function", item.lineno, getattr(item, "end_lineno", item.lineno)))
            if isinstance(item, ast.Import):
                imports.update(alias.name for alias in item.names)
            elif isinstance(item, ast.ImportFrom):
                base = item.module or ""
                if item.level:
                    parent = _module_name(path).split(".")[:-1]
                    base = ".".join(parent[: max(0, len(parent) - item.level + 1)] + ([base] if base else []))
                imports.add(base)
                imports.update(f"{base}.{alias.name}" for alias in item.names if alias.name != "*")
        resolved = sorted({modules[name] for name in imports if name in modules} | {modules[name.split(".")[0]] for name in imports if name.split(".")[0] in modules})
        nodes[path] = FileNode(path, _purpose(path, tree), sorted(symbols, key=lambda x: x.line), resolved, [])
        for target in resolved:
            edges.append({"source": path, "target": target})
    for edge in edges:
        nodes[edge["target"]].imported_by.append(edge["source"])
    entry_points = _entry_points(sorted(nodes))
    flow = _reading_flow(entry_points, nodes, edges)
    return {"language": "python", "nodes": [asdict(node) for node in nodes.values()], "edges": edges, "entry_points": entry_points, "reading_flow": flow}


def _entry_points(paths: list[str]) -> list[str]:
    preferred = [path for path in paths if path.lower().endswith(("/main.py", "/app.py", "/manage.py", "/server.py", "main.py", "app.py", "manage.py", "server.py"))]
    return (preferred or paths[:3])[:5]


def _reading_flow(entry_points: list[str], nodes: dict[str, FileNode], edges: list[dict[str, str]]) -> list[dict[str, str]]:
    outgoing: dict[str, list[str]] = {}
    for edge in edges:
        outgoing.setdefault(edge["source"], []).append(edge["target"])
    flow: list[dict[str, str]] = []
    seen: set[str] = set()
    queue = list(entry_points)
    while queue and len(flow) < 12:
        path = queue.pop(0)
        if path in seen or path not in nodes:
            continue
        seen.add(path)
        reason = "Likely entry point" if path in entry_points else "Imported by the previous step"
        flow.append({"path": path, "reason": reason})
        queue.extend(outgoing.get(path, []))
    return flow


def _module_name(path: str) -> str:
    value = str(PurePosixPath(path).with_suffix(""))
    return value.replace("/", ".").removesuffix(".__init__")


def _purpose(path: str, tree: ast.AST) -> str:
    doc = ast.get_docstring(tree)
    if doc:
        return doc.splitlines()[0][:180]
    return f"Python module: {path}"

