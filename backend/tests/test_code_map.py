from app.code_map import build_python_map


def test_python_map_finds_symbols_and_local_imports():
    result = build_python_map({"app/main.py": "from app.auth import login\ndef run():\n    return login()\n", "app/auth.py": "def login():\n    return True\n"})
    main = next(node for node in result["nodes"] if node["path"] == "app/main.py")
    assert main["symbols"][0]["name"] == "run"
    assert {edge["target"] for edge in result["edges"]} == {"app/auth.py"}


def test_map_marks_invalid_python_without_crashing():
    result = build_python_map({"bad.py": "def broken(:\n"})
    assert result["nodes"][0]["purpose"].startswith("Python file with syntax")

