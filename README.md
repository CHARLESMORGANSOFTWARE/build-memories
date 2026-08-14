# Build Memories

Turn your archived Codex chats into searchable memory for a local LLM.

Build Memories is a small, local-first CLI that reads Codex archived-session JSONL, extracts completed user/assistant turns, and sends them to a TencentDB Agent Memory-compatible gateway. It is safe by default: preview mode does not write anything, source archives are never modified, and every successful turn is checkpointed to prevent duplicates.

## Quick start

```bash
python3 build_memories.py --source-root ~/.codex/archived_sessions
python3 build_memories.py \
  --source-root ~/.codex/archived_sessions \
  --gateway-url http://127.0.0.1:8420 \
  --apply
```

See [USER_MANUAL.md](USER_MANUAL.md) for setup, privacy guidance, recovery behavior, and local-LLM retrieval.

## Gateway contract

The configured gateway must provide these JSON HTTP endpoints:

- `POST /capture` — accepts `user_content`, `assistant_content`, `session_key`, and `session_id`.
- `POST /session/end` — accepts `session_key` and `session_id`.
- `POST /recall` — used by your LLM application to retrieve relevant memory.

Build Memories does not ship a database server, a hosted service, or a model. It is an import bridge between your local Codex archive and your own memory gateway.

## Privacy

The importer labels records `local_only`. Keep the gateway local unless you intentionally choose and secure a remote deployment. Review archives before importing: chat history can contain private information.

## Status

Initial release: Codex archived-session JSONL support.

## License

[MIT](LICENSE)
