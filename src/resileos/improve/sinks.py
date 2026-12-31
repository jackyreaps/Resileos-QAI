"""Optional peer sinks. Any one missing must not break the others."""
from __future__ import annotations

import json
import logging
import os
from typing import Any, Callable
from urllib.parse import quote

log = logging.getLogger("resileos.improve")

HttpPost = Callable[..., Any]
HttpGet = Callable[..., Any]


def _env(name: str) -> str:
    return str(os.getenv(name, "") or "").strip()


def improve_recipients() -> list[str]:
    raw = _env("RESILEOS_IMPROVE_EMAIL") or "james@resileosai.fun"
    out: list[str] = []
    for part in raw.replace(";", ",").split(","):
        addr = part.strip()
        if addr and "@" in addr and addr not in out:
            out.append(addr)
    return out


def github_repo() -> str:
    named = _env("GITHUB_REPOSITORY") or _env("RESILEOS_GITHUB_REPO")
    if named and "/" in named:
        return named
    return "jackyreaps/Resileos-QAI"


def _post(http_post: HttpPost | None, url: str, **kwargs: Any) -> Any:
    if http_post is not None:
        return http_post(url, **kwargs)
    import requests

    return requests.post(url, timeout=kwargs.pop("timeout", 8), **kwargs)


def _get(http_get: HttpGet | None, url: str, **kwargs: Any) -> Any:
    if http_get is not None:
        return http_get(url, **kwargs)
    import requests

    return requests.get(url, timeout=kwargs.pop("timeout", 8), **kwargs)


def send_webhook(report: dict[str, Any], *, http_post: HttpPost | None = None) -> dict[str, Any]:
    url = _env("RESILEOS_IMPROVE_WEBHOOK_URL")
    secret = _env("RESILEOS_IMPROVE_WEBHOOK_SECRET")
    if not url or not secret:
        return {"ok": False, "skipped": True, "reason": "webhook unset"}
    try:
        response = _post(
            http_post,
            url,
            json=report,
            headers={
                "Authorization": f"Bearer {secret}",
                "Content-Type": "application/json",
            },
            timeout=8,
        )
        status = int(getattr(response, "status_code", 0) or 0)
        if status >= 400:
            response = _post(
                http_post,
                url,
                json=report,
                headers={
                    "Authorization": f"Bearer {secret}",
                    "Content-Type": "application/json",
                },
                timeout=8,
            )
            status = int(getattr(response, "status_code", 0) or 0)
        return {"ok": 200 <= status < 300, "status": status, "skipped": False}
    except Exception as exc:
        log.warning("improve webhook failed: %s", type(exc).__name__)
        try:
            response = _post(
                http_post,
                url,
                json=report,
                headers={
                    "Authorization": f"Bearer {secret}",
                    "Content-Type": "application/json",
                },
                timeout=8,
            )
            status = int(getattr(response, "status_code", 0) or 0)
            return {"ok": 200 <= status < 300, "status": status, "skipped": False}
        except Exception as retry_exc:
            log.warning("improve webhook retry failed: %s", type(retry_exc).__name__)
            return {"ok": False, "skipped": False, "reason": type(retry_exc).__name__}


def send_email_copy(report: dict[str, Any], *, http_post: HttpPost | None = None) -> dict[str, Any]:
    key = _env("RESEND_API_KEY") or _env("EMAIL_API_KEY")
    if not key:
        return {"ok": False, "skipped": True, "reason": "resend unset"}
    recipients = improve_recipients()
    if not recipients:
        return {"ok": False, "skipped": True, "reason": "no recipients"}
    kind = str(report.get("class") or report.get("kind") or "bug")
    label = {"bug": "Bug", "parameter": "Tuning", "feature": "Feature"}.get(kind, "Report")
    title = str(report.get("title") or "Improvement report")
    sender = _env("RESILEOS_IMPROVE_FROM") or "reports@resileosai.fun"
    body = "\n".join(
        [
            str(report.get("summary") or title),
            "",
            f"Where: {report.get('where') or 'unknown'}",
            f"Fingerprint: {report.get('fingerprint') or ''}",
            f"Count: {(report.get('evidence') or {}).get('count') or 1}",
            f"App version: {report.get('app_version') or 'unknown'}",
        ]
    )
    url = _env("EMAIL_API_URL") or "https://api.resend.com/emails"
    try:
        response = _post(
            http_post,
            url,
            json={"from": sender, "to": recipients, "subject": f"[Resileos] {label}: {title}", "text": body},
            headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
            timeout=8,
        )
        status = int(getattr(response, "status_code", 0) or 0)
        return {"ok": 200 <= status < 300, "status": status, "skipped": False}
    except Exception as exc:
        log.warning("improve email failed: %s", type(exc).__name__)
        return {"ok": False, "skipped": False, "reason": type(exc).__name__}


def _github_headers(token: str) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }


def find_github_issue(fingerprint: str, *, http_get: HttpGet | None = None) -> dict[str, Any] | None:
    token = _env("GITHUB_TOKEN")
    if not token or not fingerprint:
        return None
    repo = github_repo()
    query = quote(f'repo:{repo} label:self-improvement "{fingerprint}" in:body')
    url = f"https://api.github.com/search/issues?q={query}"
    try:
        response = _get(http_get, url, headers=_github_headers(token), timeout=8)
        data = response.json() if hasattr(response, "json") else {}
        items = data.get("items") if isinstance(data, dict) else None
        if items:
            return items[0]
    except Exception as exc:
        log.warning("improve github search failed: %s", type(exc).__name__)
    return None


def open_github_issue(
    report: dict[str, Any],
    *,
    http_post: HttpPost | None = None,
    http_get: HttpGet | None = None,
) -> dict[str, Any]:
    token = _env("GITHUB_TOKEN")
    if not token:
        return {"ok": False, "skipped": True, "reason": "github unset"}
    fingerprint = str(report.get("fingerprint") or "")
    existing = find_github_issue(fingerprint, http_get=http_get)
    if existing:
        return {
            "ok": True,
            "skipped": False,
            "deduped": True,
            "number": existing.get("number"),
            "url": existing.get("html_url"),
        }
    repo = github_repo()
    title = f"[self-improvement] {report.get('title') or 'Bug'}"
    body = "\n".join(
        [
            str(report.get("summary") or ""),
            "",
            f"- class: `{report.get('class')}`",
            f"- where: `{report.get('where')}`",
            f"- fingerprint: `{fingerprint}`",
            f"- count: `{(report.get('evidence') or {}).get('count') or 1}`",
            f"- app_version: `{report.get('app_version') or ''}`",
            "",
            "Evidence (redacted):",
            "```",
            json.dumps(report.get("evidence") or {}, indent=2)[:3000],
            "```",
            "",
            "Owner: label stays `self-improvement`. Dispatch the **Self-improvement**",
            "workflow, or add that label, to prepare a fix branch. No outside assistant is required.",
        ]
    )
    try:
        response = _post(
            http_post,
            f"https://api.github.com/repos/{repo}/issues",
            json={"title": title[:240], "body": body, "labels": ["self-improvement"]},
            headers=_github_headers(token),
            timeout=8,
        )
        status = int(getattr(response, "status_code", 0) or 0)
        payload = {}
        try:
            payload = response.json()
        except Exception:
            payload = {}
        return {
            "ok": 200 <= status < 300,
            "status": status,
            "skipped": False,
            "number": payload.get("number") if isinstance(payload, dict) else None,
            "url": payload.get("html_url") if isinstance(payload, dict) else None,
        }
    except Exception as exc:
        log.warning("improve github issue failed: %s", type(exc).__name__)
        return {"ok": False, "skipped": False, "reason": type(exc).__name__}


def fan_out(
    report: dict[str, Any],
    *,
    http_post: HttpPost | None = None,
    http_get: HttpGet | None = None,
) -> dict[str, Any]:
    """Call every configured sink. Failures stay isolated."""
    results = {
        "webhook": send_webhook(report, http_post=http_post),
        "email": send_email_copy(report, http_post=http_post),
        "github": {"ok": False, "skipped": True, "reason": "not a bug"},
    }
    if str(report.get("class") or "") == "bug":
        results["github"] = open_github_issue(report, http_post=http_post, http_get=http_get)
    return results
