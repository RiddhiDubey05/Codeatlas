from io import BytesIO
from zipfile import ZipFile, ZipInfo

from app.config import Settings
from app.github import _read_archive


def _archive(entries):
    buffer = BytesIO()
    with ZipFile(buffer, "w") as archive:
        for name, content, mode in entries:
            info = ZipInfo(name)
            if mode:
                info.external_attr = mode << 16
            archive.writestr(info, content)
    return buffer.getvalue()


def test_skips_env_and_redacts_secrets():
    snapshot = _read_archive("owner", "repo", "abc", _archive([
        ("repo-abc/.env", "API_KEY=do-not-read", 0),
        ("repo-abc/app.py", "TOKEN = visible-but-redacted", 0),
    ]), Settings(), {"description": None, "language": "Python", "stargazers_count": 0})
    assert ".env" not in snapshot.files
    assert "[REDACTED]" in snapshot.source_text["app.py"]


def test_rejects_symlink_entries():
    snapshot = _read_archive("owner", "repo", "abc", _archive([("repo-abc/link.py", "target", 0o120777)]), Settings(), {})
    assert snapshot.files == []
