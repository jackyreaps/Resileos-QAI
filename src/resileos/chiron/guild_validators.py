"""Deterministic Guild artifact validators. No LLM judging."""
from __future__ import annotations

import hashlib
import json
from typing import Any, Callable, Mapping

from resileos.agents.rslz_exporter import ExportRejected, strip_for_rslz_export
from resileos.agents.schemas import SoulCharter
from resileos.spectral.crawlers import MetaCodexCone

ALLOWED_MATH_AXIOMS = frozenset({"peano", "equality", "extensionality", "induction"})
ValidatorFn = Callable[..., dict[str, Any]]


def _digest(payload: Any) -> str:
    blob = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")
    return hashlib.sha3_256(blob).hexdigest()


def _report(passed: bool, diagnostics: list[str], payload: Any) -> dict[str, Any]:
    return {
        "passed": bool(passed) and not diagnostics,
        "diagnostics": list(diagnostics),
        "audit_digest": _digest(payload),
    }


def validate_agent_code(payload: Mapping[str, Any] | None, *, signing_key: bytes | str) -> dict[str, Any]:
    artifact = dict(payload or {})
    diagnostics: list[str] = []
    charter = SoulCharter.from_dict(artifact.get("charter") or {})
    if not charter.verify(signing_key):
        diagnostics.append("SoulCharter signature is missing or invalid.")
    dry = artifact.get("dry_run") if isinstance(artifact.get("dry_run"), dict) else {}
    tests = list(dry.get("tests") or [])
    if not dry.get("passed") or not tests or not all(bool(row.get("passed")) for row in tests if isinstance(row, dict)):
        diagnostics.append("The automated dry-run suite did not pass.")
    leaks = artifact.get("styx_leaks") or []
    if leaks:
        diagnostics.append("A Styx boundary leak was found.")
    if artifact.get("fail_closed") is not True:
        diagnostics.append("Fail-closed error handling is missing.")
    if not str(artifact.get("runner_fn") or "").strip():
        diagnostics.append("A deterministic runner is missing.")
    try:
        strip_for_rslz_export(artifact)
    except (ExportRejected, ValueError, TypeError):
        diagnostics.append("The agent artifact still contains secret material.")
    return _report(not diagnostics, diagnostics, artifact)


def validate_site_bundle(payload: Mapping[str, Any] | None, **_: Any) -> dict[str, Any]:
    artifact = dict(payload or {})
    diagnostics: list[str] = []
    manifest = artifact.get("manifest") if isinstance(artifact.get("manifest"), dict) else {}
    routes = list(manifest.get("routes") or [])
    if not str(manifest.get("lang") or "").strip():
        diagnostics.append("The site is missing a language tag.")
    if len(routes) < 2:
        diagnostics.append("A multi-page site needs at least two routes.")
    paths = []
    for route in routes:
        if not isinstance(route, dict):
            diagnostics.append("A route entry is not a structured page.")
            continue
        path = str(route.get("path") or "").strip()
        title = str(route.get("title") or "").strip()
        if not path or not title:
            diagnostics.append("Every route needs a path and a title.")
        paths.append(path)
        for image in route.get("images") or []:
            if not isinstance(image, dict) or not str(image.get("alt") or "").strip():
                diagnostics.append("Every image needs alternative text.")
                break
    known = {path for path in paths if path}
    if len(known) != len([path for path in paths if path]):
        diagnostics.append("Route paths must be unique.")
    for route in routes:
        if not isinstance(route, dict):
            continue
        for link in route.get("links") or []:
            if str(link) not in known:
                diagnostics.append("A broken internal link was found.")
                break
    return _report(not diagnostics, diagnostics, artifact)


def validate_cinema_sequence(payload: Mapping[str, Any] | None, **_: Any) -> dict[str, Any]:
    artifact = dict(payload or {})
    diagnostics: list[str] = []
    scenes = list(artifact.get("scenes") or [])
    if len(scenes) < 4:
        diagnostics.append("A cinema sequence needs at least four linked scenes.")
    anchor = str(artifact.get("character_anchor") or "")
    ids = [str(scene.get("id") or "") for scene in scenes if isinstance(scene, dict)]
    for index, scene in enumerate(scenes):
        if not isinstance(scene, dict):
            diagnostics.append("A scene entry is not structured.")
            continue
        if str(scene.get("character_anchor") or "") != anchor or not anchor:
            diagnostics.append("Character anchor consistency failed.")
        try:
            score = float(scene.get("keep_score") or 0.0)
        except (TypeError, ValueError):
            score = 0.0
        if score < 0.75:
            diagnostics.append("A scene keep score is below 0.75.")
        if scene.get("recipe_lock") is not True:
            diagnostics.append("A visual recipe lock is missing.")
        nxt = str(scene.get("next") or "")
        if index < len(scenes) - 1:
            expected = ids[index + 1] if index + 1 < len(ids) else ""
            if nxt != expected:
                diagnostics.append("Scenes are not linked in order.")
        elif nxt:
            diagnostics.append("The last scene should not point past the sequence.")
    return _report(not diagnostics, diagnostics, artifact)


def validate_math_proof(payload: Mapping[str, Any] | None, **_: Any) -> dict[str, Any]:
    artifact = dict(payload or {})
    diagnostics: list[str] = []
    nodes = [row for row in (artifact.get("nodes") or []) if isinstance(row, dict)]
    if not nodes:
        diagnostics.append("The proof artifact has no definition nodes.")
    if int(artifact.get("sorry_count") or 0) != 0:
        diagnostics.append("The proof still has open sorry gaps.")
    lean_ref = str(artifact.get("lean") or "future_external")
    if lean_ref not in {"", "future_external"}:
        diagnostics.append("Lean remains a future external checker and is not on this path.")
    allowed = frozenset(str(row.get("id") or "") for row in nodes if row.get("id"))
    cone = MetaCodexCone(
        headline_id=str(artifact.get("headline_id") or "proof"),
        allowed_nodes=allowed,
        require_lean_cert=False,
    )
    known = set(allowed)
    for node in nodes:
        ident = str(node.get("id") or "")
        provenance = str(node.get("provenance") or "")
        if provenance == "RETROFITTED_FOLK":
            diagnostics.append("A RETROFITTED_FOLK gap is still in the dependency cone.")
        if provenance != "LEARNED_STRUCTURAL":
            diagnostics.append("Every proof node must be LEARNED_STRUCTURAL.")
        if not cone.contains(ident) or not cone.is_lean_verified(ident):
            diagnostics.append("A node sits outside the structural dependency cone.")
        for axiom in node.get("axioms") or []:
            if str(axiom) not in ALLOWED_MATH_AXIOMS:
                diagnostics.append("An axiom check failed.")
                break
        for dep in node.get("depends_on") or []:
            if str(dep) not in known:
                diagnostics.append("A dependency leaves the audited cone.")
                break
    return _report(not diagnostics, diagnostics, artifact)


VALIDATORS: dict[str, ValidatorFn] = {
    "validate_agent_code": validate_agent_code,
    "validate_site_bundle": validate_site_bundle,
    "validate_cinema_sequence": validate_cinema_sequence,
    "validate_math_proof": validate_math_proof,
}


def run_validator(key: str, payload: Mapping[str, Any] | None, *, signing_key: bytes | str) -> dict[str, Any]:
    fn = VALIDATORS.get(str(key or ""))
    if fn is None:
        return {"passed": False, "diagnostics": [f"Unknown validator {key}"], "audit_digest": ""}
    if key == "validate_agent_code":
        return fn(payload, signing_key=signing_key)
    return fn(payload)
