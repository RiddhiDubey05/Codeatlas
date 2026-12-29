import json
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed, TimeoutError as FuturesTimeoutError
from collections import Counter
from dataclasses import dataclass
from io import BytesIO
from pathlib import PurePosixPath
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from urllib.parse import quote

from .config import Settings
from .security import is_secret_path, redact_secrets


class RepositoryError(Exception):
    pass


@dataclass
class RepositorySnapshot:
    owner: str
    repo: str
    commit_id: str
    files: list[str]
    tree: str
    selected_text: dict[str, str]
    source_text: dict[str, str]
    metadata: dict[str, str | int]


def _get_json(url: str) -> dict:
    request = Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "CodeAtlas/1.0"})
    try:
        with urlopen(request, timeout=15) as response:
            return json.loads(response.read())
    except HTTPError as exc:
        if exc.code in {403, 429}:
            raise RepositoryError("GitHub is rate limiting this request. Try again later.") from exc
        if exc.code == 404:
            raise RepositoryError("Repository not found or it is not public.") from exc
        raise RepositoryError("GitHub could not provide that repository.") from exc
    except (URLError, TimeoutError) as exc:
        raise RepositoryError("GitHub could not be reached. Try again later.") from exc


def _download(url: str, settings: Settings) -> bytes:
    request = Request(url, headers={"User-Agent": "CodeAtlas/1.0", "Accept": "application/zip"})
    try:
        with urlopen(request, timeout=settings.max_analysis_seconds) as response:
            length = response.headers.get("Content-Length")
            if length and int(length) > settings.max_download_bytes:
                raise RepositoryError("This repository is too large to analyse safely.")
            chunks: list[bytes] = []
            total = 0
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    return b"".join(chunks)
                total += len(chunk)
                if total > settings.max_download_bytes:
                    raise RepositoryError("This repository is too large to analyse safely.")
                chunks.append(chunk)
    except (URLError, TimeoutError) as exc:
        raise RepositoryError("The repository download timed out. Try again later.") from exc


def load_repository(owner: str, repo: str, settings: Settings) -> RepositorySnapshot:
    api = f"https://api.github.com/repos/{owner}/{repo}"
    metadata = _get_json(api)
    if metadata.get("private") or metadata.get("visibility") not in {None, "public"}:
        raise RepositoryError("Only public repositories can be analysed.")
    branch = metadata.get("default_branch") or "main"
    branch_data = _get_json(f"{api}/branches/{branch}")
    commit_id = branch_data.get("commit", {}).get("sha", "")
    if not commit_id:
        raise RepositoryError("Could not identify the repository commit.")
    return _read_tree(owner, repo, commit_id, settings, metadata)


def _read_tree(owner: str, repo: str, commit_id: str, settings: Settings, metadata: dict) -> RepositorySnapshot:
    api = f"https://api.github.com/repos/{owner}/{repo}"
    tree_data = _get_json(f"{api}/git/trees/{commit_id}?recursive=1")
    entries = tree_data.get("tree", [])[: settings.max_tree_entries]
    files = sorted({entry["path"] for entry in entries if entry.get("type") == "blob" and _safe_repo_path(entry["path"]) and not is_secret_path(entry["path"])})
    if len(files) > settings.max_file_count:
        files = files[: settings.max_file_count]
    selected_paths = _select_paths(files, settings.max_source_files)
    selected: dict[str, str] = {}
    source_text: dict[str, str] = {}
    total_downloaded = 0
    deadline = time.monotonic() + settings.max_analysis_seconds

    def fetch(path: str) -> tuple[str, str] | None:
        if time.monotonic() >= deadline:
            return None
        try:
            text = _download_text(f"https://raw.githubusercontent.com/{owner}/{repo}/{commit_id}/{quote(path, safe='/')}", settings)
            return path, text
        except RepositoryError:
            return None

    # Raw-file requests are independent. Parallel bounded reads prevent a large
    # repository from spending minutes waiting on one file at a time.
    pool = ThreadPoolExecutor(max_workers=12)
    try:
        futures = [pool.submit(fetch, path) for path in selected_paths]
        for future in as_completed(futures, timeout=max(1, settings.max_analysis_seconds)):
            if time.monotonic() >= deadline or total_downloaded >= settings.max_extracted_bytes:
                break
            result = future.result()
            if not result:
                continue
            path, text = result
            size = len(text.encode("utf-8"))
            if total_downloaded + size > settings.max_extracted_bytes:
                continue
            total_downloaded += size
            if _is_relevant(path):
                selected[path] = text
            if _is_text_source(path):
                source_text[path] = text
    except FuturesTimeoutError:
        pass
    finally:
        for future in futures:
            future.cancel()
        pool.shutdown(wait=False, cancel_futures=True)
    file_types = Counter((path.rsplit(".", 1)[-1].lower() if "." in path.rsplit("/", 1)[-1] else "no extension") for path in files)
    folders = Counter((path.split("/", 1)[0] if "/" in path else "/") for path in files)
    metadata_out = {"description": metadata.get("description") or "Not found", "language": metadata.get("language") or "Not found", "stars": metadata.get("stargazers_count", 0), "file_types": dict(file_types.most_common(10)), "top_folders": dict(folders.most_common(10)), "analysis_files_read": len(source_text), "analysis_strategy": "Git tree plus bounded relevant files", "tree_sampled": bool(tree_data.get("truncated"))}
    return RepositorySnapshot(owner, repo, commit_id, files, _build_tree(files), selected, source_text, metadata_out)


def _download_text(url: str, settings: Settings) -> str:
    request = Request(url, headers={"User-Agent": "CodeAtlas/1.0", "Accept": "text/plain"})
    try:
        with urlopen(request, timeout=min(8, settings.max_analysis_seconds)) as response:
            length = response.headers.get("Content-Length")
            if length and int(length) > settings.max_file_bytes:
                raise RepositoryError("A selected repository file is too large to inspect safely.")
            data = response.read(settings.max_file_bytes + 1)
            if len(data) > settings.max_file_bytes:
                raise RepositoryError("A selected repository file is too large to inspect safely.")
            return redact_secrets(data.decode("utf-8", errors="replace"))
    except (URLError, TimeoutError) as exc:
        raise RepositoryError("A repository file could not be read.") from exc


def _safe_repo_path(path: str) -> bool:
    candidate = PurePosixPath(path)
    return not candidate.is_absolute() and ".." not in candidate.parts and "\\" not in path


def _select_paths(files: list[str], limit: int) -> list[str]:
    names = ("readme", "pyproject.toml", "requirements.txt", "package.json", "go.mod", "cargo.toml", "pom.xml", "build.gradle", "dockerfile", "manage.py", "main.py", "app.py", "server.py", "index.js", "index.ts", "src/main", "src/index")
    priority = [path for path in files if any(path.lower() == name or path.lower().endswith("/" + name) or name in path.lower() for name in names)]
    source = [path for path in files if _is_text_source(path) and path not in priority]
    source.sort(key=lambda path: (path.count("/"), len(path), path))
    return list(dict.fromkeys(priority + source))[:limit]


def _read_archive(owner: str, repo: str, commit_id: str, archive: bytes, settings: Settings, metadata: dict) -> RepositorySnapshot:
    files: list[str] = []
    selected: dict[str, str] = {}
    source_text: dict[str, str] = {}
    total_extracted = 0
    try:
        with zipfile.ZipFile(BytesIO(archive)) as zipped:
            for info in zipped.infolist():
                path = PurePosixPath(info.filename)
                parts = path.parts
                is_symlink = (info.external_attr >> 16) & 0o170000 == 0o120000
                if len(parts) < 2 or path.is_absolute() or ".." in parts or info.is_dir() or is_symlink:
                    continue
                relative = "/".join(parts[1:])
                if is_secret_path(relative):
                    continue
                if len(files) >= settings.max_file_count:
                    raise RepositoryError("This repository has too many files to analyse safely.")
                total_extracted += info.file_size
                if total_extracted > settings.max_extracted_bytes:
                    raise RepositoryError("The extracted repository is too large to analyse safely.")
                files.append(relative)
                if _is_relevant(relative):
                    data = zipped.read(info)
                    if len(data) <= 120_000:
                        selected[relative] = redact_secrets(data.decode("utf-8", errors="replace"))
                if _is_text_source(relative) and info.file_size <= 120_000:
                    data = zipped.read(info)
                    source_text[relative] = redact_secrets(data.decode("utf-8", errors="replace"))
    except zipfile.BadZipFile as exc:
        raise RepositoryError("GitHub returned an invalid repository archive.") from exc
    file_types = Counter((path.rsplit(".", 1)[-1].lower() if "." in path.rsplit("/", 1)[-1] else "no extension") for path in files)
    folders = Counter((path.split("/", 1)[0] if "/" in path else "/") for path in files)
    return RepositorySnapshot(owner, repo, commit_id, sorted(files), _build_tree(files), selected, source_text, {"description": metadata.get("description") or "Not found", "language": metadata.get("language") or "Not found", "stars": metadata.get("stargazers_count", 0), "file_types": dict(file_types.most_common(10)), "top_folders": dict(folders.most_common(10))})


def _is_relevant(path: str) -> bool:
    lower = path.lower()
    names = ("readme.md", "pyproject.toml", "requirements.txt", "package.json", "go.mod", "cargo.toml", "pom.xml", "build.gradle")
    return lower.endswith(names) or (path.count("/") <= 1 and lower.endswith((".py", ".js", ".ts", ".tsx", ".java", ".go", ".rs")))


def _is_text_source(path: str) -> bool:
    return path.lower().endswith((".py", ".js", ".jsx", ".ts", ".tsx", ".java", ".go", ".rs", ".css", ".html", ".md", ".txt", ".toml", ".yaml", ".yml", ".json"))


def _build_tree(files: list[str]) -> str:
    return "\n".join(files)

