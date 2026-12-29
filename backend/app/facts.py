from .github import RepositorySnapshot


def build_fact_explanation(snapshot: RepositorySnapshot) -> dict:
    """Create a truthful no-AI explanation from repository evidence."""
    files = snapshot.files
    language = snapshot.metadata.get("language") or "Not found"
    description = snapshot.metadata.get("description") or "Not found"
    important = [path for path in files if path.lower().endswith(("readme.md", "pyproject.toml", "requirements.txt", "package.json", "go.mod", "cargo.toml", "main.py", "app.py", "server.py"))][:8]
    run_steps = []
    if "requirements.txt" in snapshot.selected_text or "pyproject.toml" in snapshot.selected_text:
        run_steps = [{"step": "Create a Python environment and install the repository dependencies.", "based_on": [path for path in important if path.lower().endswith(("requirements.txt", "pyproject.toml"))]}]
    elif "package.json" in snapshot.selected_text:
        run_steps = [{"step": "Install the Node.js dependencies and use the scripts declared in package.json.", "based_on": ["package.json"]}]
    else:
        run_steps = [{"step": "Not found", "based_on": important[:1] or ["Not found"]}]
    flow = [{"step": f"The repository contains {len(files)} visible files.", "based_on": ["repository file tree"]}, {"step": f"The detected primary language is {language}.", "based_on": ["GitHub repository metadata"]}]
    if important:
        flow.append({"step": f"Start reading with {important[0]} and then inspect the adjacent entry or dependency files.", "based_on": important[:3]})
    return {
        "what_it_does": description,
        "who_it_is_for": "Not found",
        "problem_solved": "Not found",
        "tech_stack": [{"name": str(language), "based_on": ["GitHub repository metadata"]}],
        "features": [{"text": f"Contains {len(files)} visible files and a bounded set of readable source files.", "based_on": ["repository file tree"]}],
        "how_it_works": flow,
        "how_to_run": run_steps,
        "where_to_start_reading": [{"path": path, "reason": "Selected from the repository tree as a README, dependency file, or likely entry point.", "based_on": [path]} for path in important[:5]] or [{"path": "Not found", "reason": "Not found", "based_on": ["Not found"]}],
        "limitations": [{"text": "AI explanation was unavailable, so unsupported claims are shown as Not found.", "based_on": ["CodeAtlas fallback"]}],
    }
