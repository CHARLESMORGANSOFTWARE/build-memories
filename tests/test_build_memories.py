from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path


MODULE_PATH = Path(__file__).resolve().parents[1] / "build_memories.py"


def load_module():
    spec = importlib.util.spec_from_file_location("build_memories", MODULE_PATH)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def write_archive(path: Path) -> None:
    events = [
        {"type": "session_meta", "payload": {"id": "archive-1", "timestamp": "2026-08-13T00:00:00Z", "cwd": "/project"}},
        {"type": "turn_context", "payload": {"turn_id": "turn-1"}},
        {"type": "response_item", "payload": {"type": "message", "role": "user", "content": [{"type": "input_text", "text": "What did we decide?"}]}},
        {"type": "response_item", "payload": {"type": "message", "role": "assistant", "content": [{"type": "output_text", "text": "Use local-only memory."}]}},
    ]
    path.write_text("\n".join(json.dumps(event) for event in events) + "\n", encoding="utf-8")


class FakeGateway:
    def __init__(self) -> None:
        self.captures: list[dict[str, object]] = []
        self.finished: list[dict[str, object]] = []

    def capture(self, payload: dict[str, object]) -> dict[str, object]:
        self.captures.append(payload)
        return {"ok": True}

    def end_session(self, payload: dict[str, object]) -> dict[str, object]:
        self.finished.append(payload)
        return {"ok": True}


class BuildMemoriesTests(unittest.TestCase):
    def test_preview_extracts_completed_turn_without_writing(self) -> None:
        memory = load_module()
        with tempfile.TemporaryDirectory() as tmpdir:
            source = Path(tmpdir, "archives")
            source.mkdir()
            write_archive(source / "archive.jsonl")
            state = Path(tmpdir, "state.json")
            gateway = FakeGateway()

            report = memory.import_archives(source, state, gateway, apply=False)

        self.assertEqual(1, report["turn_count"])
        self.assertEqual([], gateway.captures)
        self.assertFalse(state.exists())

    def test_apply_records_provenance_and_rerun_skips_captured_turn(self) -> None:
        memory = load_module()
        with tempfile.TemporaryDirectory() as tmpdir:
            source = Path(tmpdir, "archives")
            source.mkdir()
            archive = source / "archive.jsonl"
            write_archive(archive)
            state = Path(tmpdir, "state.json")
            first_gateway = FakeGateway()

            first = memory.import_archives(source, state, first_gateway, apply=True, project="demo")
            second_gateway = FakeGateway()
            second = memory.import_archives(source, state, second_gateway, apply=True, project="demo")

            metadata = json.loads(str(first_gateway.captures[0]["assistant_content"]).split("[build-memories-metadata]\n", 1)[1])

        self.assertEqual(1, first["imported_turn_count"])
        self.assertEqual("build-memories:demo:archive-1", first_gateway.captures[0]["session_key"])
        self.assertEqual("codex-archived-session", metadata["source"])
        self.assertEqual("local_only", metadata["visibility"])
        self.assertEqual(str(archive.resolve()), metadata["source_path"])
        self.assertEqual([], second_gateway.captures)
        self.assertEqual(1, second["skipped_turn_count"])

