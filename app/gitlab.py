from __future__ import annotations

import base64
import json
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable


class GitLabPushError(RuntimeError):
    """Raised when GitLab rejects the commit or is unreachable."""


def _request(
    url: str, *, token: str, data: bytes | None = None, method: str = "GET"
) -> tuple[int, bytes]:
    headers = {"PRIVATE-TOKEN": token}
    if data is not None:
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()
    except OSError as exc:
        raise GitLabPushError(f"No se pudo contactar a GitLab: {exc}") from exc


def file_exists(base_url: str, token: str, project: str, branch: str, file_path: str) -> bool:
    encoded_path = urllib.parse.quote(file_path, safe="")
    url = (
        f"{base_url}/projects/{project}/repository/files/{encoded_path}"
        f"?ref={urllib.parse.quote(branch, safe='')}"
    )
    status, _ = _request(url, token=token)
    return status == 200


def build_actions(files: list[tuple[str, bytes]], exists: Callable[[str], bool]) -> list[dict]:
    """Build GitLab Commits API actions, encoding binaries as base64."""
    actions = []
    for file_path, data in files:
        action = "update" if exists(file_path) else "create"
        try:
            text = data.decode("utf-8")
            body = {"action": action, "file_path": file_path, "content": text}
        except UnicodeDecodeError:
            body = {
                "action": action,
                "file_path": file_path,
                "content": base64.b64encode(data).decode("ascii"),
                "encoding": "base64",
            }
        actions.append(body)
    return actions


def create_commit(
    base_url: str,
    token: str,
    project: str,
    branch: str,
    message: str,
    actions: list[dict],
) -> None:
    url = f"{base_url}/projects/{project}/repository/commits"
    payload = json.dumps({"branch": branch, "commit_message": message, "actions": actions}).encode(
        "utf-8"
    )
    status, body = _request(url, token=token, data=payload, method="POST")
    if status not in (200, 201):
        detail = body.decode("utf-8", "replace")[:500]
        raise GitLabPushError(f"GitLab rechazó el commit ({status}): {detail}")
