from app.facts import build_fact_explanation
from app.github import RepositorySnapshot


def test_fact_fallback_is_complete_and_truthful():
    snapshot = RepositorySnapshot("o", "r", "abc", ["README.md", "requirements.txt", "app.py"], "README.md\nrequirements.txt\napp.py", {"requirements.txt": "fastapi"}, {"app.py": "def main(): pass"}, {"description": "A public API", "language": "Python"})
    result = build_fact_explanation(snapshot)
    assert result["what_it_does"] == "A public API"
    assert result["who_it_is_for"] == "Not found"
    assert result["how_to_run"][0]["based_on"] == ["requirements.txt"]
