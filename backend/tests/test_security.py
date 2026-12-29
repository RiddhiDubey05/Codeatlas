import pytest
from app.security import parse_public_github_url, redact_secrets, is_secret_path


def test_accepts_only_public_github_shape():
    assert parse_public_github_url("https://github.com/octocat/Hello-World") == ("octocat", "Hello-World")
    for value in ["http://github.com/a/b", "https://gitlab.com/a/b", "https://github.com/a/b?x=1", "https://github.com/a/b/extra"]:
        with pytest.raises(ValueError):
            parse_public_github_url(value)


def test_redacts_secret_values_and_paths():
    assert "[REDACTED]" in redact_secrets("api_key = super-secret")
    assert is_secret_path("config/.env.production")
    assert not is_secret_path("src/main.py")

