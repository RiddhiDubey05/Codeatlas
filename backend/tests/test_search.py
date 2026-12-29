from app.search import bm25_search


def test_bm25_returns_relevant_file_and_line():
    results = bm25_search({"auth.py": "def login(user):\n    return user\n", "main.py": "print('hello')\n"}, "where is login handled")
    assert results[0]["path"] == "auth.py"
    assert 1 in results[0]["lines"]


def test_bm25_returns_empty_for_no_terms():
    assert bm25_search({"a.py": "x = 1"}, "!!!") == []
