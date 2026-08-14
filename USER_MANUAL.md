# Build Memories User Manual

## What Build Memories does

Build Memories converts your archived Codex conversations into searchable memory for a local LLM.

It reads Codex archived-session JSONL files, extracts completed user/assistant conversation turns, and sends those turns to a TencentDB Agent Memory-compatible local gateway. The gateway stores and indexes the material so your local LLM can retrieve a small, relevant history packet before answering a new prompt.

```text
Codex archived chats
        ↓
Build Memories
        ↓
TencentDB-compatible local memory gateway
        ↓
Relevant recalled context for your local LLM
```

Build Memories is not a chatbot, a hosted service, or a replacement for your LLM. It is an import tool that gives your local LLM access to prior conversations.

## What it reads

The first release supports Codex archived sessions in:

```text
~/.codex/archived_sessions/*.jsonl
```

It reads only the session identity, working-directory metadata, user text, and assistant text needed to form completed conversation turns. It ignores tool output, internal event noise, images, and incomplete turns.

## What it writes

Build Memories does not edit, move, or delete any Codex archive.

When you choose `--apply`, it writes completed turns to your configured memory gateway through its HTTP API:

```text
POST /capture
POST /session/end
```

It also writes a local import manifest. The manifest records each successful turn so you can rerun an interrupted import without duplicating memory entries.

## Before you begin

You need:

1. Python 3.9 or later.
2. A local TencentDB Agent Memory-compatible gateway that provides `/capture`, `/recall`, and `/session/end` endpoints.
3. A local Codex archive directory.

The gateway URL is configurable. Build Memories does not include a TencentDB server or upload content to a hosted service.

## Preview an import

Run a preview first. It reads your archive and reports how many completed conversations it can import, but it does not write any memory:

```bash
python3 build_memories.py --source-root ~/.codex/archived_sessions
```

## Import the archive

After reviewing the preview, add `--apply`:

```bash
python3 build_memories.py \
  --source-root ~/.codex/archived_sessions \
  --gateway-url http://127.0.0.1:8420 \
  --apply
```

If the import is stopped, run the same command again. The local manifest causes already-imported turns to be skipped.

## Make the memory available to a local LLM

Your LLM application should call the gateway before generating an answer:

```text
POST /recall
{ "query": "current user question", "session_key": "your-llm-session" }
```

Put the returned context into the model prompt as recalled history. Keep it bounded: retrieve only the few results relevant to the new question, rather than injecting your entire chat archive.

## Privacy and safety

- Keep your gateway on your own machine unless you have explicitly chosen a secure remote deployment.
- Treat imported chats as recalled context, not as verified current truth.
- Review source archives before importing them if they may contain credentials, private third-party information, or material you do not want your local LLM to retrieve.
- Use a local-only visibility policy unless you have deliberately reviewed material for remote-model use.
