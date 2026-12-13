import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

_RELEASE_KEYS = (
    "STRELTON_RELEASE",
    "SENTRY_RELEASE",
    "RELEASE",
    "GIT_COMMIT_SHA",
    "GIT_SHA",
    "SOURCE_VERSION",
    "HEROKU_SLUG_COMMIT",
    "VERCEL_GIT_COMMIT_SHA",
    "RAILWAY_GIT_COMMIT_SHA",
    "RENDER_GIT_COMMIT",
    "FLY_MACHINE_VERSION",
    "K_REVISION",
    "CI_COMMIT_SHA",
    "GITHUB_SHA",
    "CIRCLE_SHA1",
    "TRAVIS_COMMIT",
    "BUILD_SOURCEVERSION",
    "CODEBUILD_RESOLVED_SOURCE_VERSION",
    "AWS_LAMBDA_FUNCTION_VERSION",
)
_ENVIRONMENT_KEYS = (
    "STRELTON_ENVIRONMENT",
    "SENTRY_ENVIRONMENT",
    "APP_ENV",
    "ENVIRONMENT",
    "RAILS_ENV",
    "FLASK_ENV",
    "DJANGO_ENV",
)
_HEX = frozenset("0123456789abcdefABCDEF")


@dataclass(frozen=True)
class Detection:
    release: str
    environment: str
    release_source: str
    environment_source: str


def detect(
    env: Optional[Mapping[str, str]] = None,
    *,
    cwd: Optional[str] = None,
) -> Detection:
    values = dict(os.environ if env is None else env)
    release, release_source = _release_from_environment(values)
    if not release:
        release, release_source = _release_from_git(cwd)
    environment, environment_source = _environment_from_environment(values)
    return Detection(release, environment, release_source, environment_source)


def _release_from_environment(
    values: Mapping[str, str],
) -> tuple[str, str]:
    for key in _RELEASE_KEYS:
        value = str(values.get(key, "")).strip()
        if value and len(value) <= 200:
            return value, f"env:{key}"
    return "", ""


def _release_from_git(cwd: Optional[str]) -> tuple[str, str]:
    base = Path(cwd or os.getcwd()).resolve()
    for parent in [base, *base.parents][:6]:
        commit_file = parent / "GIT_COMMIT"
        commit = _read_text(commit_file)
        if _valid_commit(commit):
            return commit, f"file:{commit_file.name}"
        dotgit = parent / ".git"
        if dotgit.is_dir():
            commit = _git_commit(dotgit)
            if commit:
                return commit, "git:HEAD"
        elif dotgit.is_file():
            content = _read_text(dotgit)
            if content.startswith("gitdir: "):
                target = (parent / content[8:].strip()).resolve()
                commit = _git_commit(target)
                if commit:
                    return commit, "git:HEAD"
    return "", ""


def _git_commit(dotgit: Path) -> str:
    head = _read_text(dotgit / "HEAD")
    if not head:
        return ""
    if head.startswith("ref: "):
        reference = head[5:].strip()
        value = _read_text(dotgit / reference)
        if _valid_commit(value):
            return value
        packed = _read_text(dotgit / "packed-refs")
        for line in packed.splitlines():
            if line.startswith("#") or not line.strip():
                continue
            sha, _, name = line.partition(" ")
            if name.strip() == reference and _valid_commit(sha):
                return sha
        return ""
    return head if _valid_commit(head) else ""


def _read_text(path: Path) -> str:
    try:
        if not path.is_file() or path.stat().st_size > 4096:
            return ""
        return path.read_text(encoding="utf-8", errors="replace").strip()
    except (OSError, ValueError):
        return ""


def _valid_commit(value: str) -> bool:
    return len(value) in {40, 64} and all(character in _HEX for character in value)


def _environment_from_environment(
    values: Mapping[str, str],
) -> tuple[str, str]:
    for key in _ENVIRONMENT_KEYS:
        value = str(values.get(key, "")).strip()
        if value:
            return value, f"env:{key}"
    vercel = str(values.get("VERCEL_ENV", "")).strip()
    if vercel:
        return vercel, "env:VERCEL_ENV"
    netlify = str(values.get("NETLIFY_CONTEXT", "")).strip()
    if netlify:
        mapped = {
            "production": "production",
            "deploy-preview": "preview",
            "branch-deploy": "preview",
        }.get(netlify, netlify)
        return mapped, "env:NETLIFY_CONTEXT"
    for key in ("RAILWAY_ENVIRONMENT", "RENDER", "DYNO", "FLY_APP_NAME"):
        value = str(values.get(key, "")).strip()
        if value:
            return "production", f"env:{key}"
    for key in ("K_SERVICE", "AWS_LAMBDA_FUNCTION_NAME", "KUBERNETES_SERVICE_HOST"):
        value = str(values.get(key, "")).strip()
        if value:
            return "production", f"env:{key}"
    if str(values.get("FLASK_DEBUG", "")).strip().lower() in {"1", "true", "yes"}:
        return "development", "env:FLASK_DEBUG"
    if "test" in str(values.get("DJANGO_SETTINGS_MODULE", "")).lower():
        return "test", "env:DJANGO_SETTINGS_MODULE"
    if values.get("PYTEST_CURRENT_TEST"):
        return "test", "env:PYTEST_CURRENT_TEST"
    if str(values.get("CI", "")).strip().lower() in {"1", "true", "yes"}:
        return "ci", "env:CI"
    return "production", "default"


__all__ = ["Detection", "detect"]
