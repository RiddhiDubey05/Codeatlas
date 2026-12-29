from app.gemini import _complete_interview
from app.github import RepositorySnapshot


def test_interview_always_has_ten_questions():
    snapshot = RepositorySnapshot("o", "r", "abc", ["README.md", "app.py"], "README.md\napp.py", {"README.md": "A project"}, {"app.py": "def main(): pass"}, {"description": "A project", "language": "Python"})
    result = _complete_interview({}, snapshot)
    assert len(result["questions"]) == 10
    assert result["two_minute_explanation"]
    assert result["weak_points"]
