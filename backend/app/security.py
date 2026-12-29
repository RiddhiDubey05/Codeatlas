import re
from urllib.parse import urlparse


GITHUB_RE = re.compile(r"^https://github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)/?$")


def parse_public_github_url(value: str) -> tuple[str, str]:
    value = value.strip()
    match = GITHUB_RE.fullmatch(value)
    parsed = urlparse(value)
    if not match or parsed.query or parsed.fragment or parsed.username or parsed.password:
        raise ValueError("Use a public repository link like https://github.com/owner/repository")
    owner, repo = match.groups()
    if owner in {".", ".."} or repo in {".", ".."}:
        raise ValueError("That repository link is not valid")
    return owner, repo


SECRET_NAME_RE = re.compile(r"(^|[/\\])(?:\.env(?:\..*)?|.*(?:secret|credential|token|password|private.?key).*)(?:$|[/\\])", re.I)
SECRET_VALUE_RE = re.compile(r"(?i)(api[_-]?key|secret|token|password|private[_-]?key)(\s*[=:]\s*)([^\s,;]+)")


def is_secret_path(path: str) -> bool:
    name = path.replace("\\", "/").split("/")[-1]
    return bool(SECRET_NAME_RE.search(path) or name.lower() in {".npmrc", ".pypirc", "id_rsa"})


def redact_secrets(text: str) -> str:
    return SECRET_VALUE_RE.sub(lambda m: f"{m.group(1)}{m.group(2)}[REDACTED]", text)

