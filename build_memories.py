#!/usr/bin/env python3
"""Import archived Codex conversations into a compatible local memory gateway."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import tempfile
from pathlib import Path
from typing import Mapping, Protocol
from urllib import request as urllib_request


DEFAULT_SOURCE_ROOT = Path("~/.codex/archived_sessions").expanduser()
DEFAULT_STATE_PATH = Path("~/.local/share/build-memories/imported.json").expanduser()
DEFAULT_GATEWAY_URL = "http://127.0.0.1:8420"


class Gateway(Protocol):
    def capture(self, payload: dict[str, object]) -> Mapping[str, object]: ...

    def end_session(self, payload: dict[str, object]) -> Mapping[str, object]: ...


class HttpGateway:
    def __init__(self, base_url: str) -> None:
        self.base_url = base_url.rstrip("/")

    def capture(self, payload: dict[str, object]) -> Mapping[str, object]:
        return self._post("/capture", payload)

    def end_session(self, payload: dict[str, object]) -> Mapping[str, object]:
        return self._post("/session/end", payload)

    def _post(self, path: str, payload: dict[str, object]) -> Mapping[str, object]:
        request = urllib_request.Request(
            f"{self.base_url}{path}",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            method="POST",
            headers={"content-type": "application/json", "accept": "application/json"},
        )
        with urllib_request.urlopen(request, timeout=10) as response:
            result = json.loads(response.read().decode("utf-8"))
        if not isinstance(result, Mapping):
            raise ValueError(f"unexpected response from {path}")
        return result


def import_archives(source_root: Path, state_path: Path, gateway: Gateway, *, apply: bool, project: str = "global") -> dict[str, int]:
    state = _load_state(state_path)
    report = {"session_count": 0, "turn_count": 0, "imported_turn_count": 0, "skipped_turn_count": 0, "failed_session_count": 0}
    for archive in sorted(source_root.expanduser().glob("*.jsonl")):
        report["session_count"] += 1
        metadata, turns = _extract_turns(archive)
        report["turn_count"] += len(turns)
        source_key = str(archive.resolve())
        digest = _sha256(archive)
        entry = state["sessions"].get(source_key, {})
        imported = set(entry.get("turns", [])) if entry.get("sha256") == digest else set()
        if not apply:
            report["skipped_turn_count"] += len(imported)
            continue
        try:
            for turn_number, user_text, assistant_text in turns:
                if turn_number in imported:
                    report["skipped_turn_count"] += 1
                    continue
                gateway.capture(_capture_payload(metadata, turn_number, user_text, assistant_text, archive, project))
                imported.add(turn_number)
                state["sessions"][source_key] = {"sha256": digest, "session_id": metadata["id"], "turns": sorted(imported)}
                _atomic_json(state_path, state)
                report["imported_turn_count"] += 1
            gateway.end_session({"session_key": _session_key(project, metadata["id"]), "session_id": metadata["id"]})
        except Exception:
            report["failed_session_count"] += 1
    return report


def _extract_turns(path: Path) -> tuple[dict[str, str], list[tuple[int, str, str]]]:
    metadata = {"id": path.stem, "timestamp": "", "cwd": ""}
    turns: list[tuple[int, str, str]] = []
    user_parts: list[str] = []
    assistant_parts: list[str] = []
    turn_number = 0

    def finish_turn() -> None:
        user = "\n".join(user_parts).strip()
        assistant = "\n".join(assistant_parts).strip()
        if user and assistant:
            turns.append((turn_number, user, assistant))
        user_parts.clear()
        assistant_parts.clear()

    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        payload = event.get("payload") if isinstance(event, Mapping) else None
        if not isinstance(payload, Mapping):
            continue
        if event.get("type") == "session_meta":
            metadata = {"id": str(payload.get("id") or metadata["id"]), "timestamp": str(payload.get("timestamp") or ""), "cwd": str(payload.get("cwd") or "")}
        elif event.get("type") == "turn_context":
            finish_turn()
            turn_number += 1
        elif event.get("type") == "response_item" and payload.get("type") == "message" and isinstance(payload.get("content"), list):
            if payload.get("role") == "user":
                text = _message_text(payload["content"], "input_text")
                if text:
                    user_parts.append(text)
            elif payload.get("role") == "assistant":
                text = _message_text(payload["content"], "output_text")
                if text:
                    assistant_parts.append(text)
    finish_turn()
    return metadata, turns


def _message_text(content: list[object], block_type: str) -> str:
    return "\n".join(str(item.get("text") or "").strip() for item in content if isinstance(item, Mapping) and item.get("type") == block_type and str(item.get("text") or "").strip())


def _capture_payload(metadata: Mapping[str, str], turn_number: int, user_text: str, assistant_text: str, archive: Path, project: str) -> dict[str, object]:
    provenance = {"source": "codex-archived-session", "source_path": str(archive.resolve()), "turn_number": turn_number, "session_timestamp": metadata["timestamp"], "workspace": metadata["cwd"], "visibility": "local_only"}
    return {"user_content": user_text[:20_000], "assistant_content": f"{assistant_text[:30_000]}\n\n[build-memories-metadata]\n{json.dumps(provenance, ensure_ascii=False, sort_keys=True)}", "session_key": _session_key(project, metadata["id"]), "session_id": metadata["id"]}


def _session_key(project: str, session_id: str) -> str:
    return f"build-memories:{_slug(project)}:{_slug(session_id)}"


def _slug(value: str) -> str:
    text = "".join(character if character.isalnum() else "-" for character in str(value).lower())
    return "-".join(part for part in text.split("-") if part) or "default"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load_state(path: Path) -> dict[str, dict[str, object]]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    except (OSError, json.JSONDecodeError):
        payload = {}
    return {"sessions": dict(payload.get("sessions", {})) if isinstance(payload, Mapping) and isinstance(payload.get("sessions", {}), Mapping) else {}}


def _atomic_json(path: Path, payload: Mapping[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix=".build-memories-", dir=path.parent)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2, sort_keys=True)
            handle.write("\n")
        Path(temporary).replace(path)
    finally:
        Path(temporary).unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, default=DEFAULT_SOURCE_ROOT)
    parser.add_argument("--state-path", type=Path, default=DEFAULT_STATE_PATH)
    parser.add_argument("--gateway-url", default=DEFAULT_GATEWAY_URL)
    parser.add_argument("--project", default="global")
    parser.add_argument("--apply", action="store_true", help="Write memory; omit for a read-only preview.")
    args = parser.parse_args()
    report = import_archives(args.source_root, args.state_path, HttpGateway(args.gateway_url), apply=args.apply, project=args.project)
    print(json.dumps(report, sort_keys=True))
    return 1 if report["failed_session_count"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
