import ast
import json
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError


def find_hotspots(owner: str, repo: str, source_text: dict[str, str], limit: int = 20) -> dict:
    commits = []
    try:
        req = Request(f"https://api.github.com/repos/{owner}/{repo}/commits?per_page=100", headers={"Accept": "application/vnd.github+json", "User-Agent": "CodeAtlas/1.0"})
        with urlopen(req, timeout=15) as response:
            commits = json.loads(response.read())
    except (HTTPError, URLError, TimeoutError):
        commits = []
    changes = {}
    for commit in commits:
        for file in commit.get("files", []):
            path = file.get("filename")
            if path in source_text:
                changes[path] = changes.get(path, 0) + 1
    rows = []
    for path, text in source_text.items():
        if not path.endswith(".py"):
            continue
        try:
            tree = ast.parse(text)
            complexity = 1 + sum(isinstance(node, (ast.If, ast.For, ast.While, ast.Try, ast.BoolOp, ast.ExceptHandler)) for node in ast.walk(tree))
        except SyntaxError:
            complexity = 0
        rows.append({"path": path, "changes": changes.get(path, 0), "complexity": complexity, "note": "A place to look, not proof of a bug."})
    rows.sort(key=lambda row: (row["changes"], row["complexity"]), reverse=True)
    return {"commits_considered": len(commits), "files": rows[:limit], "note": "Hotspots show change frequency and structural complexity; they are not proof of bugs."}
