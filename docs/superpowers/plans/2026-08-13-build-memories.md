# Build Memories Implementation Plan

**Goal:** Provide a public, safe-by-default CLI that imports Codex archived-session JSONL into a compatible local memory gateway.

**Architecture:** Parse only `session_meta`, `turn_context`, and user/assistant text message events. Send completed turns to configurable `/capture` and `/session/end` endpoints; checkpoint every captured turn in a user-owned manifest so a rerun cannot duplicate it.

**Tech Stack:** Python 3 standard library, unittest, GitHub.

### Task 1: Test archive parsing and resumable gateway import

- [ ] Add controlled JSONL fixtures and fake gateway tests for dry-run, turn extraction, provenance, and interrupted-turn resumption.
- [ ] Verify the tests fail before the CLI exists.

### Task 2: Implement the standalone CLI

- [ ] Add `build_memories.py` with no Telethryve imports or absolute product paths.
- [ ] Run focused tests and Python compilation.

### Task 3: Document and publish

- [ ] Add an MIT license, README, user manual, `.gitignore`, and an explicit privacy boundary.
- [ ] Initialize Git, commit the tested source, create a public GitHub repository, and push `main`.
